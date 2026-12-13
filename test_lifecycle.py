import json
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from unittest import TestCase
from unittest.mock import patch

import store
from test_workspace import WorkspaceFixture


class LifecycleTest(WorkspaceFixture, TestCase):
    def setUp(self):
        super().setUp()
        self.headers = {"Origin": self.base, "Content-Type": "application/x-www-form-urlencoded"}
        status, _ = self.exchange(body=b"title=Synthetic&brief=Initial", **self.headers)
        self.assertEqual(status, 303)

    def post(self, version, action, brand="royal-fit-hub", **fields):
        path = f"/brands/{brand}/proposals/1/versions/{version}/{action}"
        return self.exchange(path, urlencode(fields).encode(), **self.headers)

    def state(self):
        tables = ("proposal", "proposal_version", "change_request", "approval", "production_task")
        with store.database(self.path) as db:
            return [list(map(tuple, db.execute(f"SELECT * FROM {table} ORDER BY rowid"))) for table in tables]

    def test_review_revise_and_retry(self):
        self.assertEqual(self.post(0, "submit")[0], 200)
        self.assertEqual(self.post(1, "request-changes", comment="Revise")[0], 200)
        before = self.state()
        self.assertEqual(self.post(1, "approve")[0], 409)
        self.assertEqual(self.post(1, "resubmit", title=" ", brief="Revision")[0], 400)
        self.assertEqual(self.state(), before)
        self.assertEqual(self.post(1, "resubmit", title="Revised", brief="Revision")[0], 200)
        before = self.state()
        self.assertEqual(self.post(1, "approve")[0], 409)
        self.assertEqual(self.state(), before)
        with ThreadPoolExecutor(4) as pool:
            replies = list(pool.map(lambda _: self.post(2, "approve"), range(4)))
        self.assertEqual(len(set(replies)), 1)
        status, data = replies[0]
        self.assertEqual(status, 200)
        proposal, versions, comments, approvals, tasks = self.state()
        self.assertEqual(proposal[0][-1], "approved")
        self.assertEqual([v[2:4] for v in versions], [("Synthetic", "Initial"), ("Revised", "Revision")])
        self.assertEqual(comments[0][-1], "resolved")
        self.assertEqual(len(approvals), 1)
        self.assertEqual(approvals[0][:4], (json.loads(data)["approval_id"], 1, 2, "fixture-pilot-operator"))
        self.assertEqual(sorted(t[2] for t in tasks), ["copy", "design", "video", "voice"])
        self.assertTrue(all(t[1] == approvals[0][0] and t[-1] == "todo" for t in tasks))
        for target, code in [("done", 409), ("in_progress", 200), ("done", 200)]:
            self.assertEqual(self.post(2, "tasks/copy/advance", status=target)[0], code)

    def test_rejections_and_task_failure_are_atomic(self):
        before = self.state()
        self.assertEqual(self.post(0, "submit", approver="synthetic")[0], 400)
        self.assertEqual(self.post(0, "submit", brand="maktab-almotakhasis"),
                         self.post(0, "submit", brand="sample-studio"))
        self.assertEqual(self.post(0, "submit", brand="sample-studio")[0], 404)
        self.assertEqual(self.state(), before)
        self.assertEqual(self.post(0, "submit")[0], 200)
        before = self.state()
        with store.database(self.path) as db:
            for sql in ("UPDATE proposal_version SET title='changed'", "DELETE FROM proposal_version"):
                with self.assertRaises(store.sqlite3.IntegrityError):
                    db.execute(sql)
            db.execute("""CREATE TRIGGER fail_task BEFORE INSERT ON production_task WHEN NEW.kind='video'
                          BEGIN SELECT RAISE(ABORT,'Synthetic storage failure'); END""")
        self.assertEqual(self.post(1, "approve")[0], 503)
        self.assertEqual(self.state(), before)
        with store.database(self.path) as db:
            db.execute("DROP TRIGGER fail_task")
        self.assertEqual(self.post(1, "approve")[0], 200)
        self.assertEqual(len(self.state()[-1]), 4)

    def test_approved_snapshot_rejects_replacement(self):
        self.assertEqual(self.post(0, "submit")[0], 200)
        self.assertEqual(self.post(1, "approve")[0], 200)
        approved = self.state()
        with store.database(self.path) as db:
            with self.assertRaises(store.sqlite3.IntegrityError):
                db.execute("""INSERT OR REPLACE INTO proposal_version
                    (proposal_id, version, title, brief, created_by)
                    VALUES (1, 1, 'Replacement', 'Changed', 'fixture-pilot-operator')""")
        self.assertEqual(self.state(), approved)

    def test_brand_lookup_failure_returns_503(self):
        before = self.state()
        failure = store.sqlite3.OperationalError("Synthetic lookup failure")
        with patch.object(store, "brands", side_effect=failure):
            status, body = self.post(0, "submit")
        self.assertEqual(status, 503)
        self.assertNotIn(str(failure), body)
        self.assertEqual(self.state(), before)
        self.assertEqual(self.post(0, "submit")[0], 200)
