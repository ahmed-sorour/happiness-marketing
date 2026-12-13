import json
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from unittest import TestCase
from unittest.mock import patch

import store
import proposal_view
from test_workspace import WorkspaceFixture


class LifecycleTest(WorkspaceFixture, TestCase):
    def setUp(self):
        super().setUp()
        self.headers = {"Accept": "application/json", "Origin": self.base, "Content-Type": "application/x-www-form-urlencoded"}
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
        self.assertEqual(comments[0][4], "resolved")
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

    def test_detail_and_browser_contract(self):
        self.headers.pop("Accept")
        path = "/brands/royal-fit-hub/proposals/1"
        self.assertIn(path, self.request("/brands/royal-fit-hub"))
        self.assertIn("/versions/0/submit", self.request(path))
        self.assertEqual(self.post(0, "submit")[0], 303)
        listing = self.request("/brands/royal-fit-hub")
        self.assertIn(path, listing)
        self.assertIn('data-status="in_review"', listing)
        self.assertIn("/versions/1/approve", self.request(path))
        self.assertEqual(self.post(1, "request-changes", comment="<edit>")[0], 303)
        revision = self.request(path)
        self.assertIn("&lt;edit&gt;", revision)
        self.assertIn("/versions/1/resubmit", revision)
        code, body = self.post(1, "resubmit", title=" ", brief="<keep>")
        self.assertEqual(code, 400)
        self.assertIn("&lt;keep&gt;", body)
        self.assertIn("أدخل العنوان.", body)
        self.assertEqual(self.post(1, "resubmit", title="Revised", brief="New")[0], 303)
        code, body = self.post(1, "request-changes", comment="<keep>")
        self.assertEqual(code, 409)
        self.assertIn('data-conflict="stale_version"', body)
        self.assertIn("&lt;keep&gt;", body)
        self.assertIn("/versions/2/approve", body)
        self.assertEqual(self.post(2, "approve")[0], 303)
        page = self.request(path)
        self.assertIn("Synthetic", page)
        self.assertIn("Revised", page)
        self.assertIn("/tasks/copy/advance", page)
        self.assertEqual(page.count('/advance"'), 4)
        code, body = self.post(2, "request-changes", comment="<unsaved>")
        self.assertEqual(code, 409)
        self.assertIn('data-conflict="invalid_transition"', body)
        self.assertIn("&lt;unsaved&gt;", body)
        self.assertNotIn("/versions/2/approve", body)
        missing = self.exchange(path + "9", None)
        self.assertEqual(missing[0], 404)
        for brand in ("maktab-almotakhasis", "sample-studio"):
            self.assertEqual(self.exchange(f"/brands/{brand}/proposals/1", None), missing)

    def test_comment_validation_and_scoped_failure(self):
        self.assertEqual(self.post(0, "submit")[0], 200)
        for comment, expected in (("", "comment_required"), ("x"*3001, "comment_too_long")):
            code, body = self.post(1, "request-changes", comment=comment)
            self.assertEqual(code, 400)
            self.assertEqual(json.loads(body)["field_errors"], {"comment": expected})
        self.headers.pop("Accept")
        before = self.state()
        with store.database(self.path) as db:
            db.execute("""CREATE TRIGGER fail_comment BEFORE INSERT ON change_request
                          BEGIN SELECT RAISE(ABORT,'Fixture failure'); END""")
        code, body = self.post(1, "request-changes", comment="<keep>")
        self.assertEqual(code, 503)
        self.assertIn("لم يُحفظ", body)
        self.assertIn("أعد المحاولة", body)
        self.assertIn("&lt;keep&gt;", body)
        self.assertIn("/versions/1/request-changes", body)
        self.assertEqual(before, self.state())

    def test_accessible_bindings_and_navigation(self):
        from server import LABELS, render
        self.assertEqual(self.post(0, "submit")[0], 200)
        self.assertEqual(self.post(1, "request-changes", comment="Edit")[0], 200)
        self.headers.pop("Accept")
        code, body = self.post(1, "resubmit", title="", brief="<keep>")
        self.assertEqual(code, 400)
        self.assertIn('aria-current="page"><bdi>Royal Fit Hub', body)
        self.assertNotIn('href="/brands/sample-studio"', body)

        def bindings(feedback):
            captured = {}
            def capture(name, **fields):
                captured.setdefault(name, []).append(fields)
                return render(name, **fields)
            with store.database(self.path) as db:
                model = proposal_view.detail(db, "royal-fit-hub", 1)
                proposal_view.render_detail(model, feedback, capture, LABELS)
            return captured

        data = bindings({"values": {"title": "", "brief": "<keep>"}, "conflict": "",
                         "notice": "invalid_fields", "field_errors": {"title": "title_required"}})
        form = data["actions_resubmit"][0]
        self.assertEqual([form[k + "_invalid"] for k in ("comment", "title", "brief")],
                         ["false", "true", "false"])
        self.assertEqual(form["brief_value"], "&lt;keep&gt;")
        request = data["change_request_item"][0]
        self.assertEqual(request["status_label"], LABELS["cr_status.open"])
        self.assertRegex(request["created_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(request["requested_by_label"], LABELS["actor.fixture-pilot-operator"])
        self.assertEqual(self.post(1, "resubmit", title="Edited", brief="Updated")[0], 303)
        self.assertEqual(self.post(2, "approve")[0], 303)
        code, body = self.post(1, "request-changes", comment="<kept>")
        self.assertEqual(code, 409)
        self.assertIn('dir="auto" aria-label="' + LABELS["field.comment"] + '">&lt;kept&gt;', body)
        tasks = bindings({})["task_advance"]
        self.assertEqual(len(tasks), 4)
        for task in tasks:
            self.assertIn(task["kind_label"], task["advance_label"])
            self.assertEqual(task["next_status"], "in_progress")
        self.assertEqual(self.post(2, "tasks/copy/advance", status="in_progress")[0], 303)
        self.assertEqual(bindings({})["task_advance"][0]["next_status"], "done")
        self.assertEqual(self.post(2, "tasks/copy/advance", status="done")[0], 303)
        self.assertEqual(len(bindings({})["task_advance"]), 3)
