"""Vigil case workflow: a stateful process with tools, evidence, exceptions, approvals and audit.

States: received -> awaiting_documents -> pending_review -> approved | rejected -> exported
Policy lives in code. The model proposes; only a named human approves, sends or exports.
"""
import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

from . import agents, audit, council, db, identity, masking, rules, security, sentinel
from .config import EXPORTS, MATERIAL_AMOUNT, UPLOADS
from .pdf_tools import IMAGE_EXT, read_document

MAX_FILE_BYTES = 15 * 1024 * 1024
ALLOWED_EXT = {".pdf", *IMAGE_EXT}
UNREADABLE = "unreadable"

REQUIRED_DOCS = {
    "vat_preparation": {"purchase_invoice": "Factures d'achat de la période",
                        "sales_summary": "État des ventes de la période (chiffre d'affaires et TVA collectée)"},
    "invoice_processing": {"purchase_invoice": "Facture(s) à traiter"},
}
AGENT = "agent"


class PolicyError(Exception):
    pass


class ConflictError(PolicyError):
    """The action was already done, or the signed version changed: refused with HTTP 409."""


# --------------------------------------------------------------------------- creation
def create_case(client_id, channel, request_text, actor="intake-inbox"):
    cid = "C-" + uuid.uuid4().hex[:6].upper()
    masked, found = masking.mask(request_text)
    with db.conn() as c:
        c.execute("INSERT INTO cases (id, created_at, client_id, channel, request_text, request_masked, status) "
                  "VALUES (?,?,?,?,?,?,?)", (cid, db.now(), client_id, channel, request_text, masked, "received"))
    audit.log(cid, actor, "case_received", {"channel": channel, "request_sha256": audit.sha256(request_text),
                                           "identifiers_masked": len(found)})
    return cid


def upload_problem(filename, data: bytes):
    """Why a file cannot be read at all, before any model sees it (None if it can be tried)."""
    from pathlib import Path
    if not data:
        return "fichier vide"
    if len(data) > MAX_FILE_BYTES:
        return "fichier trop volumineux (15 Mo maximum)"
    if Path(filename).suffix.lower() not in ALLOWED_EXT:
        return "type de fichier non accepté (PDF ou photo)"
    return None


def _mark_unreadable(doc_id, reason):
    db.update_doc(doc_id, doc_type=UNREADABLE, raw_text="", masked_text="",
                  extraction_json=db.jdump({"doc_type": UNREADABLE, "fields": {}, "_engine": "none",
                                            "_source": f"illisible, merci de renvoyer ({reason})"}),
                  security_json=db.jdump({"findings": []}), quarantined=0)


def add_document(case_id, filename, data: bytes, actor="client"):
    did = "D-" + uuid.uuid4().hex[:6].upper()
    path = UPLOADS / f"{did}_{filename}"
    problem = upload_problem(filename, data)
    path.write_bytes(b"" if problem else data)   # a refused file is never kept on disk
    h = audit.sha256(data)
    with db.conn() as c:
        # a new file from the client replaces the earlier unreadable ones in the "missing" list
        c.execute("UPDATE documents SET doc_type=? WHERE case_id=? AND doc_type=?", (UNREADABLE + "_replaced", case_id, UNREADABLE))
        c.execute("INSERT INTO documents (id, case_id, filename, path, sha256, created_at) VALUES (?,?,?,?,?,?)",
                  (did, case_id, filename, str(path), h, db.now()))
    audit.log(case_id, actor, "document_received", {"doc_id": did, "filename": filename, "sha256": h})
    if problem:
        _mark_unreadable(did, problem)
        audit.log(case_id, AGENT, "document_unreadable", {"doc_id": did, "reason": problem})
    return did


# --------------------------------------------------------------------------- steps
def _read_and_mask(doc):
    """Sequential, in filename order: pseudonym numbering ([ORG_1]...) must not depend on thread timing,
    otherwise the same documents produce different model inputs on every run."""
    try:
        pdf = read_document(doc["path"])
    except Exception as e:   # corrupted, truncated or unsupported: flag it, never stop the whole request
        return {"doc": doc, "unreadable": _reason(e)}
    masked, found = masking.mask(pdf["visible_text"])
    return {"doc": doc, "pdf": pdf, "masked": masked, "found": found}


def _reason(e):
    name = type(e).__name__
    if isinstance(e, ModuleNotFoundError):
        return f"module Python manquant : {e.name} (pip install -r requirements.txt)"
    if "pdfminer" in name.lower() or "pdfium" in name.lower() or "PDFSyntax" in name:
        return "PDF endommagé ou incomplet"
    return f"fichier illisible ({name})"


def _process_document(pre):
    """Extract and scan an already-masked document. No DB writes, so it can run in parallel."""
    if pre.get("unreadable"):
        return pre
    doc, pdf, masked, found = pre["doc"], pre["pdf"], pre["masked"], pre["found"]
    raw = pdf["visible_text"]
    ext = agents.extract(masked)
    # Layer 1: deterministic screen (hidden text, patterns, corroborated extractor flags) — no model needed
    findings = security.scan(raw, pdf["hidden_text"], ext.get("embedded_instructions"))
    # Layer 2: the security sentinel, a different model family, corroborated against the text
    sfind, sreport = sentinel.check(masked)
    findings += sfind
    field_rules = rules.field_statuses(ext, masked)
    return {"doc": doc, "raw": raw, "hidden": pdf["hidden_text"], "masked": masked, "found": found,
            "source": pdf.get("source"), "sentinel": sreport,
            "ext": ext, "findings": findings, "field_rules": field_rules}


def _tax_ids(ext):
    out = {}
    for k in ("supplier_tax_id", "client_tax_id"):
        v = rules.fval(ext, k)
        if v:
            out[k] = masking.unmask(str(v))
    return out


def _deadline(period):
    if not period:
        return None
    y, m = map(int, period.split("-"))
    y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return date(y, m, 28).isoformat()


def run(case_id, progress=lambda msg: None):
    case = db.get_case(case_id)
    if case["status"] in ("approved", "rejected", "exported"):
        return case

    # 1. Intake
    intake = db.jload(case["intake_json"])
    if not intake:
        progress("Agent d’accueil : analyse de la demande…")
        intake = agents.intake(case["request_masked"])
        inj = security.scan(case["request_text"], "", intake.get("embedded_instructions"))
        progress("Sentinelle de sécurité : recherche d’instructions visant l’IA dans la demande…")
        sfind, sreport = sentinel.check(case["request_masked"], source="request")
        inj += sfind
        intake["security"] = inj
        intake["sentinel"] = sreport
        db.update_case(case_id, intake_json=db.jdump(intake))
        audit.log(case_id, AGENT, "intake_classified", {
            "engine": intake.get("_engine"), "request_type": intake.get("request_type"),
            "language": intake.get("language"), "period": intake.get("period"), "plan": intake.get("plan"),
            "security_findings": len(inj)})
        if inj:
            audit.log(case_id, AGENT, "security_event", {"source": "request", "findings": inj})

    # 2. Documents (parallel extraction)
    pending = sorted((d for d in db.get_docs(case_id) if not d["extraction_json"]), key=lambda d: d["filename"])
    if pending:
        progress(f"Extraction et sentinelle de sécurité : lecture de {len(pending)} document(s), masquage des identifiants…")
        prepared = [_read_and_mask(d) for d in pending]
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(_process_document, prepared))
        for r in results:
            if r.get("unreadable"):
                _mark_unreadable(r["doc"]["id"], r["unreadable"])
                audit.log(case_id, AGENT, "document_unreadable", {"doc_id": r["doc"]["id"], "reason": r["unreadable"]})
                continue
            d, ext = r["doc"], r["ext"]
            # Only high-severity findings quarantine; a "suspicious" sentinel verdict raises the risk tier instead
            quarantined = 1 if any(f.get("severity") == "high" for f in r["findings"]) else 0
            db.update_doc(d["id"], doc_type=ext.get("doc_type"), raw_text=r["raw"], masked_text=r["masked"],
                          extraction_json=db.jdump({**ext, "field_rules": r["field_rules"],
                                                    "_source": r["source"]}),
                          security_json=db.jdump({"findings": r["findings"], "hidden_text": r["hidden"],
                                                  "sentinel": r["sentinel"]}),
                          quarantined=quarantined)
            audit.log(case_id, AGENT, "sentinel_screened", {
                "doc_id": d["id"], "model": r["sentinel"].get("model"), "verdict": r["sentinel"].get("verdict"),
                "verified_spans": len(r["sentinel"].get("spans") or [])})
            audit.log(case_id, AGENT, "document_extracted", {
                "doc_id": d["id"], "engine": ext.get("_engine"), "doc_type": ext.get("doc_type"),
                "masked_text_sha256": audit.sha256(r["masked"]), "identifiers_masked": len(r["found"]),
                "output_sha256": audit.sha256(db.jdump(ext))})
            if quarantined:
                audit.log(case_id, AGENT, "security_event", {
                    "doc_id": d["id"], "action": "quarantined",
                    "rules": sorted({f["rule"] for f in r["findings"]})})

    # Stable order (ids are random): same case -> same model input -> answers reused from the local cache
    docs = sorted(db.get_docs(case_id), key=lambda d: d["filename"])
    usable = [d for d in docs if not d["quarantined"] and not (d["doc_type"] or "").startswith(UNREADABLE)]

    # 3. Missing documents -> ask the client (agent decides, human approves sending)
    rtype = intake.get("request_type")
    required = REQUIRED_DOCS.get(rtype, {})
    present = {d["doc_type"] for d in usable}
    missing = [label for t, label in required.items() if t not in present]
    missing += [f"{d['filename']} : illisible, merci de renvoyer" for d in docs if d["doc_type"] == UNREADABLE]
    db.update_case(case_id, missing_json=db.jdump(missing))
    if missing:
        if case["status"] != "awaiting_documents" or db.jload(case["missing_json"]) != missing:
            progress("Documents manquants : rédaction d’une demande au client…")
            msg, engine = agents.doc_request(intake.get("language"), intake.get("period"), missing)
            db.update_case(case_id, status="awaiting_documents", doc_request_draft=msg, doc_request_sent_at=None)
            audit.log(case_id, AGENT, "missing_documents_detected", {"missing": missing, "engine": engine,
                                                                    "draft_sha256": audit.sha256(msg)})
        return db.get_case(case_id)

    # 4. Deterministic checks per document (Checker, code part)
    progress("Contrôleur : recalcul de la TVA et des totaux dans le code…")
    period = intake.get("period")
    doc_checks, seen = {}, {}
    with db.conn() as c:
        for d in usable:
            ext = db.jload(d["extraction_json"], {})
            res = list(ext.get("field_rules", []))
            if d["doc_type"] == "purchase_invoice":
                tids = _tax_ids(ext)
                res += rules.check_invoice(ext, tids, period)
                k = rules.dup_key(tids, ext)
                if k:
                    prior = c.execute("SELECT case_id, doc_id FROM ledger WHERE dup_key=?", (k,)).fetchone()
                    if k in seen:
                        res.append(rules.res("R_DUPLICATE", "fail", f"Doublon du document {seen[k]} de cette demande",
                                             "invoice_number", "high"))
                    elif prior and prior["doc_id"] != d["id"]:
                        res.append(rules.res("R_DUPLICATE", "fail",
                                             f"Déjà traitée dans le dossier {prior['case_id']} ({prior['doc_id']})",
                                             "invoice_number", "high"))
                    else:
                        seen[k] = d["id"]
            elif d["doc_type"] == "sales_summary":
                res += rules.check_sales_summary(ext)
            doc_checks[d["id"]] = res

    # 5. Authoritative workpaper computed in code
    wp = _workpaper(usable, doc_checks, period)

    # 6. Preparer drafts (maker), sees masked data only, not the checker results
    payload = _preparer_payload(intake, usable, docs, missing)
    progress("Préparateur : rédaction de la feuille de TVA et de la réponse au client…")
    draft = agents.prepare(payload)
    audit.log(case_id, AGENT, "draft_prepared", {"engine": draft.get("_engine"),
                                                "output_sha256": audit.sha256(db.jdump(draft))})

    # 7. Checker: compare maker vs code, then LLM refutation pass
    progress("Contrôleur : réfutation du projet…")
    compare = _compare(draft.get("workpaper"), wp)
    crit = agents.critic({"intake": {k: intake.get(k) for k in ("request_type", "language", "period")},
                          "documents": payload["documents"],
                          "rule_results": {_docname(docs, d): [_brief(r) for r in rs if r["status"] != "pass"]
                                           for d, rs in doc_checks.items()},
                          "verified_workpaper": _wp_for_model(wp), "preparer_draft": draft})
    audit.log(case_id, AGENT, "draft_checked", {"engine": crit.get("_engine"), "verdict": crit.get("verdict"),
                                               "issues": len(crit.get("issues", [])),
                                               "disagreements": [c for c in compare if not c["agree"]]})

    # 8. One revision round: maker addresses checker findings
    findings = [f"{r['message']} ({_docname(docs, d)})" for d, rs in doc_checks.items() for r in rs
                if r["status"] in ("fail", "abstain")]
    findings += [i["message"] for i in crit.get("issues", []) if i.get("severity") in ("medium", "high")]
    if findings:
        progress(f"Préparateur : révision du projet après {len(findings)} constat(s) du contrôleur…")
        struct = []
        for d_id, rs in doc_checks.items():
            dd = next((x for x in usable if x["id"] == d_id), None)
            inv = rules.fval(db.jload(dd["extraction_json"], {}), "invoice_number") if dd else None
            struct += [{"rule": r["rule"], "invoice": inv} for r in rs if r["status"] in ("fail", "abstain")]
        draft2 = agents.prepare({**payload, "checker_findings": findings[:12], "checker_findings_struct": struct})
        draft2["revised_after"] = len(findings)
        draft = draft2
        audit.log(case_id, AGENT, "draft_revised", {"engine": draft.get("_engine"), "findings": len(findings),
                                                   "output_sha256": audit.sha256(db.jdump(draft))})

    # 9. Review council: three independent reviewers vote on the final draft (advisory only)
    cctx = {"intake": {k: intake.get(k) for k in ("request_type", "language", "period", "summary_fr",
                                                   "client_asks", "question")},
            "documents": payload["documents"],
            "rule_results": {_docname(docs, d): [_brief(r) for r in rs if r["status"] != "pass"]
                             for d, rs in doc_checks.items()},
            "verified_workpaper": _wp_for_model(wp), "draft_workpaper": draft.get("workpaper"),
            "draft_reply": draft.get("client_reply"), "missing_documents": missing,
            "quarantined_documents": payload["quarantined_documents"],
            "request_security": bool(intake.get("security"))}
    cn = council.convene(cctx, progress)
    audit.log(case_id, AGENT, "council_convened", {
        "votes": {m["seat"]: {"first": m["first"], "final": m["final"], "engine": m["engine"], "model": m["model"]}
                  for m in cn["members"]},
        "outcome": cn["tally"]["outcome"], "recommendation": cn["tally"]["recommendation"],
        "peer_review": cn["peer_review"], "memo_sha256": audit.sha256(cn["chair"]["memo"]), "advisory": True})

    # 10. Risk tier (policy in code)
    tier, reasons = _tier(docs, doc_checks, compare, crit, wp, intake, cn)
    checks = {"doc_checks": doc_checks, "compare": compare, "critic": crit, "council": cn}
    db.update_case(case_id, status="pending_review", draft_json=db.jdump(draft), checks_json=db.jdump(checks),
                   workpaper_json=db.jdump(wp), tier=tier, tier_reasons=db.jdump(reasons))
    audit.log(case_id, AGENT, "routed_to_accountant", {"tier": tier, "reasons": reasons})
    progress(f"Terminé : transmis au comptable (niveau {tier}).")
    return db.get_case(case_id)


def _brief(r):
    """A rule result as the models see it: no field metadata, fewer tokens."""
    return {k: r[k] for k in ("rule", "status", "message") if k in r}


def _wp_for_model(wp):
    """Workpaper keyed by filename (stable across runs, so the model cache can be reused)."""
    if not wp:
        return wp
    return {**{k: v for k, v in wp.items() if k not in ("invoices", "deadline_note")},
            "invoices": [{k: v for k, v in r.items() if k != "doc_id"} for r in wp["invoices"]]}


def _docname(docs, doc_id):
    for d in docs:
        if d["id"] == doc_id:
            return d["filename"]
    return doc_id


def _preparer_payload(intake, usable, docs, missing):
    out = []
    for d in usable:
        ext = db.jload(d["extraction_json"], {})
        out.append({"doc": d["filename"], "doc_type": d["doc_type"],
                    "fields": {k: {"value": v.get("value")} for k, v in (ext.get("fields") or {}).items()
                               if isinstance(v, dict)},
                    "lines": ext.get("lines", []), "sales_rows": ext.get("sales_rows", [])})
    return {"intake": {k: intake.get(k) for k in ("request_type", "language", "period", "summary_fr",
                                                   "client_asks", "question")},
            "request_text_masked": None,
            "documents": out,
            "missing_documents": missing,
            "quarantined_documents": [d["filename"] for d in docs if d["quarantined"]]}


def _workpaper(usable, doc_checks, period):
    rows, ded_ok, ded_disputed, collected = [], Decimal("0"), Decimal("0"), None
    by_rate = {}
    for d in usable:
        ext = db.jload(d["extraction_json"], {})
        blocking = [r for r in doc_checks.get(d["id"], []) if r["status"] in ("fail", "abstain")]
        if d["doc_type"] == "purchase_invoice":
            ht = rules.parse_amount(rules.fval(ext, "total_ht"))
            rate = rules.parse_rate(rules.fval(ext, "vat_rate"))
            vat = rules.parse_amount(rules.fval(ext, "vat_amount"))
            status = "disputed" if blocking else "verified"
            rows.append({"doc_id": d["id"], "file": d["filename"],
                         "invoice_number": rules.fval(ext, "invoice_number"),
                         "supplier": rules.fval(ext, "supplier_name"),
                         "total_ht": str(ht) if ht is not None else None,
                         "vat_rate": rate, "vat_stated": str(vat) if vat is not None else None,
                         "status": status, "issues": [r["rule"] for r in blocking]})
            if vat is not None:
                if blocking:
                    ded_disputed += vat
                else:
                    ded_ok += vat
                    if rate is not None:
                        by_rate[rate] = by_rate.get(rate, Decimal("0")) + vat
        elif d["doc_type"] == "sales_summary":
            collected = rules.parse_amount(rules.fval(ext, "total_vat_collected"))
    if not rows and collected is None:
        return None
    net = (collected - ded_ok) if collected is not None else None
    return {"period": period, "invoices": rows,
            "vat_deductible_verified": str(rules.q3(ded_ok)),
            "vat_deductible_by_rate": {f"{k:g}%": str(rules.q3(v)) for k, v in sorted(by_rate.items())},
            "vat_deductible_disputed": str(rules.q3(ded_disputed)),
            "vat_collected": str(collected) if collected is not None else None,
            "net_vat_payable": str(rules.q3(net)) if net is not None else None,
            "result": ("VAT payable" if net >= 0 else "VAT credit") if net is not None else "Deductible VAT recorded",
            "deadline": _deadline(period) if net is not None else None,
            "deadline_note": "Monthly VAT return for companies: 28th of the following month (confirm for the client's regime)"}


def _num(x):
    try:
        return rules.q3(Decimal(str(x)))
    except Exception:
        return None


def _compare(draft_wp, wp):
    if not draft_wp or not wp:
        return []
    stated_all = sum((Decimal(r["vat_stated"]) for r in wp["invoices"] if r["vat_stated"]), Decimal("0"))
    pairs = [("total_vat_deductible", "TVA déductible (toutes factures, montants indiqués)", rules.q3(stated_all)),
             ("total_vat_collected", "TVA collectée", _num(wp.get("vat_collected") or 0))]
    collected = _num(wp.get("vat_collected") or 0) or Decimal("0")
    pairs.append(("net_vat_payable", "TVA nette (base du préparateur)", rules.q3(collected - stated_all)))
    out = []
    for key, label, truth in pairs:
        p = _num(draft_wp.get(key))
        out.append({"item": label, "preparer": str(p) if p is not None else None, "checker": str(truth),
                    "agree": p is not None and abs(p - truth) <= Decimal("0.01")})
    return out


def _tier(docs, doc_checks, compare, crit, wp, intake, cn=None):
    reasons = list(council.tier_reasons(cn)) if cn else []
    if any(d["quarantined"] for d in docs):
        reasons.append("Document en quarantaine (injection de prompt possible)")
    if (intake.get("security") or []):
        reasons.append("Texte ressemblant à une instruction dans la demande du client")
    if any(f.get("severity") == "medium" for d in docs if not d["quarantined"]
           for f in db.jload(d["security_json"], {}).get("findings", [])):
        reasons.append("Sentinelle de sécurité : texte suspect dans un document, à lire avant de signer")
    fails = {r["rule"] for rs in doc_checks.values() for r in rs if r["status"] == "fail"}
    if fails:
        reasons.append("Contrôles échoués : " + ", ".join(sorted(fails)))
    if any(r["status"] == "abstain" for rs in doc_checks.values() for r in rs):
        reasons.append("Champ à faible confiance (l’agent s’est abstenu)")
    if any(not c["agree"] for c in compare):
        reasons.append("Le préparateur et le contrôleur sont en désaccord")
    if any(i.get("severity") == "high" for i in crit.get("issues", [])):
        reasons.append("Le contrôleur a soulevé une objection grave")
    if wp:
        for r in wp["invoices"]:
            ht = _num(r.get("total_ht") or 0)
            if ht and ht > MATERIAL_AMOUNT:
                reasons.append("Montant significatif")
                break
    if reasons:
        return 3, reasons
    return 2, ["La feuille de TVA et le message au client exigent toujours la signature du comptable"]


# --------------------------------------------------------------------------- human actions
def _require_human(reviewer):
    try:
        identity.check_reviewer(reviewer)
    except identity.IdentityError as e:
        raise PolicyError(str(e))


def approve_doc_request(case_id, reviewer, message):
    _require_human(reviewer)
    case = db.get_case(case_id)
    if case["status"] != "awaiting_documents":
        raise PolicyError("Aucune demande de documents en attente.")
    import re as _re
    # small models sometimes leave a mail-merge placeholder ("Cher [CLIENT_NAME]"): never send one to a client
    message = _re.sub(r"(?i)\b(cher|chère)?\s*\[(client[_ ]?name|nom[^\]]*|client)\]\s*,?", "Madame, Monsieur,", message)
    # ...and sometimes signs with the client's own company name: the firm signs its own messages
    message = _re.sub(r"(?is)((?:cordialement|bien à vous|salutations distinguées)[,.]?\s*\n)\s*[^\n]*\s*$", r"\1Votre cabinet", message.rstrip())
    with db.conn() as c:
        c.execute("INSERT INTO outbox (case_id, kind, recipient, body, sent_at, sent_by) VALUES (?,?,?,?,?,?)",
                  (case_id, "document_request", case["client_id"], masking.unmask(message), db.now(), reviewer))
    db.update_case(case_id, doc_request_sent_at=db.now(), doc_request_draft=message)
    audit.log(case_id, reviewer, "document_request_sent", {"approved_by": reviewer,
                                                          "message_sha256": audit.sha256(message)})


def decide(case_id, reviewer, decision, rationale, final_reply):
    _require_human(reviewer)
    case = db.get_case(case_id)
    if case["status"] != "pending_review":
        raise PolicyError(f"Le dossier est « {case['status']} », pas en attente de revue.")
    if decision not in ("approved", "rejected"):
        raise PolicyError("La décision doit être approuvée ou rejetée.")
    if (case["tier"] or 3) >= 3 and len((rationale or "").strip()) < 10:
        raise PolicyError("Dossier de niveau 3 : une justification écrite (au moins 10 caractères) est obligatoire.")
    if decision == "rejected" and len((rationale or "").strip()) < 5:
        raise PolicyError("Un rejet doit être motivé.")
    draft = db.jload(case["draft_json"], {})
    original = masking.unmask(draft.get("client_reply", ""))
    if decision == "rejected" and (not (final_reply or "").strip() or (final_reply or "").strip() == original.strip()):
        # the drafted reply was written for an approval: a refusal must tell the client why and what to do
        final_reply = rejection_message(rationale)
    edited = (final_reply or "").strip() != original.strip()
    db.update_case(case_id, status=decision, reviewer=reviewer, rationale=rationale,
                   reply_final=final_reply, decided_at=db.now())
    if edited:
        audit.log(case_id, reviewer, "reply_edited_by_accountant", {
            "before_sha256": audit.sha256(original), "after_sha256": audit.sha256(final_reply or "")})
    audit.log(case_id, reviewer, f"case_{decision}", {"reviewer": reviewer, "tier": case["tier"],
                                                     "rationale": rationale,
                                                     "reply_sha256": audit.sha256(final_reply or ""),
                                                     "workpaper_version": 1,
                                                     "workpaper_sha256": workpaper_hash(case["workpaper_json"]),
                                                     "evidence_reviewed": evidence_reviewed(case)})


def evidence_reviewed(case):
    """What was in front of the accountant at signature: each document by fingerprint, the check results,
    the open fields and the council's advice. Written into the signed audit record."""
    checks = db.jload(case["checks_json"], {}) or {}
    rs = [r for v in (checks.get("doc_checks") or {}).values() for r in v]
    docs = db.get_docs(case["id"])
    review_fields = sum(1 for d in docs for f in ((db.jload(d["extraction_json"], {}) or {}).get("fields") or {}).values()
                        if isinstance(f, dict) and f.get("status") in ("needs_review", "abstained"))
    tally = (checks.get("council") or {}).get("tally") or {}
    return {"documents": [{"doc_id": d["id"], "file": d["filename"], "sha256": d["sha256"],
                           "quarantined": bool(d["quarantined"])} for d in docs],
            "checks": {s: sum(1 for r in rs if r["status"] == s) for s in ("pass", "fail", "warn", "abstain")},
            "failed_rules": sorted({r["rule"] for r in rs if r["status"] == "fail"}),
            "fields_flagged_for_review": review_fields,
            "council": {"outcome": tally.get("outcome"), "recommendation": tally.get("recommendation"),
                        "counts": tally.get("counts")},
            "tier_reasons": db.jload(case["tier_reasons"], []) or []}


def workpaper_hash(workpaper_json):
    """Fingerprint of the workpaper as signed: canonical JSON, so key order or spacing never changes it."""
    wp = db.jload(workpaper_json)
    if wp is None:
        return None
    return audit.sha256(json.dumps(wp, sort_keys=True, ensure_ascii=False, separators=(",", ":")))


def signed_hash(case_id):
    """The workpaper fingerprint written into the signed approval record (hash-chained audit), or None."""
    sig = next((e for e in reversed(audit.events(case_id)) if e["action"] == "case_approved"), None)
    if not sig:
        return None
    d = json.loads(sig["details"]) if isinstance(sig["details"], str) else sig["details"]
    return d.get("workpaper_sha256")


def enforce_signature(case_id):
    """If the workpaper changed after signature, the signature no longer covers it: back to review.
    Returns True when the case was sent back."""
    case = db.get_case(case_id)
    if not case or case["status"] not in ("approved", "exported"):
        return False
    signed = signed_hash(case_id)
    current = workpaper_hash(case["workpaper_json"])
    if signed and current != signed:
        db.update_case(case_id, status="pending_review")
        audit.log(case_id, "system", "signature_invalidated_workpaper_changed",
                  {"signed_sha256": signed, "current_sha256": current})
        return True
    return False


def tamper_workpaper_for_demo(case_id):
    """Demo only: edit the net VAT directly in the database, bypassing Vigil, as an insider could."""
    case = db.get_case(case_id)
    wp = db.jload(case["workpaper_json"]) if case else None
    if not wp:
        return False
    key = "net_vat_payable" if wp.get("net_vat_payable") is not None else "vat_deductible_verified"
    wp[key] = str((Decimal(wp[key]) + Decimal("1000")).quantize(Decimal("0.001")))
    db.update_case(case_id, workpaper_json=json.dumps(wp, ensure_ascii=False))
    return True


def rejection_message(rationale):
    return ("Bonjour,\n\nAprès vérification, votre comptable ne peut pas valider cette demande en l’état.\n"
            f"Motif : {(rationale or '').strip()}\n\n"
            "Vous pouvez envoyer les pièces corrigées ou poser une question depuis votre espace client.\n\n"
            "Cordialement,\nVotre cabinet")


def send_reply(case_id, actor):
    """Approval or refusal: either way the client is told, and only after a named accountant has signed."""
    _require_human(actor)
    case = db.get_case(case_id)
    if case["status"] not in ("approved", "exported", "rejected"):
        raise PolicyError("Bloqué : la réponse ne peut partir qu’après la décision signée du comptable.")
    kind = "decision_rejected" if case["status"] == "rejected" else "client_reply"
    with db.conn() as c:
        dup = c.execute("SELECT id FROM outbox WHERE case_id=? AND kind IN ('client_reply','decision_rejected') "
                        "AND sent_at >= ?", (case_id, case["decided_at"] or "")).fetchone()
    if dup:   # this decision was already sent: never send it twice
        audit.log(case_id, actor, "send_refused_duplicate", {"outbox_id": dup["id"]})
        raise ConflictError("Déjà envoyé : cette réponse est partie une fois, elle n’est pas renvoyée.")
    with db.conn() as c:
        c.execute("INSERT INTO outbox (case_id, kind, recipient, body, sent_at, sent_by) VALUES (?,?,?,?,?,?)",
                  (case_id, kind, case["client_id"], case["reply_final"], db.now(), actor))
    audit.log(case_id, actor, "client_reply_sent", {"kind": kind, "reply_sha256": audit.sha256(case["reply_final"] or "")})


# --------------------------------------------------------------------------- client space: questions and documents
def client_question(case_id, client_id, body):
    body = (body or "").strip()[:2000]
    if not body:
        raise PolicyError("Message vide.")
    from .clients import screen
    body = screen(body, "client_question", client_id, case_id)
    with db.conn() as c:
        c.execute("INSERT INTO client_messages (case_id, client_id, body, created_at) VALUES (?,?,?,?)",
                  (case_id, client_id, body, db.now()))
    audit.log(case_id, "client", "client_question_received", {"body_sha256": audit.sha256(body)})


def accountant_message(case_id, actor, body):
    """A free answer to the client. Like every message that leaves the firm, it is sent by a named accountant."""
    _require_human(actor)
    body = (body or "").strip()
    if len(body) < 2:
        raise PolicyError("Message vide.")
    case = db.get_case(case_id)
    with db.conn() as c:
        c.execute("INSERT INTO outbox (case_id, kind, recipient, body, sent_at, sent_by) VALUES (?,?,?,?,?,?)",
                  (case_id, "accountant_message", case["client_id"], body, db.now(), actor))
        c.execute("UPDATE client_messages SET answered_at=? WHERE case_id=? AND answered_at IS NULL", (db.now(), case_id))
    audit.log(case_id, actor, "accountant_message_sent", {"body_sha256": audit.sha256(body)})


def thread(case_id):
    """Everything said on this request, in order: the client's questions and every signed message from the firm."""
    with db.conn() as c:
        q = [{"from": "client", "body": r["body"], "at": r["created_at"], "answered": bool(r["answered_at"])}
             for r in c.execute("SELECT * FROM client_messages WHERE case_id=? ORDER BY id", (case_id,))]
        o = [{"from": "firm", "kind": r["kind"], "body": r["body"], "at": r["sent_at"], "by": r["sent_by"]}
             for r in c.execute("SELECT * FROM outbox WHERE case_id=? ORDER BY id", (case_id,))]
    return sorted(q + o, key=lambda m: m["at"])


STAGE = {"received": "reçue, en cours de traitement", "awaiting_documents": "en attente de pièces du client",
         "pending_review": "en revue par le comptable", "approved": "acceptée par le comptable",
         "rejected": "refusée par le comptable (motif dans les messages)", "exported": "acceptée et traitée"}
NEXT = {"received": "Rien à faire : l’analyse est en cours.",
        "awaiting_documents": "Envoyer les pièces manquantes (bouton Scanner ou Fichier).",
        "pending_review": "Rien à faire : le comptable vérifie le dossier.",
        "approved": "Rien à faire : la réponse du cabinet est dans les messages.",
        "rejected": "Lire le motif, puis envoyer des pièces corrigées ou poser une question au comptable.",
        "exported": "Rien à faire : le dossier est traité."}


def client_assist(case_id, client_id, question, history):
    """The client's assistant: explains where ONE request stands, from its status only. It sees no amounts that
    the accountant has not already signed, gives no tax advice, and hands anything substantive to the accountant."""
    import re as _re
    case = db.get_case(case_id)
    question = (question or "").strip()[:800]
    if not question:
        raise PolicyError("Question vide.")
    ck = checklist(case)
    signed = [m["body"] for m in thread(case_id) if m["from"] == "firm"]
    status = {"request_id": case_id, "stage": STAGE.get(case["status"], case["status"]),
              "next_step_for_client": NEXT.get(case["status"], ""),
              "documents": [{"document": i["label"], "state": i["status"], "files": [f["name"] for f in i["files"]]}
                            for i in ck["items"]],
              "required_complete": f"{ck['complete']}/{ck['required']}",
              "signed_messages": signed[-3:]}
    status_m = json.loads(masking.mask(json.dumps(status, ensure_ascii=False))[0])
    q_m = masking.mask(question)[0]
    hist = [{"role": h.get("role"), "content": masking.mask(str(h.get("content", "")))[0]} for h in (history or [])
            if h.get("role") in ("user", "assistant")]
    out, engine = agents.client_assistant(status_m, q_m, hist)
    guard = None
    if out and out["answer"]:
        answer = masking.unmask(out["answer"])
        allowed = json.dumps(status, ensure_ascii=False)
        # reply guard: no figure the client could take as advice unless it is already in the request's signed record
        nums = [n for n in _re.findall(r"\d[\d\s.,]{2,}\d", answer) if _re.sub(r"\D", "", n) not in _re.sub(r"\D", "", allowed)]
        if nums or _re.search(r"https?://|\bRIB\b|\bIBAN\b", answer):
            guard, out = "chiffre ou coordonnée absent du dossier", None
    if not out or not out["answer"]:
        missing = [i["label"] for i in ck["items"] if i["status"] in ("missing", "quarantined")]
        answer = (f"Votre demande {case_id} est {STAGE.get(case['status'], case['status'])}. "
                  + (f"Pièces encore attendues : {', '.join(missing)}. " if missing else
                     f"Pièces requises reçues : {ck['complete']} sur {ck['required']}. " if ck["required"] else "")
                  + NEXT.get(case["status"], ""))
        out, engine = {"answer": answer, "forward": False}, engine if not guard else "guarded"
    audit.log(case_id, "client", "client_assistant_answered", {"engine": engine, "forward": out["forward"],
                                                              "question_sha256": audit.sha256(question), "guard": guard})
    return {"answer": answer, "forward": out["forward"], "engine": engine}


DOC_LABEL = {"purchase_invoice": "Facture d’achat", "sales_summary": "État des ventes", "bank_statement": "Relevé bancaire",
             "other": "Autre pièce"}


def checklist(case):
    """Supporting documents for this request: what the request type needs, what arrived, what is still missing."""
    intake = db.jload(case["intake_json"], {}) or {}
    required = REQUIRED_DOCS.get(intake.get("request_type"), {})
    docs = db.get_docs(case["id"])
    items = []
    for t, label in required.items():
        got = [d for d in docs if d["doc_type"] == t]
        ok = [d for d in got if not d["quarantined"]]
        status = "received" if ok else "quarantined" if got else "missing"
        items.append({"type": t, "label": label, "status": status, "required": True,
                      "files": [{"name": d["filename"], "quarantined": bool(d["quarantined"])} for d in got]})
    for d in docs:
        if d["doc_type"] in required:
            continue
        items.append({"type": d["doc_type"] or "pending", "label": DOC_LABEL.get(d["doc_type"], "Pièce en cours de lecture"),
                      "status": "reading" if not d["doc_type"] else "quarantined" if d["quarantined"] else "received",
                      "required": False, "files": [{"name": d["filename"], "quarantined": bool(d["quarantined"])}]})
    need = [i for i in items if i["required"]]
    return {"items": items, "required": len(need), "complete": sum(1 for i in need if i["status"] == "received"),
            "request_type": intake.get("request_type")}


def _export_gate(case_id, actor):
    """Shared by the JSON and CSV exports: a named accountant, a signed case, and the workpaper exactly as signed."""
    _require_human(actor)
    case = db.get_case(case_id)
    signed, current = signed_hash(case_id), workpaper_hash(case["workpaper_json"])
    if signed and current != signed:
        audit.log(case_id, actor, "export_refused_modified_after_signature",
                  {"signed_sha256": signed, "current_sha256": current})
        enforce_signature(case_id)
        raise ConflictError("Export refusé : la feuille a été modifiée après la signature. Elle repasse en revue.")
    if case["status"] not in ("approved", "exported") or not signed:
        raise PolicyError("Bloqué : l’export n’est possible qu’après la signature du comptable.")
    return case, signed


CSV_COLUMNS = ["case_id", "invoice_id", "supplier", "date", "amount_excl_vat", "vat_rate", "vat_amount", "total",
               "currency", "status", "reviewer", "approved_at", "signed_workpaper_sha256"]


def export_csv(case_id, actor):
    """The approved workpaper, one invoice per line, for import into accounting software. UTF-8 with BOM (Excel).
    Supplier names stay pseudonymised ([ORG_n]); the firm maps them locally."""
    import csv
    import io
    case, signed = _export_gate(case_id, actor)
    wp = db.jload(case["workpaper_json"]) or {}
    docs = {d["id"]: d for d in db.get_docs(case_id)}
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(CSV_COLUMNS)
    for row in wp.get("invoices", []):
        d = docs.get(row.get("doc_id"))
        ext = (db.jload(d["extraction_json"], {}) if d else {}) or {}
        ttc = rules.parse_amount(rules.fval(ext, "total_ttc"))
        w.writerow([case_id, row.get("invoice_number") or "", row.get("supplier") or "",
                    rules.fval(ext, "invoice_date") or "", row.get("total_ht") or "",
                    "" if row.get("vat_rate") is None else f"{row['vat_rate']:g}", row.get("vat_stated") or "",
                    "" if ttc is None else str(ttc), "TND", row.get("status") or "",
                    case["reviewer"] or "", case["decided_at"] or "", signed])
    data = ("﻿" + buf.getvalue()).encode("utf-8")
    path = EXPORTS / f"{case_id}_workpaper.csv"
    path.write_bytes(data)
    audit.log(case_id, actor, "csv_exported", {"file": path.name, "sha256": audit.sha256(data),
                                              "rows": len(wp.get("invoices", []))})
    return path


def export(case_id, actor):
    case, signed = _export_gate(case_id, actor)
    wp = db.jload(case["workpaper_json"])
    docs = db.get_docs(case_id)
    lineage = []
    for d in docs:
        ext = db.jload(d["extraction_json"], {}) or {}
        lineage.append({"doc_id": d["id"], "file": d["filename"], "sha256": d["sha256"], "doc_type": d["doc_type"],
                        "fields": {k: {"value": masking.unmask(str(f.get("value"))) if f.get("value") is not None else None,
                                       "source_quote": masking.unmask(f.get("quote") or ""),
                                       "quote_found_in_document": bool(f.get("evidence_verified")),
                                       "confidence": f.get("confidence"), "status": f.get("status")}
                                   for k, f in (ext.get("fields") or {}).items() if isinstance(f, dict)}})
    sig = next((e for e in reversed(audit.events(case_id)) if e["action"] == "case_approved"), None)
    pkg = {"schema": "vigil.vat-workpaper/1", "case_id": case_id, "client_id": case["client_id"],
           "approval": {"approved_by": case["reviewer"], "approved_at": case["decided_at"],
                        "rationale": case["rationale"], "tier": case["tier"],
                        "workpaper_sha256": signed,
                        "signature_record": sig["hash"] if sig else None},
           "workpaper": masking.unmask_obj(wp),
           "lineage": lineage,
           "documents": [{"doc_id": d["id"], "file": d["filename"], "sha256": d["sha256"],
                          "quarantined": bool(d["quarantined"])} for d in docs],
           "audit_head": audit.events(case_id)[-1]["hash"],
           "status": "prepared_and_approved_not_filed",
           "note": "Prepared for import into the firm's accounting software. Not filed with any authority; "
                   "TEIF / El Fatoora output not produced. Contract: docs/EXPORT_CONTRACT.md"}
    path = EXPORTS / f"{case_id}_workpaper.json"
    path.write_text(json.dumps(pkg, ensure_ascii=False, indent=2), encoding="utf-8")
    with db.conn() as c:
        for row in (wp or {}).get("invoices", []):
            if row["status"] == "verified":
                d = next((x for x in db.get_docs(case_id) if x["id"] == row["doc_id"]), None)
                if d:
                    ext = db.jload(d["extraction_json"], {})
                    k = rules.dup_key(_tax_ids(ext), ext)
                    if k:
                        c.execute("INSERT OR IGNORE INTO ledger (dup_key, case_id, doc_id) VALUES (?,?,?)",
                                  (k, case_id, d["id"]))
    db.update_case(case_id, status="exported")
    audit.log(case_id, actor, "package_exported", {"file": path.name, "sha256": audit.sha256(path.read_bytes())})
    return path
