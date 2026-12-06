"""The firm's client master data and the direct conversation between an accountant and a client.

Demo clients come from data/registry.json; clients created by an accountant live in the `clients` table.
The chat is outside any request: a client can ask anything, and every message from the firm is sent by a
named accountant and written to the audit chain (only a fingerprint of the text goes into the audit)."""
import json
import re

from . import audit, db, identity, security
from .config import DATA

MF_RE = re.compile(r"^\d{7}\s*/\s*[A-Z]\s*/\s*[A-Z]\s*/\s*[A-Z]\s*/\s*\d{3}$")
LANGS = ("fr", "ar", "mixed")


class ClientError(Exception):
    pass


def _registry():
    p = DATA / "registry.json"
    return json.loads(p.read_text(encoding="utf-8")).get("clients", []) if p.exists() else []


def created():
    with db.conn() as c:
        return [dict(r) | {"created": True} for r in c.execute("SELECT * FROM clients ORDER BY created_at")]


def all_clients():
    return _registry() + created()


def get(client_id):
    return next((c for c in all_clients() if c["id"] == client_id), None)


def _named(actor):
    try:
        return identity.check_reviewer(actor)
    except identity.IdentityError as e:
        raise ClientError(str(e))


HELD = ("Message retenu par le contrôle de sécurité : il contient une instruction qui vise l’IA. "
        "Votre comptable peut le lire dans la quarantaine.")


def screen(text, source, client_id, case_id=None):
    """Same deterministic injection scanner as the documents (no model call). On a hit the text is held in the
    quarantine table and the conversation shows a notice instead. Returns the text to store."""
    findings = security.scan(text)
    if not findings:
        return text
    with db.conn() as c:
        c.execute("INSERT INTO quarantine (source, client_id, case_id, body, rules, created_at) VALUES (?,?,?,?,?,?)",
                  (source, client_id, case_id, text, ",".join(sorted({f["rule"] for f in findings})), db.now()))
    audit.log(case_id, "agent", "security_event", {"source": source, "client_id": client_id, "action": "quarantined",
                                                   "rules": sorted({f["rule"] for f in findings}),
                                                   "body_sha256": audit.sha256(text)})
    return HELD


def create(actor, data):
    _named(actor)
    name = (data.get("name") or "").strip()
    if len(name) < 3:
        raise ClientError("Raison sociale obligatoire.")
    mf = (data.get("mf") or "").strip().upper()
    if mf and not MF_RE.match(mf):
        raise ClientError("Matricule fiscal au format 1234567/A/B/C/000.")
    existing = all_clients()
    if any(c["name"].strip().lower() == name.lower() for c in existing):
        raise ClientError("Ce client existe déjà.")
    if mf and any((c.get("mf") or "").replace(" ", "") == mf.replace(" ", "") for c in existing):
        raise ClientError("Ce matricule fiscal est déjà utilisé.")
    n = max([int(c["id"][2:]) for c in existing if re.fullmatch(r"CL\d+", c["id"])] + [0]) + 1
    row = {"id": f"CL{n:02d}", "name": name, "mf": mf or None,
           "contact": (data.get("contact") or "").strip() or None, "email": (data.get("email") or "").strip() or None,
           "phone": (data.get("phone") or "").strip() or None,
           "lang": data.get("lang") if data.get("lang") in LANGS else "fr",
           "sector": (data.get("sector") or "").strip() or None, "created_at": db.now(), "created_by": actor}
    with db.conn() as c:
        c.execute(f"INSERT INTO clients ({','.join(row)}) VALUES ({','.join('?' * len(row))})", tuple(row.values()))
    audit.log(None, actor, "client_created", {"client_id": row["id"], "name_sha256": audit.sha256(name)})
    return row


# --------------------------------------------------------------------------- chat
def _msg(r):
    return {"id": r["id"], "from": r["sender"], "author": r["author"], "body": r["body"], "at": r["created_at"],
            "read": bool(r["read_at"])}


def messages(client_id, reader):
    """Messages of one conversation. Opening it marks the other side's messages as read."""
    other = "client" if reader == "accountant" else "accountant"
    with db.conn() as c:
        c.execute("UPDATE chat SET read_at=? WHERE client_id=? AND sender=? AND read_at IS NULL", (db.now(), client_id, other))
        return [_msg(r) for r in c.execute("SELECT * FROM chat WHERE client_id=? ORDER BY id", (client_id,))]


def unread_for_client(client_id):
    with db.conn() as c:
        return c.execute("SELECT COUNT(*) n FROM chat WHERE client_id=? AND sender='accountant' AND read_at IS NULL",
                         (client_id,)).fetchone()["n"]


def send(client_id, sender, author, body):
    body = (body or "").strip()[:4000]
    if not body:
        raise ClientError("Message vide.")
    if not get(client_id):
        raise ClientError("Client inconnu.")
    if sender == "accountant":
        _named(author)
    else:
        body = screen(body, "chat", client_id)
    with db.conn() as c:
        c.execute("INSERT INTO chat (client_id, sender, author, body, created_at) VALUES (?,?,?,?,?)",
                  (client_id, sender, author, body, db.now()))
    audit.log(None, author if sender == "accountant" else "client",
              "chat_message_sent" if sender == "accountant" else "chat_message_received",
              {"client_id": client_id, "body_sha256": audit.sha256(body)})


def conversations():
    """One row per client for the accountant's inbox: last message and how many client messages are unread."""
    with db.conn() as c:
        rows = {r["client_id"]: dict(r) for r in c.execute(
            """SELECT client_id, MAX(id) last_id, SUM(CASE WHEN sender='client' AND read_at IS NULL THEN 1 ELSE 0 END) unread
               FROM chat GROUP BY client_id""")}
        last = {r["id"]: r for r in c.execute("SELECT * FROM chat WHERE id IN (%s)" % ",".join("?" * len(rows)),
                                              [v["last_id"] for v in rows.values()])} if rows else {}
    out = []
    for cl in all_clients():
        r = rows.get(cl["id"])
        m = last.get(r["last_id"]) if r else None
        out.append({"id": cl["id"], "name": cl["name"], "contact": cl.get("contact"), "sector": cl.get("sector"),
                    "lang": cl.get("lang"), "created": bool(cl.get("created")),
                    "last": _msg(m) if m else None, "unread": (r or {}).get("unread") or 0})
    out.sort(key=lambda x: (x["last"] is None, "" if x["last"] is None else x["last"]["at"]), reverse=False)
    with_msgs = sorted([x for x in out if x["last"]], key=lambda x: x["last"]["at"], reverse=True)
    return with_msgs + [x for x in out if not x["last"]]
