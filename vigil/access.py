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

from .config import ACCESS_CODE, PORTAL_CODE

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
REMOTE_ALLOWED = PUBLIC and ENABLED          # LAN or tunnel access needs BOTH the flag and access codes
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


def login_page(next_path="/", err=""):
    safe = next_path if next_path.startswith("/") and not next_path.startswith("//") else "/"
    html = LOGIN_HTML.replace("__NEXT__", escape(safe, quote=True)).replace("__ERR__", escape(err))
    return HTMLResponse(html)
