"""Access control for a server reachable from the internet (tunnel).

Two roles:
  staff   — the accountant's cockpit, every API (VIGIL_ACCESS_CODE)
  client  — the client portal only: list clients, see own requests, send a request (VIGIL_PORTAL_CODE)
A signed cookie keeps the session. Local scripts can send the staff code in the X-Vigil-Code header.
Portal writes are rate-limited per IP so a public link cannot flood the local GPU.
"""
import hashlib
import hmac
import os
import time
from collections import defaultdict, deque
from html import escape
from urllib.parse import quote

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from .config import ACCESS_CODE, LOGIN_SECRET, PORTAL_CODE, STAFF_NAME, STAFF_PASSWORD, STAFF_USER

COOKIE = "vigil_access"
ENABLED = bool(ACCESS_CODE)
_SECRET = hashlib.sha256(f"vigil|{ACCESS_CODE}|{PORTAL_CODE}".encode()).digest()
PORTAL_WRITES_PER_10_MIN = 6
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
_writes = defaultdict(deque)


def _token(role):
    return role + "." + hmac.new(_SECRET, role.encode(), hashlib.sha256).hexdigest()[:32]


def _same(a, b):
    return bool(a) and bool(b) and hmac.compare_digest(a.strip().encode(), b.strip().encode())


def role_for_code(code):
    if _same(code, ACCESS_CODE):
        return "staff"
    if _same(code, PORTAL_CODE):
        return "client"
    return None


def role(request: Request):
    if _same(request.headers.get("x-vigil-code", ""), ACCESS_CODE):
        return "staff"
    tok = request.cookies.get(COOKIE, "")
    for r in ("staff", "client"):
        if hmac.compare_digest(tok, _token(r)):
            return r
    return None


def client_ip(request: Request):
    return request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "?")


def base_url(request: Request, lan_ip):
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
    if not host or host.startswith(("localhost", "127.0.0.1")):
        return f"http://{lan_ip}:8000"
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme
    return f"{proto}://{host}"


def portal_link(request: Request, lan_ip):
    url = base_url(request, lan_ip) + "/portal"
    return url + (f"?k={quote(PORTAL_CODE)}" if ENABLED and PORTAL_CODE else "")


def set_cookie(resp, r, request: Request):
    secure = (request.headers.get("x-forwarded-proto") or request.url.scheme) == "https"
    resp.set_cookie(COOKIE, _token(r), max_age=7 * 24 * 3600, httponly=True, samesite="lax", secure=secure)
    return resp


def _portal_path(request: Request):
    p, m = request.url.path, request.method
    return (p in ("/portal", "/client") or (p == "/api/clients" and m == "GET") or p.startswith("/api/portal/")
            or (p == "/api/cases" and m == "POST"))


# ------------------------------------------------------------------ network exposure
PUBLIC = os.environ.get("VIGIL_PUBLIC", "").strip() == "1"
REMOTE_ALLOWED = PUBLIC and (ENABLED or bool(STAFF_PASSWORD))   # LAN or tunnel: the flag AND a login or access codes
_LOOPBACK = {"127.0.0.1", "::1", "localhost"}
_PROXY_HEADERS = ("cf-connecting-ip", "cf-ray", "x-forwarded-for", "x-forwarded-host", "forwarded")


def is_local(request: Request):
    """A request typed on this laptop. A tunnel (cloudflared) also connects from 127.0.0.1, so any proxy header
    means the caller is somewhere else."""
    host = request.client.host if request.client else ""
    return host in _LOOPBACK and not any(h in request.headers for h in _PROXY_HEADERS)


def destructive(request: Request):
    p = request.url.path
    return request.method == "POST" and (
        p in ("/api/reset", "/api/cache/clear", "/api/eval/run") or p.startswith("/api/audit/tamper/")
        or (p.startswith("/api/cases/") and p.endswith("/tamper-workpaper")))


def _wants_reveal(request: Request):
    return request.query_params.get("reveal", "0") not in ("", "0", "false")


def _deny(request: Request, status, msg):
    if request.method == "GET" and not request.url.path.startswith("/api/"):
        return HTMLResponse(f"<!DOCTYPE html><meta charset='utf-8'><title>Vigil</title>"
                            f"<p style='font-family:sans-serif;padding:32px'>{escape(msg)}</p>", status)
    return JSONResponse({"detail": msg}, status)


def _rate_limited(request: Request):
    q, now = _writes[client_ip(request)], time.time()
    while q and now - q[0] > 600:
        q.popleft()
    if len(q) >= PORTAL_WRITES_PER_10_MIN:
        return True
    q.append(now)
    return False


# ------------------------------------------------------------------ login per space
# Two separate sessions, so the cockpit (tab 1) and a client's space (tab 2) can be open in the same browser:
#   cockpit -> the accountant's account (VIGIL_STAFF_USER / VIGIL_STAFF_PASSWORD), every cockpit page and API
#   client  -> one account per client: client id + a personal code the firm gives the client; that client only
LOGIN = bool(STAFF_PASSWORD)
_LKEY = hashlib.sha256(f"vigil-login|{LOGIN_SECRET or STAFF_PASSWORD}".encode()).digest()
SPACE_COOKIE = {"staff": "vigil_cabinet", "client": "vigil_client"}
_PUBLIC = ("/", "/login", "/api/login", "/logout", "/favicon.ico")


def _sig(text):
    return hmac.new(_LKEY, text.encode(), hashlib.sha256).hexdigest()[:32]


def client_code(client_id):
    """The client's personal access code, derived from the firm's secret: nothing to store, nothing in the repo."""
    n = int(_sig("client|" + client_id), 16) % 10**8
    return f"{n // 10**4:04d}-{n % 10**4:04d}"


def check_login(space, user, password, client_ids):
    user, password = (user or "").strip(), (password or "").strip()
    if space == "staff":
        return user.lower() == STAFF_USER.lower() and _same(password, STAFF_PASSWORD)
    cid = user.upper()
    return cid in client_ids and _same(password.replace(" ", ""), client_code(cid))


def session_token(space, subject):
    return f"{subject}.{_sig(space + '|' + subject)}"


def session(request: Request, space):
    tok = request.cookies.get(SPACE_COOKIE[space], "")
    subject, _, sig = tok.rpartition(".")
    return subject if subject and hmac.compare_digest(sig, _sig(space + "|" + subject)) else None


def space_of(request: Request):
    """Which space a request belongs to: the client's pages and API, or a shared API called from the client page."""
    p = request.url.path
    if p in ("/portal", "/client") or p.startswith("/api/portal/"):
        return "client"
    if _portal_path(request) or p == "/api/me":
        ref = request.headers.get("referer", "")
        path = ref.split("://", 1)[-1].partition("/")[2]
        if path.startswith(("client", "portal")):
            return "client"
    return "staff"


def login_url(space, next_path):
    return f"/login?space={'client' if space == 'client' else 'cabinet'}&next={quote(next_path)}"


async def _login_gate(request: Request, call_next):
    p = request.url.path
    if p.startswith("/static/") or p in _PUBLIC:
        return await call_next(request)
    if _same(request.headers.get("x-vigil-code", ""), STAFF_PASSWORD) and is_local(request):
        request.state.staff = STAFF_NAME                      # local scripts on the firm's computer
        return await call_next(request)
    space = space_of(request)
    who = session(request, space)
    if who and space == "client":
        parts = p.split("/")
        if p.startswith("/api/portal/") and len(parts) > 3 and parts[3] != who:
            return _deny(request, 403, "Cet espace appartient à un autre client.")
        request.state.client = who
        return await call_next(request)
    if who:
        if _wants_reveal(request) and not is_local(request):
            return _deny(request, 403, "Identifiants réservés à l’ordinateur du cabinet.")
        request.state.staff = STAFF_NAME
        return await call_next(request)
    if request.method == "GET" and not p.startswith("/api/"):
        return RedirectResponse(login_url(space, p), 303)
    return JSONResponse({"detail": "Connexion requise"}, 401)


def staff_name(request: Request, typed=""):
    """With login on, the name on every signature is the signed-in accountant's, never a typed one."""
    return getattr(request.state, "staff", None) or typed if LOGIN else typed


def client_of(request: Request):
    return getattr(request.state, "client", None) if LOGIN else None


async def gate(request: Request, call_next):
    """Applied to every route. Order: who may connect at all, size cap, local-only actions, then codes."""
    local = is_local(request)
    if not local and not REMOTE_ALLOWED:
        return _deny(request, 403, "Accès distant désactivé. Sur l’ordinateur du cabinet : définir VIGIL_ACCESS_CODE "
                                   "et VIGIL_PORTAL_CODE dans .env, puis démarrer avec VIGIL_PUBLIC=1.")
    if request.method == "POST" and int(request.headers.get("content-length") or 0) > MAX_UPLOAD_BYTES:
        return JSONResponse({"detail": "Fichiers trop volumineux (15 Mo maximum)"}, 413)
    if not local and (destructive(request) or _wants_reveal(request)):
        return _deny(request, 403, "Action réservée à l’ordinateur du cabinet.")
    if not local and request.method == "POST" and _portal_path(request) and _rate_limited(request):
        return JSONResponse({"detail": "Trop d'envois, réessayez dans quelques minutes"}, 429)
    if LOGIN:
        return await _login_gate(request, call_next)
    if not ENABLED:
        return await call_next(request)
    p = request.url.path
    if p.startswith("/static/") or p in ("/login", "/api/login", "/favicon.ico"):
        return await call_next(request)
    # Link from the QR code: /portal?k=<portal code> signs the phone in directly
    k = request.query_params.get("k")
    if p == "/portal" and k and role_for_code(k):
        return set_cookie(RedirectResponse("/portal", 303), role_for_code(k), request)
    r = role(request)
    if r == "client" and not _portal_path(request):
        r = None
    if r:
        if _wants_reveal(request) and r != "staff":
            return _deny(request, 403, "Identifiants réservés au comptable.")
        return await call_next(request)
    if request.method == "GET" and not p.startswith("/api/"):
        return RedirectResponse(f"/login?next={quote(p)}", 303)
    return JSONResponse({"detail": "Code d’accès requis"}, 401)


LOGIN_HTML = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Vigil — connexion</title>
<link rel="stylesheet" href="/static/app.css">
<style>body{display:grid;place-items:center;min-height:100vh}form{width:min(340px,calc(100vw - 32px));box-sizing:border-box;padding:28px}
.brand{padding:0;margin-bottom:20px}.err{color:var(--red);font-size:13px;margin-top:8px;min-height:20px}</style></head>
<body><form class="card" method="post" action="/api/login">
<div class="brand"><div class="mark"><svg class="ic" viewBox="0 0 24 24"><path d="M20 6 9 17l-5-5"/></svg></div>
<div><b>Vigil</b> <span>bureau de révision</span></div></div>
<label class="lbl" style="margin-top:0" for="code">Code d’accès</label>
<input class="in" id="code" name="code" type="password" autocomplete="current-password" autofocus>
<input type="hidden" name="next" value="__NEXT__">
<div class="err">__ERR__</div>
<button class="btn primary block" style="margin-top:8px">Se connecter</button>
<div class="faint" style="margin-top:16px">Serveur de démonstration. Toutes les données sont fictives</div>
</form></body></html>"""


SPACE_LOGIN_HTML = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Vigil — __TITLE__</title>
<link rel="stylesheet" href="/static/app.css">
<style>body{display:grid;place-items:center;min-height:100vh;margin:0}form{width:min(380px,calc(100vw - 32px));box-sizing:border-box;padding:28px}
.brand{padding:0;margin-bottom:6px}.space{font-size:20px;font-weight:500;margin:18px 0 4px}.err{color:var(--red);font-size:13px;margin-top:8px;min-height:20px}
.other{margin-top:18px;font-size:13px}.other a{color:var(--ink2)}</style></head>
<body><form class="card" method="post" action="/api/login">
<div class="brand"><div class="mark"><svg class="ic" viewBox="0 0 24 24"><path d="M20 6 9 17l-5-5"/></svg></div>
<div><b>Vigil</b> <span>bureau de révision</span></div></div>
<div class="space">__TITLE__</div><div class="faint">__SUB__</div>
<label class="lbl" for="user">__USER__</label>
<input class="in" id="user" name="user" autocomplete="username" autofocus value="__UVAL__" placeholder="__UPH__">
<label class="lbl" for="password">__PASS__</label>
<input class="in" id="password" name="password" type="password" autocomplete="current-password">
<input type="hidden" name="space" value="__SPACE__"><input type="hidden" name="next" value="__NEXT__">
<div class="err">__ERR__</div>
<button class="btn primary block" style="margin-top:8px">Se connecter</button>
<div class="other"><a href="__OTHER__">__OTHERT__</a> · <a href="/">Accueil</a></div>
<div class="faint" style="margin-top:12px">Démonstration : toutes les données sont fictives</div>
</form></body></html>"""


def space_login_page(space, next_path="", err="", user=""):
    staff = space != "client"
    default = "/cabinet" if staff else "/client"
    safe = next_path if next_path.startswith("/") and not next_path.startswith("//") else default
    vals = {
        "__TITLE__": "Cabinet · connexion" if staff else "Espace client · connexion",
        "__SUB__": "Réservé aux comptables du cabinet" if staff else "Vos demandes, vos pièces et les réponses signées de votre comptable",
        "__USER__": "Identifiant" if staff else "Identifiant client",
        "__UPH__": "" if staff else "ex. CL01",
        "__PASS__": "Mot de passe" if staff else "Code d’accès remis par votre cabinet",
        "__SPACE__": "staff" if staff else "client",
        "__OTHER__": "/login?space=client" if staff else "/login?space=cabinet",
        "__OTHERT__": "Je suis client" if staff else "Je suis comptable",
        "__NEXT__": escape(safe, quote=True), "__ERR__": escape(err), "__UVAL__": escape(user, quote=True),
    }
    html = SPACE_LOGIN_HTML
    for k, v in vals.items():
        html = html.replace(k, v)
    return HTMLResponse(html, 401 if err else 200)


def login_page(next_path="/", err=""):
    safe = next_path if next_path.startswith("/") and not next_path.startswith("//") else "/"
    html = LOGIN_HTML.replace("__NEXT__", escape(safe, quote=True)).replace("__ERR__", escape(err))
    return HTMLResponse(html)
