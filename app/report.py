import bisect
import json
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import core

VERY_HIGH = 250
SLOT_MIN = 5
MEAL_KINDS = ("breakfast", "lunch", "snack", "dinner", "night")


def pct(sorted_vals, p):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p / 100.0
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


def _hm(s, dflt):
    try:
        h, m = str(s).split(":")
        v = int(h) * 60 + int(m)
        return v if 0 <= v < 1440 else dflt
    except (ValueError, AttributeError):
        return dflt


def meal_kind(ldt, settings):
    m = ldt.hour * 60 + ldt.minute
    lunch = _hm(settings.get("meal_lunch"), 630)
    snack = _hm(settings.get("meal_snack"), 900)
    dinner = _hm(settings.get("meal_dinner"), 1050)
    night = _hm(settings.get("meal_night"), 1320)
    if m < 240 or m >= night:
        return "night"
    if m < lunch:
        return "breakfast"
    if m < snack:
        return "lunch"
    if m < dinner:
        return "snack"
    return "dinner"


def bolus_kind(event):
    if event == "SMB":
        return "smb"
    if event == "External Insulin":
        return "external"
    return "manual"


def _raw(s):
    try:
        v = json.loads(s)
        return v if isinstance(v, dict) else {}
    except (TypeError, ValueError):
        return {}


def scheduled_basal():
    """Scheduled basal rates of the latest uploaded profile: [(seconds_from_midnight, U/h)], or []."""
    row = core.conn().execute("SELECT raw FROM profiles ORDER BY ts DESC LIMIT 1").fetchone()
    if not row:
        return []
    try:
        obj = json.loads(row[0])
        if isinstance(obj, list):
            obj = obj[0] if obj else {}
        store = obj.get("store") or {}
        prof = store.get(obj.get("defaultProfile") or "default") or (next(iter(store.values())) if store else {})
        out = []
        for b in prof.get("basal") or []:
            secs = b.get("timeAsSeconds")
            if secs is None:
                hh, mm = str(b.get("time", "00:00")).split(":")[:2]
                secs = int(hh) * 3600 + int(mm) * 60
            out.append((int(secs), float(b["value"])))
        return sorted(out)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        return []


def basal_segments(temps, t0, t1, tz, sched):
    """temps: [(ts, rate, duration_min)] sorted by ts, may start before t0. A new temp basal replaces the one
    before it, so a segment ends at the next start at the latest. Gaps are filled with the scheduled basal.
    Returns [[start_ms, end_ms, U/h, 'temp'|'sched']] clipped to [t0, t1]."""
    segs = []
    n = len(temps)
    for i, (ts, rate, dur) in enumerate(temps):
        end = ts + int((dur or 0) * 60000)
        if i + 1 < n:
            end = min(end, temps[i + 1][0])
        s, e = max(ts, t0), min(end, t1)
        if e > s and rate is not None:
            segs.append([s, e, rate, "temp"])

    def fill(a, b):
        if not sched or b <= a:
            return []
        pts = []
        d = datetime.fromtimestamp(a / 1000, tz).date() - timedelta(days=1)
        last = datetime.fromtimestamp(b / 1000, tz).date()
        while d <= last:
            mid = datetime(d.year, d.month, d.day, tzinfo=tz)
            for secs, val in sched:
                pts.append((int((mid + timedelta(seconds=secs)).timestamp() * 1000), val))
            d += timedelta(days=1)
        pts.sort()
        out = []
        for i, (pt, val) in enumerate(pts):
            nxt = pts[i + 1][0] if i + 1 < len(pts) else b + 1
            s, e = max(pt, a), min(nxt, b)
            if e > s:
                out.append([s, e, val, "sched"])
        return out

    out, cur = [], t0
    for s, e, r, k in segs:
        if s > cur:
            out += fill(cur, s)
        out.append([s, e, r, k])
        cur = max(cur, e)
    if cur < t1:
        out += fill(cur, t1)
    return out


def _temps(c, t0, t1):
    rows = c.execute("SELECT ts, rate, duration FROM treatments WHERE event='Temp Basal' AND ts>=? AND ts<? ORDER BY ts",
                     (t0 - 6 * 3600000, t1)).fetchall()
    return [(ts, rate, dur) for ts, rate, dur in rows]


def _effective_end(t1):
    return min(t1, int(datetime.now(timezone.utc).timestamp() * 1000))


def build(days, settings, end_date=None):
    """Returns the report in mg/dL. All conversion to the display unit happens later."""
    tz = ZoneInfo(settings.get("tz") or "Europe/Berlin")
    low, high = float(settings["low"]), float(settings["high"])
    now = datetime.now(tz)
    end = end_date or now.date()
    start = end - timedelta(days=days - 1)
    t0 = int(datetime(start.year, start.month, start.day, tzinfo=tz).timestamp() * 1000)
    t1 = int(datetime(end.year, end.month, end.day, tzinfo=tz).timestamp() * 1000) + 86400000
    c = core.conn()
    ent = c.execute("SELECT ts, sgv FROM entries WHERE ts>=? AND ts<? ORDER BY ts", (t0, t1)).fetchall()
    tre = c.execute("SELECT ts, event, insulin, carbs, raw FROM treatments WHERE ts>=? AND ts<? AND event!='Temp Basal'",
                    (t0, t1)).fetchall()
    stat = c.execute("SELECT COUNT(*) FROM status WHERE ts>=? AND ts<?", (t0, t1)).fetchone()[0]

    day_index = {}
    mids = []
    daily = []
    for i in range(days):
        d = start + timedelta(days=i)
        day_index[d] = len(daily)
        mids.append(int(datetime(d.year, d.month, d.day, tzinfo=tz).timestamp() * 1000))
        daily.append({"date": d.isoformat(), "n": 0, "sum": 0.0, "sq": 0.0, "low": 0, "range": 0, "high": 0, "vhigh": 0,
                      "carbs": 0.0, "fpu": 0.0, "bolus": 0.0, "manual": 0.0, "smb": 0.0, "smb_n": 0, "basal": 0.0,
                      "meals": {k: 0.0 for k in MEAL_KINDS},
                      "has_carbs": False, "has_ins": False})

    bins = [[] for _ in range(48)]
    allv = []
    for ts, sgv in ent:
        ldt = datetime.fromtimestamp(ts / 1000, tz)
        idx = day_index.get(ldt.date())
        if idx is None:
            continue
        d = daily[idx]
        d["n"] += 1
        d["sum"] += sgv
        d["sq"] += sgv * sgv
        if sgv < low:
            d["low"] += 1
        elif sgv <= high:
            d["range"] += 1
        elif sgv <= VERY_HIGH:
            d["high"] += 1
        else:
            d["vhigh"] += 1
        bins[ldt.hour * 2 + (1 if ldt.minute >= 30 else 0)].append(sgv)
        allv.append(sgv)

    meal_ts = []
    for ts, ev, ins, carbs, raw in tre:
        ldt = datetime.fromtimestamp(ts / 1000, tz)
        idx = day_index.get(ldt.date())
        if idx is None:
            continue
        d = daily[idx]
        if carbs and carbs > 0:
            if not _raw(raw).get("fpuID") and carbs >= 5:
                meal_ts.append(ts)
            if _raw(raw).get("fpuID"):
                d["fpu"] += carbs
            else:
                d["carbs"] += carbs
                d["meals"][meal_kind(ldt, settings)] += carbs
            d["has_carbs"] = True
        if ins and ins > 0:
            k = bolus_kind(ev)
            d["bolus"] += ins
            d["has_ins"] = True
            if k == "smb":
                d["smb"] += ins
                d["smb_n"] += 1
            elif k == "manual":
                d["manual"] += ins

    eff = _effective_end(t1)
    for s, e, rate, _k in basal_segments(_temps(c, t0, t1), t0, eff, tz, scheduled_basal()):
        i = max(bisect.bisect_right(mids, s) - 1, 0)
        while s < e and i < len(daily):
            nxt = mids[i + 1] if i + 1 < len(mids) else t1
            part = min(e, nxt)
            daily[i]["basal"] += rate * (part - s) / 3600000.0
            daily[i]["has_ins"] = True
            s = part
            i += 1

    meal_ts.sort()
    win = {k: {"n": 0, "sum": 0, "inr": 0} for k in ("night", "day", "meal")}
    for ts, sgv in ent:
        ldt = datetime.fromtimestamp(ts / 1000, tz)
        if ldt.date() not in day_index:
            continue
        keys = ["night" if ldt.hour < 6 else "day"]
        j = bisect.bisect_right(meal_ts, ts) - 1
        if j >= 0 and ts - meal_ts[j] <= 3 * 3600000:
            keys.append("meal")
        for k in keys:
            w = win[k]
            w["n"] += 1
            w["sum"] += sgv
            if low <= sgv <= high:
                w["inr"] += 1
    windows = {k: {"n": w["n"], "mean": (w["sum"] / w["n"]) if w["n"] else None,
                   "tir": (100.0 * w["inr"] / w["n"]) if w["n"] else None} for k, w in win.items()}

    total = len(allv)
    n_all = total or 1
    cnt = {k: sum(d[k] for d in daily) for k in ("low", "range", "high", "vhigh")}
    mean = (sum(d["sum"] for d in daily) / total) if total else None
    var = (sum(d["sq"] for d in daily) / total - mean * mean) if total else None
    sd = (max(var, 0) ** 0.5) if var is not None else None

    for d in daily:
        n = d["n"]
        d["avg"] = d["sum"] / n if n else None
        d["tir"] = 100.0 * d["range"] / n if n else None
        d["coverage"] = min(100.0, 100.0 * n / (1440 / SLOT_MIN))
        for k in ("sum", "sq"):
            del d[k]

    ins_days = [d for d in daily if d["has_ins"] and d["coverage"] >= 50]
    carb_days = [d for d in daily if d["has_carbs"]]
    agp = []
    for i, b in enumerate(bins):
        b.sort()
        agp.append({"h": i / 2.0, "p10": pct(b, 10), "p25": pct(b, 25), "p50": pct(b, 50), "p75": pct(b, 75), "p90": pct(b, 90)})

    def avg(key, rows):
        return (sum(d[key] for d in rows) / len(rows)) if rows else None

    meal_avg = {k: (sum(d["meals"][k] for d in carb_days) / len(carb_days)) if carb_days else None for k in MEAL_KINDS}
    return {
        "days": days, "from": start.isoformat(), "to": end.isoformat(), "readings": total,
        "coverage": 100.0 * total / (days * 1440 / SLOT_MIN),
        "mean": mean, "sd": sd, "cv": (100.0 * sd / mean) if mean else None,
        "gmi": (3.31 + 0.02392 * mean) if mean else None,
        "zones": {k: 100.0 * cnt[k] / n_all for k in cnt} if total else {k: 0 for k in cnt},
        "low": low, "high": high,
        "insulin_day": (sum(d["bolus"] + d["basal"] for d in ins_days) / len(ins_days)) if ins_days else None,
        "bolus_day": avg("bolus", ins_days), "manual_day": avg("manual", ins_days), "smb_day": avg("smb", ins_days),
        "basal_day": avg("basal", ins_days),
        "carbs_day": avg("carbs", carb_days), "fpu_day": avg("fpu", carb_days), "meal_avg": meal_avg,
        "loop_pct": min(100.0, 100.0 * stat / (days * 1440 / SLOT_MIN)) if stat else None,
        "windows": windows,
        "daily": daily, "agp": agp, "has_data": total > 0,
    }


def _near(series, ts, tol):
    """Reading closest to ts within tol ms, else None. series: sorted [(ts, sgv)]."""
    if not series:
        return None
    i = bisect.bisect_left(series, (ts, -1))
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(series) and abs(series[j][0] - ts) <= tol:
            if best is None or abs(series[j][0] - ts) < abs(best[0] - ts):
                best = series[j]
    return best[1] if best else None


def day(date, settings):
    """Everything needed to draw one day (all glucose values in mg/dL)."""
    tz = ZoneInfo(settings.get("tz") or "Europe/Berlin")
    low, high = float(settings["low"]), float(settings["high"])
    t0 = int(datetime(date.year, date.month, date.day, tzinfo=tz).timestamp() * 1000)
    t1 = int(datetime(date.year, date.month, date.day, tzinfo=tz).timestamp() * 1000) + 86400000
    c = core.conn()
    pad = 4 * 3600000  # look ahead so that a late meal still gets its curve
    ent = c.execute("SELECT ts, sgv FROM entries WHERE ts>=? AND ts<? ORDER BY ts", (t0 - 3600000, t1 + pad)).fetchall()
    tre = c.execute("SELECT ts, event, insulin, carbs, raw FROM treatments WHERE ts>=? AND ts<? AND event!='Temp Basal' ORDER BY ts",
                    (t0 - 3600000, t1 + pad)).fetchall()
    glu = [(ts, v) for ts, v in ent if t0 <= ts < t1]

    boluses, carbs_rows, fpu = [], [], 0.0
    for ts, ev, ins, carbs, raw in tre:
        inside = t0 <= ts < t1
        if ins and ins > 0:
            boluses.append({"ts": ts, "u": ins, "kind": bolus_kind(ev), "in": inside})
        if carbs and carbs > 0:
            r = _raw(raw)
            if r.get("fpuID"):
                if inside:
                    fpu += carbs
            else:
                carbs_rows.append({"ts": ts, "g": carbs, "note": (r.get("foodType") or r.get("notes") or "")[:40],
                                   "fat": r.get("fat"), "protein": r.get("protein"), "in": inside})

    # merge entries made within 20 minutes of each other into one meal
    meals = []
    for r in carbs_rows:
        if meals and r["ts"] - meals[-1]["ts_last"] <= 20 * 60000:
            m = meals[-1]
            m["g"] += r["g"]
            m["ts_last"] = r["ts"]
            m["in"] = m["in"] or r["in"]
            if r["note"] and r["note"] not in m["note"]:
                m["note"] = (m["note"] + " " + r["note"]).strip()
        else:
            meals.append({"ts": r["ts"], "ts_last": r["ts"], "g": r["g"], "note": r["note"], "in": r["in"]})
    meals = [m for m in meals if t0 <= m["ts"] < t1]

    for i, m in enumerate(meals):
        ts = m["ts"]
        nxt = meals[i + 1]["ts"] if i + 1 < len(meals) else ts + 4 * 3600000
        end = min(ts + 3 * 3600000, nxt)
        after = [(t, v) for t, v in ent if ts < t <= end]
        peak = max(after, key=lambda x: x[1]) if after else None
        trough = min(([(t, v) for t, v in ent if ts < t <= min(ts + 4 * 3600000, nxt)] or [None]), key=lambda x: x[1] if x else 0)
        m["kind"] = meal_kind(datetime.fromtimestamp(ts / 1000, tz), settings)
        m["g0"] = _near(ent, ts, 15 * 60000)
        m["peak"] = peak[1] if peak else None
        m["peak_min"] = int((peak[0] - ts) / 60000) if peak else None
        m["min_after"] = trough[1] if trough else None
        m["min_after_min"] = int((trough[0] - ts) / 60000) if trough else None
        m["g2h"] = _near(ent, ts + 120 * 60000, 12 * 60000) if ts + 120 * 60000 <= nxt else None
        m["g3h"] = _near(ent, ts + 180 * 60000, 12 * 60000) if ts + 180 * 60000 <= nxt else None
        m["manual"] = [{"ts": b["ts"], "u": b["u"]} for b in boluses if b["kind"] == "manual" and ts - 30 * 60000 <= b["ts"] <= ts + 15 * 60000]
        smb = [b for b in boluses if b["kind"] == "smb" and ts < b["ts"] <= end]
        m["smb_u"] = sum(b["u"] for b in smb)
        m["smb_n"] = len(smb)
        m["window_min"] = int((end - ts) / 60000)
        m["curve"] = [[int((t - ts) / 60000), v] for t, v in ent if ts - 30 * 60000 <= t <= ts + 3 * 3600000 and (t - ts) % 1 == 0][::1]
        del m["ts_last"]

    temps = _temps(c, t0, t1)
    eff = _effective_end(t1)
    segs = basal_segments(temps, t0, eff, tz, scheduled_basal())
    sched_line = []
    sch = scheduled_basal()
    if sch:
        for s, e, r, k in basal_segments([], t0, eff, tz, sch):
            sched_line.append([s, e, r])

    inside = [b for b in boluses if b["in"]]
    manual = sum(b["u"] for b in inside if b["kind"] == "manual")
    smbs = [b for b in inside if b["kind"] == "smb"]
    ext = sum(b["u"] for b in inside if b["kind"] == "external")
    basal_u = sum(r * (e - s) / 3600000.0 for s, e, r, _k in segs)
    vals = [v for _t, v in glu]
    n = len(vals)
    zones = {
        "low": sum(1 for v in vals if v < low), "range": sum(1 for v in vals if low <= v <= high),
        "high": sum(1 for v in vals if high < v <= VERY_HIGH), "vhigh": sum(1 for v in vals if v > VERY_HIGH),
    }
    by_meal = {k: 0.0 for k in MEAL_KINDS}
    for m in meals:
        by_meal[m["kind"]] += m["g"]
    mn = min(glu, key=lambda x: x[1]) if glu else None
    mx = max(glu, key=lambda x: x[1]) if glu else None
    return {
        "date": date.isoformat(), "t0": t0, "t1": t1, "low": low, "high": high,
        "glucose": [[t, v] for t, v in glu],
        "meals": [{k: v for k, v in m.items() if k != "in"} for m in meals],
        "boluses": [{"ts": b["ts"], "u": b["u"], "kind": b["kind"]} for b in inside],
        "basal": [[s, e, r, k] for s, e, r, k in segs], "basal_sched": sched_line,
        "totals": {
            "carbs": sum(m["g"] for m in meals), "fpu": fpu, "by_meal": by_meal,
            "manual": manual, "smb": sum(b["u"] for b in smbs), "smb_n": len(smbs), "external": ext, "basal": basal_u,
            "readings": n, "mean": (sum(vals) / n) if n else None,
            "tir": (100.0 * zones["range"] / n) if n else None, "zones": {k: (100.0 * v / n) if n else 0 for k, v in zones.items()},
            "min": [mn[0], mn[1]] if mn else None, "max": [mx[0], mx[1]] if mx else None,
        },
        "has_data": n > 0 or bool(meals) or bool(inside),
    }
