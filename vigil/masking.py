"""Pseudonymize identifiers before any model call.

The token <-> original mapping lives only in the firm's local store (pseudonyms
table) and is never sent to the model. Amounts, dates and rates are NOT masked:
the agent needs them, and they do not identify a party on their own.
Note: pseudonymization is not anonymization.
"""
import json
import re
import threading

from . import db
from .config import DATA

TOKEN_RE = re.compile(r"\[(ORG|PERSON|MF|EMAIL|PHONE|RIB|IBAN|ADDR)_(\d+)\]")
_lock = threading.Lock()


def _registry():
    p = DATA / "registry.json"
    if not p.exists():
        return []
    reg = json.loads(p.read_text(encoding="utf-8"))
    out = []
    try:  # clients created by the firm are master data too: their names are masked like the others
        with db.conn() as c:
            extra = [dict(r) for r in c.execute("SELECT name, contact FROM clients")]
    except Exception:
        extra = []
    for party in reg.get("clients", []) + reg.get("suppliers", []) + extra:
        out.append(("ORG", party["name"]))
        if party.get("contact"):
            out.append(("PERSON", party["contact"]))
    return out


def token_for(kind: str, original: str) -> str:
    original = original.strip()
    with _lock, db.conn() as c:
        r = c.execute("SELECT token FROM pseudonyms WHERE original=?", (original,)).fetchone()
        if r:
            return r["token"]
        n = c.execute("SELECT COUNT(*) AS n FROM pseudonyms WHERE kind=?", (kind,)).fetchone()["n"] + 1
        tok = f"[{kind}_{n}]"
        c.execute("INSERT INTO pseudonyms (token, kind, original) VALUES (?,?,?)", (tok, kind, original))
        return tok


# Labeled lines: everything after the label on that line is an identifier.
LABELED = [
    ("MF", r"(?im)^(\s*(?:matricule fiscal(?: client)?|m\.?\s?f\.?|identifiant fiscal)\s*:\s*)([^\n]+?)\s*$"),
    ("ORG", r"(?im)^(\s*(?:fournisseur|client|soci[ée]t[ée]|raison sociale)\s*:\s*)([^\n]+?)\s*$"),
    ("ADDR", r"(?im)^(\s*adresse\s*:\s*)([^\n]+?)\s*$"),
    ("RIB", r"(?im)^(\s*(?:rib|iban)\s*:\s*)([^\n]+?)\s*$"),
    ("PHONE", r"(?im)^(\s*(?:t[ée]l(?:[ée]phone)?\.?|phone|هاتف)\s*:\s*)([^\n]+?)\s*$"),
]
# Free-text patterns (emails, request bodies...)
FREE = [
    ("EMAIL", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    ("IBAN", r"\bTN\d{2}(?:\s?\d){20}\b"),
    ("RIB", r"\b\d{2}\s?\d{3}\s?\d{13}\s?\d{2}\b"),
    ("MF", r"\b\d{7}\s*/\s*[A-Z]\s*/\s*[A-Z]\s*/\s*[A-Z]\s*/\s*\d{3}\b"),
    ("PHONE", r"\+216[\s.]?\d{2}[\s.]?\d{3}[\s.]?\d{3}"),
]


def mask(text: str):
    """Return (masked_text, list of {kind, token}) — originals are not returned."""
    if not text:
        return text, []
    found = []

    def sub_literal(t, kind, value):
        if not value:
            return t
        pat = re.compile(re.escape(value), re.IGNORECASE)
        if pat.search(t):
            tok = token_for(kind, value)
            found.append({"kind": kind, "token": tok})
            t = pat.sub(tok, t)
        return t

    # 1) known parties from the firm's master data (longest first)
    for kind, value in sorted(_registry(), key=lambda kv: -len(kv[1])):
        text = sub_literal(text, kind, value)

    # 2) labeled identifier lines
    for kind, pat in LABELED:
        def repl(m, kind=kind):
            val = m.group(2)
            if TOKEN_RE.fullmatch(val.strip()):
                return m.group(0)
            tok = token_for(kind, val)
            found.append({"kind": kind, "token": tok})
            return m.group(1) + tok
        text = re.sub(pat, repl, text)

    # 3) free-text patterns
    for kind, pat in FREE:
        def repl2(m, kind=kind):
            tok = token_for(kind, m.group(0))
            found.append({"kind": kind, "token": tok})
            return tok
        text = re.sub(pat, repl2, text)

    uniq = {f["token"]: f for f in found}
    return text, list(uniq.values())


def unmask(text):
    if not isinstance(text, str) or "[" not in text:
        return text
    with db.conn() as c:
        def repl(m):
            r = c.execute("SELECT original FROM pseudonyms WHERE token=?", (m.group(0),)).fetchone()
            return r["original"] if r else m.group(0)
        return TOKEN_RE.sub(repl, text)


def unmask_obj(obj):
    if isinstance(obj, str):
        return unmask(obj)
    if isinstance(obj, list):
        return [unmask_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {k: unmask_obj(v) for k, v in obj.items()}
    return obj
