"""Demo-day warm-up: runs demo requests A, B, D and C once so every model answer is in the local cache,
then resets the data. The live demo then replays the same answers instantly.

Usage (server and Ollama running):  .venv\\Scripts\\python scripts\\warmup.py
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from vigil.config import ACCESS_CODE  # noqa: E402

B = "http://localhost:8000"
REVIEWER = "Mme Expert-Comptable"


def call(path, data=None, timeout=900):
    req = urllib.request.Request(B + path, method="POST" if data is not None else "GET")
    body = json.dumps(data).encode() if data is not None else None
    if body:
        req.add_header("Content-Type", "application/json")
    if ACCESS_CODE:
        req.add_header("X-Vigil-Code", ACCESS_CODE)
    with urllib.request.urlopen(req, body, timeout=timeout) as r:
        return json.loads(r.read() or b"null")


def wait(cid):
    time.sleep(0.5)
    while call(f"/api/cases/{cid}/run")["running"]:
        time.sleep(0.5)
    err = call(f"/api/cases/{cid}/run").get("error")
    if err:
        raise SystemExit(f"Agent error on {cid}: {err}")


def main():
    st = call("/api/status")
    print("Model:", st["model"], "online" if st["online"] else "OFFLINE (rules engine only)")
    for s in st.get("council", []):
        print(f"  council seat {s['seat']}: {s['model'] or 'rules engine'}")
    t0 = time.time()
    call("/api/reset", {})
    a = call("/api/demo/A", {})["case_id"]; wait(a)
    d = call(f"/api/cases/{a}")
    if d["summary"]["status"] == "awaiting_documents":
        call(f"/api/cases/{a}/doc-request/approve", {"reviewer": REVIEWER, "message": d["doc_request_draft"]})
        call(f"/api/cases/{a}/simulate-reply", {}); wait(a)
    print(f"A done ({time.time() - t0:.0f}s)")
    # Same order as the live demo (DEMO_DAY.md): pseudonym numbers ([ORG_3]...) are shared across cases, so a
    # request's model inputs, and its cache hits, depend on which requests ran before it.
    b = call("/api/demo/B", {})["case_id"]; wait(b)
    print(f"B done ({time.time() - t0:.0f}s)")
    if any(r["id"] == "D" for r in call("/api/demo")):
        d4 = call("/api/demo/D", {})["case_id"]; wait(d4)
        print(f"D done ({time.time() - t0:.0f}s)")
    c = call("/api/demo/C", {})["case_id"]; wait(c)
    print(f"C done ({time.time() - t0:.0f}s)")
    call("/api/reset", {})
    print(f"Cache warm, data reset. Total {time.time() - t0:.0f}s. Run it twice: the second run should take under a minute.")


if __name__ == "__main__":
    main()
