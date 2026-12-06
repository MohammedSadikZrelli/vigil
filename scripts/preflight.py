"""Pre-submission and pre-demo check. Prints PASS / FAIL per item, then READY or NOT READY with the blocking items.
Never modifies store/: the demo replay runs on a temporary copy of it, on port 8011.
Usage:  .venv\\Scripts\\python scripts\\preflight.py            (add --build-slides to rebuild docs/slides.pdf first)"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
sys.path.insert(0, str(ROOT / "scripts"))
import check_requirements  # noqa: E402
import package  # noqa: E402

README_SECTIONS = ["What it does", "How to run", "Architecture", "AI services used", "How data is protected",
                   "Where the accountant validates", "Evaluation", "Limitations", "Pilot plan"]
results = []


def check(name, fn):
    try:
        ok, detail = fn()
    except Exception as e:  # a check that crashes is a failure, with the reason
        ok, detail = False, f"{type(e).__name__}: {e}"
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")


def secrets_tree():
    hits = package.scan(list(package.files()))
    return not hits, "no secret value, user name or home path in the files that go into the repository" if not hits \
        else "; ".join(f"{r} ({w})" for r, w in hits)


def secrets_zip():
    out = subprocess.run([PY, str(ROOT / "scripts" / "package.py")], capture_output=True, text=True, cwd=ROOT)
    if out.returncode:
        return False, (out.stderr or out.stdout).strip()[-300:]
    with zipfile.ZipFile(package.OUT) as z:
        names = z.namelist()
        bad = [n for n in names if re.search(r"(^|/)(\.env|.*api key.*|.*\.db|store/.*|pic/.*)$", n, re.I)]
    return not bad, f"{len(names)} files in dist/vigil-source.zip, none excluded by policy" if not bad else f"in zip: {bad}"


def requirements():
    miss = check_requirements.missing()
    return not miss, "every import is listed" if not miss else f"missing: {miss}"


def readme():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    heads = re.findall(r"^## (.+)$", text, re.M)
    miss = [s for s in README_SECTIONS if s not in heads]
    return not miss, f"{len(README_SECTIONS)} required sections present" if not miss else f"missing sections: {miss}"


def slides():
    p = ROOT / "docs" / "slides.pdf"
    if not p.exists():
        return False, "docs/slides.pdf not found (run with --build-slides)"
    import pypdfium2 as pdfium
    d = pdfium.PdfDocument(str(p))
    w, h = d[0].get_size()
    return 8 <= len(d) <= 12 and abs(w / h - 16 / 9) < 0.01, f"{len(d)} pages, {w:.0f}x{h:.0f} pt"


def build_slides():
    edge = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
    src = (ROOT / "docs" / "slides.html").as_uri()
    prof = tempfile.mkdtemp(prefix="vigil_edge_")
    subprocess.run([str(edge), "--headless=new", "--disable-gpu", f"--user-data-dir={prof}", "--no-pdf-header-footer",
                    f"--print-to-pdf={ROOT / 'docs' / 'slides.pdf'}", src], capture_output=True, timeout=120)


def pytest(k=None):
    args = [PY, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"] + (["-k", k] if k else [])
    out = subprocess.run(args, capture_output=True, text=True, cwd=ROOT)
    last = (out.stdout.strip().splitlines() or ["no output"])[-1]
    return out.returncode == 0, last


def demo_replay():
    """Copy store/ to a temp dir, start the server on it (port 8011), replay A, B, D, C in DEMO_DAY order,
    and count live model calls. The real store is never written."""
    tmp = Path(tempfile.mkdtemp(prefix="vigil_preflight_"))
    shutil.copytree(ROOT / "store", tmp / "store", ignore=shutil.ignore_patterns("uploads", "exports"))
    env = {**os.environ, "VIGIL_STORE": str(tmp / "store"), "PYTHONIOENCODING": "utf-8", "VIGIL_STAFF_PASSWORD": ""}
    env.pop("VIGIL_PUBLIC", None)
    code = ("import uvicorn, server; uvicorn.run(server.app, host='127.0.0.1', port=8011, log_level='warning')")
    srv = subprocess.Popen([PY, "-c", code], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    B = "http://127.0.0.1:8011"

    def call(p, data=None):
        req = urllib.request.Request(B + p, method="POST" if data is not None else "GET",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, json.dumps(data).encode() if data is not None else None, timeout=600) as r:
            return json.loads(r.read() or b"null")

    def wait(cid):
        while call(f"/api/cases/{cid}/run")["running"]:
            time.sleep(0.3)
    try:
        for _ in range(60):
            try:
                call("/api/status"); break
            except OSError:
                time.sleep(0.5)
        call("/api/reset", {})
        m0 = call("/api/settings")["cache"]["misses"]
        a = call("/api/demo/A", {})["case_id"]; wait(a)
        d = call(f"/api/cases/{a}")
        if d["summary"]["status"] == "awaiting_documents":
            call(f"/api/cases/{a}/doc-request/approve", {"reviewer": "Mme Expert-Comptable", "message": d["doc_request_draft"]})
            call(f"/api/cases/{a}/simulate-reply", {}); wait(a)
        for k in "BDC":
            wait(call(f"/api/demo/{k}", {})["case_id"])
        s = call("/api/settings")["cache"]
        misses = s["misses"] - m0
        return misses == 0, f"requests A, B, D, C replayed: {misses} live model calls, {s['hits']} recorded answers used"
    finally:
        srv.terminate()
        shutil.rmtree(tmp, ignore_errors=True)


def tunnel():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq cloudflared.exe"], capture_output=True, text=True)
    running = "cloudflared" in out.stdout.lower()
    return not running, "cloudflared is not running" if not running else "cloudflared is running: stop it (Ctrl+C) unless access codes are on"


def bound_local():
    out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
    lines = [l.split() for l in out.splitlines() if ":8000 " in l + " " and "LISTEN" in l.upper()]
    addrs = sorted({l[1] for l in lines if len(l) > 1 and l[1].endswith(":8000")})
    if not addrs:
        return True, "no server on port 8000 right now (start it with: .venv\\Scripts\\python server.py)"
    public = [a for a in addrs if not a.startswith(("127.0.0.1", "[::1]"))]
    return not public, f"listening on {', '.join(addrs)}" + ("  -> restart server.py (it now binds 127.0.0.1)" if public else "")


if __name__ == "__main__":
    if "--build-slides" in sys.argv:
        build_slides()
    check("No secrets in the repository files", secrets_tree)
    check("No secrets in the built zip", secrets_zip)
    check("Imports vs requirements.txt", requirements)
    check("README has the required sections", readme)
    check("Slides PDF (16:9, 8-12 pages incl. appendix)", slides)
    check("CSV export works (gate, BOM, columns)", lambda: pytest("Csv"))
    check("Tests pass", pytest)
    check("Demo path: zero cache misses", demo_replay)
    check("Tunnel not running", tunnel)
    check("Server bound to localhost", bound_local)
    blocking = [n for n, ok, _ in results if not ok]
    print()
    print("READY" if not blocking else "NOT READY. Blocking: " + "; ".join(blocking))
    sys.exit(0 if not blocking else 1)
