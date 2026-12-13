from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from server import WorkspaceServer
import store


class WorkspaceFixture:
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = temp.name + "/workspace.sqlite"
        self.start()

    def start(self, tenant="pilot"):
        store.initialize(self.path, tenant)
        server = WorkspaceServer(("127.0.0.1", 0), self.path, tenant)
        self.live = server
        self.base = f"http://127.0.0.1:{server.server_port}"
        thread = Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        return server

    def request(self, path, **fields):
        data = urlencode(fields).encode() if fields else None
        with urlopen(Request(self.base + path, data, {"Origin": self.base}), timeout=3) as response:
            return response.read().decode()

    def exchange(self, path="/brands/royal-fit-hub/proposals", body=b"title=x&brief=y", **headers):
        conn = HTTPConnection("127.0.0.1", self.live.server_port, timeout=5)
        try:
            conn.request("GET" if body is None else "POST", path, body, headers)
            response = conn.getresponse()
            return response.status, response.read().decode()
        finally:
            conn.close()


class WorkspaceTest(WorkspaceFixture, TestCase):
    def test_brand_draft_survives_restart_and_is_isolated(self):
        home = self.request("/")
        self.assertIn("Royal Fit Hub", home)
        self.assertIn("مكتب المتخصص", home)
        path = "/brands/royal-fit-hub"
        self.assertIn("&lt;عرض&gt;", self.request(path + "/proposals", title="<عرض>", brief="موجز"))
        self.live.shutdown()
        self.start()
        self.assertIn("&lt;عرض&gt;", self.request(path))
        self.assertNotIn("&lt;عرض&gt;", self.request("/brands/maktab-almotakhasis"))

    def test_invalid_inputs(self):
        for path, title, status in [("royal-fit-hub", " ", 400), ("unknown", "عنوان", 404)]:
            with self.assertRaises(HTTPError) as error:
                self.request(f"/brands/{path}/proposals", title=title, brief="موجز")
            self.assertEqual(error.exception.code, status)

    def test_sample_tenant_cannot_access_pilot(self):
        self.live.shutdown()
        self.path += ".sample"
        store.initialize(self.path, "sample")
        with self.assertRaises(ValueError):
            store.initialize(self.path, "pilot")
        self.start("sample")
        self.assertIn("Synthetic Studio", self.request("/"))
        self.assertNotIn("Royal Fit Hub", self.request("/"))
        for suffix, fields in [("", {}), ("/proposals", {"title": "Test", "brief": "Test"})]:
            with self.assertRaises(HTTPError) as error:
                self.request("/brands/royal-fit-hub" + suffix, **fields)
            self.assertEqual(error.exception.code, 404)

    def test_policy(self):
        form = {"Origin": self.base, "Content-Type": "application/x-www-form-urlencoded"}
        for headers in [
            {"Host": "example.org"}, {"Origin": "https://example.org"},
            {"Sec-Fetch-Site": "same-site"}, {"Sec-Fetch-Site": "cross-site"},
            {"Content-Type": "text/plain"},
        ]:
            status, html = self.exchange(**(form | headers))
            self.assertEqual(status, 403)
            self.assertIn('lang="ar"', html)
            self.assertNotIn("Royal Fit Hub", html)
        self.assertEqual(self.exchange(**{"Content-Type": form["Content-Type"]})[0], 403)
        self.assertEqual(self.exchange(Origin=self.base)[0], 403)
        for path in ["/", "/brands/royal-fit-hub"]:
            self.assertEqual(self.exchange(path, None, Host="example.org")[0], 403)
        with store.database(self.path) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM proposal").fetchone()[0], 0)
        for site in ("same-origin", "none"):
            headers = {"Sec-Fetch-Site": site, "Content-Type": form["Content-Type"] + "; charset=UTF-8"}
            self.assertEqual(self.exchange(Origin=self.base, **headers)[0], 303)

    def test_limits_and_errors(self):
        form = {"Origin": self.base, "Content-Type": "application/x-www-form-urlencoded"}
        maximum = urlencode({"title": "a"*120, "brief": "ب"*3000}).encode()
        self.assertEqual(self.exchange(body=maximum, **form)[0], 303)
        padded = b"title=x&brief=y".ljust(50000)
        self.assertEqual(self.exchange(body=padded, **form)[0], 303)
        for body in [b"", padded+b" ", b"title=x&brief=y&extra=z", b"title=x&title=y",
                     b"title=x&brief=", b"title=x&brief=%00", b"title=x&brief="+b"x"*3001,
                     b"title="+b"x"*121+b"&brief=y"]:
            self.assertEqual(self.exchange(body=body, **form)[0], 400)
        status, html = self.exchange(body=b"title=&brief=%3Ctest%3E", **form)
        self.assertEqual(status, 400)
        self.assertIn("&lt;test&gt;", html)
        self.assertIn("أدخل العنوان", html)
        self.assertNotIn("<test>", html)
        unknown = self.exchange("/brands/unknown", None)
        self.assertEqual(unknown[0], 404)
        self.assertIn('lang="ar"', unknown[1])
        self.assertEqual(unknown, self.exchange("/brands/sample-studio", None))

    def test_concurrent_writes(self):
        def submit(index):
            self.request("/brands/royal-fit-hub/proposals", title=str(index), brief="test")

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(submit, range(8)))
        with store.database(self.path) as db:
            titles = sorted(row["title"] for row in store.proposals(db, "royal-fit-hub"))
            self.assertEqual(titles, list("01234567"))


class MigrationTest(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "legacy.sqlite"
        with store.database(self.path) as db:
            db.executescript("""
                CREATE TABLE brand(id TEXT PRIMARY KEY, name TEXT NOT NULL);
                CREATE TABLE proposal(id INTEGER PRIMARY KEY, brand_id TEXT NOT NULL REFERENCES brand(id),
                    title TEXT NOT NULL, brief TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft');
                INSERT INTO brand VALUES ('royal-fit-hub', 'Synthetic');
                INSERT INTO proposal VALUES (7,'royal-fit-hub','test','saved','draft');
            """)

    def reject(self, tenant):
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            store.initialize(self.path, tenant)
        self.assertEqual(self.path.read_bytes(), before)

    def test_migrate_once(self):
        self.reject("sample")
        store.initialize(self.path)
        store.initialize(self.path)
        with store.database(self.path) as db:
            self.assertEqual(dict(store.brands(db))["royal-fit-hub"], "Synthetic")
            self.assertEqual([tuple(row) for row in store.proposals(db, "royal-fit-hub")],
                             [(7, "royal-fit-hub", "test", "saved", "draft", 0)])

    def test_unknown_schemas_and_references(self):
        original = self.path.read_bytes()
        for change in ["PRAGMA user_version=42", "CREATE TABLE extra(x)", "INSERT INTO brand VALUES ('foreign','other')",
                       "PRAGMA foreign_keys=OFF; UPDATE proposal SET brand_id='foreign'",
                       "DELETE FROM proposal; DELETE FROM brand",
                       "PRAGMA foreign_keys=OFF; DROP TABLE brand",
                       "DROP TABLE proposal; DROP TABLE brand; CREATE TABLE unrelated(x)"]:
            with self.subTest(change=change):
                self.path.write_bytes(original)
                with store.database(self.path) as db:
                    db.executescript(change)
                for tenant in store.FIXTURES:
                    self.reject(tenant)
