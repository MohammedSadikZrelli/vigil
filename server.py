"""Vigil web server.  Run:  .venv\\Scripts\\python server.py   ->  http://localhost:8000"""
import io
import json
import shutil
import socket
import threading
import time
from pathlib import Path
from typing import List, Optional

import qrcode
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from fastapi import Request
from fastapi.responses import RedirectResponse

from vigil import access, agents, audit, council, db, insights, llm, masking, pdf_tools, selfcheck, workflow as wf
from vigil.config import DATA, EXPORTS, MANUAL_MINUTES_PER_DOC, ROOT, STORE, UPLOADS

app = FastAPI(title="Vigil")
app.middleware("http")(access.gate)
WEB = ROOT / "web"
app.mount("/static", StaticFiles(directory=WEB), name="static")

REQS = json.loads((DATA / "demo" / "requests.json").read_text(encoding="utf-8"))
REG = json.loads((DATA / "registry.json").read_text(encoding="utf-8"))
from vigil import clients as clientsmod


class _Clients:
    """Demo clients from the registry plus the ones the firm created, always read fresh."""
    def _d(self):
        return {c["id"]: c for c in clientsmod.all_clients()}

    def get(self, k, d=None):
        return self._d().get(k, d)

    def __contains__(self, k):
        return k in self._d()

    def values(self):
        return self._d().values()


CLIENTS = _Clients()
RUNS = {}   # case_id -> {"running": bool, "steps": [...], "error": str|None}


# ------------------------------------------------------------------ helpers
def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def start_agent(case_id):
    run = RUNS.setdefault(case_id, {"running": False, "steps": [], "error": None})
    if run["running"]:
        return
    run.update(running=True, error=None)
    run["steps"].append({"t": time.time(), "msg": "Agent démarré"})

    def go():
        h0, m0, t0 = llm.CACHE_STATS["hits"], llm.CACHE_STATS["misses"], time.time()
        try:
            wf.run(case_id, progress=lambda m: run["steps"].append({"t": time.time(), "msg": m}))
        except Exception as e:  # keep the server alive
            run["error"] = scrub(f"{type(e).__name__}: {e}")
        finally:
            run["running"] = False
            # honest UI: was this run answered by the models now, or replayed from the recorded answers?
            hits, misses = llm.CACHE_STATS["hits"] - h0, llm.CACHE_STATS["misses"] - m0
            if hits or misses:
                audit.log(case_id, "system", "agent_run_finished", {
                    "recorded_answers_replayed": hits, "live_model_calls": misses,
                    "seconds": round(time.time() - t0, 1)})
    threading.Thread(target=go, daemon=True).start()


def maybe_reveal(obj, reveal):
    return masking.unmask_obj(obj) if reveal else obj


_REVEAL_SEEN = {}          # (who, screen) -> last time it was written to the audit log
REVEAL_LOG_EVERY = 600     # seconds: one entry per screen per accountant while real names stay visible


def log_reveal(request: Request, reveal, screen, case_id=None):
    """Showing real names and tax IDs is written to the audit log, by the server, so the page cannot skip it."""
    if not reveal:
        return
    who = access.staff_name(request, "") or "comptable (sans connexion)"
    key, now = (who, screen), time.time()
    if now - _REVEAL_SEEN.get(key, 0) < REVEAL_LOG_EVERY:
        return
    _REVEAL_SEEN[key] = now
    audit.log(case_id, who, "identities_revealed", {"screen": screen, "by": who, "local": access.is_local(request)})


def case_summary(c):
    intake = db.jload(c["intake_json"], {})
    docs = db.get_docs(c["id"])
    return {"id": c["id"], "created_at": c["created_at"], "client_id": c["client_id"],
            "client_name": CLIENTS.get(c["client_id"], {}).get("name", c["client_id"]),
            "channel": c["channel"], "status": c["status"], "tier": c["tier"],
            "request_type": intake.get("request_type"), "language": intake.get("language"),
            "period": intake.get("period"), "summary": intake.get("summary_fr"),
            "preview": (c["request_masked"] or "")[:140], "n_docs": len(docs),
            "n_quarantined": sum(d["quarantined"] for d in docs),
            "running": RUNS.get(c["id"], {}).get("running", False)}


def need_case(cid):
    c = db.get_case(cid)
    if not c:
        raise HTTPException(404, "Dossier inconnu")
    return c


def policy(fn, cid, *a):
    """Every case action: unknown case -> 404, already done / changed after signature -> 409, refused -> 403."""
    need_case(cid)
    try:
        return fn(cid, *a)
    except wf.ConflictError as e:
        raise HTTPException(409, str(e))
    except wf.PolicyError as e:
        raise HTTPException(403, str(e))


_HOME = str(Path.home())


def scrub(s):
    """Never return an absolute path or the Windows user name."""
    if not isinstance(s, str):
        return s
    return s.replace(str(ROOT) + "\\", "").replace(str(ROOT), ".").replace(_HOME, "~")


# ------------------------------------------------------------------ pages
@app.get("/", response_class=HTMLResponse)
def welcome():
    return (WEB / "welcome.html").read_text(encoding="utf-8")


@app.get("/cabinet", response_class=HTMLResponse)
def cockpit():
    return (WEB / "index.html").read_text(encoding="utf-8")


@app.get("/pitch", response_class=HTMLResponse)
def pitch():
    return (WEB / "pitch.html").read_text(encoding="utf-8")


@app.get("/portal", response_class=HTMLResponse)
def portal():
    return (WEB / "portal.html").read_text(encoding="utf-8")


@app.get("/login", response_class=HTMLResponse)
def login(next: str = "", space: str = "cabinet"):
    if access.LOGIN:
        return access.space_login_page("client" if space == "client" else "staff", next)
    if not access.ENABLED:
        return RedirectResponse("/", 303)
    return access.login_page(next or "/")


@app.get("/logout")
def logout(space: str = "cabinet"):
    s = "client" if space == "client" else "staff"
    resp = RedirectResponse(access.login_url(s, "/client" if s == "client" else "/cabinet"), 303)
    resp.delete_cookie(access.SPACE_COOKIE[s])
    if access.LOGIN:
        audit.log(None, "client" if s == "client" else "accountant", "signed_out", {"space": s})
    return resp


@app.get("/api/me")
def me(request: Request):
    staff, client = getattr(request.state, "staff", None), getattr(request.state, "client", None)
    return {"login": access.LOGIN, "name": staff, "client_id": client}


@app.get("/api/access/codes")
def access_codes(request: Request):
    """The firm hands each client their personal code. Cockpit only, and only on the firm's computer."""
    if not access.LOGIN:
        return {"login": False, "codes": []}
    if not access.is_local(request):
        raise HTTPException(403, "Codes visibles seulement sur l’ordinateur du cabinet")
    return {"login": True, "staff_user": access.STAFF_USER,
            "codes": [{"id": c["id"], "name": c["name"], "code": access.client_code(c["id"])} for c in CLIENTS.values()]}


@app.post("/api/login")
def do_login(request: Request, code: str = Form(""), next: str = Form("/"), user: str = Form(""),
             password: str = Form(""), space: str = Form("staff")):
    if access.LOGIN:
        s = "client" if space == "client" else "staff"
        if not access.check_login(s, user, password, {c["id"] for c in CLIENTS.values()}):
            time.sleep(1)  # slows down guessing
            audit.log(None, "system", "login_refused", {"space": s, "user_sha256": audit.sha256(user.strip().lower())})
            return access.space_login_page(s, next, "Identifiant ou mot de passe incorrect", user)
        subject = user.strip().upper() if s == "client" else access.STAFF_USER
        default = "/client" if s == "client" else "/cabinet"
        dest = next if next.startswith("/") and not next.startswith("//") and next != "/" else default
        audit.log(None, "client" if s == "client" else "accountant", "signed_in",
                  {"space": s, "who": subject if s == "client" else access.STAFF_NAME})
        resp = RedirectResponse(dest, 303)
        secure = (request.headers.get("x-forwarded-proto") or request.url.scheme) == "https"
        resp.set_cookie(access.SPACE_COOKIE[s], access.session_token(s, subject), max_age=12 * 3600,
                        httponly=True, samesite="lax", secure=secure)
        return resp
    r = access.role_for_code(code)
    if not r:
        time.sleep(1)  # slows down guessing
        return access.login_page(next, "Code incorrect")
    dest = next if next.startswith("/") and not next.startswith("//") else "/"
    if r == "client":
        dest = "/portal"
    return access.set_cookie(RedirectResponse(dest, 303), r, request)


# ------------------------------------------------------------------ status
@app.get("/api/status")
def status(request: Request):
    st = llm.status()
    seats = council.roster()
    st = {**st, "council": [{"seat": s["name"], "model": s["model"], "wanted": s["wanted"]} for s in seats]}
    return {**st, "portal_url": access.portal_link(request, lan_ip()), "access_code": access.ENABLED,
            "engine": (f"Local AI · {st['model']}" if st["online"] and st["local"]
                       else f"AI · {st['model']}" if st["online"] else "Local rules engine")}


@app.get("/api/security")
def security_checks():
    return selfcheck.run()


@app.get("/api/llm-usage")
def llm_usage():
    return {"total": len(llm.USAGE), "recent": llm.USAGE[-60:]}


@app.get("/api/qr")
def qr(request: Request):
    img = qrcode.make(access.portal_link(request, lan_ip()))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


@app.get("/api/clients")
def clients(request: Request):
    own = access.client_of(request)
    return [c for c in CLIENTS.values() if not own or c["id"] == own]


class NewClient(BaseModel):
    reviewer: str
    name: str
    mf: str = ""
    contact: str = ""
    email: str = ""
    phone: str = ""
    lang: str = "fr"
    sector: str = ""


@app.post("/api/clients")
def create_client(request: Request, body: NewClient):
    try:
        return clientsmod.create(access.staff_name(request, body.reviewer), body.model_dump() if hasattr(body, "model_dump") else body.dict())
    except clientsmod.ClientError as e:
        raise HTTPException(400, str(e))


# ------------------------------------------------------------------ chat between the firm and its clients
class ChatIn(BaseModel):
    body: str
    reviewer: str = ""


@app.get("/api/chat")
def chat_list():
    return clientsmod.conversations()


@app.get("/api/chat/{client_id}")
def chat_get(client_id: str):
    if client_id not in CLIENTS:
        raise HTTPException(404)
    return {"client": CLIENTS.get(client_id), "messages": clientsmod.messages(client_id, "accountant")}


@app.post("/api/chat/{client_id}")
def chat_post(request: Request, client_id: str, body: ChatIn):
    try:
        clientsmod.send(client_id, "accountant", access.staff_name(request, body.reviewer), body.body)
    except clientsmod.ClientError as e:
        raise HTTPException(403, str(e))
    return {"ok": True}


@app.get("/api/portal/{client_id}/chat")
def portal_chat_get(client_id: str, peek: int = 0):
    if client_id not in CLIENTS:
        raise HTTPException(404)
    if peek:
        return {"unread": clientsmod.unread_for_client(client_id)}
    return {"messages": clientsmod.messages(client_id, "client")}


@app.post("/api/portal/{client_id}/chat")
def portal_chat_post(client_id: str, body: ChatIn):
    try:
        clientsmod.send(client_id, "client", "client", body.body)
    except clientsmod.ClientError as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.get("/api/demo")
def demo_list():
    return REQS


# ------------------------------------------------------------------ cases
@app.post("/api/demo/{rid}")
def demo_receive(rid: str):
    r = next((x for x in REQS if x["id"] == rid), None)
    if not r:
        raise HTTPException(404)
    cid = wf.create_case(r["client_id"], r["channel"], r["text"])
    for f in r["files"]:
        wf.add_document(cid, f, (DATA / "demo" / f).read_bytes())
    start_agent(cid)
    return {"case_id": cid}


@app.post("/api/cases")
async def create_case(request: Request, client_id: str = Form(...), text: str = Form(""), channel: str = Form("portal"),
                      files: Optional[List[UploadFile]] = File(None)):
    own = access.client_of(request)
    if own and client_id != own:
        raise HTTPException(403, "Cet espace appartient à un autre client.")
    if client_id not in CLIENTS:
        raise HTTPException(400, "unknown client")
    if not text.strip() and not files:
        raise HTTPException(400, "empty request")
    cid = wf.create_case(client_id, channel, text or "(documents envoyés sans message)")
    for f in files or []:
        wf.add_document(cid, Path(f.filename).name, await f.read())
    start_agent(cid)
    return {"case_id": cid}


@app.get("/api/cases")
def list_cases(request: Request, reveal: int = 0):
    log_reveal(request, reveal, "cases")
    out = [case_summary(c) for c in db.list_cases()]
    if not reveal:
        for o in out:
            o["client_name"] = masking.mask(o["client_name"])[0]
    return maybe_reveal(out, reveal)


@app.get("/api/cases/{cid}")
def get_case(request: Request, cid: str, reveal: int = 0):
    need_case(cid)
    log_reveal(request, reveal, "case:" + cid, cid)
    wf.enforce_signature(cid)      # workpaper changed after signature -> back to review, before anything is shown
    c = db.get_case(cid)
    docs = []
    for d in db.get_docs(cid):
        docs.append({"id": d["id"], "filename": d["filename"], "doc_type": d["doc_type"], "sha256": d["sha256"],
                     "quarantined": bool(d["quarantined"]), "extraction": db.jload(d["extraction_json"], {}),
                     "security": db.jload(d["security_json"], {}), "masked_text": d["masked_text"],
                     "raw_text": d["raw_text"] if reveal else None,
                     "is_image": Path(d["filename"]).suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".bmp")})
        if not reveal and docs[-1]["security"].get("findings"):
            for f in docs[-1]["security"]["findings"]:
                f["evidence"] = masking.mask(f.get("evidence", ""))[0]
    draft = db.jload(c["draft_json"], {})
    summ = case_summary(c)
    if not reveal:
        summ["client_name"] = masking.mask(summ["client_name"])[0]
    body = {
        "summary": summ,
        "request_text": c["request_text"] if reveal else c["request_masked"],
        "request_masked": c["request_masked"], "request_raw": c["request_text"] if reveal else None,
        "intake": db.jload(c["intake_json"], {}), "documents": docs,
        "checks": db.jload(c["checks_json"], {}), "workpaper": db.jload(c["workpaper_json"]),
        "draft": draft, "tier": c["tier"], "tier_reasons": db.jload(c["tier_reasons"], []),
        "missing": db.jload(c["missing_json"], []), "doc_request_draft": c["doc_request_draft"],
        "doc_request_sent_at": c["doc_request_sent_at"],
        "reply": c["reply_final"] or masking.unmask(draft.get("client_reply", "")),
        "reviewer": c["reviewer"], "rationale": c["rationale"], "decided_at": c["decided_at"],
        "events": [{**e, "details": json.loads(e["details"])} for e in audit.events(cid)],
        "run": RUNS.get(cid, {"running": False, "steps": [], "error": None}),
        "has_followup": any(r["followup_files"] and set(r["files"]) <= {d["filename"] for d in docs}
                            for r in REQS),
        "exported": (EXPORTS / f"{cid}_workpaper.json").exists(),
        "exported_csv": (EXPORTS / f"{cid}_workpaper.csv").exists(),
        "integrity": workpaper_integrity(c),
        "thread": wf.thread(cid), "checklist": wf.checklist(c),
    }
    out = maybe_reveal(body, reveal)
    out["reply"] = body["reply"]          # the reply editor always shows what the client will receive
    return out


def workpaper_integrity(c):
    """Signed version vs what is in the database now. A mismatch means someone edited it after signature."""
    sig = next((e for e in reversed(audit.events(c["id"])) if e["action"] == "case_approved"), None)
    if not sig:
        return None
    d = json.loads(sig["details"]) if isinstance(sig["details"], str) else sig["details"]
    signed = d.get("workpaper_sha256")
    current = wf.workpaper_hash(c["workpaper_json"])
    return {"version": d.get("workpaper_version", 1), "signed_sha256": signed, "current_sha256": current,
            "match": bool(signed) and signed == current, "signed_at": sig["ts"], "signed_by": sig["actor"]}


@app.get("/api/database")
def database(request: Request, table: Optional[str] = None, reveal: int = 0):
    log_reveal(request, reveal, "database")
    out = insights.database(table, bool(reveal))
    out["path"] = "store/vigil.db"
    for row in (out.get("selected") or {}).get("rows") or []:
        if isinstance(row, dict) and isinstance(row.get("path"), str):
            row["path"] = Path(row["path"]).name
    return out


@app.get("/api/cases/{cid}/privacy-check")
def privacy_check(cid: str):
    r = insights.privacy_check(cid)
    if not r:
        raise HTTPException(404)
    return r


@app.post("/api/cases/{cid}/tamper-workpaper")
def tamper_workpaper(cid: str):
    need_case(cid)
    return {"ok": wf.tamper_workpaper_for_demo(cid)}


@app.get("/api/cases/{cid}/run")
def run_state(cid: str):
    c = db.get_case(cid)
    return {"status": c["status"] if c else None, **RUNS.get(cid, {"running": False, "steps": [], "error": None})}


@app.post("/api/cases/{cid}/documents")
async def add_docs(cid: str, files: List[UploadFile] = File(...)):
    need_case(cid)
    for f in files:
        wf.add_document(cid, Path(f.filename).name, await f.read())
    start_agent(cid)
    return {"ok": True}


@app.post("/api/cases/{cid}/simulate-reply")
def simulate_reply(cid: str):
    names = {d["filename"] for d in db.get_docs(cid)}
    r = next((x for x in REQS if x["followup_files"] and set(x["files"]) <= names), None)
    if not r:
        raise HTTPException(400, "no demo follow-up for this case")
    for f in r["followup_files"]:
        wf.add_document(cid, f, (DATA / "demo" / f).read_bytes(), actor="client")
    start_agent(cid)
    return {"ok": True}


class DocReq(BaseModel):
    reviewer: str
    message: str


@app.post("/api/cases/{cid}/doc-request/approve")
def approve_doc_request(request: Request, cid: str, body: DocReq):
    policy(wf.approve_doc_request, cid, access.staff_name(request, body.reviewer), body.message)
    return {"ok": True}


class Decision(BaseModel):
    reviewer: str
    decision: str
    rationale: str = ""
    reply: str = ""


@app.post("/api/cases/{cid}/decide")
def decide(request: Request, cid: str, body: Decision):
    policy(wf.decide, cid, access.staff_name(request, body.reviewer), body.decision, body.rationale, body.reply)
    return {"ok": True}


class Actor(BaseModel):
    reviewer: str


@app.post("/api/cases/{cid}/send")
def send(request: Request, cid: str, body: Actor):
    policy(wf.send_reply, cid, access.staff_name(request, body.reviewer))
    return {"ok": True}


class StaffMsg(BaseModel):
    reviewer: str
    body: str


@app.post("/api/cases/{cid}/message")
def staff_message(request: Request, cid: str, body: StaffMsg):
    policy(wf.accountant_message, cid, access.staff_name(request, body.reviewer), body.body)
    return {"ok": True}


@app.post("/api/cases/{cid}/export")
def export(request: Request, cid: str, body: Actor):
    p = policy(wf.export, cid, access.staff_name(request, body.reviewer))
    return {"ok": True, "file": p.name}


@app.post("/api/cases/{cid}/export-csv")
def export_csv(request: Request, cid: str, body: Actor):
    p = policy(wf.export_csv, cid, access.staff_name(request, body.reviewer))
    return {"ok": True, "file": p.name}


@app.get("/api/cases/{cid}/export-file")
def export_file(cid: str, fmt: str = "json"):
    p = EXPORTS / f"{cid}_workpaper.{'csv' if fmt == 'csv' else 'json'}"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, filename=p.name, media_type="text/csv; charset=utf-8" if fmt == "csv" else None)


class Ask(BaseModel):
    question: str
    history: list = []


@app.post("/api/cases/{cid}/ask")
def ask(cid: str, body: Ask):
    c = db.get_case(cid)
    if not c:
        raise HTTPException(404)
    docs = db.get_docs(cid)
    names = {d["id"]: d["filename"] for d in docs}
    checks = db.jload(c["checks_json"], {})
    ctx = {"intake": {k: v for k, v in db.jload(c["intake_json"], {}).items() if not k.startswith("_")},
           "status": c["status"], "tier": c["tier"], "tier_reasons": db.jload(c["tier_reasons"], []),
           "documents": [{"file": d["filename"], "type": d["doc_type"], "quarantined": bool(d["quarantined"]),
                          "fields": {k: v.get("value") for k, v in db.jload(d["extraction_json"], {}).get("fields", {}).items()
                                     if isinstance(v, dict)},
                          "security": [f["rule"] for f in db.jload(d["security_json"], {}).get("findings", [])]}
                         for d in docs],
           "checks": {names.get(k, k): v for k, v in checks.get("doc_checks", {}).items()},
           "maker_vs_checker": checks.get("compare"), "checker_objections": checks.get("critic", {}).get("issues"),
           "review_council": {"memo": (checks.get("council") or {}).get("chair", {}).get("memo"),
                              "tally": (checks.get("council") or {}).get("tally"),
                              "votes": [{k: m.get(k) for k in ("name", "final", "key_point", "objections")}
                                        for m in (checks.get("council") or {}).get("members", [])]},
           "workpaper": db.jload(c["workpaper_json"]), "missing_documents": db.jload(c["missing_json"], [])}
    q_masked = masking.mask(body.question)[0]
    hist = [{"role": h["role"], "content": masking.mask(h["content"])[0]} for h in body.history[-6:]
            if h.get("role") in ("user", "assistant")]
    answer, engine = agents.ask(ctx, hist + [{"role": "user", "content": q_masked}])
    audit.log(cid, "accountant", "asked_vigil", {"question_sha256": audit.sha256(body.question), "engine": engine})
    return {"answer": masking.unmask(answer), "engine": engine}


@app.get("/api/docs/{did}/file")
def doc_file(did: str):
    with db.conn() as c:
        r = c.execute("SELECT path, filename FROM documents WHERE id=?", (did,)).fetchone()
    if not r:
        raise HTTPException(404)
    return FileResponse(r["path"], headers={"Content-Disposition": f'inline; filename="{r["filename"]}"'})


@app.get("/api/docs/{did}/evidence")
def doc_evidence(did: str, field: str):
    """The invoice region a field was read from, highlighted. The quote is unmasked locally, never sent anywhere."""
    with db.conn() as c:
        r = c.execute("SELECT path, extraction_json FROM documents WHERE id=?", (did,)).fetchone()
    if not r:
        raise HTTPException(404)
    f = ((db.jload(r["extraction_json"], {}) or {}).get("fields") or {}).get(field) or {}
    hit = pdf_tools.evidence_png(r["path"], masking.unmask(f.get("quote") or ""))
    if not hit:
        raise HTTPException(404, "Zone introuvable")
    return Response(hit[0], media_type="image/png", headers={"X-Page": str(hit[1]), "Cache-Control": "max-age=600"})


# ------------------------------------------------------------------ portal (client side)
@app.get("/api/portal/{client_id}")
def portal_cases(client_id: str):
    out = []
    with db.conn() as c:
        for cs in c.execute("SELECT * FROM cases WHERE client_id=? ORDER BY created_at DESC", (client_id,)):
            msgs = [dict(m) for m in c.execute(
                "SELECT kind, body, sent_at, sent_by FROM outbox WHERE case_id=? ORDER BY id", (cs["id"],))]
            told = any(m["kind"] in ("client_reply", "decision_rejected") for m in msgs)
            label = {"received": "Reçue", "awaiting_documents": "Pièces manquantes",
                     "pending_review": "En revue par votre comptable",
                     "approved": "Acceptée" if told else "Décision signée, message en préparation",
                     "rejected": "Refusée" if told else "Décision signée, message en préparation",
                     "exported": "Acceptée et traitée"}.get(cs["status"], cs["status"])
            out.append({"id": cs["id"], "created_at": cs["created_at"], "status": cs["status"], "label": label,
                        "decided": told, "text": cs["request_text"][:200], "messages": msgs,
                        "thread": wf.thread(cs["id"]), "checklist": wf.checklist(cs),
                        "running": RUNS.get(cs["id"], {}).get("running", False)})
    return out


class ClientMsg(BaseModel):
    body: str


class AssistQ(BaseModel):
    question: str
    history: list = []


@app.post("/api/portal/{client_id}/cases/{cid}/assistant")
def portal_assistant(client_id: str, cid: str, body: AssistQ):
    c = db.get_case(cid)
    if not c or c["client_id"] != client_id:
        raise HTTPException(404)
    return policy(wf.client_assist, cid, client_id, body.question, body.history)


@app.get("/client", response_class=HTMLResponse)
def client_page():
    return (WEB / "portal.html").read_text(encoding="utf-8")


@app.post("/api/portal/{client_id}/cases/{cid}/messages")
def portal_question(client_id: str, cid: str, body: ClientMsg):
    c = db.get_case(cid)
    if not c or c["client_id"] != client_id:
        raise HTTPException(404)
    policy(wf.client_question, cid, client_id, body.body)
    return {"ok": True}


@app.post("/api/portal/{client_id}/cases/{cid}/documents")
async def portal_add_docs(client_id: str, cid: str, files: List[UploadFile] = File(...)):
    c = db.get_case(cid)
    if not c or c["client_id"] != client_id:
        raise HTTPException(404)
    if c["status"] in ("approved", "exported"):
        raise HTTPException(409, "Demande déjà acceptée : envoyez une nouvelle demande")
    for f in files:
        wf.add_document(cid, Path(f.filename).name, await f.read(), actor="client")
    if c["status"] == "rejected":
        # corrected documents after a refusal: the request goes back to the agents, then to a new signature
        db.update_case(cid, status="received", reviewer=None, rationale=None, reply_final=None, decided_at=None)
        audit.log(cid, "client", "case_reopened_by_client", {"after": "rejected", "files": len(files)})
    start_agent(cid)
    return {"ok": True}


# ------------------------------------------------------------------ audit / dashboard / eval
@app.get("/api/audit")
def audit_list(request: Request, reveal: int = 0):
    log_reveal(request, reveal, "audit")
    evs = [{**e, "details": json.loads(e["details"])} for e in audit.events()]
    return maybe_reveal(list(reversed(evs)), reveal)


@app.post("/api/audit/verify")
def audit_verify():
    ok, bad, n = audit.verify()
    return {"ok": ok, "bad_id": bad, "n": n}


@app.post("/api/audit/tamper/{eid}")
def audit_tamper(eid: int):
    return {"ok": audit.tamper_for_demo(eid)}


@app.get("/api/dashboard")
def dashboard():
    cases = db.list_cases()
    with db.conn() as c:
        docs = [dict(r) for r in c.execute("SELECT * FROM documents")]
        n_events = c.execute("SELECT COUNT(*) n FROM audit").fetchone()["n"]
        sent = c.execute("SELECT COUNT(*) n FROM outbox").fetchone()["n"]
    errors = 0
    rule_counts = {}
    for cs in cases:
        for rs in db.jload(cs["checks_json"], {}).get("doc_checks", {}).values():
            for r in rs:
                if r["status"] in ("fail", "abstain"):
                    errors += 1
                    rule_counts[r["rule"]] = rule_counts.get(r["rule"], 0) + 1
    deadlines = []
    for cs in cases:
        wp = db.jload(cs["workpaper_json"])
        if wp and wp.get("deadline") and wp.get("net_vat_payable") is not None:
            deadlines.append({"client": masking.mask(CLIENTS.get(cs["client_id"], {}).get("name", ""))[0],
                              "case_id": cs["id"], "what": f"TVA {wp['period']}", "date": wp["deadline"],
                              "amount": wp["net_vat_payable"], "status": cs["status"]})
    by_status = {}
    for cs in cases:
        by_status[cs["status"]] = by_status.get(cs["status"], 0) + 1
    processed = sum(1 for d in docs if d["extraction_json"])
    return {"cases": len(cases), "by_status": by_status, "documents": processed,
            "quarantined": sum(d["quarantined"] for d in docs), "errors_caught": errors,
            "rule_counts": rule_counts, "awaiting_approval": by_status.get("pending_review", 0),
            "messages_sent": sent, "audit_events": n_events,
            "minutes_saved": processed * MANUAL_MINUTES_PER_DOC, "minutes_per_doc": MANUAL_MINUTES_PER_DOC,
            "deadlines": sorted(deadlines, key=lambda d: d["date"]),
            "activity": [{**e, "details": None} for e in list(reversed(audit.events()))[:12]]}


@app.get("/api/client-files")
def client_files(request: Request, reveal: int = 0):
    log_reveal(request, reveal, "clients")
    return insights.clients(clientsmod.all_clients(), bool(reveal))


@app.get("/api/approvals")
def approvals(request: Request, reveal: int = 0):
    log_reveal(request, reveal, "approvals")
    return maybe_reveal(insights.approvals(), reveal)


@app.get("/api/analytics")
def analytics():
    return insights.analytics()


@app.get("/api/settings")
def settings_get():
    return insights.settings(council.roster())


@app.post("/api/cache/clear")
def cache_clear():
    n = insights.clear_cache()
    audit.log(None, "accountant", "cache_cleared", {"entries": n})
    return {"cleared": n}


@app.get("/api/eval")
def eval_get():
    p = STORE / "eval_results.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


@app.post("/api/eval/run")
def eval_run():
    from vigil import evaluate
    return evaluate.run(progress=lambda m: None)


@app.post("/api/reset")
def reset():
    """Demo rehearsal: wipe cases, documents, audit and pseudonyms (keeps the model answer cache)."""
    with db.conn() as c:
        for t in ("cases", "documents", "ledger", "outbox", "pseudonyms", "client_messages", "chat", "clients", "quarantine"):
            c.execute(f"DELETE FROM {t}")
    audit.reset_chain("accountant", "réinitialisation de la démonstration")
    for d in (UPLOADS, EXPORTS):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True, exist_ok=True)
    RUNS.clear()
    return {"ok": True}


def _startup_checks(port):
    """Clear, specific messages instead of stack traces. Returns the host to bind, or exits."""
    import subprocess
    import sys
    if access.PUBLIC and not access.REMOTE_ALLOWED:
        sys.exit("Refus de démarrer : VIGIL_PUBLIC=1 demande une connexion. Définissez VIGIL_STAFF_PASSWORD (ou les "
                 "codes VIGIL_ACCESS_CODE et VIGIL_PORTAL_CODE) dans .env, ou retirez VIGIL_PUBLIC.")
    host = "0.0.0.0" if access.REMOTE_ALLOWED else "127.0.0.1"
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((host, port))
    except OSError:
        sys.exit(f"Le port {port} est déjà utilisé : Vigil tourne peut-être déjà (ouvrez http://localhost:{port}), "
                 f"sinon fermez l’autre programme qui utilise ce port.")
    finally:
        s.close()
    try:
        import numpy  # noqa: F401
    except ImportError:
        print("Attention : numpy manquant, les photos ne pourront pas être lues (pip install -r requirements.txt)")
    st = llm.status(force=True)
    if not st["online"]:
        print(f"Attention : serveur de modèles injoignable ou {st['model']} absent ; le moteur de règles local prend "
              f"le relais (ollama serve, puis ollama pull {st['model']}).")
    else:
        for m in {st["model"], st.get("vision_model")} | {x["wanted"] for x in council.roster()}:
            if m and not llm.installed(m):
                print(f"Attention : modèle {m} absent (ollama pull {m}).")
    try:
        tl = subprocess.run(["tasklist", "/FI", "IMAGENAME eq cloudflared.exe"], capture_output=True, text=True, timeout=5)
        if "cloudflared" in tl.stdout.lower() and not access.REMOTE_ALLOWED:
            print("Attention : un tunnel cloudflared tourne, mais l’accès distant est désactivé : "
                  "toute requête qui passe par lui sera refusée (403).")
    except Exception:
        pass
    return host


if __name__ == "__main__":
    PORT = 8000
    HOST = _startup_checks(PORT)
    if access.REMOTE_ALLOWED:
        print(f"Vigil: http://localhost:{PORT} (cabinet: /cabinet, client: /client)   phone portal: http://{lan_ip()}:{PORT}/portal")
    else:
        print(f"Vigil: http://localhost:{PORT} (cabinet: /cabinet, client: /client). Accessible from this computer only "
              f"(remote access: access codes in .env + VIGIL_PUBLIC=1)")
    fp = selfcheck.model_fingerprints()
    if fp:
        audit.log(None, "system", "engine_started", {"models": fp, "agent_version": "vigil-0.3"})
    if access.LOGIN:
        print(f"Login: ON  · cabinet: {access.STAFF_USER} + VIGIL_STAFF_PASSWORD · clients: id + code (Paramètres > Connexion)")
    else:
        print("Access codes: " + ("ON (VIGIL_ACCESS_CODE / VIGIL_PORTAL_CODE in .env)" if access.ENABLED
                                  else "OFF (set VIGIL_STAFF_PASSWORD in .env before opening a public link)"))
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
