"""Simulates iAPS uploading to the server, then checks the reports. Run: DATA_DIR=/tmp/nsdata python3 tests/simulate.py"""
import hashlib, math, os, random, sys, json
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import core, report, server

c = server.app.test_client()
secret = core.api_secret()
H = {"api-secret": hashlib.sha1(secret.encode()).hexdigest()}
assert c.get("/api/v1/entries.json").status_code == 401
assert c.get("/api/v1/entries.json", headers={"api-secret": "bad"}).status_code == 401
r = c.post("/api/v1/treatments.json", headers=H, json={"eventType": "Note", "enteredBy": "iAPS", "notes": "iAPS connected"})
assert r.status_code == 200, r.data

random.seed(7)
now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
now = now.replace(minute=now.minute // 5 * 5)
start = now - timedelta(days=30)
entries, treatments, statuses = [], [], []
t = start
meal_hours = {7: 45, 12: 60, 15: 25, 19: 70, 22: 15}
gap = (now - timedelta(days=9), now - timedelta(days=6))  # simulated outage
while t < now:
    h = (t.hour + 1) + t.minute / 60  # rough local hour
    base = 6.5 + 1.6 * math.sin((h - 9) / 24 * 2 * math.pi) + random.gauss(0, 0.5)
    for mh in meal_hours:
        dh = h - mh
        if 0 <= dh < 3:
            base += 3.0 * math.exp(-((dh - 1.1) ** 2) / 0.7)
    sgv = max(45, min(380, base * 18.0182))
    if not (gap[0] <= t < gap[1]):
        ms = int(t.timestamp() * 1000)
        entries.append({"_id": f"x{ms}", "sgv": int(sgv), "date": ms, "dateString": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                        "direction": "Flat", "type": "sgv"})
        statuses.append({"created_at": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "openaps": {"iob": {"iob": 1.2}, "suggested": {"COB": 20}}})
    if not (gap[0] <= t < gap[1]):
        # like iAPS: a new 30 minute temp basal every 5 minutes, each replacing the one before it
        treatments.append({"eventType": "Temp Basal", "created_at": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                           "rate": 0.55, "absolute": 0.55, "duration": 30, "enteredBy": "iAPS"})
        h2 = (t.hour + 1) + t.minute / 60
        if any(0.3 < h2 - mh < 2.5 for mh in meal_hours) and t.minute % 15 == 0:
            treatments.append({"eventType": "SMB", "created_at": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                               "insulin": 0.2, "enteredBy": "iAPS"})
    if t.minute == 0 and not (gap[0] <= t < gap[1]):
        if t.hour in meal_hours:
            treatments.append({"eventType": "Meal Bolus", "created_at": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "insulin": round(meal_hours[t.hour] / 10, 1), "carbs": meal_hours[t.hour] + random.randint(-5, 5), "enteredBy": "iAPS"})
    t += timedelta(minutes=5)

for i in range(0, len(entries), 500):
    assert c.post("/api/v1/entries.json", headers=H, json=entries[i:i + 500]).status_code == 200
for i in range(0, len(treatments), 300):
    assert c.post("/api/v1/treatments.json", headers=H, json=treatments[i:i + 300]).status_code == 200
for i in range(0, len(statuses), 500):
    assert c.post("/api/v1/devicestatus.json", headers=H, json=statuses[i:i + 500]).status_code == 200
c.post("/api/v1/profile.json", headers=H, json=[{"defaultProfile": "default", "units": "mg/dl", "store": {"default": {
    "dia": 6, "units": "mg/dl", "basal": [{"time": "00:00", "value": 0.55, "timeAsSeconds": 0}, {"time": "06:00", "value": 0.7, "timeAsSeconds": 21600}],
    "carbratio": [{"time": "00:00", "value": 10}], "sens": [{"time": "00:00", "value": 45}],
    "target_low": [{"time": "00:00", "value": 100}], "target_high": [{"time": "00:00", "value": 110}]}}}])
# idempotency
n_before = core.conn().execute("select count(*) from entries").fetchone()[0]
c.post("/api/v1/entries.json", headers=H, json=entries[:200])
assert core.conn().execute("select count(*) from entries").fetchone()[0] == n_before
print("entries", n_before, "treatments", core.conn().execute("select count(*) from treatments").fetchone()[0])

# iAPS style glucose fetch
since = (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
r = c.get("/api/v1/entries/sgv.json", headers=H, query_string={"count": 500, "sort$desc": "dateString", "find[dateString][$gte]": since})
rows = r.get_json()
assert 20 <= len(rows) <= 26 and {"_id", "sgv", "date", "dateString"} <= set(rows[0]), (len(rows), rows[:1])
# delete a treatment like iAPS does
r = c.delete("/api/v1/treatments.json", headers=H, query_string={"find[created_at][$gte]": treatments[0]["created_at"], "find[created_at][$lte]": treatments[0]["created_at"], "find[eventType]": "Temp Basal"})
print("delete ->", r.get_json())

for days in (7, 14, 30):
    rep = c.get(f"/ui/api/report?days={days}").get_json()
    print(days, "d  cov %.0f%%  tir %.0f%%  mean %.1f mmol  gmi %.1f  ins/d %s  carbs/d %s" % (
        rep["coverage"], rep["zones"]["range"], rep["mean"] / 18.0182, rep["gmi"], rep["insulin_day"] and round(rep["insulin_day"], 1), rep["carbs_day"] and round(rep["carbs_day"])))
rep = c.get("/ui/api/report?days=14").get_json()
gap_days = [d["date"] for d in rep["daily"] if d["coverage"] < 10]
print("gap days flagged:", gap_days)
assert len(gap_days) >= 2

# settings + unit switch
assert c.post("/ui/api/settings", json={"unit": "mgdl", "name": "Тест Тестов", "dob": "01.01.1980"}).status_code == 200
os.makedirs("/tmp/nsout", exist_ok=True)
for style in ("band", "editorial"):
    c.post("/ui/api/settings", json={"pdf_style": style})
    for unit in ("mmol", "mgdl"):
        c.post("/ui/api/settings", json={"unit": unit})
        for lang in ("bg", "de", "en"):
            r = c.get(f"/ui/report.pdf?days=30&lang={lang}")
            assert r.status_code == 200 and r.data[:4] == b"%PDF", r.data[:200]
            open(f"/tmp/nsout/{style}-{unit}-{lang}.pdf", "wb").write(r.data)
    r = c.get("/ui/report.pdf?days=90&lang=bg")
    assert r.status_code == 200 and r.data[:4] == b"%PDF"
    open(f"/tmp/nsout/{style}-90d.pdf", "wb").write(r.data)
print("pdfs ok")

# look: theme / pdf style validated and applied
assert c.post("/ui/api/settings", json={"theme": "bogus", "pdf_style": "x", "meal_lunch": "99:99"}).status_code == 200
st = c.get("/ui/api/settings").get_json()
assert st["theme"] == "fresh" and st["pdf_style"] == "editorial" and st["meal_lunch"] == "10:30", st
for th in ("night", "fresh", "editorial"):
    c.post("/ui/api/settings", json={"theme": th})
    html = c.get("/").get_data(as_text=True)
    assert f'data-theme="{th}"' in html and "__" not in html.split("<script>")[0]
    man = c.get("/manifest.webmanifest").get_json()
    assert man["icons"][0]["src"] == "/static/icon-180.png"
assert c.get("/static/icon-180.png").status_code == 200 and c.get("/static/icon-512.png").status_code == 200
c.post("/ui/api/settings", json={"theme": "fresh", "pdf_style": "band", "meal_lunch": "11:00"})
assert report.meal_kind(datetime(2026, 12, 1, 10, 45, tzinfo=timezone.utc), c.get("/ui/api/settings").get_json()) == "breakfast"
c.post("/ui/api/settings", json={"meal_lunch": "10:30"})
# day / meals / profile / custom range
dd = c.get("/ui/api/day?date=" + (now - timedelta(days=3)).strftime("%Y-%m-%d")).get_json()
assert dd["has_data"] and dd["totals"]["smb_n"] > 0 and dd["totals"]["manual"] > 0 and len(dd["meals"]) >= 3, dd["totals"]
assert abs(dd["totals"]["basal"] - 13.2) < 1.5, dd["totals"]["basal"]   # 0.55 U/h for 24 h, not 6 times that
assert all(m["peak"] is not None and m["curve"] for m in dd["meals"])
assert c.get("/ui/api/day?date=oops").status_code == 400
rg = c.get("/ui/api/report?from=%s&to=%s" % ((now - timedelta(days=9)).strftime("%Y-%m-%d"), (now - timedelta(days=2)).strftime("%Y-%m-%d"))).get_json()
assert rg["days"] == 8 and 11 < rg["basal_day"] < 15 and rg["smb_day"] > 0 and rg["manual_day"] > 0, (rg["days"], rg["basal_day"])
assert rg["windows"]["night"]["n"] > 0 and rg["windows"]["meal"]["n"] > 0
mm = c.get("/ui/api/meals?days=5").get_json()
assert len(mm["meals"]) >= 10 and "breakfast" in mm["agg"]
pf = c.get("/ui/api/profile").get_json()
assert pf["has"] and pf["basal"][1]["value"] == 0.7 and pf["sens"][0]["value"] == 45
assert c.get("/ui/report.pdf?from=2026-12-01&to=2026-12-10&lang=de").status_code == 200
print("look ok")

# Clarity-style CSV import
csv_text = "Index,Timestamp (YYYY-MM-DDThh:mm:ss),Event Type,Event Subtype,Patient Info,Device Info,Source Device ID,Glucose Value (mg/dL)\n" \
           "1,2026-11-01T08:00:00,EGV,,,,,112\n2,2026-11-01T08:05:00,EGV,,,,,118\n3,2026-11-01T08:10:00,Calibration,,,,,120\n4,2026-11-01T08:15:00,EGV,,,,,High\n"
r = c.post("/ui/api/import", data=csv_text.encode())
print("import ->", r.get_json())
assert r.get_json()["added"] == 2
c.post("/ui/api/settings", json={"unit": "mmol"})
print("ALL OK")
