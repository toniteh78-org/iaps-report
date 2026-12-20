from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import core

VERY_HIGH = 250
SLOT_MIN = 5


def pct(sorted_vals, p):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p / 100.0
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)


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
    tre = c.execute("SELECT ts, event, insulin, carbs, rate, duration FROM treatments WHERE ts>=? AND ts<?", (t0, t1)).fetchall()
    stat = c.execute("SELECT COUNT(*) FROM status WHERE ts>=? AND ts<?", (t0, t1)).fetchone()[0]

    day_index = {}
    daily = []
    for i in range(days):
        d = start + timedelta(days=i)
        day_index[d] = len(daily)
        daily.append({"date": d.isoformat(), "n": 0, "sum": 0.0, "sq": 0.0, "low": 0, "range": 0, "high": 0, "vhigh": 0,
                      "carbs": 0.0, "bolus": 0.0, "basal": 0.0, "has_carbs": False, "has_ins": False})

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

    for ts, ev, ins, carbs, rate, dur in tre:
        ldt = datetime.fromtimestamp(ts / 1000, tz)
        idx = day_index.get(ldt.date())
        if idx is None:
            continue
        d = daily[idx]
        if carbs and carbs > 0:
            d["carbs"] += carbs
            d["has_carbs"] = True
        if ev == "Temp Basal":
            if rate is not None and dur and dur > 0:
                d["basal"] += rate * dur / 60.0
                d["has_ins"] = True
        elif ins and ins > 0:
            d["bolus"] += ins
            d["has_ins"] = True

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

    cov_days = [d for d in daily if d["n"] > 0]
    ins_days = [d for d in daily if d["has_ins"] and d["coverage"] >= 50]
    carb_days = [d for d in daily if d["has_carbs"]]
    agp = []
    for i, b in enumerate(bins):
        b.sort()
        agp.append({"h": i / 2.0, "p10": pct(b, 10), "p25": pct(b, 25), "p50": pct(b, 50), "p75": pct(b, 75), "p90": pct(b, 90)})

    return {
        "days": days, "from": start.isoformat(), "to": end.isoformat(), "readings": total,
        "coverage": 100.0 * total / (days * 1440 / SLOT_MIN),
        "mean": mean, "sd": sd, "cv": (100.0 * sd / mean) if mean else None,
        "gmi": (3.31 + 0.02392 * mean) if mean else None,
        "zones": {k: 100.0 * cnt[k] / n_all for k in cnt} if total else {k: 0 for k in cnt},
        "low": low, "high": high,
        "insulin_day": (sum(d["bolus"] + d["basal"] for d in ins_days) / len(ins_days)) if ins_days else None,
        "bolus_day": (sum(d["bolus"] for d in ins_days) / len(ins_days)) if ins_days else None,
        "basal_day": (sum(d["basal"] for d in ins_days) / len(ins_days)) if ins_days else None,
        "carbs_day": (sum(d["carbs"] for d in carb_days) / len(carb_days)) if carb_days else None,
        "loop_pct": min(100.0, 100.0 * stat / (days * 1440 / SLOT_MIN)) if stat else None,
        "daily": daily, "agp": agp, "has_data": total > 0,
    }
