import hashlib
import json
import os
import secrets
import sqlite3
import threading
from datetime import datetime, timezone

DATA_DIR = os.environ.get("DATA_DIR", "/data")
DB_PATH = os.path.join(DATA_DIR, "report.db")
MMOL = 18.0182

DEFAULTS = {
    "unit": "mmol", "lang": "bg", "low": "70", "high": "180",
    "name": "", "dob": "", "tz": "Europe/Berlin",
    "theme": "fresh", "pdf_style": "band",
    "meal_lunch": "10:30", "meal_snack": "15:00", "meal_dinner": "17:30", "meal_night": "22:00",
}

_lock = threading.Lock()
_conn = None


def conn():
    global _conn
    if _conn is None:
        os.makedirs(DATA_DIR, exist_ok=True)
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS entries(ts INTEGER PRIMARY KEY, sgv INTEGER NOT NULL, direction TEXT, src TEXT);
        CREATE TABLE IF NOT EXISTS treatments(k TEXT PRIMARY KEY, ts INTEGER NOT NULL, event TEXT, insulin REAL,
            carbs REAL, rate REAL, duration REAL, raw TEXT);
        CREATE INDEX IF NOT EXISTS treatments_ts ON treatments(ts);
        CREATE TABLE IF NOT EXISTS status(ts INTEGER PRIMARY KEY, iob REAL, cob REAL);
        CREATE TABLE IF NOT EXISTS profiles(ts INTEGER PRIMARY KEY, raw TEXT);
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
        """)
    return _conn


def get_settings():
    with _lock:
        rows = conn().execute("SELECT k, v FROM settings").fetchall()
    s = dict(DEFAULTS)
    s.update({k: v for k, v in rows})
    return s


def set_settings(d):
    with _lock:
        for k, v in d.items():
            if k in DEFAULTS:
                conn().execute("INSERT INTO settings(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))
        conn().commit()


def api_secret():
    env = os.environ.get("API_SECRET")
    if env:
        return env
    path = os.path.join(DATA_DIR, "secret.txt")
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_urlsafe(15).replace("-", "a").replace("_", "b"))
    with open(path) as f:
        return f.read().strip()


def secret_ok(provided):
    if not provided:
        return False
    s = api_secret()
    return provided.lower() in (hashlib.sha1(s.encode()).hexdigest(), s.lower(), hashlib.sha256(s.encode()).hexdigest())


def parse_time_ms(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return int(v) if v > 1e11 else int(v * 1000)
    s = str(v).strip()
    if s.replace(".", "", 1).isdigit():
        return parse_time_ms(float(s))
    s = s.replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return int(d.timestamp() * 1000)


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{int(ms % 1000):03d}Z"


def num(x):
    try:
        return float(x) if x is not None and x != "" else None
    except (TypeError, ValueError):
        return None


def add_entries(items, src="ns"):
    n = 0
    with _lock:
        c = conn()
        for e in items:
            if not isinstance(e, dict):
                continue
            ts = parse_time_ms(e.get("date")) or parse_time_ms(e.get("dateString")) or parse_time_ms(e.get("sysTime"))
            sgv = num(e.get("sgv"))
            if sgv is None:
                sgv = num(e.get("glucose"))
            if ts is None or sgv is None or sgv <= 0:
                continue
            cur = c.execute("INSERT OR IGNORE INTO entries(ts,sgv,direction,src) VALUES(?,?,?,?)",
                            (ts, int(round(sgv)), e.get("direction"), src))
            n += cur.rowcount
        c.commit()
    return n


def treatment_key(t, ts):
    tid = t.get("_id") or t.get("id")
    if tid:
        return str(tid)
    base = "|".join(str(t.get(x)) for x in ("eventType", "insulin", "carbs", "rate", "absolute", "duration")) + f"|{ts}"
    return hashlib.sha1(base.encode()).hexdigest()


def add_treatments(items):
    out = []
    with _lock:
        c = conn()
        for t in items:
            if not isinstance(t, dict):
                continue
            ts = parse_time_ms(t.get("created_at")) or parse_time_ms(t.get("timestamp")) or parse_time_ms(t.get("date"))
            if ts is None:
                continue
            rate = num(t.get("absolute"))
            if rate is None:
                rate = num(t.get("rate"))
            k = treatment_key(t, ts)
            raw = json.dumps(t, ensure_ascii=False, default=str)
            c.execute(
                "INSERT INTO treatments(k,ts,event,insulin,carbs,rate,duration,raw) VALUES(?,?,?,?,?,?,?,?) "
                "ON CONFLICT(k) DO UPDATE SET ts=excluded.ts,event=excluded.event,insulin=excluded.insulin,"
                "carbs=excluded.carbs,rate=excluded.rate,duration=excluded.duration,raw=excluded.raw",
                (k, ts, t.get("eventType"), num(t.get("insulin")), num(t.get("carbs")), rate, num(t.get("duration")), raw))
            t2 = dict(t)
            t2["_id"] = k
            out.append(t2)
        c.commit()
    return out


def add_status(items):
    with _lock:
        c = conn()
        for s in items:
            if not isinstance(s, dict):
                continue
            ts = parse_time_ms(s.get("created_at")) or parse_time_ms(s.get("timestamp"))
            if ts is None:
                continue
            ap = s.get("openaps") or s.get("loop") or {}
            iob = num((ap.get("iob") or {}).get("iob")) if isinstance(ap.get("iob"), dict) else None
            cob = num((ap.get("suggested") or {}).get("COB")) if isinstance(ap.get("suggested"), dict) else None
            c.execute("INSERT OR REPLACE INTO status(ts,iob,cob) VALUES(?,?,?)", (ts, iob, cob))
        c.commit()


def add_profile(raw):
    with _lock:
        conn().execute("INSERT OR REPLACE INTO profiles(ts,raw) VALUES(?,?)",
                       (int(datetime.now(timezone.utc).timestamp() * 1000), json.dumps(raw, ensure_ascii=False, default=str)))
        conn().commit()


def to_unit(mgdl, unit):
    return mgdl / MMOL if unit == "mmol" else mgdl
