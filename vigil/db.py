import json
import sqlite3
from datetime import datetime, timezone

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    created_at TEXT,
    client_id TEXT,
    channel TEXT,
    request_text TEXT,
    request_masked TEXT,
    status TEXT,
    intake_json TEXT,
    draft_json TEXT,
    checks_json TEXT,
    workpaper_json TEXT,
    tier INTEGER,
    tier_reasons TEXT,
    missing_json TEXT,
    doc_request_draft TEXT,
    doc_request_sent_at TEXT,
    reply_final TEXT,
    reviewer TEXT,
    rationale TEXT,
    decided_at TEXT
);
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    case_id TEXT,
    filename TEXT,
    path TEXT,
    sha256 TEXT,
    doc_type TEXT,
    raw_text TEXT,
    masked_text TEXT,
    extraction_json TEXT,
    security_json TEXT,
    quarantined INTEGER DEFAULT 0,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS pseudonyms (
    token TEXT PRIMARY KEY,
    kind TEXT,
    original TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT,
    case_id TEXT,
    actor TEXT,
    action TEXT,
    details TEXT,
    prev_hash TEXT,
    hash TEXT
);
CREATE TABLE IF NOT EXISTS llm_cache (
    key TEXT PRIMARY KEY,
    response TEXT
);
CREATE TABLE IF NOT EXISTS ledger (
    dup_key TEXT PRIMARY KEY,
    case_id TEXT,
    doc_id TEXT
);
CREATE TABLE IF NOT EXISTS outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT,
    kind TEXT,
    recipient TEXT,
    body TEXT,
    sent_at TEXT,
    sent_by TEXT
);
CREATE TABLE IF NOT EXISTS clients (
    id TEXT PRIMARY KEY,
    name TEXT,
    mf TEXT,
    contact TEXT,
    email TEXT,
    phone TEXT,
    lang TEXT,
    sector TEXT,
    created_at TEXT,
    created_by TEXT
);
CREATE TABLE IF NOT EXISTS chat (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id TEXT,
    sender TEXT,
    author TEXT,
    body TEXT,
    created_at TEXT,
    read_at TEXT
);
CREATE TABLE IF NOT EXISTS quarantine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT,
    client_id TEXT,
    case_id TEXT,
    body TEXT,
    rules TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS client_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT,
    client_id TEXT,
    body TEXT,
    created_at TEXT,
    answered_at TEXT
);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


def init():
    with conn() as c:
        c.executescript(SCHEMA)


def jload(s, default=None):
    if not s:
        return default
    return json.loads(s)


def jdump(o) -> str:
    return json.dumps(o, ensure_ascii=False)


def get_case(case_id):
    with conn() as c:
        r = c.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
    return dict(r) if r else None


def update_case(case_id, **fields):
    if not fields:
        return
    cols = ", ".join(f"{k}=?" for k in fields)
    with conn() as c:
        c.execute(f"UPDATE cases SET {cols} WHERE id=?", (*fields.values(), case_id))


def list_cases():
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM cases ORDER BY created_at DESC")]


def get_docs(case_id):
    with conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM documents WHERE case_id=? ORDER BY created_at, filename", (case_id,))]


def update_doc(doc_id, **fields):
    cols = ", ".join(f"{k}=?" for k in fields)
    with conn() as c:
        c.execute(f"UPDATE documents SET {cols} WHERE id=?", (*fields.values(), doc_id))


init()
