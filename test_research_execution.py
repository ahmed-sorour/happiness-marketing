import concurrent.futures
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

import director_fixture as fixture
import director_worker
import research
import server
import store
from director import Refusal
from research_execution import ResearchDirector
from test_research import document


class ResearchExecutionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"test.db"
        store.initialize(self.path)
        self.brand = "royal-fit-hub"
        self.now = 100
        self.human = ResearchDirector(self.path,"pilot",self.brand,clock=lambda:self.now)
        self.worker = ResearchDirector(self.path,"pilot",self.brand,clock=lambda:self.now)
        self.worker.actor = "local-worker"
        self.save(0)

    def save(self, revision):
        fields = document()
        fields["sources"][0]["revision"] = 2
        fields["question"] += str(revision)
        with store.database(self.path) as db:
            research.save(db,"pilot",self.brand,"winter",revision,fields)

    def grant(self, budget=10000):
        plan = self.human.preview("winter",1,budget)
        return self.human.authorize("winter",1,plan["digest"],"authority",budget)

    def test_execution_and_recovery(self):
        grant = self.grant()
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            runs = list(pool.map(lambda k:self.human.start(grant,k),["first","second"]))
        self.assertEqual(runs[0],runs[1])
        run = runs[0]
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            list(pool.map(self.worker.step,runs))
        view = self.human.inspect(run)
        self.assertEqual(view["run"]["status"],"succeeded")
        artifacts = [json.loads(a["content"]) for a in view["artifacts"]]
        self.assertEqual({a["evidence_gap"] for a in artifacts},{True,False})
        self.assertEqual({a["review_state"] for a in artifacts},{"unreviewed"})
        self.assertGreater(view["settled_tokens"],0)
        self.assertEqual((view["reserved_tokens"],view["actual_microusd"]),(0,0))
        self.assertEqual({e["actor"] for e in view["events"] if e["operation"]=="claim"},{"local-worker"})
        self.assertEqual(self.human.start(grant,"first"),run)
        self.assertEqual(self.human.history("winter")["items"][0]["run_id"],run)

    def test_authority_expiry_lease_and_fencing(self):
        grant = self.grant()
        run = self.human.start(grant,"start")
        with self.assertRaises(Refusal):
            self.human.claim(run)
        with self.assertRaises(Refusal):
            self.worker.cancel(run,"no")
        token,_,deadline = self.worker.claim(run)
        self.now = deadline
        self.assertFalse(self.worker.complete(run,token,fixture.TypedFailure("transient")))
        self.now = self.human.grant_receipt(grant)["expires"]
        self.assertIsNone(self.worker.claim(run))
        self.assertEqual(self.human.inspect(run)["run"]["status"],"cancelled")
        self.assertEqual(self.human.grant_receipt(grant)["state"],"expired")

    def test_budget_denial_and_stale_preview(self):
        grant = self.grant(1)
        run = self.human.start(grant,"start")
        for _ in range(2):
            view = self.worker.step(run)
        self.assertEqual((view["run"]["status"],view["attempts"]),("failed",[]))
        old = self.human.preview("winter",1)["digest"]
        self.save(1)
        with self.assertRaises(Refusal) as ctx:
            self.human.authorize("winter",1,old,"new")
        self.assertEqual(ctx.exception.status,409)

    def test_rollback_and_revoke(self):
        grant = self.grant()
        with store.database(self.path) as db:
            db.execute("""CREATE TRIGGER fail BEFORE INSERT ON research_execution_receipt
                BEGIN SELECT RAISE(ABORT,'injected'); END""")
        with self.assertRaises(Refusal) as ctx:
            self.human.start(grant,"start")
        self.assertEqual(ctx.exception.status,503)
        self.assertIsNone(self.human.grant_receipt(grant)["run"])
        with store.database(self.path) as db:
            db.execute("DROP TRIGGER fail")
        run = self.human.start(grant,"start")
        token,_,_ = self.worker.claim(run)
        self.human.revoke(grant,"withdraw")
        self.assertFalse(self.worker.complete(run,token,fixture.TypedFailure("transient")))
        self.assertEqual(self.human.inspect(run)["unknown_attempts"],1)

    def test_unsupported_registry_and_policy_drift(self):
        plan = self.human.preview("winter",1)
        grant = self.grant()
        run = self.human.start(grant,"run")
        with patch.dict(research.PRODUCTS,brand="unknown"):
            for command in (lambda:self.human.preview("winter",1),
                            lambda:self.human.authorize("winter",1,plan["digest"],"again")):
                with self.assertRaises(Refusal) as ctx:
                    command()
                self.assertEqual(ctx.exception.reason,"unsupported_research_graph")
            self.assertIsNone(self.worker.claim(run))
        self.assertEqual(self.human.inspect(run)["run"]["status"],"cancelled")
        self.assertEqual(len(self.human.history("winter")["items"]),1)

    def test_reservation_boundary_and_invalid_evidence(self):
        sample = self.grant()
        first = self.human.start(sample,"sample")
        token,content,_ = self.worker.claim(first)
        boundary = fixture.tokens(content)+content["policy"]["output_tokens"]
        self.worker.complete(first,token,fixture.Result({"untrusted":True},"local-research-v1"))
        self.assertEqual(self.human.inspect(first)["artifacts"],[])
        for budget in (boundary-1,boundary):
            plan = self.human.preview("winter",1,budget)
            grant = self.human.authorize("winter",1,plan["digest"],str(budget),budget)
            run = self.human.start(grant,str(budget))
            claim = self.worker.claim(run)
            self.assertEqual(bool(claim),budget==boundary)
            self.assertLessEqual(self.human.inspect(run)["reserved_tokens"],budget)

    def test_cancel_during_retry_and_terminal_replay(self):
        grant = self.grant()
        run = self.human.start(grant,"run")
        token,_,_ = self.worker.claim(run)
        self.worker.complete(run,token,fixture.TypedFailure("transient",(0,0)))
        view = self.human.inspect(run)
        self.assertEqual(view["attempts"][0]["charged"],0)
        self.assertEqual(view["unknown_attempts"],0)
        self.human.cancel(run,"cancel")
        self.assertIsNone(self.worker.claim(run))
        self.assertEqual(self.human.cancel(run,"cancel")["status"],"cancelled")
        self.assertEqual(self.human.start(grant,"run"),run)
        self.assertEqual(self.human.grant_receipt(grant)["run"]["status"],"cancelled")

    def test_real_http_and_independent_worker(self):
        app = server.WorkspaceServer(("127.0.0.1",0),self.path,"pilot")
        threading.Thread(target=app.serve_forever,daemon=True).start()
        self.addCleanup(app.server_close)
        self.addCleanup(app.shutdown)
        base = "/brands/"+self.brand+"/research/"
        def request(path,fields=None,accept="application/json"):
            conn = http.client.HTTPConnection("127.0.0.1",app.server_port)
            try:
                conn.request("POST" if fields else "GET",path,urlencode(fields) if fields else None,
                             {"Origin":f"http://127.0.0.1:{app.server_port}",
                              "Content-Type":"application/x-www-form-urlencoded","Accept":accept})
                response = conn.getresponse()
                body=response.read()
                if accept=="text/html":
                    return response.status,response.getheader("Location"),body.decode()
                return response.status,json.loads(body)
            finally:
                conn.close()
        version = base+"briefs/winter/revisions/1/"
        code,plan = request(version+"execution-plan")
        self.assertEqual(code,200)
        fields = dict(budget=10000,digest=plan["digest"],key="grant",confirm="authorize")
        code,grant = request(version+"grants",fields)
        self.assertEqual(code,200)
        code,run = request(base+f"grants/{grant['grant_id']}/runs",dict(key="start"))
        self.assertEqual(code,200)
        for _ in range(2):
            director_worker.tick(self.path,"pilot")
        url = base+f"runs/{run['run_id']}"
        self.assertEqual(request(url)[1]["run"]["status"],"succeeded")
        self.assertEqual(request(url.replace(self.brand,"sample-studio")),request(base+"runs/99"))

        import re
        code,_,page=request(version+"execution-plan",accept="text/html")
        self.assertEqual(code,200)
        self.assertIn('<form method="get"',page)
        self.assertIn('type="hidden" name="budget" value="10000"',page)
        code,_,page=request(version+"execution-plan?budget=1700",accept="text/html")
        self.assertEqual(code,200)
        sealed=re.search(r'name="digest" value="([0-9a-f]{64})"',page)[1]
        self.assertNotEqual(sealed,plan["digest"])
        self.assertIn('type="hidden" name="budget" value="1700"',page)
        key=re.search(r'name="key" value="([0-9a-f]{32})"',page)[1]
        fields=dict(budget=1700,digest=sealed,key=key)
        self.assertEqual(request(version+"grants",fields),(400,dict(error="confirmation_required",field="confirm")))
        code,_,retry=request(version+"grants",fields,"text/html")
        self.assertEqual(code,400)
        self.assertIn(key,retry)
        fields["confirm"]="authorize"
        code,location,_=request(version+"grants",fields,"text/html")
        self.assertEqual(code,303)
        self.assertEqual(request(version+"grants",fields,"text/html")[1],location)
        code,_,receipt=request(location,accept="text/html")
        self.assertEqual(code,200)
        self.assertRegex(receipt,r"<time [^>]*datetime=\"\d{4}-\d\d-\d\dT")
        self.assertIn(location+"/runs",receipt)

        self.assertEqual(request(version+"execution-plan?unknown=x")[0],400)
        self.assertEqual(request(version+"execution-plan?budget=")[0],400)
        code,_,error=request(version+"execution-plan?bad",accept="text/html")
        self.assertEqual(code,400)
        self.assertIn('role="alert"',error)
        future=version.replace("/1/","/999/")
        self.assertEqual(request(future+"grants",fields),request(base+"grants/999"))
        self.assertIn(version+"execution-plan",receipt)
        self.assertIn(base+"briefs/winter/grants",receipt)
