"""Append-only, SHA-256 hash-chained audit log.

Each record's hash covers the previous record's hash plus the canonical event
content, so altering any past event breaks verification from that point on.
This gives integrity and traceability, not absolute security.
"""
import hashlib
import json
import threading

from . import db
from .config import AGENT_VERSION, STORE

GENESIS = "0" * 64
ANCHOR = STORE / "audit_anchor.json"
_lock = threading.Lock()


def sha256(data) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _body(ts, case_id, actor, action, details):
    return {"ts": ts, "case_id": case_id, "actor": actor, "action": action,
            "details": details, "agent_version": AGENT_VERSION}


def _write_anchor(c):
    """Local anchor: head hash and record count, in a file next to (not inside) the database. Deleting the last
    records or emptying the table no longer goes unnoticed. It is local, not an external anchor: someone who can
    rewrite both the database and this file can still hide changes."""
    r = c.execute("SELECT hash, (SELECT COUNT(*) FROM audit) n FROM audit ORDER BY id DESC LIMIT 1").fetchone()
    ANCHOR.write_text(json.dumps({"head": r["hash"] if r else GENESIS, "n": r["n"] if r else 0, "ts": db.now()}),
                      encoding="utf-8")


def log(case_id, actor, action, details=None):
    details = details or {}
    with _lock, db.conn() as c:
        prev = c.execute("SELECT hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
        prev_hash = prev["hash"] if prev else GENESIS
        ts = db.now()
        h = sha256(prev_hash + canonical(_body(ts, case_id, actor, action, details)))
        c.execute(
            "INSERT INTO audit (ts, case_id, actor, action, details, prev_hash, hash) VALUES (?,?,?,?,?,?,?)",
            (ts, case_id, actor, action, canonical(details), prev_hash, h))
        _write_anchor(c)
    return h


def anchor():
    try:
        return json.loads(ANCHOR.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def verify():
    """Return (ok, first_bad_id, n_records). first_bad_id is "anchor" when the chain itself is intact but no longer
    matches the local anchor (latest records deleted, table emptied)."""
    prev = GENESIS
    with db.conn() as c:
        rows = c.execute("SELECT * FROM audit ORDER BY id").fetchall()
    for r in rows:
        try:
            details = json.loads(r["details"])
        except json.JSONDecodeError:
            return False, r["id"], len(rows)
        expected = sha256(prev + canonical(_body(r["ts"], r["case_id"], r["actor"], r["action"], details)))
        if r["prev_hash"] != prev or r["hash"] != expected:
            return False, r["id"], len(rows)
        prev = r["hash"]
    a = anchor()
    if a and (a.get("n") != len(rows) or a.get("head") != prev):
        return False, "anchor", len(rows)
    return True, None, len(rows)


def reset_chain(actor, reason):
    """Demo rehearsal reset: the old chain is deleted, so the new one starts by saying so (never a silent 'valid')."""
    a = anchor() or {}
    with _lock, db.conn() as c:
        c.execute("DELETE FROM audit")
        _write_anchor(c)
    log(None, actor, "audit_log_reset", {"reason": reason, "previous_records": a.get("n"), "previous_head": a.get("head")})


def events(case_id=None):
    with db.conn() as c:
        if case_id:
            rows = c.execute("SELECT * FROM audit WHERE case_id=? ORDER BY id", (case_id,)).fetchall()
        else:
            rows = c.execute("SELECT * FROM audit ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def tamper_for_demo(event_id: int):
    """Demo only: silently alter a past record to show the chain detects it."""
    with db.conn() as c:
        r = c.execute("SELECT details FROM audit WHERE id=?", (event_id,)).fetchone()
        if not r:
            return False
        d = json.loads(r["details"])
        d["tampered"] = "approved by agent"
        c.execute("UPDATE audit SET details=? WHERE id=?", (canonical(d), event_id))
    return True
