import csv
import io
import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from zoneinfo import ZoneInfo, available_timezones

from flask import Flask, Response, abort, jsonify, request, send_from_directory

import core
import pdfgen
import report
from i18n import T

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024
STATIC = os.path.join(os.path.dirname(__file__), "static")
THEMES = ("night", "fresh", "editorial")
PDF_STYLES = ("band", "editorial")
VERSION = "1.0.3"


# ---------- Nightscout-compatible API (what iAPS talks to) ----------

def need_secret(fn):
    @wraps(fn)
    def w(*a, **k):
        given = request.headers.get("api-secret") or request.args.get("secret") or request.args.get("token")
        if not core.secret_ok(given):
            return jsonify({"status": 401, "message": "Unauthorized"}), 401
        return fn(*a, **k)
    return w


def body_list():
    data = request.get_json(force=True, silent=True)
    if data is None:
        return []
    return data if isinstance(data, list) else [data]


FIND = re.compile(r"^find\[([^\]]+)\](?:\[(\$\w+)\])?$")


def finds():
    out = {}
    for k, v in request.args.items():
        m = FIND.match(k)
        if m:
            out[(m.group(1), m.group(2) or "$eq")] = v
    return out


def ms_of(v):
    return core.parse_time_ms(v)


@app.get("/api/v1/status.json")
def ns_status():
    return jsonify({"status": "ok", "name": "iaps-report", "version": VERSION,
                    "serverTime": datetime.now(timezone.utc).isoformat(), "apiEnabled": True,
                    "settings": {"units": "mg/dl"}})


@app.get("/api/v1/version_check")
@app.get("/api/v1/version_check.json")
def ns_version():
    return jsonify({"main": VERSION, "dev": VERSION})


@app.route("/api/v1/entries.json", methods=["GET", "POST"])
@app.route("/api/v1/entries", methods=["GET", "POST"])
@app.route("/api/v1/entries/sgv.json", methods=["GET"])
@need_secret
def ns_entries():
    if request.method == "POST":
        items = body_list()
        core.add_entries(items, "iaps")
        return jsonify(items)
    f = finds()
    where, args = ["1=1"], []
    for (field, op), v in f.items():
        if field in ("date", "dateString", "sysTime"):
            ms = ms_of(v)
            sql = {"$gte": ">=", "$gt": ">", "$lte": "<=", "$lt": "<"}.get(op)
            if ms is not None and sql:
                where.append(f"ts {sql} ?")
                args.append(ms)
    count = min(int(request.args.get("count", 10)), 5000)
    order = "ASC" if any(k.startswith("sort$asc") or k == "sort" for k in request.args) else "DESC"
    rows = core.conn().execute(f"SELECT ts, sgv, direction FROM entries WHERE {' AND '.join(where)} ORDER BY ts {order} LIMIT ?", args + [count]).fetchall()
    return jsonify([{"_id": f"e{ts}", "sgv": sgv, "date": ts, "dateString": core.iso(ts),
                     "direction": d or "NONE", "type": "sgv"} for ts, sgv, d in rows])


@app.route("/api/v1/treatments.json", methods=["GET", "POST", "DELETE"])
@app.route("/api/v1/treatments", methods=["GET", "POST", "DELETE"])
@need_secret
def ns_treatments():
    if request.method == "POST":
        return jsonify(core.add_treatments(body_list()))
    f = finds()
    where, args = ["1=1"], []
    for (field, op), v in f.items():
        sql = {"$gte": ">=", "$gt": ">", "$lte": "<=", "$lt": "<"}.get(op)
        if field == "created_at" and sql:
            ms = ms_of(v)
            if ms is not None:
                where.append(f"ts {sql} ?")
                args.append(ms)
        elif field == "eventType" and op == "$eq":
            where.append("event = ?")
            args.append(v)
        elif field == "carbs" and op == "$exists":
            where.append("carbs IS NOT NULL" if v in ("true", "1") else "carbs IS NULL")
        elif field == "insulin" and op == "$exists":
            where.append("insulin IS NOT NULL" if v in ("true", "1") else "insulin IS NULL")
    if request.method == "DELETE":
        if len(where) == 1:
            return jsonify({"status": 400, "message": "refusing to delete without a filter"}), 400
        cur = core.conn().execute(f"DELETE FROM treatments WHERE {' AND '.join(where)}", args)
        core.conn().commit()
        return jsonify({"deleted": cur.rowcount})
    count = min(int(request.args.get("count", 100)), 5000)
    rows = core.conn().execute(f"SELECT raw FROM treatments WHERE {' AND '.join(where)} ORDER BY ts DESC LIMIT ?", args + [count]).fetchall()
    return jsonify([json.loads(r[0]) for r in rows])


@app.route("/api/v1/devicestatus.json", methods=["GET", "POST"])
@app.route("/api/v1/devicestatus", methods=["GET", "POST"])
@need_secret
def ns_devicestatus():
    if request.method == "POST":
        items = body_list()
        core.add_status(items)
        return jsonify(items)
    return jsonify([])


@app.route("/api/v1/profile.json", methods=["GET", "POST"])
@app.route("/api/v1/profile", methods=["GET", "POST"])
@need_secret
def ns_profile():
    if request.method == "POST":
        for p in body_list():
            core.add_profile(p)
        return jsonify({"status": "ok"})
    row = core.conn().execute("SELECT raw FROM profiles ORDER BY ts DESC LIMIT 1").fetchone()
    return jsonify([json.loads(row[0])] if row else [])


@app.route("/api/v1/upload/<path:what>", methods=["POST", "PUT"])
@need_secret
def ns_upload_other(what):
    return jsonify({"status": "ok"})


# ---------- UI API ----------

def ui_settings():
    s = core.get_settings()
    s["low"], s["high"] = float(s["low"]), float(s["high"])
    return s


@app.get("/ui/api/settings")
def get_settings():
    s = ui_settings()
    host = request.headers.get("X-Forwarded-Host") or request.host
    scheme = request.headers.get("X-Forwarded-Proto") or request.scheme
    s["secret"] = core.api_secret()
    s["address"] = f"{scheme}://{host}"
    s["version"] = VERSION
    return jsonify(s)


@app.post("/ui/api/settings")
def post_settings():
    d = request.get_json(force=True, silent=True) or {}
    clean = {}
    if d.get("unit") in ("mmol", "mgdl"):
        clean["unit"] = d["unit"]
    if d.get("lang") in T:
        clean["lang"] = d["lang"]
    for k in ("low", "high"):
        try:
            v = float(d[k])
            if 40 <= v <= 400:
                clean[k] = v
        except (KeyError, TypeError, ValueError):
            pass
    for k in ("name", "dob"):
        if k in d:
            clean[k] = str(d[k])[:80]
    if d.get("tz") in available_timezones():
        clean["tz"] = d["tz"]
    if d.get("theme") in THEMES:
        clean["theme"] = d["theme"]
    if d.get("pdf_style") in PDF_STYLES:
        clean["pdf_style"] = d["pdf_style"]
    for k in ("meal_lunch", "meal_snack", "meal_dinner", "meal_night"):
        v = str(d.get(k, ""))
        if len(v) == 5 and v[2] == ":" and v[:2].isdigit() and v[3:].isdigit() and int(v[:2]) < 24 and int(v[3:]) < 60:
            clean[k] = v
    core.set_settings(clean)
    return jsonify({"ok": True})


@app.get("/ui/api/strings")
def strings():
    return jsonify(T.get(request.args.get("lang", "bg"), T["bg"]))


def parse_range():
    """?from=YYYY-MM-DD&to=YYYY-MM-DD (max 366 days) or ?days=N. Returns (days, end_date_or_None)."""
    f, t = request.args.get("from"), request.args.get("to")
    if f and t:
        try:
            a, b = date.fromisoformat(f), date.fromisoformat(t)
        except ValueError:
            return None, None
        if b < a:
            a, b = b, a
        return min((b - a).days + 1, 366), b
    try:
        return max(1, min(int(request.args.get("days", 14)), 365)), None
    except ValueError:
        return 14, None


@app.get("/ui/api/report")
def get_report():
    days, end = parse_range()
    if days is None:
        return jsonify({"error": "bad date"}), 400
    return jsonify(report.build(days, ui_settings(), end))


@app.get("/ui/api/day")
def get_day():
    s = ui_settings()
    tz = ZoneInfo(s.get("tz") or "Europe/Berlin")
    try:
        d = date.fromisoformat(request.args["date"]) if request.args.get("date") else datetime.now(tz).date()
    except ValueError:
        return jsonify({"error": "bad date"}), 400
    return jsonify(report.day(d, s))


@app.get("/ui/api/meals")
def get_meals():
    s = ui_settings()
    days, end = parse_range()
    if days is None:
        return jsonify({"error": "bad date"}), 400
    days = min(days, 92)
    tz = ZoneInfo(s.get("tz") or "Europe/Berlin")
    end = end or datetime.now(tz).date()
    rows = []
    for i in range(days):
        d = end - timedelta(days=i)
        for m in report.day(d, s)["meals"]:
            m = dict(m)
            m.pop("curve", None)
            m["date"] = d.isoformat()
            rows.append(m)
    rows.sort(key=lambda m: m["ts"], reverse=True)
    agg = {}
    for k in report.MEAL_KINDS:
        ms = [m for m in rows if m["kind"] == k]
        if not ms:
            continue

        def av(f, ms=ms):
            v = [f(m) for m in ms if f(m) is not None]
            return (sum(v) / len(v)) if v else None

        agg[k] = {
            "n": len(ms), "carbs": av(lambda m: m["g"]), "g0": av(lambda m: m["g0"]),
            "rise": av(lambda m: (m["peak"] - m["g0"]) if m["peak"] is not None and m["g0"] is not None else None),
            "peak_min": av(lambda m: m["peak_min"]), "g2h": av(lambda m: m["g2h"]),
            "manual": av(lambda m: sum(b["u"] for b in m["manual"])), "smb": av(lambda m: m["smb_u"]),
        }
    return jsonify({"from": (end - timedelta(days=days - 1)).isoformat(), "to": end.isoformat(), "meals": rows, "agg": agg,
                    "low": float(s["low"]), "high": float(s["high"])})


@app.get("/ui/api/profile")
def get_profile():
    row = core.conn().execute("SELECT ts, raw FROM profiles ORDER BY ts DESC LIMIT 1").fetchone()
    if not row:
        return jsonify({"has": False})
    try:
        obj = json.loads(row[1])
        if isinstance(obj, list):
            obj = obj[0] if obj else {}
        store = obj.get("store") or {}
        prof = store.get(obj.get("defaultProfile") or "default") or (next(iter(store.values())) if store else {})
    except (ValueError, TypeError, AttributeError):
        return jsonify({"has": False})
    out = {"has": True, "ts": row[0], "units": prof.get("units") or obj.get("units"), "dia": prof.get("dia")}
    for k in ("basal", "carbratio", "sens", "target_low", "target_high"):
        v = prof.get(k)
        out[k] = [{"time": x.get("time"), "value": x.get("value")} for x in v] if isinstance(v, list) else []
    return jsonify(out)


@app.get("/ui/report.pdf")
def get_pdf():
    days, end = parse_range()
    if days is None:
        return "bad date", 400
    s = ui_settings()
    lang = request.args.get("lang", s["lang"])
    if lang not in T:
        lang = "bg"
    rep = report.build(days, s, end)
    pdf = pdfgen.render(rep, s, lang, s["unit"])
    name = f"report-{rep['from']}_{rep['to']}-{lang}.pdf"
    return Response(pdf, mimetype="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})


def parse_csv_text(text, tzname):
    sample = text[:4096]
    delim = ";" if sample.count(";") > sample.count(",") else ("\t" if sample.count("\t") > sample.count(",") else ",")
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    hdr_i = None
    for i, r in enumerate(rows[:30]):
        low = [x.lower() for x in r]
        if any("glucose" in x or "sgv" in x or "wert" in x or "value" in x for x in low) and any(
                "time" in x or "date" in x or "zeit" in x for x in low):
            hdr_i = i
            break
    if hdr_i is None:
        return []
    hdr = [x.strip().lower() for x in rows[hdr_i]]
    ti = next(i for i, x in enumerate(hdr) if "timestamp" in x or "time" in x or "date" in x or "zeit" in x)
    gi = next(i for i, x in enumerate(hdr) if "glucose" in x or "sgv" in x or "wert" in x or "value" in x)
    ei = next((i for i, x in enumerate(hdr) if "event type" in x), None)
    mmol = "mmol" in hdr[gi]
    tz = ZoneInfo(tzname)
    out = []
    for r in rows[hdr_i + 1:]:
        if len(r) <= max(ti, gi):
            continue
        if ei is not None and len(r) > ei and r[ei].strip().upper() not in ("EGV", ""):
            continue
        v = core.num(r[gi].replace(",", ".").replace("<", "").replace(">", "")) if r[gi].strip().lower() not in ("low", "high") else None
        if v is None:
            continue
        if mmol:
            v = v * core.MMOL
        raw_t = r[ti].strip()
        dt = None
        for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M", "%m/%d/%Y %H:%M"):
            try:
                dt = datetime.strptime(raw_t, fmt)
                break
            except ValueError:
                pass
        if dt is None:
            ms = core.parse_time_ms(raw_t)
            if ms is None:
                continue
        else:
            ms = int(dt.replace(tzinfo=tz).timestamp() * 1000)
        out.append({"date": ms, "sgv": int(round(v))})
    return out


@app.post("/ui/api/import")
def import_csv():
    raw = request.get_data()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    items = parse_csv_text(text, ui_settings()["tz"])
    n = core.add_entries(items, "import")
    return jsonify({"parsed": len(items), "added": n})


@app.get("/healthz")
def healthz():
    core.conn().execute("SELECT 1")
    return "ok"


THEME_COLORS = {"night": "#0E1F26", "fresh": "#EAF3F0", "editorial": "#FBFAF7"}


@app.get("/")
def index():
    s = core.get_settings()
    theme = s["theme"] if s["theme"] in THEMES else "fresh"
    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as fh:
        html = fh.read()
    html = html.replace("__THEME__", theme).replace("__THEMECOLOR__", THEME_COLORS[theme])
    return Response(html, mimetype="text/html", headers={"Cache-Control": "no-cache"})


@app.get("/static/<path:p>")
def static_files(p):
    return send_from_directory(STATIC, p)


@app.get("/manifest.webmanifest")
def manifest():
    s = core.get_settings()
    theme = s["theme"] if s["theme"] in THEMES else "fresh"
    data = {
        "name": "iAPS отчет", "short_name": "Отчет", "start_url": "/", "display": "standalone", "lang": "bg",
        "background_color": THEME_COLORS[theme], "theme_color": THEME_COLORS[theme],
        "icons": [
            {"src": "/static/icon-180.png", "sizes": "180x180", "type": "image/png"},
            {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }
    return Response(json.dumps(data, ensure_ascii=False), mimetype="application/manifest+json")


if __name__ == "__main__":
    core.conn()
    core.api_secret()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), threaded=True)
