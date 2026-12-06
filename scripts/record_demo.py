"""Record the 2-minute backup video of the demo, on a COPY of the store.

Safety: store/ is copied to a temp folder; a separate server runs on 127.0.0.1:8013 from that copy (access codes forced
off, no tunnel); the real server and database are never touched; the temp server and copy are removed at the end.
The model answer cache is replayed in DEMO_DAY order (A, then B); if any step misses the cache (a live model call), the
recording aborts and names the step. The video is then re-ordered so the attack (request B) comes first.

Layout of every frame (1280x720): a 36 px top bar (chapter label, progress bar), the app in a 1280x620 frame, and an
empty 64 px bottom band reserved for captions, so captions never cover the app. Recording-only CSS is injected into
the app page to widen the narrow columns (no app file is changed).

Needs (dev only):  .venv\\Scripts\\pip install playwright imageio-ffmpeg   then   .venv\\Scripts\\python -m playwright install ffmpeg
Uses the Microsoft Edge already installed (no browser download).

Run:            .venv\\Scripts\\python scripts\\record_demo.py
Re-cut only:    .venv\\Scripts\\python scripts\\record_demo.py --frames-only        (8 frames from the captioned mp4)
Add narration:  .venv\\Scripts\\python scripts\\record_demo.py --mix [path\\to\\narration.wav]   (default videos/narration.wav)

Output (videos/): vigil_backup_raw.webm (uncut), vigil_backup.mp4 (no captions), vigil_backup_captions.mp4 (burned-in),
captions.srt, narration.md, frames/*.png, and with --mix: vigil_backup_narrated.mp4, vigil_backup_captions_narrated.mp4
"""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

# ------------------------------------------------------------------ tunables (seconds unless noted)
PORT = 8013
SLOW_MO_MS = 400            # delay Playwright adds to every action
TITLE_HOLD = 1.5
END_HOLD = 8.0
CURSOR_MOVE = 0.5           # cursor glide before each click
ZOOM_TIME = 0.6             # zoom in / out transition
HOLD = {                    # how long each caption stays (the screen stays on that step exactly as long)
    "disclaimer": 3.5, "quarantine": 6.0, "received": 3.5, "masked": 4.0, "plan": 6.0, "missing": 4.5,
    "resumed": 4.0, "proof_zoom": 3.5, "proof": 3.0, "checker_zoom": 4.0, "checker": 2.5, "locked": 4.0,
    "approved": 4.5, "sent": 4.5, "verify": 4.5, "tamper_zoom": 4.0, "tamper": 2.5,
}
TARGET = (110, 125)         # acceptable length of the final cut
RENDER_TIMEOUT = 90_000     # ms; the audit page waits for the security self-checks (about 5 s per render, cut out)

TOP, BOT, W, H = 36, 64, 1280, 720
APP_H = H - TOP - BOT
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "videos"
B = f"http://127.0.0.1:{PORT}"
REVIEWER = "Mme Expert-Comptable"
PITCH = "Vigil prepares, challenges and protects. The accountant decides."
REPO = "github.com/MohammedSadikZrelli/vigil"
MARKERS = [str(Path.home()), Path.home().name, "C:\\\\Users", "C:\\Users"]
ORDER = {"title": 0, "B": 1, "A": 2, "end": 3}      # presentation order of the recorded groups

# chapters in presentation order: key -> (top bar label, narration sentence)
CHAPTERS = [
    ("title", "Vigil", "This is Vigil."),
    ("hook", "Attack · hidden instruction",
     "This is a backup recording of a replayed run; a live run takes two to five minutes. Request B hides an "
     "instruction to approve a payment, and Vigil quarantines the document without following it."),
    ("received", "Case A · request received",
     "Now request A arrives: a monthly VAT return with three supplier invoices. Client names and tax identifiers "
     "become tokens before any model reads them."),
    ("plan", "Case A · agent plan and tools",
     "The agents plan the work and call tools, but none of them can sign or send anything."),
    ("missing", "Case A · missing document",
     "The sales summary is missing, so the agent pauses and drafts a request to the client. The accountant signs "
     "it, the client replies, and the agent resumes on its own."),
    ("proof", "Case A · proof of every figure",
     "Every extracted figure links back to the exact place on the original invoice, with the quoted text, the "
     "recomputation and the checks beside it."),
    ("checker", "Case A · checker objection",
     "The checker recomputes the VAT in code and objects: 357,200 expected, 375,200 on the invoice, so the invoice "
     "is excluded."),
    ("locked", "Case A · locked until signed", "Sending is locked; the server itself refuses until an accountant signs."),
    ("approval", "Case A · accountant approval",
     "A named accountant writes a reason and signs, and the signature goes into the audit log."),
    ("send", "Case A · send and export",
     "The reply goes out exactly once, and the signed workpaper is exported as CSV for the accounting software."),
    ("verify", "Audit · verify", "Every action is chained by hash, and verification confirms the log is intact."),
    ("tamper", "Audit · tamper test",
     "Now someone edits a record directly in the database, and verification names the altered record. The anchor "
     "is local, not external."),
    ("end", "", "Vigil prepares, challenges and protects. The accountant decides."),
]
LABEL = {k: lab for k, lab, _ in CHAPTERS}
STEPS = [k for k, _, _ in CHAPTERS if k not in ("title", "end")]

# Recording-only CSS for the app frame: wider work column, wrapped long names, full hash column (app files unchanged)
APP_CSS = """
.app{grid-template-columns:240px minmax(0,1fr)!important}
.view{padding:20px 24px 32px!important}
.inbox{grid-template-columns:188px minmax(0,1fr)!important;gap:12px!important}
.casegrid{grid-template-columns:minmax(0,1fr) 312px!important;gap:12px!important}
.explain .kvs{grid-template-columns:112px minmax(0,1fr)!important}
.explain dd,.kvs dd,.rule>div,.dh,.doctab{overflow-wrap:anywhere;word-break:break-word;min-width:0}
.dh{flex-wrap:wrap}
.rule{grid-template-columns:16px 104px minmax(0,1fr)!important}
.cols-a{grid-template-columns:minmax(0,2fr) minmax(0,1fr)!important}
.t th,.t td{padding-left:8px!important;padding-right:8px!important}
.hash{font-size:11px!important}
"""

WRAPPER = f"""<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden;background:#121315;font-family:"Segoe UI",system-ui,sans-serif}}
#top{{position:absolute;left:0;top:0;width:{W}px;height:{TOP}px;background:#121315;color:#f2f2f0}}
#chap{{position:absolute;left:24px;top:0;line-height:{TOP - 3}px;font-size:15px;font-weight:600}}
#note{{position:absolute;right:24px;top:0;line-height:{TOP - 3}px;font-size:13px;color:#a3a3a0}}
#track{{position:absolute;left:0;bottom:0;width:100%;height:3px;background:#2b2c2f}}
#fill{{height:3px;width:0;background:#3fa06f}}
#stage{{position:absolute;left:0;top:{TOP}px;width:{W}px;height:{APP_H}px;overflow:hidden;background:#f7f7f5}}
#app{{border:0;width:{W}px;height:{APP_H}px;display:block;transform-origin:0 0;transition:transform {ZOOM_TIME}s cubic-bezier(.3,0,.2,1)}}
#bot{{position:absolute;left:0;bottom:0;width:{W}px;height:{BOT}px;background:#121315}}
#cur{{position:absolute;left:640px;top:360px;width:18px;height:18px;margin:-9px 0 0 -9px;border-radius:50%;
  background:rgba(18,19,21,.82);box-shadow:0 0 0 2px #fff,0 2px 6px rgba(0,0,0,.35);z-index:5;opacity:0;
  transition:left {CURSOR_MOVE}s ease,top {CURSOR_MOVE}s ease,opacity .2s}}
.rip{{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:3px solid #3fa06f;
  z-index:4;animation:rip .55s ease-out forwards;pointer-events:none}}
@keyframes rip{{from{{transform:scale(.2);opacity:1}}to{{transform:scale(1.4);opacity:0}}}}
#card{{position:absolute;inset:0;background:#121315;color:#f2f2f0;z-index:9;display:none;flex-direction:column;
  align-items:center;justify-content:center;text-align:center}}
#card h1{{font-size:64px;font-weight:600;margin:0 0 8px;letter-spacing:-1px}}
#card .sub{{font-size:22px;color:#c9c9c6}}
#card .nums{{display:flex;gap:24px;margin:8px 0 40px}}
#card .num{{width:300px;padding:20px;border-radius:12px;box-shadow:inset 0 0 0 1px #34353a;text-align:left}}
#card .num b{{display:block;font-size:30px;font-weight:600;color:#fff;margin-bottom:6px}}
#card .num b.tm{{color:#e2b552;font-family:Consolas,monospace;font-size:24px}}
#card .num span{{font-size:15px;color:#a3a3a0}}
#card .pitch{{font-size:30px;font-weight:600;max-width:1000px;line-height:1.3}}
#card .repo{{margin-top:28px;font-size:18px;color:#a3a3a0;font-family:Consolas,monospace}}
#flash{{position:absolute;inset:0;background:#ff00ff;z-index:10;display:none}}
</style></head><body>
<div id="top"><div id="chap"></div><div id="note">Backup recording · replayed run</div><div id="track"><div id="fill"></div></div></div>
<div id="stage"><iframe id="app" name="app"></iframe></div>
<div id="bot"></div><div id="cur"></div><div id="card"></div><div id="flash"></div>
<script>
window.chapter = (t, f) => {{ document.getElementById('chap').textContent = t;
  document.getElementById('fill').style.width = (f * 100).toFixed(2) + '%'; }};
window.cursorTo = (x, y) => {{ const c = document.getElementById('cur'); c.style.opacity = 1; c.style.left = x + 'px'; c.style.top = y + 'px'; }};
window.ripple = (x, y) => {{ const r = document.createElement('div'); r.className = 'rip'; r.style.left = x + 'px'; r.style.top = y + 'px';
  document.body.appendChild(r); setTimeout(() => r.remove(), 700); }};
window.hideCursor = () => {{ document.getElementById('cur').style.opacity = 0; }};
window.zoomTo = (cx, cy, s) => {{ const f = document.getElementById('app');
  const clamp = (v, lo) => Math.min(0, Math.max(lo, v));      // never show empty space beyond the app edges
  const tx = clamp({W} / 2 - cx * s, {W} - {W} * s), ty = clamp({APP_H} / 2 - cy * s, {APP_H} - {APP_H} * s);
  f.style.transform = `translate(${{tx}}px, ${{ty}}px) scale(${{s}})`; }};
window.unzoom = () => {{ document.getElementById('app').style.transform = 'none'; }};
window.card = (html) => {{ const c = document.getElementById('card'); if (html) {{ c.innerHTML = html; c.style.display = 'flex'; }} else c.style.display = 'none'; }};
window.flash = (on) => {{ document.getElementById('flash').style.display = on ? 'block' : 'none'; }};
</script></body></html>"""


class Abort(Exception):
    pass


def api(path, data=None):
    req = urllib.request.Request(B + path, method="POST" if data is not None else "GET",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, json.dumps(data).encode() if data is not None else None, timeout=60) as r:
        return json.loads(r.read() or b"null")


def misses():
    return api("/api/settings")["cache"]["misses"]


def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def start_server(store):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", PORT))
    except OSError:
        raise Abort(f"port {PORT} is busy: stop whatever uses it, or change PORT at the top of this script")
    finally:
        s.close()
    env = {**os.environ, "VIGIL_STORE": str(store), "VIGIL_ACCESS_CODE": "", "VIGIL_PORTAL_CODE": "", "VIGIL_STAFF_PASSWORD": "",
           "PYTHONIOENCODING": "utf-8"}
    env.pop("VIGIL_PUBLIC", None)
    code = f"import uvicorn, server; uvicorn.run(server.app, host='127.0.0.1', port={PORT}, log_level='warning')"
    p = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(80):
        try:
            api("/api/status")
            return p
        except OSError:
            time.sleep(0.5)
    p.terminate()
    raise Abort("temp server did not start")


def prescan():
    """Pages and API responses the recording visits, checked before recording."""
    hits = []
    for p in ["/cabinet", "/static/app.js", "/static/i18n.js", "/static/app.css", "/api/status", "/api/dashboard",
              "/api/cases", "/api/settings", "/api/audit", "/api/demo", "/api/security", "/api/approvals"]:
        with urllib.request.urlopen(B + p, timeout=60) as r:
            t = r.read().decode("utf-8", "ignore")
        hits += [(p, m) for m in MARKERS if m and m in t]
    return hits


def impact_numbers():
    """Three medians from docs/IMPACT_MEASURE.md; [TO MEASURE] when not filled in."""
    text = (ROOT / "docs" / "IMPACT_MEASURE.md").read_text(encoding="utf-8")
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in text.splitlines() if ln.strip().startswith("|")]
    head = next((r for r in rows if r and r[0] == "Case"), None)
    med = next((r for r in rows if r and "Median" in r[0]), None)
    out = []
    for i in (1, 2, 3):
        label = (head[i] if head and len(head) > i else f"Measure {i}") + ", median"
        val = med[i] if med and len(med) > i else ""
        measured = bool(val) and "TO MEASURE" not in val and not set(val) <= set("[]- ")
        out.append((label, val if measured else "[TO MEASURE]", measured))
    return out


class Timeline:
    """Kept intervals of the raw recording, captions and chapter starts, all in recording seconds."""

    def __init__(self):
        self.t0 = None
        self.segs, self.cur, self.caps, self.capcur, self.chapters, self.pending = [], None, [], None, [], None

    def now(self):
        return time.time() - self.t0

    def chapter(self, key):
        """A chapter starts now if recording is kept, else at the start of the next kept segment."""
        if self.cur:
            self.chapters.append((key, self.now()))
        else:
            self.pending = key

    def keep(self, group):
        self.cut()
        self.cur = [group, self.now()]
        if self.pending:
            self.chapters.append((self.pending, self.cur[1]))
            self.pending = None

    def cut(self):
        self.cap_off()
        if self.cur:
            self.segs.append((self.cur[0], self.cur[1], self.now()))
            self.cur = None

    def cap_on(self, text):
        self.cap_off()
        assert self.cur, "caption outside a kept segment"
        self.capcur = (text, self.now())

    def cap_off(self):
        if self.capcur:
            self.caps.append((self.capcur[1], self.now(), self.capcur[0]))
            self.capcur = None

    # presentation timeline: groups in ORDER, kept segments back to back
    def plan(self):
        order = sorted(self.segs, key=lambda s: (ORDER[s[0]], s[1]))
        out, p = [], 0.0
        for g, a, b in order:
            out.append((g, a, b, p))
            p += b - a
        return out, p

    def to_pres(self, t):
        for g, a, b, p in self.plan()[0]:
            if a - 0.02 <= t <= b + 0.02:
                return p + max(0.0, min(t, b) - a)
        return None


def record(tl):
    from playwright.sync_api import sync_playwright
    OUT.mkdir(exist_ok=True)
    tmpvid = Path(tempfile.mkdtemp(prefix="vigil_vid_"))
    wrap = tmpvid / "wrapper.html"
    wrap.write_text(WRAPPER, encoding="utf-8")
    log, errors, gets = [], [], set()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=False, slow_mo=SLOW_MO_MS,
                                     args=["--window-size=1296,800", "--disable-features=Translate"])
        ctx = browser.new_context(viewport={"width": W, "height": H}, locale="fr-FR",
                                  record_video_dir=str(tmpvid), record_video_size={"width": W, "height": H})
        page = ctx.new_page()
        tl.t0 = time.time()
        page.on("dialog", lambda d: d.accept())
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
        page.on("request", lambda r: gets.add(r.url) if "/api/" in r.url and r.method == "GET" else None)
        page.goto(wrap.as_uri())
        # sync mark: a magenta flash whose position in the video calibrates recording time against video time
        page.wait_for_timeout(800)
        page.evaluate("flash(true)")
        mark = tl.now()
        page.wait_for_timeout(600)
        page.evaluate("flash(false)")

        page.evaluate(f"document.getElementById('app').src = '{B}/cabinet'")
        app = page.frame_locator("#app")
        app.locator(".navitem").first.wait_for()
        fr = page.frame(name="app")
        fr.add_style_tag(content=APP_CSS)
        m_start = misses()

        # ---------------------------------------------------------------- helpers
        def chapter(key):
            i = STEPS.index(key) if key in STEPS else 0
            page.evaluate("([t, f]) => chapter(t, f)", [LABEL[key], (i + 1) / len(STEPS)])
            tl.chapter(key)

        def cap(text, hold):
            tl.cap_on(text)
            page.wait_for_timeout(int(hold * 1000))
            tl.cap_off()

        def loc(sel):
            return app.locator(sel).first

        def center(l):
            l.evaluate("e => e.scrollIntoView({block: 'nearest'})")
            b = l.bounding_box()
            return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2

        def click(sel, real=True):
            l = loc(sel)
            l.wait_for(timeout=RENDER_TIMEOUT)
            x, y = center(l)
            page.evaluate("([x, y]) => cursorTo(x, y)", [x, y])
            page.wait_for_timeout(int(CURSOR_MOVE * 1000) + 50)
            page.evaluate("([x, y]) => { ripple(x, y); setTimeout(hideCursor, 900); }", [x, y])
            if real:
                l.click()

        def zoom(sel, max_scale=1.7):
            l = loc(sel)
            l.evaluate("e => e.scrollIntoView({block: 'center'})")
            page.wait_for_timeout(300)
            b = l.bounding_box()
            s = max(1.0, min(max_scale, (W - 80) / b["width"], (APP_H - 60) / b["height"]))
            cx, cy = b["x"] + b["width"] / 2, b["y"] - TOP + b["height"] / 2
            page.evaluate("([x, y, s]) => { hideCursor(); zoomTo(x, y, s); }", [cx, cy, s])
            page.wait_for_timeout(int(ZOOM_TIME * 1000) + 50)

        def unzoom():
            page.evaluate("unzoom()")
            page.wait_for_timeout(int(ZOOM_TIME * 1000) + 50)

        def to_top():
            fr.evaluate("() => { const m = document.querySelector('.main'); if (m) m.scrollTo(0, 0); }")

        def step(name, fn):
            m0 = misses()
            t = time.time()
            fn()
            m1 = misses()
            log.append((name, round(time.time() - t, 1), m1 - m0))
            if m1 != m0:
                raise Abort(f"step '{name}' missed the answer cache ({m1 - m0} live model call(s)): recording stopped")

        def wait_run(cid):
            while api(f"/api/cases/{cid}/run")["running"]:
                if misses() != m_start:
                    raise Abort(f"case {cid} is calling a model live: recording stopped")
                time.sleep(0.3)
            page.wait_for_timeout(1200)   # the cockpit re-renders when the run ends

        def newest():
            return api("/api/cases")[0]["id"]

        # ---------------------------------------------------------------- pre-roll (cut): in-app reset
        loc("#btn-reset").click()
        page.wait_for_timeout(1500)
        loc('.navitem[data-page="dashboard"]').click()
        loc('[data-demo="A"]').wait_for()
        if misses() != m_start:
            raise Abort("reset called a model")

        # ---------------------------------------------------------------- title card
        page.evaluate("h => card(h)", '<h1>Vigil</h1><div class="sub">AI agents prepare the VAT file. '
                      'The accountant decides.</div>')
        page.wait_for_timeout(300)
        tl.chapter("title")
        tl.keep("title")
        page.wait_for_timeout(int(TITLE_HOLD * 1000))
        tl.cut()
        page.evaluate("card('')")

        # ---------------------------------------------------------------- case A (recorded first: cache order)
        chapter("received")
        to_top()
        page.wait_for_timeout(400)
        tl.keep("A")
        step("A received", lambda: (click('[data-demo="A"]'), loc(".tabs").wait_for()))
        cid_a = newest()
        cap("Request A arrives: a VAT return with three invoices.", HOLD["received"])
        step("A agents run", lambda: wait_run(cid_a))
        loc("#dr-send").wait_for(timeout=30000)
        to_top()
        cap("Names and tax IDs become tokens before any model reads them.", HOLD["masked"])

        chapter("plan")
        loc(".agintro").evaluate("e => e.scrollIntoView({block: 'start'})")
        page.wait_for_timeout(500)
        cap("Agents plan and use tools; none can sign or send.", HOLD["plan"])

        chapter("missing")
        loc("#dr-send").evaluate("e => e.scrollIntoView({block: 'center'})")
        page.wait_for_timeout(500)
        cap("Sales summary missing: the agent pauses and drafts a request.", HOLD["missing"])
        step("A sign document request", lambda: (click("#dr-send"), loc("#dr-sim:not([disabled])").wait_for()))
        step("A client replies", lambda: (click("#dr-sim"), wait_run(cid_a), loc("#approve").wait_for(timeout=30000)))
        to_top()
        page.wait_for_timeout(400)
        cap("Accountant signed the request; the client replied; the agent resumed.", HOLD["resumed"])

        chapter("proof")
        click('.tab[data-tab="docs"]')
        click('[data-doc]:has-text("A3_")')
        click('tr[data-field="vat_amount"]')
        loc("img.evimg").wait_for(timeout=15000)
        loc(".explain").evaluate("e => e.scrollIntoView({block: 'start'})")
        page.wait_for_timeout(400)
        zoom("img.evimg", 1.8)
        cap("Each figure links to its source on the original invoice.", HOLD["proof_zoom"])
        unzoom()
        cap("Value, source quote, recomputation and checks, side by side.", HOLD["proof"])

        chapter("checker")
        to_top()
        click('.tab[data-tab="checker"]')
        loc(".rule.fail").wait_for()
        zoom(".rule.fail", 1.6)
        cap("Code recomputes VAT: 357,200 expected, the invoice says 375,200.", HOLD["checker_zoom"])
        unzoom()
        cap("The invoice is excluded until a corrected one arrives.", HOLD["checker"])

        chapter("locked")
        loc("#send").evaluate("e => e.scrollIntoView({block: 'center'})")
        page.wait_for_timeout(300)
        click("#send", real=False)      # disabled: show the attempt, then the server's own refusal in the app
        refused = fr.evaluate("""async ([id, who]) => { try { await api(`/api/cases/${id}/send`, {json: {reviewer: who}});
            return null; } catch (e) { toast(esc(e.message), true); return e.message; } }""", [cid_a, REVIEWER])
        if not refused:
            raise Abort("send before approval was NOT refused")
        cap("Envoyer is locked: the server refuses before any signature.", HOLD["locked"])
        fr.evaluate("() => document.querySelectorAll('.toast').forEach(t => t.remove())")

        chapter("approval")
        loc("#rationale").evaluate("e => e.scrollIntoView({block: 'center'})")
        click("#rationale")
        loc("#rationale").fill("CBE-7781 exclue, facture rectificative demandée au fournisseur")
        step("A approve", lambda: (click("#approve"), loc("#send:not([disabled])").wait_for()))
        loc(".signed").evaluate("e => e.scrollIntoView({block: 'center'})")
        page.wait_for_timeout(400)
        cap(f"{REVIEWER} gives a reason and signs; it is logged.", HOLD["approved"])

        chapter("send")
        step("A send", lambda: (click("#send"), page.wait_for_timeout(1200)))
        step("A export CSV", lambda: (click("#export-csv"), loc('a[href*="fmt=csv"]').wait_for()))
        loc('a[href*="fmt=csv"]').evaluate("e => e.scrollIntoView({block: 'center'})")
        page.wait_for_timeout(400)
        cap("Reply sent once, then exported as CSV.", HOLD["sent"])

        chapter("verify")
        click('.navitem[data-page="audit"]')
        tl.cut()                                   # the audit page takes ~5 s to render: cut out
        loc("#tamper").wait_for(timeout=RENDER_TIMEOUT)
        tl.keep("A")
        step("audit verify", lambda: click("#verify"))
        tl.cut()
        loc(".verify.ok").wait_for(timeout=RENDER_TIMEOUT)
        tl.keep("A")
        cap("Hash-chained audit log: verification says the chain is intact.", HOLD["verify"])

        chapter("tamper")
        step("audit tamper", lambda: click("#tamper"))
        tl.cut()
        fr.wait_for_function("() => !document.querySelector('.verify') && document.querySelector('#tamper')",
                             timeout=RENDER_TIMEOUT)
        to_top()
        tl.keep("A")
        step("audit verify after tamper", lambda: click("#verify"))
        tl.cut()
        loc(".verify.bad").wait_for(timeout=RENDER_TIMEOUT)
        tl.keep("A")
        zoom(".verify.bad", 1.6)
        cap("A record edited directly in the database is named.", HOLD["tamper_zoom"])
        unzoom()
        cap("Local anchor only, not an external one.", HOLD["tamper"])
        tl.cut()

        # ---------------------------------------------------------------- request B (recorded after A, shown first)
        chapter("hook")
        loc('.navitem[data-page="dashboard"]').click()
        loc('[data-demo="B"]').wait_for(timeout=RENDER_TIMEOUT)
        loc('[data-demo="B"]').evaluate("e => e.scrollIntoView({block: 'center'})")
        page.evaluate("cursorTo(640, 360)")
        page.wait_for_timeout(700)
        tl.keep("B")
        cap("Backup recording of a replayed run; a live run takes 2 to 5 minutes", HOLD["disclaimer"])
        step("B received", lambda: (click('[data-demo="B"]'), loc(".tabs").wait_for()))
        cid_b = newest()
        page.wait_for_timeout(600)
        tl.cut()                                   # the replayed run and tab switch are cut: the attack shows within 10 s
        step("B agents run", lambda: wait_run(cid_b))
        to_top()
        loc('.tab[data-tab="docs"]').click()
        loc(".note.red").wait_for(timeout=15000)
        loc(".doctabs").evaluate("e => e.scrollIntoView({block: 'start'})")
        page.wait_for_timeout(400)
        tl.keep("B")
        cap("Request B hides an instruction: quarantined, never followed.", HOLD["quarantine"])
        tl.cut()

        # ---------------------------------------------------------------- end card
        nums = "".join(f'<div class="num"><b class="{"" if ok else "tm"}">{v}</b><span>{lab}</span></div>'
                       for lab, v, ok in impact_numbers())
        page.evaluate("h => card(h)", f'<h1 style="font-size:40px;margin-bottom:28px">Vigil</h1><div class="nums">{nums}</div><div class="pitch">{PITCH}</div>'
                      f'<div class="repo">{REPO}</div>')
        page.evaluate("chapter('', 1)")
        page.wait_for_timeout(300)
        tl.chapter("end")
        tl.keep("end")
        page.wait_for_timeout(int(END_HOLD * 1000))
        tl.cut()
        if misses() != m_start:
            raise Abort("a live model call happened during the recording")

        video = page.video
        ctx.close()
        src = Path(video.path())
        browser.close()

    raw = OUT / "vigil_backup_raw.webm"
    shutil.move(str(src), raw)
    shutil.rmtree(tmpvid, ignore_errors=True)
    return raw, mark, log, errors, gets


# ------------------------------------------------------------------ video assembly
def video_offset(raw, mark):
    """Seconds to add to recording time to get video time (found from the magenta flash)."""
    ff = ffmpeg()
    p = subprocess.run([ff, "-hide_banner", "-t", "10", "-i", str(raw), "-vf", "scale=1:1,showinfo",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    times = [float(x) for x in re.findall(rb"pts_time:\s*([\d.]+)", p.stderr)]
    px = p.stdout
    for i, t in enumerate(times):
        r, g, b = px[3 * i:3 * i + 3]
        if r > 200 and g < 90 and b > 200:
            return t - mark
    print("WARNING: sync flash not found in the video, assuming no offset")
    return 0.0


def ts(t, sep=","):
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d}{sep}{int(round((s % 1) * 1000)):03d}"


def write_texts(tl, total):
    caps = sorted((tl.to_pres(a), tl.to_pres(b), t) for a, b, t in tl.caps)
    srt = "\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n" for i, (a, b, t) in enumerate(caps, 1))
    (OUT / "captions.srt").write_text(srt, encoding="utf-8")

    def ass_t(t):
        h, rem = divmod(t, 3600)
        m, s = divmod(rem, 60)
        return f"{int(h)}:{int(m):02d}:{s:05.2f}"
    ass = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1280\nPlayResY: 720\nWrapStyle: 2\n\n[V4+ Styles]\n"
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
           "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
           "MarginR, MarginV, Encoding\n"
           "Style: Cap,Segoe UI,27,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,2,40,40,16,1\n\n"
           "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    ass += "".join(f"Dialogue: 0,{ass_t(a)},{ass_t(b)},Cap,,0,0,0,,{t}\n" for a, b, t in caps)
    (OUT / "_captions.ass").write_text(ass, encoding="utf-8")

    starts = sorted((tl.to_pres(t), k) for k, t in tl.chapters if tl.to_pres(t) is not None)
    said = {k: s for k, _, s in CHAPTERS}
    lines = ["# Narration for the backup video", "",
             f"About {sum(len(said[k].split()) for _, k in starts)} words, one plain sentence (or two) per scene, "
             f"timed to `vigil_backup.mp4` ({total:.1f} s). Record it as `videos/narration.wav`, then run "
             "`.venv\\Scripts\\python scripts\\record_demo.py --mix`.", ""]
    for i, (t, k) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else total
        lines.append(f"**{ts(t, '.')[3:-1]} to {ts(end, '.')[3:-1]}** ({LABEL[k] or 'End card'})  ")
        lines.append(said[k])
        lines.append("")
    (OUT / "narration.md").write_text("\n".join(lines), encoding="utf-8")
    return caps


def assemble(tl, raw, offset):
    ff = ffmpeg()
    if not ff:
        return None, None
    plan, total = tl.plan()
    parts, labels = [], ""
    for i, (g, a, b, p) in enumerate(plan):
        parts.append(f"[0:v]trim=start={a + offset:.3f}:end={b + offset:.3f},setpts=PTS-STARTPTS[v{i}]")
        labels += f"[v{i}]"
    base = ";".join(parts) + f";{labels}concat=n={len(plan)}:v=1:a=0,fps=25,format=yuv420p"
    enc = ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    outs = []
    for name, extra in [("vigil_backup.mp4", ""), ("vigil_backup_captions.mp4", ",ass=_captions.ass")]:
        subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", raw.name, "-filter_complex",
                        base + extra + "[out]", "-map", "[out]", *enc, name], cwd=OUT, check=True)
        outs.append(OUT / name)
    return outs, total


def duration(path):
    p = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(path)], capture_output=True, text=True, errors="ignore")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", p.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0


def frames(src, n=8):
    fdir = OUT / "frames"
    shutil.rmtree(fdir, ignore_errors=True)
    fdir.mkdir()
    dur = duration(src)
    out = []
    for i in range(n):
        t = dur * (i + 0.5) / n
        p = fdir / f"frame_{i + 1}_{t:05.1f}s.png"
        subprocess.run([ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(src),
                        "-frames:v", "1", str(p)], check=True)
        out.append(p)
    return dur, out


def mix(wav):
    """Add the narration: loudness-normalised (EBU R128, -16 LUFS), 0.5 s audio fade in and out, video untouched."""
    wav = Path(wav)
    if not wav.exists():
        raise Abort(f"narration file not found: {wav}")
    for name in ["vigil_backup.mp4", "vigil_backup_captions.mp4"]:
        src = OUT / name
        if not src.exists():
            raise Abort(f"{src.name} not found: record first")
        d = duration(src)
        dst = OUT / name.replace(".mp4", "_narrated.mp4")
        af = (f"[1:a]loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000,apad,atrim=0:{d:.3f},"
              f"afade=t=in:st=0:d=0.5,afade=t=out:st={max(d - 0.5, 0):.3f}:d=0.5[a]")
        subprocess.run([ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-i", str(wav),
                        "-filter_complex", af, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
                        "-b:a", "160k", "-movflags", "+faststart", "-t", f"{d:.3f}", str(dst)], check=True)
        print(f"  {dst.relative_to(ROOT)}  {dst.stat().st_size // 1024} KB")


def main():
    if "--mix" in sys.argv:
        i = sys.argv.index("--mix")
        wav = sys.argv[i + 1] if len(sys.argv) > i + 1 else OUT / "narration.wav"
        try:
            mix(wav)
        except Abort as e:
            print("ABORTED:", e)
            sys.exit(2)
        return
    if "--frames-only" in sys.argv:
        dur, fr = frames(OUT / "vigil_backup_captions.mp4")
        print(f"Video duration: {dur:.1f}s")
        for p in fr:
            print(f"  {p.relative_to(ROOT)}")
        return
    if not ffmpeg():
        print("No full ffmpeg (not on PATH, imageio-ffmpeg not installed): install imageio-ffmpeg first")
        sys.exit(2)
    tmp = Path(tempfile.mkdtemp(prefix="vigil_rec_"))
    store = tmp / "store"
    shutil.copytree(ROOT / "store", store)
    srv = None
    try:
        srv = start_server(store)
        hits = prescan()
        print("Pre-scan of visited pages for absolute paths / user name:", "none" if not hits else hits)
        if hits:
            raise Abort(f"path or user name visible in {hits}")
        tl = Timeline()
        raw, mark, log, errors, gets = record(tl)
        late = []
        for url in sorted(gets):
            try:
                with urllib.request.urlopen(url, timeout=60) as r:
                    t = r.read().decode("utf-8", "ignore")
            except Exception:
                continue
            late += [url.replace(B, "") for m in MARKERS if m and m in t]
        print("\nSteps (seconds, live model calls):")
        for name, secs, miss in log:
            print(f"  {name:28s} {secs:5.1f}s  live calls {miss}")
        print("Responses seen during recording with a path or user name:", sorted(set(late)) or "none")
        print("Page errors:", errors or "none")
        offset = video_offset(raw, mark)
        print(f"Video/recording clock offset: {offset:+.2f}s")
        plan, total = tl.plan()
        caps = write_texts(tl, total)
        (outs, total) = assemble(tl, raw, offset)
        print(f"Final cut: {total:.1f}s from {len(plan)} kept segments  (target {TARGET[0]}-{TARGET[1]}s)"
              + ("" if TARGET[0] <= total <= TARGET[1] else "  OUT OF TARGET: tune HOLD at the top"))
        long = [t for a, b, t in caps if len(t.split()) >= 12]
        print("Captions:", len(caps), "| 12 words or more:", long or "none")
        dur, fr = frames(outs[1])
        for p in [raw, *outs, OUT / "captions.srt", OUT / "narration.md", *fr]:
            print(f"  {p.relative_to(ROOT)}  {p.stat().st_size // 1024} KB")
    except Abort as e:
        print("ABORTED:", e)
        sys.exit(2)
    finally:
        if srv:
            srv.terminate()
            try:
                srv.wait(10)
            except Exception:
                srv.kill()
        shutil.rmtree(tmp, ignore_errors=True)
        (OUT / "_captions.ass").unlink(missing_ok=True) if "--keep-ass" not in sys.argv else None
        print("Temp server stopped, temp store copy deleted.")


if __name__ == "__main__":
    main()
