"""Capture sharp (2x) product images for the slides, on a COPY of the store (same safety as record_demo.py).

Runs the demo in the documented order (A, then B) against a temp server on 127.0.0.1:8013 and aborts on any live
model call. Output: docs/img/*.png.   Run: .venv\\Scripts\\python scripts\\capture_screens.py
"""
import shutil
import sys
import tempfile
import time
from pathlib import Path

import record_demo as rd

IMG = rd.ROOT / "docs" / "img"


def main():
    from playwright.sync_api import sync_playwright
    IMG.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="vigil_cap_"))
    shutil.copytree(rd.ROOT / "store", tmp / "store")
    srv = None
    try:
        srv = rd.start_server(tmp / "store")
        hits = rd.prescan()
        if hits:
            raise rd.Abort(f"path or user name visible in {hits}")
        with sync_playwright() as pw:
            b = pw.chromium.launch(channel="msedge", headless=True)
            pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2, locale="fr-FR")
            pg.on("dialog", lambda d: d.accept())
            pg.goto(rd.B + "/cabinet")
            pg.wait_for_selector(".navitem")
            m0 = rd.misses()

            def check(step):
                if rd.misses() != m0:
                    raise rd.Abort(f"live model call at '{step}'")

            def shot(sel, name, pad=0):
                el = pg.locator(sel).first
                el.scroll_into_view_if_needed()
                pg.wait_for_timeout(300)
                if pad:
                    bb = el.bounding_box()
                    pg.screenshot(path=str(IMG / name), clip={"x": bb["x"] - pad, "y": bb["y"] - pad,
                                                             "width": bb["width"] + 2 * pad, "height": bb["height"] + 2 * pad})
                else:
                    el.screenshot(path=str(IMG / name))
                print("  docs/img/" + name)

            def wait_run(cid):
                while rd.api(f"/api/cases/{cid}/run")["running"]:
                    check(f"run {cid}")
                    time.sleep(0.3)
                pg.wait_for_timeout(1500)

            def tab(k):
                pg.click(f'.tab[data-tab="{k}"]')
                pg.wait_for_timeout(700)

            pg.click("#btn-reset")
            pg.wait_for_timeout(1500)
            pg.click('.navitem[data-page="dashboard"]')
            pg.wait_for_selector(".agents")
            shot(".card:has(.agents)", "agents.png")

            pg.click('[data-demo="A"]')
            pg.wait_for_selector(".tabs")
            cid = rd.api("/api/cases")[0]["id"]
            wait_run(cid)
            # capture-only: hide the browser's native "no file selected" text, which is clipped at the card edge
            pg.add_style_tag(content="input[type=file]{color:transparent;max-width:100%}")
            shot(".note.amb:has(#dr-send)", "missing.png")
            pg.click("#dr-send")
            pg.wait_for_selector("#dr-sim:not([disabled])")
            pg.click("#dr-sim")
            wait_run(cid)
            pg.wait_for_selector("#approve")
            pg.evaluate("document.querySelector('.main').scrollTo(0, 0)")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(IMG / "case.png"))
            print("  docs/img/case.png")

            tab("docs")
            pg.click('[data-doc]:has-text("A3_")')
            pg.wait_for_timeout(500)
            pg.click('tr[data-field="vat_amount"]')
            pg.wait_for_selector("img.evimg")
            shot(".explain", "proof.png")

            tab("checker")
            shot(".rule.fail", "checker.png", pad=12)

            pg.fill("#rationale", "CBE-7781 exclue, facture rectificative demandée au fournisseur")
            pg.click("#approve")
            pg.wait_for_selector("#send:not([disabled])")
            pg.wait_for_timeout(4000)   # let the toast fade
            shot(".signed", "signed.png", pad=16)
            pg.click("#send")
            pg.wait_for_timeout(1500)
            pg.click("#export-csv")
            pg.wait_for_selector('a[href*="fmt=csv"]')
            check("A")

            # the client's side of request A, at phone size: status, documents, the signed reply
            client_a = rd.api(f"/api/cases/{cid}")["summary"]["client_id"]
            ph = b.new_page(viewport={"width": 412, "height": 880}, device_scale_factor=3, locale="fr-FR")
            ph.goto(rd.B + "/client")
            ph.wait_for_selector("#client option", state="attached")
            ph.select_option("#client", client_a)
            ph.wait_for_timeout(2500)
            ph.screenshot(path=str(IMG / "portal.png"))
            print("  docs/img/portal.png")
            ph.close()
            check("portal")

            pg.click('.navitem[data-page="dashboard"]')
            pg.wait_for_selector('[data-demo="B"]')
            pg.click('[data-demo="B"]')
            pg.wait_for_selector(".tabs")
            cid_b = rd.api("/api/cases")[0]["id"]
            wait_run(cid_b)
            tab("docs")
            try:
                pg.wait_for_selector(".note.red", timeout=15000)
            except Exception:
                pg.screenshot(path=str(IMG / "_debug.png"))
                raise rd.Abort("quarantine note not shown; see docs/img/_debug.png")
            shot(".note.red", "quarantine.png")

            pg.click('.navitem[data-page="audit"]')
            pg.wait_for_selector("#tamper", timeout=90_000)
            pg.click("#verify")                      # verify first, so the re-render after tampering is detectable
            pg.wait_for_selector(".verify.ok", timeout=90_000)
            pg.click("#tamper")
            pg.wait_for_function("() => !document.querySelector('.verify') && document.querySelector('#tamper')",
                                 timeout=90_000)
            pg.evaluate("document.querySelector('.main').scrollTo(0, 0)")
            pg.click("#verify")
            pg.wait_for_selector(".verify.bad", timeout=90_000)
            pg.wait_for_timeout(500)
            bb = pg.locator(".verify.bad").bounding_box()
            card = pg.locator(".card").filter(has_text="Enregistrements").first.bounding_box()
            pg.screenshot(path=str(IMG / "audit.png"), clip={"x": bb["x"] - 16, "y": bb["y"] - 16,
                                                             "width": card["width"] + 32, "height": 420})
            print("  docs/img/audit.png")
            check("audit")
            b.close()
        print("Live model calls: 0")
    except rd.Abort as e:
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
        print("Temp server stopped, temp store copy deleted.")


if __name__ == "__main__":
    main()
