"""Login per space: the accountant's cockpit and each client's own space. Uses a temporary store, no model call.
The login is switched on for these tests only, by patching vigil.access (the other tests run with login off)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("VIGIL_STORE", tempfile.mkdtemp(prefix="vigil_test_login_"))
os.environ["VIGIL_OFFLINE"] = "1"
os.environ.pop("VIGIL_PUBLIC", None)
os.environ.setdefault("VIGIL_STAFF_PASSWORD", "")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402
from vigil import access  # noqa: E402

PW = "test-password-only"


class Login(unittest.TestCase):
    def setUp(self):
        self._saved = (access.LOGIN, access.STAFF_PASSWORD, access._LKEY)
        access.LOGIN, access.STAFF_PASSWORD, access._LKEY = True, PW, b"k" * 32

    def tearDown(self):
        access.LOGIN, access.STAFF_PASSWORD, access._LKEY = self._saved

    def browser(self):
        return TestClient(server.app, client=("127.0.0.1", 50011), follow_redirects=False)

    def test_no_session_goes_to_the_right_login_page(self):
        b = self.browser()
        self.assertIn("space=cabinet", b.get("/cabinet").headers["location"])
        self.assertIn("space=client", b.get("/client").headers["location"])
        self.assertEqual(b.get("/api/cases").status_code, 401)
        self.assertEqual(b.get("/api/portal/CL01").status_code, 401)
        self.assertEqual(b.get("/").status_code, 200)            # the welcome page stays open

    def test_wrong_password_is_refused(self):
        b = self.browser()
        r = b.post("/api/login", data={"space": "staff", "user": access.STAFF_USER, "password": "nope"})
        self.assertEqual(r.status_code, 401)
        self.assertNotIn(access.SPACE_COOKIE["staff"], b.cookies)
        r = b.post("/api/login", data={"space": "client", "user": "CL01", "password": "0000-0000"})
        self.assertEqual(r.status_code, 401)

    def test_accountant_signs_in_and_signs_with_own_name(self):
        b = self.browser()
        r = b.post("/api/login", data={"space": "staff", "user": access.STAFF_USER, "password": PW, "next": "/cabinet"})
        self.assertEqual(r.status_code, 303)
        self.assertEqual(b.get("/api/cases").status_code, 200)
        self.assertEqual(b.get("/api/me").json()["name"], access.STAFF_NAME)
        codes = b.get("/api/access/codes").json()["codes"]
        self.assertTrue(any(c["id"] == "CL01" and c["code"] == access.client_code("CL01") for c in codes))

    def test_client_sees_only_their_own_space(self):
        b = self.browser()
        r = b.post("/api/login", data={"space": "client", "user": "cl01", "password": access.client_code("CL01")})
        self.assertEqual(r.status_code, 303)
        self.assertEqual(b.get("/api/portal/CL01").status_code, 200)
        self.assertEqual(b.get("/api/portal/CL02").status_code, 403)
        self.assertEqual(b.get("/api/cases").status_code, 401)   # the cockpit API needs the accountant's session
        self.assertIn("space=cabinet", b.get("/cabinet").headers["location"])
        own = b.get("/api/clients", headers={"referer": "http://localhost:8000/client"}).json()
        self.assertEqual([c["id"] for c in own], ["CL01"])
        r = b.post("/api/cases", data={"client_id": "CL02", "text": "hello"},
                   headers={"referer": "http://localhost:8000/client"})
        self.assertEqual(r.status_code, 403)

    def test_two_spaces_open_in_one_browser(self):
        b = self.browser()
        b.post("/api/login", data={"space": "staff", "user": access.STAFF_USER, "password": PW})
        b.post("/api/login", data={"space": "client", "user": "CL01", "password": access.client_code("CL01")})
        self.assertEqual(b.get("/api/cases").status_code, 200)
        self.assertEqual(b.get("/api/portal/CL01").status_code, 200)
        # each page asks "who am I" and gets its own space's answer
        self.assertEqual(b.get("/api/me", headers={"referer": "http://x/client"}).json()["client_id"], "CL01")
        self.assertEqual(b.get("/api/me", headers={"referer": "http://x/cabinet"}).json()["name"], access.STAFF_NAME)

    def test_showing_real_identities_is_logged_once_per_screen(self):
        server._REVEAL_SEEN.clear()
        b = self.browser()
        b.post("/api/login", data={"space": "staff", "user": access.STAFF_USER, "password": PW})
        before = len([e for e in server.audit.events() if e["action"] == "identities_revealed"])
        b.get("/api/cases?reveal=1"); b.get("/api/cases?reveal=1"); b.get("/api/approvals?reveal=1"); b.get("/api/cases")
        new = [e for e in server.audit.events() if e["action"] == "identities_revealed"][before:]
        det = [e["details"] if isinstance(e["details"], dict) else json.loads(e["details"]) for e in new]
        self.assertEqual(sorted(d["screen"] for d in det), ["approvals", "cases"])
        self.assertTrue(all(e["actor"] == access.STAFF_NAME for e in new))

    def test_through_the_tunnel_the_login_still_applies(self):
        saved = access.REMOTE_ALLOWED
        access.REMOTE_ALLOWED = True
        try:
            b, cf = self.browser(), {"cf-ray": "x"}                       # a proxy header: the caller is remote
            self.assertIn("space=client", b.get("/client", headers=cf).headers["location"])
            r = b.post("/api/login", headers=cf, data={"space": "client", "user": "CL01", "password": access.client_code("CL01")})
            self.assertEqual(r.status_code, 303)
            self.assertEqual(b.get("/api/portal/CL01", headers=cf).status_code, 200)
            self.assertEqual(b.get("/api/portal/CL02", headers=cf).status_code, 403)
            self.assertEqual(b.post("/api/reset", headers=cf).status_code, 403)   # destructive: firm's computer only
        finally:
            access.REMOTE_ALLOWED = saved


if __name__ == "__main__":
    unittest.main()
