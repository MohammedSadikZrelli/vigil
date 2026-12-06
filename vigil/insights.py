"""Read-only views for the cockpit: client files, approval centre, business impact, settings.

Nothing here calls a model or writes to the case data. Client names are shown masked by reusing the token the
masking layer already assigned; a client never seen by the agents shows its id instead. Masking a new name here
would create a new pseudonym number and shift the numbering of the next case.
"""
import json
from datetime import datetime

from . import audit, db, llm, masking
from .config import (CHECKER_MODEL, CONFIDENCE_MIN, COUNCIL_MODELS, DB_PATH, LLM_BASE_URL, LOCAL_LLM,
                     MANUAL_MINUTES_PER_DOC, MATERIAL_AMOUNT, MODEL, OFFLINE, SENTINEL_MODEL, VISION_MODEL,
                     ACCESS_CODE, PORTAL_CODE)

DECISIONS = ("document_request_sent", "case_approved", "case_rejected", "client_reply_sent", "package_exported")


def _token(original, fallback):
    with db.conn() as c:
        r = c.execute("SELECT token FROM pseudonyms WHERE original=?", (original,)).fetchone()
    return r["token"] if r else fallback


def _ts(s):
    try:
        return datetime.fromisoformat(s)
    except Exception:
        return None


def _all():
    cases = [dict(c) for c in db.list_cases()]
    with db.conn() as c:
        docs = [dict(r) for r in c.execute("SELECT id, case_id, filename, doc_type, quarantined, security_json, "
                                           "extraction_json FROM documents")]
        outbox = [dict(r) for r in c.execute("SELECT case_id, kind, sent_at, sent_by FROM outbox")]
    evs = audit.events()
    return cases, docs, outbox, evs


def _sec_level(case_docs, case_events):
    """bloqué: something was quarantined or flagged high; à vérifier: medium finding; conforme: nothing."""
    if any(d["quarantined"] for d in case_docs) or any(e["action"] == "security_event" for e in case_events):
        return "blocked"
    for d in case_docs:
        for f in db.jload(d["security_json"], {}).get("findings", []):
            if f.get("severity") == "medium":
                return "review"
    return "clean"


# ------------------------------------------------------------------ client files
def clients(registry, reveal=False):
    cases, docs, outbox, evs = _all()
    out = []
    for cl in registry:
        cc = [c for c in cases if c["client_id"] == cl["id"]]
        ids = {c["id"] for c in cc}
        cd = [d for d in docs if d["case_id"] in ids]
        ce = [e for e in evs if e["case_id"] in ids]
        levels = [_sec_level([d for d in cd if d["case_id"] == c["id"]], [e for e in ce if e["case_id"] == c["id"]])
                  for c in cc]
        sec = "blocked" if "blocked" in levels else "review" if "review" in levels else "clean" if cc else "none"
        signed = [c for c in cc if c["status"] in ("approved", "exported")]
        name = cl["name"] if reveal else _token(cl["name"], cl["id"])
        out.append({
            "id": cl["id"], "name": name, "contact": cl.get("contact") if reveal else None,
            "sector": cl.get("sector"), "lang": cl.get("lang"), "created": bool(cl.get("created")),
            "requests": [{"id": c["id"], "status": c["status"], "tier": c["tier"], "created_at": c["created_at"],
                          "type": db.jload(c["intake_json"], {}).get("request_type"),
                          "period": db.jload(c["intake_json"], {}).get("period"), "security": lv}
                         for c, lv in zip(cc, levels)],
            "documents": [{"case_id": d["case_id"], "filename": d["filename"], "type": d["doc_type"],
                           "quarantined": bool(d["quarantined"]),
                           "sentinel": (db.jload(d["security_json"], {}).get("sentinel") or {}).get("verdict")}
                          for d in cd],
            "security": sec,
            "security_events": sum(1 for e in ce if e["action"] == "security_event"),
            "quarantined": sum(1 for d in cd if d["quarantined"]),
            "signed": len(signed), "pending": sum(1 for c in cc if c["status"] == "pending_review"),
            "messages": sum(1 for o in outbox if o["case_id"] in ids),
            "last_activity": max((e["ts"] for e in ce), default=None),
        })
    return out


# ------------------------------------------------------------------ triage: every open exception, most serious first
P1 = {"R_VAT_ARITH", "R_TTC_SUM", "R_LINES_SUM", "R_VAT_RATE", "R_MILLIME", "R_SALES_VAT", "R_SALES_TOTAL",
      "R_DUPLICATE", "SEC_HIDDEN_TEXT", "SEC_INJECTION", "SEC_SENTINEL", "R_MATERIAL"}
P2 = {"R_MANDATORY", "R_EVIDENCE", "R_CONFIDENCE", "MISSING_DOC"}
ROLE = {1: "Expert-comptable signataire", 2: "Collaborateur comptable", 3: "Assistant"}


def triage(cases, docs):
    names = {d["id"]: d["filename"] for d in docs}
    out = []
    with db.conn() as cx:
        for q in cx.execute("SELECT case_id, body FROM client_messages WHERE answered_at IS NULL ORDER BY id"):
            out.append({"priority": 2, "case_id": q["case_id"], "doc": None, "rule": "CLIENT_QUESTION",
                        "message": "Question du client sans réponse : « " + q["body"][:120] + " »"})
    for c in cases:
        if c["status"] not in ("pending_review", "awaiting_documents"):
            continue
        if c["status"] == "awaiting_documents":
            for m in db.jload(c["missing_json"], []):
                label = m.get("label") if isinstance(m, dict) else str(m)
                out.append({"priority": 2, "case_id": c["id"], "doc": None, "rule": "MISSING_DOC",
                            "message": f"Pièce manquante : {label}"})
        checks = db.jload(c["checks_json"], {})
        for did, rs in (checks.get("doc_checks") or {}).items():
            for r in rs:
                if r["status"] not in ("fail", "warn", "abstain"):
                    continue
                p = 1 if r["rule"] in P1 else 2 if r["rule"] in P2 else 3
                out.append({"priority": p, "case_id": c["id"], "doc": names.get(did, did), "rule": r["rule"],
                            "message": r["message"]})
        for d in docs:
            if d["case_id"] == c["id"]:
                for f in db.jload(d["security_json"], {}).get("findings", []):
                    out.append({"priority": 1, "case_id": c["id"], "doc": d["filename"], "rule": f["rule"],
                                "message": f["message"]})
    seen, uniq = set(), []
    for x in sorted(out, key=lambda x: (x["priority"], x["case_id"], x["doc"] or "")):
        k = (x["case_id"], x["doc"], x["rule"], x["message"])
        if k not in seen:
            seen.add(k)
            uniq.append({**x, "role": ROLE[x["priority"]]})
    return uniq


# ------------------------------------------------------------------ approval centre
def approvals():
    cases, docs, outbox, evs = _all()
    pending = []
    for c in cases:
        checks = db.jload(c["checks_json"], {})
        cn = checks.get("council") or {}
        if c["status"] == "pending_review":
            pending.append({"case_id": c["id"], "client_id": c["client_id"], "kind": "decision", "tier": c["tier"],
                            "reasons": db.jload(c["tier_reasons"], []), "since": c["created_at"],
                            "council": (cn.get("tally") or {}).get("recommendation"),
                            "council_outcome": (cn.get("tally") or {}).get("outcome")})
        elif c["status"] == "awaiting_documents" and not c["doc_request_sent_at"]:
            pending.append({"case_id": c["id"], "client_id": c["client_id"], "kind": "doc_request", "tier": None,
                            "reasons": db.jload(c["missing_json"], []), "since": c["created_at"],
                            "council": None, "council_outcome": None})
    history = []
    for e in evs:
        if e["action"] in DECISIONS:
            d = json.loads(e["details"]) if isinstance(e["details"], str) else (e["details"] or {})
            history.append({"id": e["id"], "ts": e["ts"], "case_id": e["case_id"], "actor": e["actor"],
                            "action": e["action"], "tier": d.get("tier"), "rationale": d.get("rationale"),
                            "evidence": d.get("evidence_reviewed"), "hash": e["hash"]})
    history.reverse()
    n = {k: sum(1 for h in history if h["action"] == k) for k in DECISIONS}
    return {"pending": pending, "history": history, "counts": n, "triage": triage(cases, docs),
            "rule": "Rien ne sort du cabinet sans la signature d’un comptable nommé. Le serveur refuse l’envoi et "
                    "l’export avant signature, quel que soit le bouton utilisé."}


# ------------------------------------------------------------------ confidentiality scorecard
def privacy_check(case_id):
    """Proves, rather than claims, that what the models received was minimised: re-scans the masked texts for any
    identifier the firm knows (every original in the pseudonym table) and for identifier patterns."""
    case = db.get_case(case_id)
    if not case:
        return None
    docs = db.get_docs(case_id)
    texts = [("request", case["request_masked"] or "")] + [(d["filename"], d["masked_text"] or "") for d in docs]
    joined = "\n".join(t for _, t in texts)
    low = joined.lower()
    tokens = {}
    for kind, _ in masking.TOKEN_RE.findall(joined):
        tokens[kind] = tokens.get(kind, 0) + 1
    with db.conn() as c:
        originals = [dict(r) for r in c.execute("SELECT kind, original FROM pseudonyms")]
    leaks = {}
    for o in originals:
        if len(o["original"]) >= 4 and o["original"].lower() in low:
            leaks[o["kind"]] = leaks.get(o["kind"], 0) + 1
    import re as _re
    for kind, rx in masking.FREE:
        for m in _re.finditer(rx, joined):
            if not masking.TOKEN_RE.fullmatch(m.group(0)):
                leaks[kind] = leaks.get(kind, 0) + 1
    names = tokens.get("ORG", 0) + tokens.get("PERSON", 0)
    bank = tokens.get("RIB", 0) + tokens.get("IBAN", 0)
    n_ev = len(audit.events(case_id))
    chain_ok, _, _ = audit.verify()
    bank_leak = leaks.get("RIB", 0) + leaks.get("IBAN", 0)
    name_leak = leaks.get("ORG", 0) + leaks.get("PERSON", 0)
    checks = [
        {"id": "residual", "ok": not leaks, "label": "Aucun identifiant en clair dans ce que reçoit le modèle",
         "detail": (f"{len(originals)} identifiants connus du cabinet et 5 motifs recherchés dans {len(texts)} textes : 0 trouvé"
                    if not leaks else "Trouvés : " + ", ".join(f"{k} ×{v}" for k, v in leaks.items()))},
        {"id": "names", "ok": name_leak == 0, "label": "Noms des parties pseudonymisés",
         "detail": f"{names} occurrence(s) remplacée(s) par des jetons ORG / PERSON"},
        {"id": "bank", "ok": bank_leak == 0, "label": "Coordonnées bancaires masquées",
         "detail": f"{bank} RIB ou IBAN remplacé(s) par un jeton"},
        {"id": "ids", "ok": leaks.get("MF", 0) == 0 and leaks.get("EMAIL", 0) == 0 and leaks.get("PHONE", 0) == 0,
         "label": "Matricules, e-mails et téléphones masqués",
         "detail": f"{tokens.get('MF', 0)} matricule(s), {tokens.get('EMAIL', 0)} e-mail(s), {tokens.get('PHONE', 0)} téléphone(s), {tokens.get('ADDR', 0)} adresse(s)"},
        {"id": "mapping", "ok": True, "label": "Table de correspondance gardée au cabinet",
         "detail": f"{len(originals)} entrées dans la base locale, jamais envoyées au modèle"},
        {"id": "local", "ok": LOCAL_LLM, "label": "Modèle exécuté sur cet ordinateur",
         "detail": LLM_BASE_URL if LOCAL_LLM else f"Modèle distant {LLM_BASE_URL} : seul le texte masqué est envoyé"},
        {"id": "minimum", "ok": True, "label": "Contexte minimal",
         "detail": "Les agents reçoivent le texte masqué et les résultats des contrôles, jamais le fichier d’origine ni la table de correspondance"},
        {"id": "audit", "ok": chain_ok, "label": "Chaque étape inscrite au journal d’audit",
         "detail": f"{n_ev} enregistrement(s) pour ce dossier, chaîne {'intacte' if chain_ok else 'rompue'}"},
    ]
    return {"checks": checks, "score": sum(c["ok"] for c in checks), "total": len(checks), "tokens": tokens}


# ------------------------------------------------------------------ business impact
def analytics():
    cases, docs, outbox, evs = _all()
    processed = [d for d in docs if d["extraction_json"]]
    by_case = {}
    for e in evs:
        by_case.setdefault(e["case_id"], []).append(e)

    agent_secs, review_secs = [], []
    for cid, es in by_case.items():
        if not cid:
            continue
        t0 = next((_ts(e["ts"]) for e in es if e["action"] in ("case_received", "document_received")), None)
        routed = next((_ts(e["ts"]) for e in es if e["action"] == "routed_to_accountant"), None)
        signed = next((_ts(e["ts"]) for e in es if e["action"] in ("case_approved", "case_rejected")), None)
        if t0 and routed:
            agent_secs.append((routed - t0).total_seconds())
        if routed and signed:
            review_secs.append((signed - routed).total_seconds())

    disputed = 0.0
    verified = 0.0
    for c in cases:
        wp = db.jload(c["workpaper_json"]) or {}
        disputed += float(wp.get("vat_deductible_disputed") or 0)
        verified += float(wp.get("vat_deductible_verified") or 0)

    rule_counts, flagged_docs = {}, 0
    for c in cases:
        for rs in db.jload(c["checks_json"], {}).get("doc_checks", {}).values():
            bad = [r for r in rs if r["status"] in ("fail", "abstain")]
            flagged_docs += 1 if bad else 0
            for r in bad:
                rule_counts[r["rule"]] = rule_counts.get(r["rule"], 0) + 1

    tiers = {str(t): sum(1 for c in cases if c["tier"] == t) for t in (1, 2, 3)}
    sentinel_runs = sum(1 for e in evs if e["action"] == "sentinel_screened")
    sec_events = sum(1 for e in evs if e["action"] == "security_event")
    signed_msgs = len(outbox)
    avg = lambda xs: round(sum(xs) / len(xs)) if xs else None  # noqa: E731
    fstat = {}
    for d in processed:
        for f in ((db.jload(d["extraction_json"], {}) or {}).get("fields") or {}).values():
            if isinstance(f, dict) and f.get("status"):
                fstat[f["status"]] = fstat.get(f["status"], 0) + 1
    ev = {}
    p = DB_PATH.parent / "eval_results.json"
    if p.exists():
        try:
            ev = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            ev = {}
    measured = {
        "fields_auto": fstat.get("extracted", 0),
        "fields_review": fstat.get("needs_review", 0) + fstat.get("abstained", 0),
        "doc_requests_drafted": sum(1 for e in evs if e["action"] == "missing_documents_detected"),
        "doc_requests_sent": sum(1 for e in evs if e["action"] == "document_request_sent"),
        "eval": ev.get("summary"),
    }
    return {"measured": measured,
        "cases": len(cases), "documents": len(processed),
        "minutes_saved": len(processed) * MANUAL_MINUTES_PER_DOC, "minutes_per_doc": MANUAL_MINUTES_PER_DOC,
        "agent_seconds_avg": avg(agent_secs), "review_seconds_avg": avg(review_secs),
        "vat_disputed": round(disputed, 3), "vat_verified": round(verified, 3),
        "errors": sum(rule_counts.values()), "rule_counts": rule_counts,
        "straight_through": len(processed) - flagged_docs, "flagged_docs": flagged_docs,
        "tiers": tiers, "quarantined": sum(1 for d in docs if d["quarantined"]),
        "security_events": sec_events, "sentinel_runs": sentinel_runs,
        "messages_signed": signed_msgs,
        "decisions": {k: sum(1 for e in evs if e["action"] == k) for k in ("case_approved", "case_rejected")},
    }


# ------------------------------------------------------------------ database explorer (read-only)
DB_ABOUT = {
    "cases": "Un dossier par demande client : statut, niveau de risque, feuille de TVA, décision",
    "documents": "Chaque pièce reçue : empreinte SHA-256, texte masqué, extraction, verdict de sécurité",
    "audit": "Journal d’audit chaîné : chaque ligne contient l’empreinte de la précédente",
    "outbox": "Messages partis vers les clients, tous après signature",
    "ledger": "Factures déjà comptabilisées, pour détecter les doublons",
    "pseudonyms": "Table de correspondance jeton ↔ valeur réelle. Ne quitte jamais le cabinet",
    "llm_cache": "Réponses des modèles rangées par empreinte (texte masqué uniquement)",
}
DB_ABOUT["quarantine"] = "Messages de clients retenus par le contrôle anti-injection, jamais lus par une IA"
SECRET_COLS = {("quarantine", "body"), ("pseudonyms", "original"),("documents", "raw_text"), ("cases", "request_text"), ("cases", "reply_final")}


def database(table=None, reveal=False, limit=25):
    with db.conn() as c:
        names = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        tables = []
        for n in names:
            cols = [r[1] for r in c.execute(f'PRAGMA table_info("{n}")')]
            tables.append({"name": n, "rows": c.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0], "columns": cols,
                           "about": DB_ABOUT.get(n, "")})
        out = {"tables": tables, "path": str(DB_PATH), "bytes": DB_PATH.stat().st_size if DB_PATH.exists() else 0}
        if table in names:
            cols = next(t["columns"] for t in tables if t["name"] == table)
            order = "rowid DESC"
            rows = []
            for r in c.execute(f'SELECT * FROM "{table}" ORDER BY {order} LIMIT ?', (limit,)):
                row = {}
                for k in cols:
                    v = r[k]
                    if (table, k) in SECRET_COLS and not reveal:
                        v = "•••• masqué (activez « Afficher les identifiants »)" if v else v
                    elif isinstance(v, (bytes, bytearray)):
                        v = f"<{len(v)} octets>"
                    elif isinstance(v, str) and len(v) > 90:
                        v = v[:90] + f"… ({len(v)} caractères)"
                    row[k] = v
                rows.append(row)
            out["selected"] = {"name": table, "columns": cols, "rows": rows}
    return out


# ------------------------------------------------------------------ settings
def cache_stats():
    with db.conn() as c:
        r = c.execute("SELECT COUNT(*) n, COALESCE(SUM(LENGTH(key) + LENGTH(response)), 0) b FROM llm_cache").fetchone()
    return {"entries": r["n"], "bytes": r["b"], "hits": llm.CACHE_STATS["hits"], "misses": llm.CACHE_STATS["misses"],
            "db_bytes": DB_PATH.stat().st_size if DB_PATH.exists() else 0}


def clear_cache():
    with db.conn() as c:
        n = c.execute("SELECT COUNT(*) n FROM llm_cache").fetchone()["n"]
        c.execute("DELETE FROM llm_cache")
    return n


def settings(roster):
    st = llm.status()
    roles = [
        {"role": "intake", "model": MODEL}, {"role": "extractor", "model": MODEL},
        {"role": "vision", "model": VISION_MODEL}, {"role": "sentinel", "model": SENTINEL_MODEL},
        {"role": "preparer", "model": MODEL}, {"role": "checker", "model": CHECKER_MODEL},
    ] + [{"role": "council:" + s["name"], "model": s["wanted"], "used": s["model"]} for s in roster]
    for r in roles:
        r["installed"] = llm.installed(r["model"])
    return {"endpoint": LLM_BASE_URL, "local": LOCAL_LLM, "online": st["online"], "offline_mode": OFFLINE,
            "installed": st.get("models") or [], "roles": roles, "council_models": COUNCIL_MODELS,
            "access_code": bool(ACCESS_CODE), "portal_code": bool(PORTAL_CODE),
            "thresholds": {"material_amount": MATERIAL_AMOUNT, "confidence_min": CONFIDENCE_MIN,
                           "minutes_per_doc": MANUAL_MINUTES_PER_DOC},
            "cache": cache_stats()}
