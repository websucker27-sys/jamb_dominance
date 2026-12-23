#!/usr/bin/env python3
"""
JAMB Dominance — drill web app v3.
Adds over v2: per-question SRS scheduling (SM-2 lite), Rasch ability estimator,
disputed-key workflow, per-question timing + slow-topic analytics, progress
export/import (device migration), and exam-mock helpers.
"""
import json, math, random, sqlite3, sys, os, re, contextvars, hashlib, hmac, secrets, time, uuid
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from math_text import render_text  # audit fix: render LaTeX to real glyphs for all UI text
BANK = json.load(open(ROOT / "data" / "question_bank.json"))
ROI = json.load(open(ROOT / "data" / "causal_roi.json"))
try:
    FOCUS = json.load(open(ROOT / "data" / "focus.json"))
except Exception:
    FOCUS = {"topics": [], "gate": {"min_attempts": 10, "min_acc": 0.90, "min_years": 3}, "hours_total": 0}
try:
    BATTLE = json.load(open(ROOT / "data" / "battle_plan.json"))
except Exception:
    BATTLE = {"weeks": [], "weeks_total": 13, "speed_pace_seconds": 40}
try:
    FC = json.load(open(ROOT / "data" / "forecast.json"))
except Exception:
    FC = {"evidence": {}, "tiers": {}, "topic_stats": {}, "plan_order": [], "qscore": {}}
QSCORE = FC.get("qscore", {})
DB_PATH = ROOT / "data" / "attempts.db"
HTML_PATH = ROOT / "app" / "static" / "index.html"
TEACH_DIR = ROOT / "data" / "teach"

LAGOS = timezone(timedelta(hours=1))
TODAY = max(datetime.now(LAGOS).date(), date(2026, 12, 15))
EXAM_DATE = date(2027, 3, 15)
MOCK_DATE = date(2027, 2, 20)

app = FastAPI(title="JAMB Dominance", docs_url=None, redoc_url=None, openapi_url=None)
SUBJECTS = ["english", "mathematics", "physics", "chemistry"]
MOCK_SECTIONS = {"english": 60, "mathematics": 40, "physics": 40, "chemistry": 40}


def norm(s):
    import re
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


# ---------------- persistent database ----------------
# Vercel uses DATABASE_URL (Supabase Postgres). Local development keeps SQLite.
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
USE_POSTGRES = bool(DATABASE_URL)
CREATOR_USERNAME = os.getenv("CREATOR_USERNAME", "").strip().lower()
CREATOR_PASSWORD = os.getenv("CREATOR_PASSWORD", "")
AUTH_ENABLED = os.getenv("AUTH_ENABLED", "1").lower() not in ("0", "false", "no")
# Optional non-production namespace for a sandbox schema in a shared Supabase project.
# Production keeps the existing public + learner_<id> schema names when unset.
DB_NAMESPACE = os.getenv("JD_DB_NAMESPACE", "").strip().lower()
if DB_NAMESPACE and not re.fullmatch(r"[a-z][a-z0-9]{0,11}", DB_NAMESPACE):
    raise RuntimeError("JD_DB_NAMESPACE must be 1–12 lowercase letters/digits and start with a letter.")
if DB_NAMESPACE and not USE_POSTGRES:
    raise RuntimeError("JD_DB_NAMESPACE is only supported with PostgreSQL.")
if DB_NAMESPACE and os.getenv("VERCEL_ENV", "").strip().lower() == "production":
    raise RuntimeError("JD_DB_NAMESPACE is staging-only and cannot be enabled in Vercel Production.")
AUTH_SCHEMA = f"jd_{DB_NAMESPACE}_auth" if DB_NAMESPACE else "public"
LEGACY_SCHEMA = f"jd_{DB_NAMESPACE}_legacy" if DB_NAMESPACE else "public"
CURRENT_SCHEMA = contextvars.ContextVar("jd_schema", default=LEGACY_SCHEMA)
AUTH_DB_PATH = ROOT / "data" / "auth.sqlite3"
AUTH_COOKIE = "jd_session"
AUTH_SESSION_HOURS = 24 * 14
if USE_POSTGRES and not AUTH_ENABLED:
    raise RuntimeError("Authentication cannot be disabled when DATABASE_URL is configured.")


def _learner_schema(user_id):
    if not re.fullmatch(r"[a-f0-9]{32}", str(user_id)):
        raise ValueError("Invalid internal learner identifier")
    return f"jd_{DB_NAMESPACE}_learner_{user_id}" if DB_NAMESPACE else f"learner_{user_id}"


def _valid_schema_name(schema):
    if not DB_NAMESPACE:
        return schema == "public" or bool(re.fullmatch(r"learner_[a-f0-9]{32}", schema))
    prefix = re.escape(f"jd_{DB_NAMESPACE}_")
    return bool(re.fullmatch(prefix + r"(?:auth|legacy|learner_[a-f0-9]{32})", schema))


def _pg_sql(sql):
    """Translate the small SQLite dialect used by this app to PostgreSQL."""
    q = sql.strip()
    # PostgreSQL serial columns replace SQLite AUTOINCREMENT primary keys.
    q = re.sub(r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT", "BIGSERIAL PRIMARY KEY", q, flags=re.I)
    q = re.sub(r"\b(\w+)\s+TEXT(\s+NOT NULL)?\s+DEFAULT\s+CURRENT_TIMESTAMP", lambda m: m.group(1) + " TIMESTAMPTZ" + (m.group(2) or "") + " DEFAULT CURRENT_TIMESTAMP", q, flags=re.I)
    # SQLite's INSERT OR REPLACE becomes a deterministic upsert on the natural key.
    m = re.match(r"INSERT\s+OR\s+REPLACE\s+INTO\s+(srs|flags)\s*\(([^)]+)\)\s*VALUES\s*\(([^)]+)\)", q, re.I)
    if m:
        table, cols = m.group(1).lower(), [x.strip() for x in m.group(2).split(',')]
        conflict = 'qid'
        updates = [c for c in cols if c != conflict]
        q = (f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({m.group(3)}) "
             f"ON CONFLICT ({conflict}) DO UPDATE SET " + ', '.join(f"{c}=EXCLUDED.{c}" for c in updates))
    # SQLite datetime('now', '-7 days') / datetime('now', ?) intervals.
    q = re.sub(r"datetime\('now',\s*'-(\d+) days'\)", r"(CURRENT_TIMESTAMP - INTERVAL '\1 days')", q, flags=re.I)
    q = re.sub(r"datetime\('now',\s*\?\)", "(CURRENT_TIMESTAMP + (?::interval))", q, flags=re.I)
    # All remaining question marks in app SQL are DB-API placeholders.
    q = q.replace('?', '%s')
    return q


class _PgConnection:
    def __init__(self, conn): self.conn = conn
    def __enter__(self): return self
    def __exit__(self, typ, value, tb):
        try:
            if typ is None: self.conn.commit()
            else: self.conn.rollback()
        finally: self.conn.close()
        return False
    def execute(self, sql, params=()):
        return self.conn.execute(_pg_sql(sql), tuple(params or ()))


def db():
    schema = CURRENT_SCHEMA.get()
    if USE_POSTGRES:
        if not _valid_schema_name(schema):
            raise RuntimeError("Refusing database access outside the configured schema namespace")
        import psycopg
        from psycopg.rows import dict_row
        from psycopg import sql
        conn = psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10, sslmode="require", prepare_threshold=None)
        # Each learner has a dedicated schema; in a namespaced preview, every schema stays under JD_DB_NAMESPACE.
        conn.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(schema)))
        return _PgConnection(conn)
    if AUTH_ENABLED and (schema.startswith("learner_") or (DB_NAMESPACE and schema.startswith(f"jd_{DB_NAMESPACE}_learner_"))):
        learner_id = schema.removeprefix(f"jd_{DB_NAMESPACE}_learner_" if DB_NAMESPACE else "learner_")
        if not re.fullmatch(r"[a-f0-9]{32}", learner_id):
            raise RuntimeError("Invalid learner database scope")
        path = ROOT / "data" / "learners" / f"{learner_id}.sqlite3"
        path.parent.mkdir(parents=True, exist_ok=True)
    else:
        path = DB_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _assert_namespaced_role_isolated():
    """Fail closed unless the preview DB login is not privileged and cannot create in public."""
    if not (USE_POSTGRES and DB_NAMESPACE):
        return
    import psycopg
    from psycopg.rows import dict_row
    with psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10,
                         sslmode="require", prepare_threshold=None) as c:
        r = c.execute("""SELECT current_user AS role_name,
            rolsuper AS is_superuser, rolbypassrls AS bypasses_rls,
            has_database_privilege(current_user,current_database(),'CREATE') AS can_create_schema,
            has_schema_privilege(current_user,'public','CREATE') AS can_create_public,
            pg_has_role(current_user,'postgres','MEMBER') AS member_postgres,
            pg_has_role(current_user,'service_role','MEMBER') AS member_service,
            pg_has_role(current_user,'anon','MEMBER') AS member_anon,
            pg_has_role(current_user,'authenticated','MEMBER') AS member_authenticated
            FROM pg_roles WHERE rolname=current_user""").fetchone()
        if not r:
            raise RuntimeError("Could not verify preview database role")
        if (r["role_name"] in ("postgres", "service_role", "anon", "authenticated") or
            r["is_superuser"] or r["bypasses_rls"] or not r["can_create_schema"] or
            r["can_create_public"] or r["member_postgres"] or r["member_service"] or
            r["member_anon"] or r["member_authenticated"]):
            raise RuntimeError("JD_DB_NAMESPACE requires a restricted PostgreSQL login: no superuser/BYPASSRLS, no public-schema CREATE, no membership in Supabase privileged roles, and CREATE DATABASE privilege for isolated schemas.")
        # Existing public progress tables must be protected by RLS with no policies.
        unsafe = c.execute("""SELECT COUNT(*) n FROM pg_class t JOIN pg_namespace n ON n.oid=t.relnamespace
            WHERE n.nspname='public' AND t.relkind IN ('r','p')
              AND (NOT t.relrowsecurity OR EXISTS (
                SELECT 1 FROM pg_policy p WHERE p.polrelid=t.oid)
                OR has_table_privilege(current_user, format('%I.%I',n.nspname,t.relname),'SELECT')
                OR has_table_privilege(current_user, format('%I.%I',n.nspname,t.relname),'INSERT')
                OR has_table_privilege(current_user, format('%I.%I',n.nspname,t.relname),'UPDATE')
                OR has_table_privilege(current_user, format('%I.%I',n.nspname,t.relname),'DELETE')
                OR has_table_privilege(current_user, format('%I.%I',n.nspname,t.relname),'TRUNCATE'))""").fetchone()["n"]
        if unsafe:
            raise RuntimeError("Preview namespace refused: public tables are not protected from this role by policy-free RLS and missing table grants.")


def _ensure_namespace_schemas():
    if not (USE_POSTGRES and DB_NAMESPACE):
        return
    if not _valid_schema_name(AUTH_SCHEMA) or not _valid_schema_name(LEGACY_SCHEMA):
        raise RuntimeError("Invalid preview schema namespace")
    import psycopg
    from psycopg import sql
    with psycopg.connect(DATABASE_URL, connect_timeout=10, sslmode="require", prepare_threshold=None) as c:
        for schema in (AUTH_SCHEMA, LEGACY_SCHEMA):
            ident = sql.Identifier(schema)
            c.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(ident))
            c.execute(sql.SQL("REVOKE ALL ON SCHEMA {} FROM PUBLIC, anon, authenticated, service_role").format(ident))


def init_db():
    if USE_POSTGRES:
        with db() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS attempts(
                id BIGSERIAL PRIMARY KEY, qid TEXT, subject TEXT, topic TEXT,
                correct INTEGER, chosen TEXT, time_ms INTEGER, ts TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP)""")
            c.execute("""CREATE TABLE IF NOT EXISTS flags(
                qid TEXT PRIMARY KEY, flag INTEGER DEFAULT 1, kind TEXT DEFAULT 'redrill',
                note TEXT DEFAULT '', ts TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP)""")
            c.execute("""CREATE TABLE IF NOT EXISTS srs(
                qid TEXT PRIMARY KEY, ease DOUBLE PRECISION DEFAULT 2.0, interval DOUBLE PRECISION DEFAULT 1.0,
                due TEXT, reps INTEGER DEFAULT 0, ts TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP)""")
            c.execute("""CREATE TABLE IF NOT EXISTS mock_results(
                id BIGSERIAL PRIMARY KEY, score DOUBLE PRECISION, correct INTEGER, total INTEGER,
                minutes_used INTEGER, detail TEXT DEFAULT '', ts TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP)""")
            c.execute("""CREATE TABLE IF NOT EXISTS study_log(
                id BIGSERIAL PRIMARY KEY, subject TEXT, topic TEXT,
                minutes DOUBLE PRECISION, ts TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP)""")
            c.execute("""CREATE TABLE IF NOT EXISTS mistake_causes(
                id BIGSERIAL PRIMARY KEY, qid TEXT, cause TEXT, ts TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP)""")
            schema = CURRENT_SCHEMA.get()
            if not _valid_schema_name(schema):
                raise RuntimeError("Invalid database schema scope")
            c.execute(f'REVOKE ALL ON ALL TABLES IN SCHEMA "{schema}" FROM PUBLIC, anon, authenticated, service_role')
        return
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS attempts(
            id INTEGER PRIMARY KEY AUTOINCREMENT, qid TEXT, subject TEXT, topic TEXT,
            correct INTEGER, chosen TEXT, time_ms INTEGER, ts TEXT DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("""CREATE TABLE IF NOT EXISTS flags(
            qid TEXT PRIMARY KEY, flag INTEGER DEFAULT 1, kind TEXT DEFAULT 'redrill',
            note TEXT DEFAULT '', ts TEXT DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("""CREATE TABLE IF NOT EXISTS srs(
            qid TEXT PRIMARY KEY, ease REAL DEFAULT 2.0, interval REAL DEFAULT 1.0,
            due TEXT, reps INTEGER DEFAULT 0, ts TEXT DEFAULT CURRENT_TIMESTAMP)""")
        for col in ("time_ms",):
            try: c.execute(f"ALTER TABLE attempts ADD COLUMN {col} INTEGER")
            except sqlite3.OperationalError: pass
        for col, typ in (("kind", "TEXT DEFAULT 'redrill'"), ("note", "TEXT DEFAULT ''")):
            try: c.execute(f"ALTER TABLE flags ADD COLUMN {col} {typ}")
            except sqlite3.OperationalError: pass
        c.execute("""CREATE TABLE IF NOT EXISTS mock_results(
            id INTEGER PRIMARY KEY AUTOINCREMENT, score REAL, correct INTEGER, total INTEGER,
            minutes_used INTEGER, detail TEXT DEFAULT '', ts TEXT DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("""CREATE TABLE IF NOT EXISTS study_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT, subject TEXT, topic TEXT,
            minutes REAL, ts TEXT DEFAULT CURRENT_TIMESTAMP)""")
_assert_namespaced_role_isolated()
_ensure_namespace_schemas()
init_db()

# ---------------- invite-only accounts and creator admin ----------------
def _auth_db():
    if USE_POSTGRES:
        if not _valid_schema_name(AUTH_SCHEMA):
            raise RuntimeError("Invalid authentication database schema")
        import psycopg
        from psycopg.rows import dict_row
        from psycopg import sql
        conn = psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10,
                               sslmode="require", prepare_threshold=None)
        conn.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(AUTH_SCHEMA)))
        return _PgConnection(conn)
    AUTH_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(AUTH_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _auth_init():
    if not AUTH_ENABLED:
        return
    with _auth_db() as c:
        if USE_POSTGRES:
            if not _valid_schema_name(AUTH_SCHEMA):
                raise RuntimeError("Invalid authentication schema")
            c.execute(f'CREATE SCHEMA IF NOT EXISTS "{AUTH_SCHEMA}"')
        c.execute("""CREATE TABLE IF NOT EXISTS jd_users(
            id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin','learner')), password_hash TEXT NOT NULL,
            schema_name TEXT NOT NULL UNIQUE, active INTEGER NOT NULL DEFAULT 1,
            force_password_change INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("""CREATE TABLE IF NOT EXISTS jd_sessions(
            id TEXT PRIMARY KEY, user_id TEXT NOT NULL, expires_at REAL NOT NULL,
            revoked INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("""CREATE TABLE IF NOT EXISTS jd_login_throttle(
            key_hash TEXT PRIMARY KEY, fail_count INTEGER NOT NULL DEFAULT 0,
            window_start REAL NOT NULL, blocked_until REAL NOT NULL DEFAULT 0)""")
        c.execute("CREATE TABLE IF NOT EXISTS jd_legacy_imports(user_id TEXT PRIMARY KEY, imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, counts_json TEXT NOT NULL DEFAULT '{}')")
        c.execute("CREATE TABLE IF NOT EXISTS jd_content_reports(id TEXT PRIMARY KEY, qid TEXT NOT NULL, kind TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        c.execute("CREATE TABLE IF NOT EXISTS jd_data_requests(id TEXT PRIMARY KEY, user_id TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        if USE_POSTGRES:
            for table in ("jd_users", "jd_sessions", "jd_login_throttle", "jd_legacy_imports", "jd_content_reports", "jd_data_requests"):
                c.execute(f'ALTER TABLE "{AUTH_SCHEMA}".{table} ENABLE ROW LEVEL SECURITY')
                c.execute(f'REVOKE ALL ON TABLE "{AUTH_SCHEMA}".{table} FROM PUBLIC, anon, authenticated, service_role')
    if CREATOR_USERNAME and CREATOR_PASSWORD:
        if _safe_username(CREATOR_USERNAME) != CREATOR_USERNAME or len(CREATOR_USERNAME) < 3:
            raise RuntimeError("CREATOR_USERNAME must be 3–40 lowercase letters/numbers, dot, underscore, or hyphen.")
        if len(CREATOR_PASSWORD) < 16 or len(CREATOR_PASSWORD) > 256:
            raise RuntimeError("CREATOR_PASSWORD must be 16 to 256 characters; store it as a Vercel secret.")
        uid = uuid.uuid5(uuid.NAMESPACE_URL, "jamb-dominance-admin:" + CREATOR_USERNAME).hex
        schema = _learner_schema(uid)
        pw = _hash_password(CREATOR_PASSWORD)
        with _auth_db() as c:
            c.execute("""INSERT INTO jd_users(id,username,display_name,role,password_hash,schema_name,active,force_password_change)
                     VALUES(?,?,?,'admin',?,?,1,0)
                     ON CONFLICT(username) DO UPDATE SET display_name=excluded.display_name,role='admin',
                     password_hash=excluded.password_hash,active=1,force_password_change=0""", 
                      (uid, CREATOR_USERNAME, "Creator / Admin", pw, schema))
        _create_learner_store(schema)
    with _auth_db() as c:
        has_admin = c.execute("SELECT COUNT(*) n FROM jd_users WHERE role='admin' AND active=1").fetchone()["n"]
    if not has_admin:
        raise RuntimeError("No active creator/admin account. Set CREATOR_USERNAME and CREATOR_PASSWORD before deployment.")


def _hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310000)
    return "pbkdf2_sha256$310000$" + salt.hex() + "$" + digest.hex()


def _verify_password(password, encoded):
    try:
        scheme, rounds, salt_hex, expected = encoded.split("$")
        if scheme != "pbkdf2_sha256" or int(rounds) != 310000:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds)).hex()
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _create_learner_store(schema):
    if USE_POSTGRES:
        if not _valid_schema_name(schema) or schema in ("public", AUTH_SCHEMA, LEGACY_SCHEMA):
            raise RuntimeError("Refusing to initialize an invalid or shared schema")
        import psycopg
        from psycopg import sql
        with psycopg.connect(DATABASE_URL, connect_timeout=10, sslmode="require", prepare_threshold=None) as c:
            ident = sql.Identifier(schema)
            c.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(ident))
            c.execute(sql.SQL("REVOKE ALL ON SCHEMA {} FROM PUBLIC, anon, authenticated, service_role").format(ident))
    tok = CURRENT_SCHEMA.set(schema)
    try:
        init_db()
    finally:
        CURRENT_SCHEMA.reset(tok)


def _issue_session(user_id):
    sid = secrets.token_urlsafe(32)
    digest = hashlib.sha256(sid.encode("utf-8")).hexdigest()
    with _auth_db() as c:
        c.execute("INSERT INTO jd_sessions(id,user_id,expires_at) VALUES(?,?,?)",
                  (digest, user_id, time.time() + AUTH_SESSION_HOURS * 3600))
    return sid


def _current_user(request):
    sid = request.cookies.get(AUTH_COOKIE)
    if not sid or len(sid) > 120:
        return None
    digest = hashlib.sha256(sid.encode("utf-8")).hexdigest()
    with _auth_db() as c:
        row = c.execute("""SELECT u.id,u.username,u.display_name,u.role,u.schema_name,u.active,
                          u.force_password_change,s.expires_at,s.revoked
                          FROM jd_sessions s JOIN jd_users u ON u.id=s.user_id WHERE s.id=?""", (digest,)).fetchone()
    if not row or not row["active"] or row["revoked"] or row["expires_at"] < time.time():
        return None
    return dict(row) | {"session_id": digest}


@app.middleware("http")
async def authenticate_and_scope(request: Request, call_next):
    if not AUTH_ENABLED or not request.url.path.startswith("/api/") or request.url.path.startswith("/api/auth/"):
        return await call_next(request)
    user = _current_user(request)
    if not user:
        return JSONResponse({"error": "authentication_required"}, status_code=401)
    request.state.user = user
    if user.get("force_password_change"):
        return JSONResponse({"error": "password_change_required"}, status_code=403)
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        origin = request.headers.get("origin")
        if origin:
            from urllib.parse import urlparse
            if urlparse(origin).netloc.lower() != request.url.netloc.lower():
                return JSONResponse({"error": "origin_not_allowed"}, status_code=403)
    token = CURRENT_SCHEMA.set(user["schema_name"])
    try:
        return await call_next(request)
    finally:
        CURRENT_SCHEMA.reset(token)


def _require_admin(request):
    user = getattr(request.state, "user", None)
    if not user or user.get("role") != "admin":
        return None
    return user


def _safe_username(value):
    value = re.sub(r"[^a-z0-9_.-]", "", (value or "").strip().lower())
    return value[:40]


@app.post("/api/auth/login")
def auth_login(body: dict, request: Request):
    origin = request.headers.get("origin")
    if origin:
        from urllib.parse import urlparse
        if urlparse(origin).netloc.lower() != request.url.netloc.lower():
            return JSONResponse({"error": "origin_not_allowed"}, status_code=403)
    username = _safe_username(body.get("username"))
    password = str(body.get("password") or "")
    if not username or not password or len(password) > 256:
        return JSONResponse({"error": "Invalid username or password"}, status_code=401)
    client_ip = request.client.host if request.client else "unknown"
    throttle_key = hashlib.sha256((client_ip + "|" + username).encode("utf-8")).hexdigest()
    now = time.time()
    with _auth_db() as c:
        throttle = c.execute("SELECT * FROM jd_login_throttle WHERE key_hash=?", (throttle_key,)).fetchone()
        if throttle and throttle["blocked_until"] > now:
            return JSONResponse({"error": "Too many sign-in attempts. Try again later."}, status_code=429)
        user = c.execute("SELECT * FROM jd_users WHERE username=? AND active=1", (username,)).fetchone()
    if not user or not _verify_password(password, user["password_hash"]):
        with _auth_db() as c:
            if not throttle or now-throttle["window_start"] > 900:
                c.execute("INSERT INTO jd_login_throttle(key_hash,fail_count,window_start,blocked_until) VALUES(?,1,?,0) ON CONFLICT(key_hash) DO UPDATE SET fail_count=1,window_start=excluded.window_start,blocked_until=0", (throttle_key,now))
            else:
                count=throttle["fail_count"]+1
                c.execute("UPDATE jd_login_throttle SET fail_count=?,blocked_until=? WHERE key_hash=?", (count,now+900 if count>=8 else 0,throttle_key))
        time.sleep(0.2)
        return JSONResponse({"error": "Invalid username or password"}, status_code=401)
    with _auth_db() as c:
        c.execute("DELETE FROM jd_login_throttle WHERE key_hash=?", (throttle_key,))
    sid = _issue_session(user["id"])
    out = JSONResponse({"ok": True, "user": {"username": user["username"], "display_name": user["display_name"], "role": user["role"], "force_password_change": bool(user["force_password_change"])}})
    out.set_cookie(AUTH_COOKIE, sid, httponly=True, secure=bool(USE_POSTGRES), samesite="strict",
                   max_age=AUTH_SESSION_HOURS * 3600, path="/")
    return out


@app.get("/api/auth/me")
def auth_me(request: Request):
    user = _current_user(request)
    if not user:
        return JSONResponse({"authenticated": False}, status_code=401)
    return {"authenticated": True, "user": {"username": user["username"], "display_name": user["display_name"],
            "role": user["role"], "force_password_change": bool(user["force_password_change"])}}


@app.post("/api/auth/logout")
def auth_logout(request: Request):
    sid = request.cookies.get(AUTH_COOKIE)
    if sid:
        with _auth_db() as c:
            c.execute("UPDATE jd_sessions SET revoked=1 WHERE id=?", (hashlib.sha256(sid.encode("utf-8")).hexdigest(),))
    out = JSONResponse({"ok": True})
    out.delete_cookie(AUTH_COOKIE, path="/")
    return out


@app.post("/api/auth/password")
def auth_change_password(request: Request, body: dict):
    user = _current_user(request)
    if not user:
        return JSONResponse({"error": "authentication_required"}, status_code=401)
    new_password = str(body.get("new_password") or "")
    if len(new_password) < 12 or len(new_password) > 256:
        return JSONResponse({"error": "Use a password at least 12 characters long."}, status_code=400)
    with _auth_db() as c:
        c.execute("UPDATE jd_users SET password_hash=?,force_password_change=0 WHERE id=?",
                  (_hash_password(new_password), user["id"]))
        c.execute("UPDATE jd_sessions SET revoked=1 WHERE user_id=? AND id<>?", (user["id"], user["session_id"]))
    return {"ok": True}


@app.get("/api/admin/summary")
def admin_summary(request: Request):
    if not _require_admin(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    with _auth_db() as c:
        learners = [dict(r) for r in c.execute("SELECT schema_name FROM jd_users WHERE role='learner' AND active=1")]
        sessions = c.execute("SELECT COUNT(*) n FROM jd_sessions WHERE revoked=0 AND expires_at>?", (time.time(),)).fetchone()["n"]
    attempts = 0
    for u in learners:
        tok=CURRENT_SCHEMA.set(u["schema_name"])
        try:
            with db() as c: attempts += c.execute("SELECT COUNT(*) n FROM attempts").fetchone()["n"]
        except Exception: pass
        finally: CURRENT_SCHEMA.reset(tok)
    legacy=0
    if USE_POSTGRES:
        tok=CURRENT_SCHEMA.set(LEGACY_SCHEMA)
        try:
            with db() as c: legacy=c.execute("SELECT COUNT(*) n FROM attempts").fetchone()["n"]
        except Exception: pass
        finally: CURRENT_SCHEMA.reset(tok)
    elif DB_PATH.exists():
        try:
            con=sqlite3.connect(DB_PATH); legacy=con.execute("SELECT COUNT(*) FROM attempts").fetchone()[0];con.close()
        except Exception: pass
    return {"learners":len(learners),"attempts":attempts,"sessions":sessions,"legacy_attempts":legacy}


@app.get("/api/admin/learners")
def admin_learners(request: Request):
    admin = _require_admin(request)
    if not admin:
        return JSONResponse({"error": "forbidden"}, status_code=403)
    with _auth_db() as c:
        users = [dict(r) for r in c.execute("SELECT id,username,display_name,active,created_at,schema_name FROM jd_users WHERE role='learner' ORDER BY created_at DESC")]
        imported = {r["user_id"] for r in c.execute("SELECT user_id FROM jd_legacy_imports")}
    result = []
    for u in users:
        tok = CURRENT_SCHEMA.set(u["schema_name"])
        try:
            with db() as c:
                n = c.execute("SELECT COUNT(*) n FROM attempts").fetchone()["n"]
                correct = c.execute("SELECT COALESCE(SUM(correct),0) n FROM attempts").fetchone()["n"]
            result.append({"id": u["id"], "username": u["username"], "display_name": u["display_name"],
                           "active": bool(u["active"]), "created_at": str(u["created_at"]), "attempts": n,
                           "accuracy": round(correct/n, 3) if n else None, "legacy_imported": u["id"] in imported})
        except Exception:
            result.append({"id": u["id"], "username": u["username"], "display_name": u["display_name"],
                           "active": bool(u["active"]), "created_at": str(u["created_at"]), "attempts": 0, "accuracy": None, "legacy_imported": u["id"] in imported})
        finally:
            CURRENT_SCHEMA.reset(tok)
    return {"learners": result}


@app.post("/api/admin/learners")
def admin_create_learner(request: Request, body: dict):
    admin = _require_admin(request)
    if not admin:
        return JSONResponse({"error": "forbidden"}, status_code=403)
    username = _safe_username(body.get("username"))
    display = str(body.get("display_name") or username).strip()[:80]
    password = str(body.get("temporary_password") or "")
    if len(username) < 3 or len(password) < 16 or len(password) > 256:
        return JSONResponse({"error": "Username must be 3+ characters; temporary password must be 16+ characters."}, status_code=400)
    uid = uuid.uuid4().hex
    schema = _learner_schema(uid)
    try:
        with _auth_db() as c:
            if c.execute("SELECT 1 FROM jd_users WHERE username=?", (username,)).fetchone():
                return JSONResponse({"error": "That username is already in use."}, status_code=409)
        _create_learner_store(schema)
        with _auth_db() as c:
            c.execute("INSERT INTO jd_users(id,username,display_name,role,password_hash,schema_name,active,force_password_change) VALUES(?,?,?,'learner',?,?,1,1)",
                      (uid, username, display, _hash_password(password), schema))
    except Exception:
        return JSONResponse({"error": "Could not create learner; check database health and username."}, status_code=409)
    return {"ok": True, "learner": {"id": uid, "username": username, "display_name": display},
            "note": "Give the temporary password to the learner securely; it is not shown again."}


@app.post("/api/admin/learners/{learner_id}/import-legacy")
def admin_import_legacy(learner_id: str, request: Request, body: dict):
    if not _require_admin(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if DB_NAMESPACE:
        return JSONResponse({"error": "Legacy-data import is disabled in a namespaced preview."}, status_code=403)
    if body.get("confirm_owner") is not True:
        return JSONResponse({"error": "Explicit ownership confirmation is required."}, status_code=400)
    with _auth_db() as c:
        learner = c.execute("SELECT id,schema_name FROM jd_users WHERE id=? AND role='learner'", (learner_id,)).fetchone()
        existing = c.execute("SELECT user_id FROM jd_legacy_imports WHERE user_id=?", (learner_id,)).fetchone()
    if not learner:
        return JSONResponse({"error": "Learner not found."}, status_code=404)
    if existing:
        return JSONResponse({"error": "Legacy records were already imported for this learner."}, status_code=409)
    specs = {
        "attempts": ("qid,subject,topic,correct,chosen,time_ms,ts", "INSERT INTO attempts(qid,subject,topic,correct,chosen,time_ms,ts) VALUES(?,?,?,?,?,?,?)"),
        "flags": ("qid,flag,kind,note,ts", "INSERT OR REPLACE INTO flags(qid,flag,kind,note,ts) VALUES(?,?,?,?,?)"),
        "srs": ("qid,ease,interval,due,reps,ts", "INSERT OR REPLACE INTO srs(qid,ease,interval,due,reps,ts) VALUES(?,?,?,?,?,?)"),
        "mock_results": ("score,correct,total,minutes_used,detail,ts", "INSERT INTO mock_results(score,correct,total,minutes_used,detail,ts) VALUES(?,?,?,?,?,?)"),
        "study_log": ("subject,topic,minutes,ts", "INSERT INTO study_log(subject,topic,minutes,ts) VALUES(?,?,?,?)"),
        "mistake_causes": ("qid,cause,ts", "INSERT INTO mistake_causes(qid,cause,ts) VALUES(?,?,?)"),
    }
    source_token = CURRENT_SCHEMA.set(LEGACY_SCHEMA)
    data = {}
    try:
        for table, (cols, _) in specs.items():
            try:
                with db() as c:
                    data[table] = [tuple(r[k] for k in cols.split(",")) for r in c.execute(f"SELECT {cols} FROM {table}")]
            except Exception:
                data[table] = []
    finally:
        CURRENT_SCHEMA.reset(source_token)
    dest_token = CURRENT_SCHEMA.set(learner["schema_name"])
    counts = {}
    try:
        with db() as c:
            for table, (_, query) in specs.items():
                counts[table] = 0
                for row in data[table]:
                    c.execute(query, row)
                    counts[table] += 1
    except Exception:
        return JSONResponse({"error": "Import failed; no source records were deleted."}, status_code=500)
    finally:
        CURRENT_SCHEMA.reset(dest_token)
    with _auth_db() as c:
        c.execute("INSERT INTO jd_legacy_imports(user_id,counts_json) VALUES(?,?)", (learner_id, json.dumps(counts)))
    return {"ok": True, "copied": counts, "source_preserved": True}


@app.post("/api/admin/learners/{learner_id}/reset-password")
def admin_reset_password(learner_id: str, request: Request, body: dict):
    if not _require_admin(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    password = str(body.get("temporary_password") or "")
    if len(password) < 16 or len(password) > 256:
        return JSONResponse({"error": "Temporary password must be 16+ characters."}, status_code=400)
    with _auth_db() as c:
        cur = c.execute("UPDATE jd_users SET password_hash=?,force_password_change=1 WHERE id=? AND role='learner'",
                        (_hash_password(password), learner_id))
        if cur.rowcount == 0:
            return JSONResponse({"error": "Learner not found."}, status_code=404)
        c.execute("UPDATE jd_sessions SET revoked=1 WHERE user_id=?", (learner_id,))
    return {"ok": True, "message": "Password reset; learner must change it at next sign-in."}


@app.post("/api/admin/learners/{learner_id}/disable")
def admin_disable_learner(learner_id: str, request: Request):
    if not _require_admin(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    with _auth_db() as c:
        c.execute("UPDATE jd_users SET active=0 WHERE id=? AND role='learner'", (learner_id,))
        c.execute("UPDATE jd_sessions SET revoked=1 WHERE user_id=?", (learner_id,))
    return {"ok": True}


_AUTH_INIT = False
if AUTH_ENABLED:
    try:
        _auth_init()
        _AUTH_INIT = True
    except Exception:
        # Do not silently serve private data without a working auth store.
        raise

BY_QID = {e["qid"]: e for e in BANK if e.get("qid")}
for _e in BANK:
    if _e.get("answer"):
        _e["answer"] = str(_e["answer"]).strip().lower()[:1]
    if _e.get("answer") and _e["answer"] not in "abcd":
        _e["answer"] = None


# Real-2026 paper evidence: topics that appeared in the 2026 UTME/mock papers.
# Self-maintaining — grows as mined questions enter the bank.
HITS_2026 = {}
for _e in BANK:
    if _e.get("year") == 2026 and _e.get("subject"):
        HITS_2026[(_e["subject"], _e["topic"])] = HITS_2026.get((_e["subject"], _e["topic"]), 0) + 1

PASSAGES = json.load(open(ROOT / "data" / "passages.json"))
PASSAGE_BY_ID = {p["id"]: p for p in PASSAGES}

# ---------------- SRS (SM-2 lite) ----------------
def _srs_update_in_connection(c, qid, correct):
    """Update spaced-repetition state using an already-open learner DB connection."""
    row = c.execute("SELECT * FROM srs WHERE qid=?", (qid,)).fetchone()
    ease, interval, reps = (row["ease"], row["interval"], row["reps"]) if row else (2.0, 1.0, 0)
    if correct:
        ease = min(2.5, ease + 0.1)
        reps += 1
        interval = 1.0 if reps == 1 else (3.0 if reps == 2 else round(interval * ease, 1))
    else:
        ease = max(1.3, ease - 0.2)
        reps, interval = 0, 1.0
    due = (TODAY + timedelta(days=interval)).isoformat()
    c.execute("INSERT OR REPLACE INTO srs(qid,ease,interval,due,reps) VALUES(?,?,?,?,?)",
              (qid, ease, interval, due, reps))


def srs_update(qid, correct):
    with db() as c:
        _srs_update_in_connection(c, qid, correct)


def due_qids():
    with db() as c:
        return [r["qid"] for r in c.execute("SELECT qid FROM srs WHERE due<=?", (TODAY.isoformat(),))]


# ---------------- Rasch ability (per subject) ----------------
def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-max(-30, min(30, x))))


def rasch_subject(subject):
    """Newton-Rasch on attempt history: items = (correct, difficulty)."""
    with db() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT qid, correct FROM attempts WHERE subject=?", (subject,))]
    if len(rows) < 8:
        return None
    # item difficulty from pooled per-qid accuracy (shrunk toward 0.5)
    hist = {}
    with db() as c:
        for r in c.execute("SELECT qid, AVG(correct) p, COUNT(*) n FROM attempts GROUP BY qid"):
            hist[r["qid"]] = ((r["p"] * r["n"] + 0.5 * 3) / (r["n"] + 3))
    items = [(r["correct"], -math.log(hist.get(r["qid"], 0.5) / max(1e-6, 1 - hist.get(r["qid"], 0.5))))
             for r in rows]
    theta = 0.0
    for _ in range(60):
        g = h = 0.0
        for y, b in items:
            p = sigmoid(theta - b)
            g += y - p
            h += p * (1 - p)
        if h < 1e-6:
            break
        theta += g / h
        if abs(g / h) < 1e-6:
            break
    exp_pct = sum(sigmoid(theta - b) for _, b in items) / len(items)
    return {"theta": round(theta, 2), "expected_pct": round(100 * exp_pct, 1),
            "n_attempts": len(rows)}


def predicted_score():
    """Blend Rasch expected % with Beta(2,2)-ish prior at 0.35 when data is thin."""
    detail, pred = [], 0.0
    for s in SUBJECTS:
        r = rasch_subject(s)
        with db() as c:
            n = c.execute("SELECT COUNT(*) n FROM attempts WHERE subject=?", (s,)).fetchone()["n"]
        if r:
            blend = r["expected_pct"] * (n / (n + 15)) + 35.0 * (15 / (n + 15))
            theta = r["theta"]
        else:
            blend, theta = 35.0, None
        pred += blend
        detail.append({"subject": s, "n_attempts": n, "theta": theta,
                       "predicted_subject_score": round(blend, 1)})
    return round(pred, 1), detail


# ---------------- pools & decks ----------------
def pool(subject=None, errors=False, due=False, include_seen=False):
    with db() as c:
        seen = {r["qid"] for r in c.execute("SELECT qid FROM attempts")}
        wrong = {r["qid"] for r in c.execute("SELECT qid FROM attempts WHERE correct=0")}
    dq = set(due_qids()) if due else set()
    out = []
    for e in BANK:
        if not e.get("answer") or e.get("context_missing"):
            continue
        if e.get("obsolete"):
            continue
        if e.get("passage_id"):
            continue  # drilled only with its passage via /api/passage
        if subject and e["subject"] != subject:
            continue
        if len(e["options"]) != 4:
            continue
        if len({o.strip() for o in e["options"]}) != 4:
            continue
        if due and e["qid"] not in dq:
            continue
        if errors and e["qid"] not in wrong:
            continue
        if not errors and not due and not include_seen and e["qid"] in seen:
            continue
        out.append(e)
    return out


import re as _re
TRAP_RE = _re.compile(r"\b(NOT|EXCEPT|incorrect|least|other than|instead of|no longer|cannot|fails to|unlikely|opposite|reverse)\b", _re.I)
GUARANTEED_TOPICS = ("Wounds to Wings (2027 Novel)", "Novel / reading text", "Oral forms", "Spelling")
MOCK_TARGET = {"english": 60, "mathematics": 40, "physics": 40, "chemistry": 40}


def prediction_paper():
    """The 2027 Prediction Paper: full exam structure, topics weighted by historic yield."""
    with db() as c:
        seen = {r["qid"] for r in c.execute("SELECT qid FROM attempts")}
    w = {}
    for d in FC.get("plan_order", []):
        w[(d["subject"], d["topic"])] = max(0.2, float(d.get("pts_per_hour") or 1))
    out = []
    for subj, k in MOCK_TARGET.items():
        cands = pool(subject=subj, include_seen=True)
        by_topic = {}
        for e in cands:
            by_topic.setdefault(e["topic"], []).append(e)
        for t in by_topic:
            by_topic[t].sort(key=lambda e: (1 if e["qid"] in seen else 0, -(int(e.get("year") or 0))))
        taken = {}
        while sum(taken.values()) < k:
            best, bs = None, -1.0
            for t, qs in by_topic.items():
                if taken.get(t, 0) >= len(qs):
                    continue
                sc = w.get((subj, t), 1.0) * (1 + 0.12 * min(HITS_2026.get((subj, t), 0), 8)) / (1 + taken.get(t, 0))
                if sc > bs:
                    best, bs = t, sc
            if best is None:
                break
            taken[best] = taken.get(best, 0) + 1
            out.append(by_topic[best][taken[best] - 1])
    order = {s: i for i, s in enumerate(MOCK_TARGET)}
    out.sort(key=lambda e: order[e["subject"]])
    return out


def build_deck(topic, n, subject=None):
    if topic == "##remix":
        return remix_deck(n)
    if topic == "##review":
        cands = pool(errors=True)
    elif topic == "##due":
        cands = pool(due=True)
    elif topic == "##highprob":
        cands = pool(subject=subject)
        cands.sort(key=lambda e: QSCORE.get(e["qid"], 0.0), reverse=True)
        return cands[:n]
    elif topic == "##diagnostic":
        # 24 questions: 6 per subject, 2 from each of the subject's top-3 forecast topics
        top_by_subj = {}
        for d in FC.get("plan_order", []):
            top_by_subj.setdefault(d["subject"], []).append(d["topic"])
        cands = []
        for s in SUBJECTS:
            pool_s = pool(subject=s)
            topics = [t for t in top_by_subj.get(s, [])
                      if t not in ("General / mixed", "Uncategorised")][:3]
            got = 0
            for t in topics:
                ts = [e for e in pool_s if e["topic"] == t]
                random.shuffle(ts)
                cands.extend(ts[:2])
                got += len(ts[:2])
            if got < 6:
                rest = [e for e in pool_s if e not in cands]
                random.shuffle(rest)
                cands.extend(rest[:6 - got])
        return cands[:24]
    elif topic == "##traps":
        cands = [e for e in pool(include_seen=True) if TRAP_RE.search(e.get("question") or "")]
    elif topic == "##guaranteed":
        cands = [e for e in pool(include_seen=True)
                 if e["subject"] == "english" and e["topic"] in GUARANTEED_TOPICS]
    elif topic == "##morning":
        g = [e for e in pool(include_seen=True)
             if e["subject"] == "english" and e["topic"] in GUARANTEED_TOPICS]
        tr = [e for e in pool(include_seen=True) if TRAP_RE.search(e.get("question") or "")]
        random.shuffle(g); random.shuffle(tr)
        return (g[:5] + tr[:5])[:n]
    elif topic == "##prediction":
        return prediction_paper()
    elif topic in ("##hunt", "##pace"):
        with db() as c:
            rows = [dict(r) for r in c.execute(
                "SELECT subject, topic, COUNT(*) n, AVG(correct) acc FROM attempts GROUP BY subject, topic")]
            wrong = {r["qid"] for r in c.execute("SELECT qid FROM attempts WHERE correct=0")}
            seen = {r["qid"] for r in c.execute("SELECT qid FROM attempts")}
        weak = [r for r in rows if (r["n"] or 0) >= 2 and (r["acc"] or 1) < 0.8]
        weak.sort(key=lambda r: (r["acc"], -r["n"]))
        cands = []
        for w in weak[:6]:
            qs = [e for e in pool(subject=w["subject"], include_seen=True) if e["topic"] == w["topic"]]
            retry = [e for e in qs if e["qid"] in wrong]
            fresh = [e for e in qs if e["qid"] not in seen]
            rest = [e for e in qs if e not in retry and e not in fresh]
            random.shuffle(fresh); random.shuffle(rest)
            cands.extend(retry[:4] + fresh + rest)
        if len(cands) < n:
            tr = [e for e in pool(include_seen=True) if TRAP_RE.search(e.get("question") or "")]
            random.shuffle(tr)
            cands.extend(tr)
    elif topic.startswith("year:"):
        y = topic.split(":", 1)[1].strip()
        cands = [e for e in pool(subject=subject) if str(e.get("year") or "") == y]
    elif topic in ("##maths", "##physics", "##chemistry", "##english"):
        cands = pool(subject={"##maths": "mathematics", "##physics": "physics",
                              "##chemistry": "chemistry", "##english": "english"}[topic])
    elif topic in ("##random", "ALL"):
        cands = pool(subject=subject)
    else:
        cands = [e for e in pool(subject=subject) if e["topic"] == topic]
    random.shuffle(cands)
    return cands[:n]


# ---------------- focus system (48-topic dominance set) ----------------
BANK_BY_QID = {e["qid"]: e for e in BANK}
FOCUS_TOPIC_IDS = {}   # (subject, topic) -> [qid, ...]  (year-ordered, from focus.json)
FOCUS_TOPIC_META = {}  # (subject, topic) -> focus.json row
for _row in FOCUS.get("topics", []):
    k = (_row["subject"], _row["topic"])
    FOCUS_TOPIC_IDS[k] = _row["qids"]
    FOCUS_TOPIC_META[k] = _row

try:
    _ROI = json.load(open(ROOT / "data" / "forecast.json")).get("plan_order", [])
    ROI_POS = {(d["subject"], d["topic"]): i for i, d in enumerate(_ROI)}
except Exception:
    ROI_POS = {}


def topic_attempt_stats():
    """Per (subject, topic): attempts, accuracy, recent accuracy, years touched."""
    with db() as c:
        rows = list(c.execute("SELECT qid, correct, ts FROM attempts ORDER BY ts ASC"))
    stats = {}
    for r in rows:
        e = BANK_BY_QID.get(r["qid"])
        if not e:
            continue
        k = (e["subject"], e["topic"])
        s = stats.setdefault(k, {"n": 0, "c": 0, "log": [], "years": set()})
        s["n"] += 1
        s["c"] += 1 if r["correct"] else 0
        s["log"].append(1 if r["correct"] else 0)
        if e.get("year"):
            s["years"].add(str(e["year"]))
    out = {}
    for k, s in stats.items():
        recent = s["log"][-20:]
        out[k] = {
            "n": s["n"], "c": s["c"],
            "accuracy": round(s["c"] / s["n"], 3) if s["n"] else 0.0,
            "recent_acc": round(sum(recent) / len(recent), 3) if recent else 0.0,
            "recent_n": len(recent),
            "years_touched": len(s["years"]),
        }
    return out


def focus_gate():
    return FOCUS.get("gate") or {"min_attempts": 10, "min_acc": 0.90, "min_years": 3}


def focus_rows():
    """Board rows with mastery state, in plan order; plus current target."""
    gate = focus_gate()
    stats = topic_attempt_stats()
    rows = []
    for (subj, t), qids in FOCUS_TOPIC_IDS.items():
        meta = FOCUS_TOPIC_META[(subj, t)]
        st = stats.get((subj, t), {"n": 0, "c": 0, "accuracy": 0.0, "recent_acc": 0.0,
                                   "recent_n": 0, "years_touched": 0})
        n_q = meta.get("n_q", len(qids))
        need_n = min(gate["min_attempts"], max(1, n_q))
        need_years = min(gate["min_years"], max(1, len(meta.get("years") or {"x": 1})))
        mastered = (st["n"] >= need_n and st["recent_acc"] >= gate["min_acc"]
                    and st["years_touched"] >= need_years)
        rows.append({
            "subject": subj, "topic": t, "rank": meta.get("rank", 0),
            "mixed_bucket": meta.get("mixed_bucket", False),
            "hours": meta.get("hours", 3.0), "n_q": n_q,
            "attempts": st["n"], "correct": st["c"],
            "accuracy": st["accuracy"], "recent_acc": st["recent_acc"],
            "recent_n": st["recent_n"], "years_touched": st["years_touched"],
            "gate_attempts": need_n, "gate_years": need_years,
            "mastered": mastered,
            "status": ("green" if mastered else
                       "red" if st["n"] >= 3 and st["recent_acc"] < 0.6 else
                       "amber" if st["n"] >= 3 else "untouched"),
        })
    rows.sort(key=lambda r: (SUBJECTS.index(r["subject"]), r["rank"]))
    total_attempts = sum(r["attempts"] for r in rows)
    # sequence: plan order until enough data, then weakest-first (adaptive)
    mode = "plan_order" if total_attempts < 20 else "adaptive"

    def seq_key(r):
        pos = ROI_POS.get((r["subject"], r["topic"]), 999)
        if r["mastered"]:
            return (2, 0.0, pos)
        if r["attempts"] >= 3:
            return (0, r["recent_acc"], pos)            # weak attempted topics first
        return (1, 0.0, pos)                            # untouched: global ROI order
    attack = sorted(rows, key=seq_key)
    current = next((r for r in attack if not r["mastered"]), None)
    for r in rows:
        r["current"] = bool(current and r["subject"] == current["subject"]
                            and r["topic"] == current["topic"])
    return rows, mode, current, attack


def remix_deck(n):
    """Interleaved quiz across the 48 focus topics: weak topics weighted, max 4 per topic."""
    stats = topic_attempt_stats()
    gate = focus_gate()
    buckets = []
    for (subj, t), qids in FOCUS_TOPIC_IDS.items():
        st = stats.get((subj, t))
        meta = FOCUS_TOPIC_META[(subj, t)]
        n_q = meta.get("n_q", len(qids))
        need_n = min(gate["min_attempts"], max(1, n_q))
        need_years = min(gate["min_years"], max(1, len(meta.get("years") or {"x": 1})))
        mastered = bool(st and st["n"] >= need_n and st["recent_acc"] >= gate["min_acc"]
                        and st["years_touched"] >= need_years)
        w = 0.3 if mastered else (1.1 - st["recent_acc"]) if st and st["n"] >= 3 else 1.0
        buckets.append({"subj": subj, "t": t, "w": w, "qids": list(qids)})
    random.shuffle(buckets)
    buckets.sort(key=lambda b: -b["w"])
    with db() as c:
        wrong = {r["qid"] for r in c.execute("SELECT qid FROM attempts WHERE correct=0")}
        seen = {r["qid"] for r in c.execute("SELECT qid FROM attempts")}
    out, per = [], {}
    round_i = 0
    while len(out) < n and round_i < 4:
        for b in buckets:
            if len(out) >= n or per.get(b["t"], 0) >= 4:
                continue
            qs = [BANK_BY_QID[q] for q in b["qids"] if q in BANK_BY_QID]
            fresh = [e for e in qs if e["qid"] not in seen]
            weak = [e for e in qs if e["qid"] in wrong]
            anyq = [e for e in qs if e["qid"] not in {x["qid"] for x in out}]
            pick_from = (fresh + weak + anyq) if round_i == 0 else (weak + anyq)
            pick_from = [e for e in pick_from if e["qid"] not in {x["qid"] for x in out}]
            if pick_from:
                random.shuffle(pick_from)
                out.append(pick_from[0])
                per[b["t"]] = per.get(b["t"], 0) + 1
        round_i += 1
    order = {s: i for i, s in enumerate(SUBJECTS)}
    out.sort(key=lambda e: (order.get(e["subject"], 9), e.get("year") or 9999))
    return out[:n]


def q_public(e, with_answer=False):
    _p = e.get("passage") or ""
    _q = ((_p + (("\n\n" if _p.strip() else "") if not _p.endswith(("\n", " ")) else "") + e["question"])
          if _p else e["question"])
    out = {
        "qid": e["qid"], "subject": e["subject"], "topic": e["topic"], "year": e["year"],
        "question": render_text(_q), "options": [render_text(o) for o in e["options"]],
    }
    if with_answer:
        out["answer"] = e["answer"]
        out["explanation"] = render_text(e.get("explanation") or "") or None
    return out


# ---------------- routes ----------------
@app.get("/api/meta")
def meta():
    with db() as c:
        n = c.execute("SELECT COUNT(*) n FROM attempts").fetchone()["n"]
        streak = 0
        rows = c.execute("SELECT DISTINCT date(ts) d FROM attempts ORDER BY d DESC LIMIT 30").fetchall()
        d = TODAY
        for r in rows:
            if r["d"] == str(d):
                streak += 1
                d = date.fromordinal(d.toordinal() - 1)
            else:
                break
    letters = [(e.get("answer") or "").lower() for e in BANK if e.get("answer")]
    n0 = len(letters) or 1
    return {
        "days_to_exam": (EXAM_DATE - TODAY).days,
        "days_to_mock": (MOCK_DATE - TODAY).days,
        "exam_date": str(EXAM_DATE), "mock_date": str(MOCK_DATE),
        "attempts": n, "streak": streak,
        "option_bias": {L: round(100 * letters.count(L.lower()) / n0, 1) for L in "ABCD"},
        "keyed": len(letters),
        "due_count": len(due_qids()),
        "top_topics": ROI.get("topic_cate", [])[:6],
        "exam": {"total_questions": 180, "minutes": 120,
                 "sections": [{"subject": s, "n": k} for s, k in MOCK_SECTIONS.items()],
                 "novel": "Wounds to Wings (Samuel Adekoya) — 11 chapters"},
        "blurb": "Aim: 300+/400 realistic, 330+ with effort. Drills prefer high-ROI topics, your weakest accuracies, and SRS-due questions.",
    }


@app.get("/api/topics")
def topics():
    t = {}
    ys = {}
    for e in BANK:
        if e.get("answer"):
            t.setdefault(e["topic"], {"n": 0, "topic": e["topic"]})
            t[e["topic"]]["n"] += 1
            if e.get("year"):
                ys[str(e["year"])] = ys.get(str(e["year"]), 0) + 1
    return {"topics": sorted(t.values(), key=lambda x: -x["n"]),
            "years": [{"year": y, "n": n} for y, n in sorted(ys.items(), reverse=True)]}


@app.get("/api/focus")
def focus():
    """The 48-topic dominance board: mastery gate 90%, plan order -> weakest-first."""
    rows, mode, current, attack = focus_rows()
    gate = focus_gate()
    mastered = sum(1 for r in rows if r["mastered"])
    hours_done = sum(r["hours"] for r in rows if r["mastered"])
    return {
        "mode": mode,
        "gate": gate,
        "mastered": mastered,
        "total": len(rows),
        "hours_done": round(hours_done, 1),
        "hours_total": FOCUS.get("hours_total", 0),
        "topics": rows,
        "current": current,
        "attack_order": [{"subject": r["subject"], "topic": r["topic"], "mastered": r["mastered"],
                          "recent_acc": r["recent_acc"], "status": r["status"]} for r in attack[:12]],
    }


@app.get("/api/focus/pack")
def focus_pack(subject: str, topic: str, offset: int = 0, n: int = 60,
               chunk: int = 0, year: str = ""):
    """Topic pack meta (year-by-year ladder) + on-demand question pages.

    - default: meta only (years, seen, gate status)
    - chunk=1: the next 20 unseen questions in year order (or 20 oldest if all seen)
    - year=YYYY: every question from that year (capped at 200)
    - offset/n: explicit page
    """
    k = (subject, topic)
    qids = FOCUS_TOPIC_IDS.get(k)
    if qids is None:
        return JSONResponse({"detail": f"not a focus topic: {subject}/{topic}"}, status_code=404)
    meta = FOCUS_TOPIC_META[k]
    with db() as c:
        seen = {r["qid"] for r in c.execute("SELECT qid FROM attempts")}
    seen_in_topic = [q for q in qids if q in seen]

    out = {
        "subject": subject, "topic": topic, "rank": meta.get("rank"),
        "mixed_bucket": meta.get("mixed_bucket", False),
        "hours": meta.get("hours", 3.0),
        "total": len(qids), "offset": offset,
        "years": meta.get("years", {}),
        "exam_realistic_years": meta.get("exam_realistic_years", []),
        "seen_qids": seen_in_topic,
    }
    stats = topic_attempt_stats().get(k, {"n": 0, "c": 0, "accuracy": 0.0, "recent_acc": 0.0,
                                          "recent_n": 0, "years_touched": 0})
    out["stats"] = stats

    if year:
        picks = [q for q in qids if str((BANK_BY_QID.get(q) or {}).get("year") or "undated") == year][:200]
    elif chunk:
        unseen = [q for q in qids if q not in seen]
        picks = (unseen or qids)[:20]
    else:
        picks = qids[offset:offset + max(1, min(n, 200))]
    out["questions"] = [q_public(BANK_BY_QID[q]) for q in picks if q in BANK_BY_QID]
    return out


@app.get("/api/plan")
def plan():
    """13-week battle plan + which week she is in now + topic mastery overlay."""
    rows, mode, current, _ = focus_rows()
    mastered = {(r["subject"], r["topic"]) for r in rows if r["mastered"]}
    started = {(r["subject"], r["topic"]) for r in rows if r["attempts"] > 0}
    w1 = date.fromisoformat(BATTLE.get("week1_start", "2026-12-14"))
    cur_week = (TODAY - w1).days // 7 + 1
    cur_week = max(1, min(BATTLE.get("weeks_total", 13), cur_week))
    weeks = []
    for w in BATTLE.get("weeks", []):
        w2 = dict(w)
        w2["topics"] = [{**t,
                         "mastered": (t["subject"], t["topic"]) in mastered,
                         "started": (t["subject"], t["topic"]) in started}
                        for t in w.get("topics", [])]
        w2["current"] = w.get("week") == cur_week
        weeks.append(w2)
    return {"weeks": weeks, "current_week": cur_week,
            "weeks_total": BATTLE.get("weeks_total", 13),
            "exam_date": BATTLE.get("exam_date"),
            "hours_total": BATTLE.get("hours_total"),
            "weekly_hours_learn": BATTLE.get("weekly_hours_learn"),
            "speed_pace_seconds": BATTLE.get("speed_pace_seconds", 40),
            "days_to_exam": (EXAM_DATE - TODAY).days,
            "mode": mode}


SHEETS_DIR = ROOT / "data" / "sheets"
try:
    SHEETS_INDEX = json.load(open(SHEETS_DIR / "index.json"))
except Exception:
    SHEETS_INDEX = {}


@app.get("/api/sheet")
def sheet(subject: str, topic: str):
    """One-page revision sheet for a focus topic."""
    fname = SHEETS_INDEX.get(f"{subject}|{topic}")
    if not fname:
        return JSONResponse({"detail": "no sheet for this topic"}, status_code=404)
    text = (SHEETS_DIR / fname).read_text()
    return {"subject": subject, "topic": topic, "markdown": text}


@app.get("/api/study")
def study():
    """Logged study hours per topic and per battle-plan week vs targets."""
    with db() as c:
        rows = list(c.execute("SELECT subject, topic, minutes, ts FROM study_log ORDER BY ts ASC"))
    by_topic = {}
    for r in rows:
        k = (r["subject"], r["topic"])
        by_topic[k] = by_topic.get(k, 0.0) + (r["minutes"] or 0)
    w1 = date.fromisoformat(BATTLE.get("week1_start", "2026-12-14"))
    week_targets = {w["week"]: w.get("hours_target", 0) for w in BATTLE.get("weeks", [])}
    by_week = {}
    for r in rows:
        try:
            d = datetime.fromisoformat(r["ts"]).date()
        except Exception:
            continue
        wk = (d - w1).days // 7 + 1
        if wk < 1:
            wk = 1
        by_week[wk] = by_week.get(wk, 0.0) + (r["minutes"] or 0)
    cur_week = max(1, min(BATTLE.get("weeks_total", 13), (TODAY - w1).days // 7 + 1))
    return {
        "total_minutes": round(sum(by_topic.values()), 1),
        "by_topic": [{"subject": s, "topic": t, "minutes": round(m, 1)} for (s, t), m in
                     sorted(by_topic.items(), key=lambda kv: -kv[1])],
        "by_week": [{"week": wk, "hours_logged": round(m / 60, 2),
                     "hours_target": week_targets.get(wk, 0)} for wk, m in sorted(by_week.items())],
        "current_week": cur_week,
        "current_week_hours": round(by_week.get(cur_week, 0) / 60, 2),
        "current_week_target": week_targets.get(cur_week, 0),
    }


@app.post("/api/study/log")
def study_log(body: dict):
    minutes = body.get("minutes")
    try:
        minutes = float(minutes)
    except (TypeError, ValueError):
        return JSONResponse({"detail": "minutes must be numeric"}, status_code=400)
    if not (0 < minutes <= 600):
        return JSONResponse({"detail": "minutes must be between 0 and 600"}, status_code=400)
    subject = (body.get("subject") or "").strip()
    topic = (body.get("topic") or "").strip()
    if not subject or not topic:
        return JSONResponse({"detail": "subject and topic required"}, status_code=400)
    with db() as c:
        c.execute("INSERT INTO study_log(subject, topic, minutes) VALUES(?,?,?)",
                  (subject, topic, minutes))
    return {"ok": True, "minutes": minutes}


@app.get("/api/forecast")
def forecast():
    """Repetition evidence + optimal study order + P(300+) tiers (Monte-Carlo),
    plus a live projection that blends her actual drill accuracy in."""
    tstats = FC.get("topic_stats", {})
    # live mastery per (subject, topic): shrunk accuracy (Beta(4,2) prior ~ 0.67)
    live = {}
    with db() as c:
        rows = c.execute(
            "SELECT subject, topic, COUNT(*) n, SUM(correct) k FROM attempts GROUP BY subject, topic"
        ).fetchall()
    for r in rows:
        live[(r["subject"], r["topic"])] = ((r["k"] or 0) + 4) / ((r["n"] or 0) + 6)
    topics_live = {}
    for s, rows in tstats.items():
        out = []
        for r in rows:
            r2 = dict(r)
            r2["mastery"] = round(live.get((s, r["topic"]), 0.0), 3) or None
            out.append(r2)
        topics_live[s] = out
    # tier hours from plan_order (hours per topic)
    hours_by = {(d["subject"], d["topic"]): d.get("hours", 3.0) for d in FC.get("plan_order", [])}
    tier_hours = {}
    for K in (5, 8, 10, 12, 15):
        h = 0.0
        for s in tstats:
            for r in tstats[s][:K]:
                h += hours_by.get((s, r["topic"]), 2.0 + 0.055 * r["n_q"])
        tier_hours[K] = round(h)
    # live P(300+): normal approximation over 4x100-point subjects
    pred, detail = predicted_score()
    mean = pred  # each subject contributes its predicted % of 100
    var = 0.0
    for d in detail:
        p = max(min(d["predicted_subject_score"] / 100, 0.99), 0.01)
        slots = 60 if d["subject"] == "english" else 40
        pts = (100 / 60) if d["subject"] == "english" else 2.5
        var += slots * p * (1 - p) * pts * pts
    sd = math.sqrt(max(var, 1.0))
    z = (300 - mean) / sd
    p300_live = round(0.5 * (1 - math.erf(z / math.sqrt(2))), 3)
    return {
        "evidence": FC.get("evidence", {}),
        "tiers": FC.get("tiers", {}),
        "tier_hours": tier_hours,
        "topics": topics_live,
        "plan_order": FC.get("plan_order", [])[:40],
        "live": {"expected_score": mean, "p300": p300_live, "detail": detail},
        "countdown": {"days_to_exam": (EXAM_DATE - TODAY).days,
                      "days_to_mock": (MOCK_DATE - TODAY).days,
                      "mock_optin_close": "2026-12-20"},
    }


@app.get("/api/mission")
def mission():
    """The daily session: 4 time-boxed blocks in the only sensible order."""
    due_n = len(due_qids())
    with db() as c:
        seen = {r["qid"] for r in c.execute("SELECT qid FROM attempts")}
        wrong_n = c.execute(
            "SELECT COUNT(DISTINCT qid) n FROM attempts WHERE correct=0").fetchone()["n"]
    keyed_unseen = [e for e in BANK if e.get("answer") and e["qid"] not in seen
                    and len(e.get("options") or []) == 4 and not e.get("context_missing")]
    # core block: highest-yield plan topic with enough unseen keyed questions
    counts = {}
    for e in keyed_unseen:
        counts[(e["subject"], e["topic"])] = counts.get((e["subject"], e["topic"]), 0) + 1
    core = None
    for d in FC.get("plan_order", []):
        if d["topic"] in ("General / mixed", "Uncategorised"):
            continue
        n = counts.get((d["subject"], d["topic"]), 0)
        if n >= 8:
            core = {"subject": d["subject"], "topic": d["topic"],
                    "pts_per_hour": d["pts_per_hour"], "available": n}
            break
    novel_n = counts.get(("english", "Wounds to Wings (2027 Novel)"), 0)
    blocks = [
        {"id": "warmup", "title": "Warm-up · spaced repetition",
         "mode": "##due", "n": min(due_n, 5) or 5, "minutes": 8,
         "why": "SRS-due cards — retention is cheapest when reviewed on schedule."},
        {"id": "core", "title": f"Core · {core['topic'] if core else 'highest-yield topic'}",
         "mode": (core or {}).get("topic", "##highprob"), "n": 12, "minutes": 35,
         "why": (f"Top of the forecast order ({core['pts_per_hour']} exam-pts/hour)."
                 if core else "Highest-yield questions first.")},
        {"id": "novel", "title": "Wounds to Wings · novel facts",
         "mode": "Wounds to Wings (2027 Novel)", "n": min(max(novel_n, 0), 8), "minutes": 15,
         "why": "10 questions are guaranteed on the 2027 paper — the cheapest marks available."},
        {"id": "cooldown", "title": "Cool-down · mistake re-drill",
         "mode": "##review", "n": min(wrong_n, 5) or 5, "minutes": 12,
         "why": "Error log first, always — unreviewed mistakes repeat on exam day."},
    ]
    return {"date": str(TODAY), "blocks": [b for b in blocks if b["n"] > 0],
            "total_minutes": sum(b["minutes"] for b in blocks)}


@app.post("/api/mock_result")
def mock_result(body: dict):
    try:
        score = float(body.get("score", 0) or 0)
        correct = int(body.get("correct", 0) or 0)
        total = int(body.get("total", 0) or 0)
        minutes = float(body.get("minutes_used", 0) or 0)
    except (TypeError, ValueError):
        return JSONResponse({"detail": "score/correct/total/minutes_used must be numeric"}, status_code=400)
    with db() as c:
        c.execute(
            "INSERT INTO mock_results(score, correct, total, minutes_used, detail) VALUES(?,?,?,?,?)",
            (score, correct, total, minutes, json.dumps(body.get("detail", ""))))
    return {"ok": True}


@app.get("/api/mock_results")
def mock_results():
    with db() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT * FROM mock_results ORDER BY ts DESC LIMIT 12")]
    return {"results": rows}


@app.get("/api/report/weekly")
def report_weekly():
    with db() as c:
        def span(a, b):
            r = c.execute("SELECT COUNT(*) n, COALESCE(SUM(correct),0) c FROM attempts "
                          "WHERE ts >= datetime('now', ?) AND ts < datetime('now', ?)",
                          (f"-{a} days", f"-{b} days")).fetchone()
            return {"n": r["n"], "acc": round(r["c"] / r["n"], 3) if r["n"] else None}
        wk, pv = span(7, 0), span(14, 7)
        def mins(a, b):
            r = c.execute("SELECT COALESCE(SUM(minutes),0) m FROM study_log "
                          "WHERE ts >= datetime('now', ?) AND ts < datetime('now', ?)",
                          (f"-{a} days", f"-{b} days")).fetchone()
            return round(r["m"] or 0, 1)
        m_wk, m_pv = mins(7, 0), mins(14, 7)
        mock_best = c.execute("SELECT MAX(score) s FROM mock_results WHERE ts >= datetime('now','-14 days')").fetchone()["s"]
        mock_n = c.execute("SELECT COUNT(*) n FROM mock_results WHERE ts >= datetime('now','-7 days')").fetchone()["n"]
        leaks = [dict(r) for r in c.execute(
            "SELECT subject, topic, COUNT(*) n, AVG(correct) acc FROM attempts GROUP BY subject, topic")]
        atts = [dict(r) for r in c.execute("SELECT qid, correct, time_ms FROM attempts")]
    weak = sorted([r for r in leaks if r["n"] >= 2 and (r["acc"] or 1) < 0.8], key=lambda r: r["acc"] or 0)
    trap_n = trap_c = 0
    for a in atts:
        e = BY_QID.get(a["qid"] or "")
        if e and TRAP_RE.search(e.get("question") or ""):
            trap_n += 1
            trap_c += a["correct"] or 0
    ms = [a["time_ms"] for a in atts if a["time_ms"]]
    avg_s = round(sum(ms) / len(ms) / 1000, 1) if ms else None
    recs = []
    if weak:
        recs.append(f"First target: {weak[0]['topic']} ({weak[0]['subject']}) at {round(100 * (weak[0]['acc'] or 0))}% accuracy. Ten focused questions beat fifty random ones.")
    if trap_n >= 5 and trap_c / trap_n < 0.8:
        recs.append(f"Trick questions are still catching you — {round(100 * (1 - trap_c / trap_n))}% fall rate. Sit the Exam Traps drill twice this week.")
    cc = _cause_counts()
    ctot = sum(cc.values())
    if ctot >= 5:
        top_cause = max(cc, key=cc.get)
        cause_msg = {
            "unknown": f"{round(100 * cc[top_cause] / ctot)}% of your misses were knowledge gaps — attack the leak report topics first.",
            "misread": f"{round(100 * cc[top_cause] / ctot)}% of your misses were misreadings — slow down on stems carrying NOT/EXCEPT and underline the key word.",
            "trap": f"{round(100 * cc[top_cause] / ctot)}% of your misses were traps — sit the Exam Traps drill until they stop working.",
            "time": f"{round(100 * cc[top_cause] / ctot)}% of your misses ran out of time — the Exam-Pace drill is your fix.",
        }.get(top_cause)
        if cause_msg:
            recs.append(cause_msg)
    if avg_s and avg_s > 40:
        recs.append(f"Your pace is {avg_s}s per question — above the 40-second exam rhythm. Run the Exam-Pace drill daily until it drops under 40s.")
    elif avg_s and avg_s <= 40:
        recs.append(f"Your pace ({avg_s}s per question) sits inside the exam rhythm — protect it by practising under the 40s timer.")
    if m_wk < 60:
        recs.append(f"Only {m_wk} minutes logged this week. 300+ scorers put in 20 minutes a day — the morning recall counts.")
    elif m_wk > m_pv:
        recs.append(f"Study time rose from {m_pv} to {m_wk} minutes — keep the curve climbing.")
    if mock_best is None:
        recs.append("No mock on record in two weeks — sit one full 120-minute mock to calibrate your real level.")
    elif mock_best < 300:
        recs.append(f"Best mock in two weeks: {round(mock_best)}/400. Hunt the leak-report topics, then re-sit.")
    else:
        recs.append(f"Best mock: {round(mock_best)}/400 — you are in range. Now make it repeatable.")
    return {"week": wk, "prev": pv, "minutes_week": m_wk, "minutes_prev": m_pv,
            "mock_best": mock_best, "mocks_this_week": mock_n,
            "weak": [{"subject": r["subject"], "topic": r["topic"], "n": r["n"],
                      "acc": round(r["acc"] or 0, 3)} for r in weak[:5]],
            "trap": {"n": trap_n, "acc": round(trap_c / trap_n, 3) if trap_n else None},
            "avg_s": avg_s, "recommendations": recs}


# ---- marks math: expected questions per topic on the 2027 paper (validated structure) ----
ENG_BUDGET = {
    "novel": (10, ("Wounds to Wings (2027 Novel)", "Novel / reading text")),
    "oral": (10, ("Oral forms",)),
    "comp": (5, ("Comprehension", "Comprehension & summary", "Comprehension sets")),
    "cloze": (10, ("Cloze tests",)),
    "lexis": (25, ("Lexis And Structure", "Lexis & structure", "Synonyms", "Antonyms", "Spelling",
                   "Meaning And Interpretation", "Sentence Interpretation", "Sentence interpretation",
                   "Sentence completion", "General / mixed")),
}


def marks_map():
    SUBJ_Q = {"english": 60, "mathematics": 40, "physics": 40, "chemistry": 40}
    PTS = {"english": 100 / 60, "mathematics": 2.5, "physics": 2.5, "chemistry": 2.5}
    out = {}
    share = {}
    for e in BANK:
        if e["subject"] == "english" and not e.get("passage_id"):
            share[e["topic"]] = share.get(e["topic"], 0) + 1
    for fam, (budget, topics) in ENG_BUDGET.items():
        tot = sum(share.get(t, 0) for t in topics) or 1
        for t in topics:
            exp = budget * share.get(t, 0) / tot
            if exp > 0:
                out[("english", t)] = (round(exp, 1), PTS["english"])
    for subj, rows in FC.get("topic_stats", {}).items():
        if subj == "english":
            continue
        for r in rows:
            exp = round(r.get("share", 0) * SUBJ_Q.get(subj, 40), 1)
            if exp >= 0.3:
                out[(subj, r["topic"])] = (exp, PTS.get(subj, 2.5))
    return out


@app.get("/api/contract")
def contract():
    MM = marks_map()
    with db() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT subject, topic, COUNT(*) n, AVG(correct) acc, AVG(time_ms) avg_ms FROM attempts GROUP BY subject, topic")]
        mock2 = c.execute("SELECT COUNT(*) n FROM mock_results WHERE score >= 300").fetchone()["n"]
        best = c.execute("SELECT MAX(score) s FROM mock_results").fetchone()["s"]
    acc_map = {(r["subject"], r["topic"]): (r["acc"] or 0) for r in rows if (r["n"] or 0) >= 2}
    n_map = {(r["subject"], r["topic"]): (r["n"] or 0) for r in rows}
    cands = []
    for (subj, t), (exp_q, pts) in MM.items():
        if exp_q < 1.0:
            continue
        acc = acc_map.get((subj, t))
        marks = exp_q * pts
        gap = (0.9 - (acc if acc is not None else 0.0)) * marks
        cands.append({"subject": subj, "topic": t, "expected_q": exp_q,
                      "marks_on_paper": round(marks, 1),
                      "acc": round(acc, 3) if acc is not None else None,
                      "n": n_map.get((subj, t), 0), "gap_marks": round(gap, 1)})
    cands.sort(key=lambda r: -r["gap_marks"])
    top = cands[:12]
    for r in top:
        a = r["acc"] or 0
        r["status"] = "secure" if a >= 0.9 and r["n"] >= 10 else "growing" if a >= 0.7 else "leaking"
    secured = sum(1 for r in top if r["status"] == "secure")
    ms = [r["avg_ms"] for r in rows if r["avg_ms"]]
    avg_s = round(sum(ms) / len(ms) / 1000, 1) if ms else None
    gates = {
        "topics_90": f"{secured}/12",
        "topics_ok": secured >= 12,
        "pace": f"{avg_s}s avg" if avg_s else "untested",
        "pace_ok": bool(avg_s and avg_s <= 40),
        "mocks_300": mock2,
        "mocks_ok": mock2 >= 2,
    }
    passed = sum(1 for k in ("topics_ok", "pace_ok", "mocks_ok") if gates[k])
    verdict = ("CERTIFIED — 300+ is now a floor, not a hope" if passed == 3 else
               f"{passed} of 3 gates passed — keep building" if passed else
               "The contract is open — start with the top leak")
    return {"topics": top, "secured": secured, "gates": gates, "verdict": verdict,
            "best_mock": best, "marks_total": round(sum(r["marks_on_paper"] for r in top), 1)}


@app.post("/api/cause")
def cause(body: dict):
    qid = (body.get("qid") or "")[:12]
    cz = (body.get("cause") or "").strip().lower()
    if cz not in ("unknown", "misread", "trap", "time"):
        return JSONResponse({"detail": "cause must be unknown|misread|trap|time"}, 400)
    with db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS mistake_causes(id INTEGER PRIMARY KEY AUTOINCREMENT, qid TEXT, cause TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP)")
        c.execute("INSERT INTO mistake_causes(qid, cause) VALUES(?,?)", (qid, cz))
    return {"qid": qid, "cause": cz, "logged": True}


@app.get("/api/passages")
def passages_list():
    return {"sets": [{"id": p["id"], "kind": p["kind"], "title": p["title"],
                      "n": len(p["questions"])} for p in PASSAGES]}


@app.get("/api/passage")
def passage_get(id: str = ""):
    p = PASSAGE_BY_ID.get(id)
    if not p:
        return JSONResponse({"detail": "no such passage"}, 404)
    return p


@app.get("/api/notes")
def notes():
    out = {}
    if TEACH_DIR.exists():
        for f in sorted(TEACH_DIR.glob("*.md")):
            out[f.stem] = f.read_text()[:20000]
    # The mastery sheets live in the Notes session too (subject|Topic keys).
    seen = set()
    for key, fn in sorted(SHEETS_INDEX.items()):
        subj, topic = key.split("|", 1)
        canon = (subj, topic.lower().replace("&", "and").replace("  ", " ").strip())
        if canon in seen:
            continue
        seen.add(canon)
        fp = SHEETS_DIR / fn
        if fp.exists():
            out[key] = fp.read_text()[:20000]
    return {"notes": out}


@app.get("/api/mistakes")
def mistakes():
    with db() as c:
        wrong = [dict(r) for r in c.execute(
            "SELECT qid, COUNT(*) n FROM attempts WHERE correct=0 GROUP BY qid ORDER BY MAX(ts) DESC LIMIT 80")]
        disputes = [dict(r) for r in c.execute(
            "SELECT qid, kind, note FROM flags WHERE kind='dispute'")]
    items = []
    for w in wrong:
        e = BY_QID.get(w["qid"])
        if e and e.get("answer"):
            items.append({**q_public(e, with_answer=True), "times_wrong": w["n"]})
    return {"mistakes": items, "n_wrong_qids": len(items), "disputes": disputes}


@app.get("/api/quiz")
def quiz(topic: str = "ALL", n: int = 10, subject: str = ""):
    deck = build_deck(topic, min(max(n, 1), 200), subject or None)
    if not deck and topic not in ("##review", "##due", "##traps", "##guaranteed", "##morning", "##prediction"):
        deck = build_deck("##random", min(max(n, 1), 200), subject or None)
    if topic == "##prediction":
        qs = [{**q_public(e), "answer": e["answer"], "explanation": e.get("explanation")} for e in deck]
    else:
        qs = [q_public(e) for e in deck]
    return {"questions": qs, "topic": topic, "n": len(deck)}


@app.get("/api/mock")
def mock():
    random.seed()
    out = []
    core_topics = {t["topic"] for t in (ROI.get("topic_cate") or [])[:8]}
    for subject, k in MOCK_SECTIONS.items():
        cands = [e for e in BANK if e.get("answer") and not e.get("context_missing")
                 and e["subject"] == subject and len(e["options"]) == 4]
        core = [e for e in cands if e["topic"] in core_topics]
        rest = [e for e in cands if e["topic"] not in core_topics]
        random.shuffle(core); random.shuffle(rest)
        for e in (core + rest)[:k]:
            out.append({**q_public(e), "answer": e["answer"], "explanation": e.get("explanation")})
    order = {s: i for i, s in enumerate(MOCK_SECTIONS)}
    out.sort(key=lambda q: order[q["subject"]])
    return {"questions": out, "minutes": 120,
            "sections": [{"subject": s, "n": k} for s, k in MOCK_SECTIONS.items()]}


@app.get("/api/question/{qid}")
def question(qid: str):
    e = BY_QID.get(qid)
    return q_public(e, with_answer=True) if e else JSONResponse({"error": "not found"}, 404)


@app.post("/api/attempt")
def attempt(body: dict):
    qid = body.get("qid", "")
    chosen = (body.get("chosen") or "").strip().lower()[:1]
    time_ms = body.get("time_ms")
    e = BY_QID.get(qid)
    if not e:
        return JSONResponse({"error": "unknown qid"}, 404)
    correct = int(chosen == e["answer"]) if e.get("answer") else 0
    # Persist the attempt and SRS update in one learner-scoped transaction/connection.
    # This avoids a second serverless-to-Postgres connection round-trip per answer.
    with db() as c:
        c.execute("INSERT INTO attempts(qid,subject,topic,correct,chosen,time_ms) VALUES(?,?,?,?,?,?)",
                  (qid, e["subject"], e["topic"], correct, chosen, time_ms))
        if e.get("answer"):
            _srs_update_in_connection(c, qid, bool(correct))
    return {"correct": bool(correct), "answer": e.get("answer"),
            "explanation": e.get("explanation"), "topic": e["topic"]}


def _cause_counts():
    with db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS mistake_causes(id INTEGER PRIMARY KEY AUTOINCREMENT, qid TEXT, cause TEXT, ts TEXT DEFAULT CURRENT_TIMESTAMP)")
        return {r["cause"]: r["n"] for r in c.execute("SELECT cause, COUNT(*) n FROM mistake_causes GROUP BY cause")}


@app.get("/api/hunter")
def hunter():
    with db() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT subject, topic, COUNT(*) n, SUM(correct) c, AVG(time_ms) avg_ms FROM attempts GROUP BY subject, topic")]
        atts = [dict(r) for r in c.execute("SELECT qid, subject, correct, time_ms FROM attempts")]
    leaks = sorted(
        [{"subject": r["subject"], "topic": r["topic"], "n": r["n"],
          "acc": round((r["c"] or 0) / max(1, r["n"]), 3),
          "avg_s": round((r["avg_ms"] or 0) / 1000, 1)} for r in rows],
        key=lambda r: (r["acc"], -r["n"]))
    MM = marks_map()
    for r in leaks:
        exp_q, pts = MM.get((r["subject"], r["topic"]), (0, 0))
        r["marks_on_paper"] = round(exp_q * pts, 1)
        r["gain_marks"] = round(max(0.0, 0.9 - r["acc"]) * exp_q * pts, 1)
    trap_n = trap_c = 0
    for a in atts:
        e = BY_QID.get(a["qid"] or "")
        if e and TRAP_RE.search(e.get("question") or ""):
            trap_n += 1
            trap_c += a["correct"] or 0
    pace = {}
    for a in atts:
        if a["time_ms"]:
            v = pace.setdefault(a["subject"], [0, 0, 0])
            v[0] += 1; v[1] += a["time_ms"]; v[2] += 1 if a["time_ms"] <= 40000 else 0
    return {
        "weak": [r for r in leaks if r["n"] >= 2 and r["acc"] < 0.8][:8],
        "leaks": leaks[:10],
        "trap": {"n": trap_n, "acc": round(trap_c / trap_n, 3) if trap_n else None},
        "pace": [{"subject": s, "avg_s": round(v[1] / v[0] / 1000, 1), "under40": round(v[2] / v[0], 2)}
                 for s, v in sorted(pace.items())],
        "causes": _cause_counts(),
    }


@app.post("/api/flag")
def flag(body: dict, request: Request):
    qid = str(body.get("qid", ""))[:80]
    on = bool(body.get("flag", True))
    kind = str(body.get("kind", "redrill"))[:30]
    note = str(body.get("note") or "")[:500]
    if kind == "dispute" and on:
        if qid not in BY_QID:
            return JSONResponse({"error": "Unknown question."}, status_code=404)
        rid = uuid.uuid4().hex
        with _auth_db() as ac:
            ac.execute("INSERT INTO jd_content_reports(id,qid,kind,note) VALUES(?,?,?,?)", (rid,qid,kind,note))
    with db() as c:
        if on:
            c.execute("INSERT OR REPLACE INTO flags(qid,flag,kind,note) VALUES(?,?,?,?)",
                      (qid, 1, kind, note))
        else:
            c.execute("DELETE FROM flags WHERE qid=?", (qid,))
    return {"qid": qid, "flag": on, "kind": kind}


@app.get("/api/admin/reports")
def admin_reports(request: Request):
    if not _require_admin(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    with _auth_db() as c:
        rows = [dict(r) for r in c.execute("SELECT id,qid,kind,note,status,created_at FROM jd_content_reports ORDER BY created_at DESC LIMIT 500")]
    for r in rows:
        r["question"] = q_public(BY_QID[r["qid"]]) if r["qid"] in BY_QID else None
    return {"reports": rows}


@app.post("/api/admin/reports/{report_id}/resolve")
def admin_resolve_report(report_id: str, request: Request):
    if not _require_admin(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    with _auth_db() as c:
        cur = c.execute("UPDATE jd_content_reports SET status='reviewed' WHERE id=?", (report_id,))
    if not cur.rowcount:
        return JSONResponse({"error": "Report not found."}, status_code=404)
    return {"ok": True}


@app.get("/api/admin/data-requests")
def admin_data_requests(request: Request):
    if not _require_admin(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    with _auth_db() as c:
        rows = [dict(r) for r in c.execute("SELECT r.id,r.status,r.created_at,u.username,u.display_name FROM jd_data_requests r JOIN jd_users u ON u.id=r.user_id ORDER BY r.created_at DESC")]
    return {"requests": rows}


@app.post("/api/admin/data-requests/{request_id}/fulfill")
def admin_fulfill_data_request(request_id: str, request: Request):
    if not _require_admin(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    with _auth_db() as c:
        req = c.execute("SELECT user_id FROM jd_data_requests WHERE id=? AND status='open'", (request_id,)).fetchone()
        if not req:
            return JSONResponse({"error": "Open request not found."}, status_code=404)
        user = c.execute("SELECT schema_name FROM jd_users WHERE id=? AND role='learner'", (req["user_id"],)).fetchone()
        if not user:
            return JSONResponse({"error": "Learner not found."}, status_code=404)
        schema = user["schema_name"]
        if not _valid_schema_name(schema) or schema in ("public", AUTH_SCHEMA, LEGACY_SCHEMA):
            return JSONResponse({"error": "Unsafe learner data scope; removal refused."}, status_code=500)
    try:
        if USE_POSTGRES:
            import psycopg
            from psycopg import sql
            with psycopg.connect(DATABASE_URL, connect_timeout=10, sslmode="require", prepare_threshold=None) as c:
                c.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
        else:
            uid = schema.removeprefix(f"jd_{DB_NAMESPACE}_learner_" if DB_NAMESPACE else "learner_")
            if not re.fullmatch(r"[a-f0-9]{32}", uid):
                raise RuntimeError("Invalid learner data identifier")
            path = ROOT / "data" / "learners" / f"{uid}.sqlite3"
            if path.exists(): path.unlink()
        with _auth_db() as c:
            c.execute("DELETE FROM jd_sessions WHERE user_id=?", (req["user_id"],))
            c.execute("DELETE FROM jd_legacy_imports WHERE user_id=?", (req["user_id"],))
            c.execute("DELETE FROM jd_users WHERE id=? AND role='learner'", (req["user_id"],))
            c.execute("UPDATE jd_data_requests SET status='fulfilled' WHERE id=?", (request_id,))
    except Exception:
        return JSONResponse({"error": "Removal failed; request remains available for retry. Check database health."}, status_code=500)
    return {"ok": True, "removed": True}


@app.get("/api/admin/health")
def admin_health(request: Request):
    if not _require_admin(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    checks = {"auth_store": False, "learner_store": False, "question_bank": bool(BANK)}
    try:
        with _auth_db() as c: c.execute("SELECT 1")
        checks["auth_store"] = True
        with db() as c: c.execute("SELECT 1")
        checks["learner_store"] = True
    except Exception:
        pass
    return {"status": "ok" if all(checks.values()) else "degraded", "checks": checks, "checked_at": datetime.now(timezone.utc).isoformat()}


@app.post("/api/data-removal-request")
def data_removal_request(request: Request):
    user = _current_user(request)
    if not user or user.get("role") != "learner":
        return JSONResponse({"error": "learner_authentication_required"}, status_code=401)
    with _auth_db() as c:
        c.execute("INSERT INTO jd_data_requests(id,user_id) VALUES(?,?)", (uuid.uuid4().hex,user["id"]))
    return {"ok": True, "message": "Request sent to the creator for review. Your account and progress remain until the request is completed."}


@app.get("/api/progress")
def progress():
    with db() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT subject, topic, COUNT(*) n, SUM(correct) c, AVG(time_ms) avg_ms "
            "FROM attempts GROUP BY subject, topic")]
        total = c.execute("SELECT COUNT(*) n, SUM(correct) c FROM attempts").fetchone()
        wrong = [r["qid"] for r in c.execute("SELECT DISTINCT qid FROM attempts WHERE correct=0")]
        flags = [r["qid"] for r in c.execute("SELECT qid FROM flags WHERE kind='redrill'")]
        disputes = [dict(r) for r in c.execute("SELECT qid, note FROM flags WHERE kind='dispute'")]
    pred, detail = predicted_score()
    slow = sorted([r for r in rows if r["n"] >= 3 and r["avg_ms"]],
                  key=lambda r: (-(r["avg_ms"] or 0) * (1 - (r["c"] or 0) / r["n"])))[:6]
    slow_topics = [{"subject": r["subject"], "topic": r["topic"], "n": r["n"],
                    "accuracy": round((r["c"] or 0) / r["n"], 2),
                    "avg_seconds": round((r["avg_ms"] or 0) / 1000, 1)} for r in slow]
    return {"n_attempts": total["n"] or 0, "n_correct": total["c"] or 0,
            "accuracy": round((total["c"] or 0) / max(total["n"] or 1, 1), 3),
            "predicted_score": pred, "max_score": 400, "detail": detail,
            "slow_topics": slow_topics, "due_count": len(due_qids()),
            "wrong_qids": wrong[:50], "flagged": flags, "disputes": disputes,
            "by_topic": rows}


@app.get("/api/progress/export")
def progress_export():
    with db() as c:
        atts = [dict(r) for r in c.execute("SELECT qid,subject,topic,correct,chosen,time_ms,ts FROM attempts")]
        fl = [dict(r) for r in c.execute("SELECT qid,kind,note FROM flags")]
        sr = [dict(r) for r in c.execute("SELECT qid,ease,interval,due,reps FROM srs")]
    return {"format": "jamb-dominance-progress-v1", "exported_on": str(TODAY),
            "attempts": atts, "flags": fl, "srs": sr}


@app.post("/api/progress/import")
def progress_import(body: dict):
    if body.get("format") != "jamb-dominance-progress-v1":
        return JSONResponse({"error": "bad format"}, 400)
    with db() as c:
        for a in body.get("attempts", []):
            if a.get("qid") in BY_QID:
                c.execute("INSERT INTO attempts(qid,subject,topic,correct,chosen,time_ms,ts) VALUES(?,?,?,?,?,?,?)",
                          (a["qid"], a.get("subject", ""), a.get("topic", ""), int(a.get("correct", 0)),
                           a.get("chosen", ""), a.get("time_ms"), a.get("ts")))
        for f in body.get("flags", []):
            if f.get("qid") in BY_QID:
                c.execute("INSERT OR REPLACE INTO flags(qid,flag,kind,note) VALUES(?,?,?,?)",
                          (f["qid"], 1, f.get("kind", "redrill"), f.get("note", "")))
        for s in body.get("srs", []):
            if s.get("qid") in BY_QID:
                c.execute("INSERT OR REPLACE INTO srs(qid,ease,interval,due,reps) VALUES(?,?,?,?,?)",
                          (s["qid"], s.get("ease", 2.0), s.get("interval", 1.0),
                           s.get("due"), s.get("reps", 0)))
    return {"imported_attempts": len(body.get("attempts", [])),
            "imported_flags": len(body.get("flags", [])), "imported_srs": len(body.get("srs", []))}


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    user = _current_user(request)
    if user and user.get("force_password_change"):
        return RedirectResponse("/change-password", status_code=303)
    return HTML_PATH.read_text()


@app.get("/login", response_class=HTMLResponse)
def login_page():
    return HTMLResponse(_login_html())


@app.get("/change-password", response_class=HTMLResponse)
def change_password_page(request: Request):
    user = _current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    return HTMLResponse(_change_password_html())


@app.get("/admin", response_class=HTMLResponse)
def admin_page(request: Request):
    user = _current_user(request)
    if not user:
        return RedirectResponse("/login", status_code=303)
    if user.get("force_password_change"):
        return RedirectResponse("/change-password", status_code=303)
    if user["role"] != "admin":
        return HTMLResponse("<h1>Not authorized</h1><p><a href='/'>Return to learning app</a></p>", status_code=403)
    return HTMLResponse(_admin_html())


def _login_html():
    return '''<!doctype html><html lang="en"><meta name="viewport" content="width=device-width,initial-scale=1"><meta charset="utf-8"><title>Sign in · JAMB Dominance</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f4f5fb;color:#18223b;font:16px system-ui}main{width:min(92vw,420px);padding:28px;background:white;border-radius:22px;box-shadow:0 18px 60px #101a3322}h1{margin:0 0 8px}p{color:#606b7d;line-height:1.5}label{display:block;font-weight:700;margin:16px 0 6px}input{box-sizing:border-box;width:100%;padding:14px;border:1px solid #ccd2df;border-radius:12px;font-size:16px}button{margin-top:20px;width:100%;padding:14px;border:0;border-radius:12px;background:#6554e8;color:white;font-weight:800;font-size:16px}#msg{color:#b42318;min-height:1.4em}.hint{font-size:13px}</style>
<main><h1>JAMB Dominance</h1><p>Sign in to open your personal study progress.</p><form id="f"><label for="u">Username</label><input id="u" autocomplete="username" required maxlength="40"><label for="p">Password</label><input id="p" type="password" autocomplete="current-password" required><button>Sign in</button></form><p id="msg" role="status"></p><p class="hint">Your study data is private to your account. Ask the app creator for an invite if you do not have a login.</p></main>
<script>document.getElementById('f').onsubmit=async e=>{e.preventDefault();const m=document.getElementById('msg');m.textContent='Signing in…';try{const r=await fetch('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:document.getElementById('u').value,password:document.getElementById('p').value})});const d=await r.json();if(!r.ok)throw Error(d.error||'Sign-in failed');location.href=d.user.force_password_change?'/change-password':(d.user.role==='admin'?'/admin':'/');}catch(x){m.textContent=x.message;}};</script></html>'''


def _change_password_html():
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Change password · JAMB Dominance</title>
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f4f5fb;color:#18223b;font:16px system-ui}main{width:min(92vw,440px);padding:28px;background:#fff;border-radius:20px;box-shadow:0 16px 50px #101a3322}input,button{box-sizing:border-box;width:100%;padding:14px;margin:8px 0;border-radius:11px;font-size:16px}input{border:1px solid #ccd2df}button{border:0;background:#6554e8;color:white;font-weight:800}#msg{min-height:1.4em;color:#a22}</style><main><h1>Set a new password</h1><p>Your temporary password must be replaced before using the study app.</p><form id="f"><input id="p1" type="password" minlength="12" autocomplete="new-password" placeholder="New password (12+ characters)" required><input id="p2" type="password" minlength="12" autocomplete="new-password" placeholder="Repeat new password" required><button>Save password</button></form><p id="msg"></p></main><script>document.getElementById('f').onsubmit=async e=>{e.preventDefault();const a=p1.value,b=p2.value,m=document.getElementById('msg');if(a!==b){m.textContent='Passwords do not match.';return}try{const r=await fetch('/api/auth/password',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({new_password:a})});const d=await r.json();if(!r.ok)throw Error(d.error||'Could not update password');location.href='/'}catch(x){m.textContent=x.message}};</script></html>'''


def _admin_html():
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Creator dashboard · JAMB Dominance</title>
<style>body{margin:0;background:#f4f5fb;color:#18223b;font:15px system-ui}main{max-width:980px;margin:auto;padding:24px}header{display:flex;justify-content:space-between;align-items:center;gap:12px}h1{margin:0}section{background:white;border:1px solid #e0e4ee;border-radius:18px;padding:20px;margin:16px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}.metric{background:#f5f4ff;padding:16px;border-radius:12px}.metric b{display:block;font-size:25px}input{padding:12px;border:1px solid #ccd2df;border-radius:10px;font-size:16px;margin:5px 5px 5px 0}button,.btn{padding:11px 15px;border:0;border-radius:10px;background:#6554e8;color:white;font-weight:700;cursor:pointer}button.secondary{background:#e9e8ff;color:#4537bb}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:10px;border-bottom:1px solid #e8eaf0}small{color:#5d687a}.warn{background:#fff8e6;padding:14px;border-radius:12px;line-height:1.5}#msg{color:#126b4e;min-height:1.5em}@media(max-width:600px){main{padding:14px}table{font-size:13px}}</style>
<main><header><div><h1>Creator dashboard</h1><small>Invite learners · aggregate study health · no access to question-by-question histories</small></div><div><a class="btn" href="/change-password">Change password</a> <button class="secondary" onclick="logout()">Sign out</button></div></header>
<section class="warn"><b>Legacy shared records are preserved.</b> Existing shared progress has not been assigned to any learner. New learner accounts start isolated; do not delete legacy records until you decide whether to keep or import them.</section>
<section><h2>Overview</h2><div id="summary" class="grid">Loading…</div></section>
<section><h2>Create a learner account</h2><p><small>Use a temporary password of at least 16 characters and send it privately. The learner will be asked to change it after first sign-in.</small></p><form id="create"><input id="un" placeholder="Username" minlength="3" required><input id="dn" placeholder="Display name"><input id="pw" placeholder="Temporary password (16+ chars)" minlength="16" required><button>Create learner</button></form><p id="msg"></p></section>
<section><h2>Learners</h2><div id="learners">Loading…</div></section>
<section><h2>Question reports · content review</h2><p><small>Reports omit learner identity and progress history.</small></p><div id="reports">Loading…</div></section>
<section><h2>App health</h2><div id="health">Checking…</div></section>
<section><h2>Data-removal requests</h2><p><small>Review and contact the learner before removing their account and progress.</small></p><div id="removalRequests">Loading…</div></section></main>
<script>async function req(path,opts={}){const r=await fetch(path,{...opts,headers:{'Content-Type':'application/json',...(opts.headers||{})}});if(r.status===401){location.href='/login';throw Error('Session expired')}const d=await r.json();if(!r.ok)throw Error(d.error||'Request failed');return d}async function render(){const d=await req('/api/admin/summary');document.getElementById('summary').innerHTML=`<div class="metric"><b>${d.learners}</b>Learners</div><div class="metric"><b>${d.attempts}</b>Saved attempts</div><div class="metric"><b>${d.sessions}</b>Active sessions</div><div class="metric"><b>${d.legacy_attempts}</b>Legacy shared attempts (unassigned)</div>`;const l=await req('/api/admin/learners');document.getElementById('learners').innerHTML=l.learners.length?`<table><thead><tr><th>Name</th><th>Username</th><th>Attempts</th><th>Accuracy</th><th>Status</th><th></th></tr></thead><tbody>${l.learners.map(x=>`<tr><td>${esc(x.display_name)}</td><td>${esc(x.username)}</td><td>${x.attempts}</td><td>${x.accuracy==null?'—':Math.round(x.accuracy*100)+'%'}</td><td>${x.active?'Active':'Disabled'}</td><td>${(d.legacy_attempts>0&&!x.legacy_imported)?`<button class="secondary" onclick="claimLegacy('${x.id}')">Import shared data</button> `:''}<button class="secondary" onclick="resetPassword('${x.id}')">Reset password</button> ${x.active?`<button class="secondary" onclick="disableUser('${x.id}')">Disable</button>`:''}</td></tr>`).join('')}</tbody></table>`:'No learner accounts yet.'}function esc(s){return String(s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}document.getElementById('create').onsubmit=async e=>{e.preventDefault();const m=document.getElementById('msg');try{await req('/api/admin/learners',{method:'POST',body:JSON.stringify({username:document.getElementById('un').value,display_name:document.getElementById('dn').value,temporary_password:document.getElementById('pw').value})});m.textContent='Created. Securely share the temporary password; it will not be shown again.';e.target.reset();render()}catch(x){m.textContent=x.message}};async function claimLegacy(id){if(!confirm('This copies ALL legacy shared progress into this learner account. It will not delete the source. Only continue if you confirm those old answers belong to this learner; shared data may contain other people’s work.'))return;try{const d=await req('/api/admin/learners/'+id+'/import-legacy',{method:'POST',body:JSON.stringify({confirm_owner:true})});alert('Copied records: '+JSON.stringify(d.copied));render()}catch(e){alert(e.message)}}async function resetPassword(id){const p=prompt('Enter a new temporary password of at least 16 characters. Share it privately.');if(!p)return;try{await req('/api/admin/learners/'+id+'/reset-password',{method:'POST',body:JSON.stringify({temporary_password:p})});alert('Password reset. The learner must change it after sign-in.')}catch(e){alert(e.message)}}async function disableUser(id){if(!confirm('Disable this learner’s sign-in? Existing data will be retained.'))return;await req('/api/admin/learners/'+id+'/disable',{method:'POST'});render()}async function logout(){await fetch('/api/auth/logout',{method:'POST'});location.href='/login'}async function renderExtra(){try{const x=await req('/api/admin/reports');document.getElementById('reports').innerHTML=x.reports.length?x.reports.map(r=>`<article style="padding:12px;border-bottom:1px solid #ddd"><b>${esc(r.qid)} · ${esc(r.kind)} · ${esc(r.status)}</b><p>${esc(r.note)}</p>${r.question?`<p>${esc(r.question.question||'Question available')}</p>`:'<p>Question unavailable</p>'}${r.status==='open'?`<button onclick="resolveReport('${r.id}')">Mark reviewed</button>`:''}</article>`).join(''):'No reports.';const h=await req('/api/admin/health');document.getElementById('health').textContent=JSON.stringify(h);const d=await req('/api/admin/data-requests');document.getElementById('removalRequests').innerHTML=d.requests.length?d.requests.map(r=>`<p>${esc(r.display_name)} (${esc(r.username)}) · ${esc(r.status)} · ${esc(r.created_at)} ${r.status==='open'?`<button onclick=\"fulfillRemoval('${r.id}')\">Permanently remove account and progress</button>`:''}</p>`).join(''):'No requests.'}catch(e){document.getElementById('reports').textContent=e.message}}async function fulfillRemoval(id){if(!confirm('Permanently delete this learner account and all progress in its isolated store? This cannot be undone.'))return;await req('/api/admin/data-requests/'+id+'/fulfill',{method:'POST'});renderExtra();render()}async function resolveReport(id){await req('/api/admin/reports/'+id+'/resolve',{method:'POST'});renderExtra()}render().catch(e=>document.getElementById('learners').textContent=e.message);renderExtra();</script></html>'''
