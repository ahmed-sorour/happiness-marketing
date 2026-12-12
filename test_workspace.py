from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from server import Handler, ThreadingHTTPServer
import store


class WorkspaceTest(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = temp.name + "/workspace.sqlite"
        self.start()

    def start(self, tenant="pilot"):
        store.initialize(self.path, tenant)
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.db_path = self.path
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
        with urlopen(self.base + path, data, timeout=3) as response:
            return response.read().decode()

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
