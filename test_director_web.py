import http.client
import json
import os
import re
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

import director_fixture
import director_web
import director_worker
import lifecycle
import server
import store
from director import Director, Refusal


class ApplicationTest(unittest.TestCase):
    base = "/brands/royal-fit-hub"
    proposal = base + "/proposals/1"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"synthetic.db"
        store.initialize(self.path)
        with store.database(self.path) as db:
            store.create_draft(db,"royal-fit-hub","Synthetic <title>","Local fixture")
            db.commit()
            lifecycle.transition(db,"pilot","royal-fit-hub",1,0,"submit",{})
            lifecycle.transition(db,"pilot","royal-fit-hub",1,1,"approve",{})
        self.server = server.WorkspaceServer(("127.0.0.1",0),self.path,"pilot")
        threading.Thread(target=self.server.serve_forever,daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.director=Director(self.path,"pilot","royal-fit-hub")

    def request(self,path,fields=None,accept="application/json"):
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        try:
            conn.request("GET" if fields is None else "POST",path,None if fields is None else urlencode(fields),
                {"Origin":f"http://127.0.0.1:{self.server.server_port}","Content-Type":"application/x-www-form-urlencoded","Accept":accept})
            response=conn.getresponse()
            body=response.read().decode()
            return response.status,response.getheader("Location"),json.loads(body) if response.getheader("Content-Type","").startswith("application/json") else body
        finally:
            conn.close()

    def grant(self):
        model=self.request(self.proposal+"/execution-plan")[2]
        fields=dict(re.findall(r'name="([^"]+)" value="([^"]*)"',model["authorize_form"]))
        status,url,_=self.request(self.proposal+"/execution-grants",fields)
        self.assertEqual(status,303)
        return url

    def test_operator_journey_and_concurrent_receipts(self):
        grant=self.grant()
        fields={"request_key":"c"*32}
        with ThreadPoolExecutor(4) as pool:
            starts=list(pool.map(lambda _:self.request(grant+"/runs",fields),range(4)))
        self.assertEqual({r[0] for r in starts},{303})
        self.assertEqual(len({r[1] for r in starts}),1)
        run=starts[0][1]
        self.assertEqual(self.request(run)[2]["progress_done"],0)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _:director_worker.tick(self.path,"pilot"),range(12)))
        # Once contention ends, a single worker can finish at most six remaining nodes.
        for _ in range(6):
            if self.request(run)[2]["status"] != "running":
                break
            director_worker.tick(self.path,"pilot")
        report=self.request(run)[2]
        self.assertEqual(report["status"],"succeeded")
        self.assertEqual(len(report["artifact_rows"]),6)
        self.assertEqual(report["actual_usd"],"$0")
        self.assertEqual(report["reserved_tokens"],0)
        self.assertEqual(report["unknown_attempts"],0)
        self.assertIn("local-worker",{e["actor"] for e in report["audit_rows"]})
        self.assertNotIn("correlation",json.dumps(report))
        self.assertTrue(self.request(run+"?cursor=2&limit=2")[2]["audit_prev_url"])
        self.assertIn(grant,self.request(self.proposal,accept="text/html")[2])
        self.assertEqual(self.request(grant+"/runs",fields)[1],run)
        self.assertEqual(self.request(grant+"/runs",{"request_key":"d"*32})[0],409)

    def test_boundary_and_recovery(self):
        plan=self.proposal+"/execution-plan"
        for q in ("?cursor=1","?limit=1&limit=2","?version=%ff","?version=-1"):
            self.assertEqual(self.request(plan+q)[0],400)
        self.assertEqual(self.request(plan+"?ceiling=%D9%A1")[2]["ceiling_tokens"],1)
        self.assertTrue(self.request(plan+"?ceiling=0")[2]["ceiling_error"])
        grant=self.grant()
        key={"request_key":"e"*32}
        with patch.object(Director,"start",side_effect=Refusal(503,"storage_unavailable")):
            status,_,model=self.request(grant+"/runs",key)
        self.assertEqual(status,503)
        self.assertIn(key["request_key"],model["retry_form"])
        self.assertEqual(model["receipt_url"],grant)
        self.assertEqual(self.request(grant+"/runs",{"request_key":"bad"})[0],400)
        self.assertEqual(self.request(grant.replace("royal-fit-hub","unknown")+"/runs",{})[0],404)
        run=self.request(grant+"/runs",key)[1]
        self.assertEqual(self.request(grant+"/revoke",key)[0],303)
        state=self.request(run+"?limit=1")[2]
        self.assertEqual(state["close_reason"],"revoked")
        self.assertEqual(state["run_notice"],director_web.label("ev","close.revoked"))

    def test_raw_replacement_and_surrogates(self):
        self.grant()
        with sqlite3.connect(self.path) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT OR REPLACE INTO execution_grant SELECT * FROM execution_grant")
        with self.assertRaises(Refusal) as error:
            self.director.start(1,"\ud800")
        self.assertEqual(error.exception.status,400)

    def test_scope_failure_retry_and_named_template_overlay(self):
        grant=self.grant()
        fields={"request_key":"0"*32}
        with patch.object(director_web,"grant_data",side_effect=Refusal(503,"storage_unavailable")):
            status,_,response=self.request(grant+"/runs",fields)
        self.assertEqual(status,503)
        self.assertIn(fields["request_key"],response["retry_form"])
        self.assertEqual(self.request(self.proposal)[2]["execution_items"][0]["grant_url"],grant)
        with tempfile.TemporaryDirectory() as directory:
            ui=Path(directory)
            (ui/"page.html").write_text("$body")
            (ui/"director_plan.html").write_text("$proposal_title $authorize_form $node_rows")
            (ui/"director_node_row.html").write_text("<p>$node_label</p>")
            with patch.object(server,"UI",ui):
                status,_,body=self.request(self.proposal+"/execution-plan?ceiling=20000",accept="text/html")
        self.assertEqual(status,200)
        self.assertIn("Synthetic &lt;title&gt;",body)
        self.assertIn("محلل السوق",body)
        self.assertIn('name="request_key"',body)

    def test_served_browser_states(self):
        def capture(name,url,status=200,fields=None):
            code,_,html=self.request(url,fields,accept="text/html")
            self.assertEqual(code,status)
            self.assertEqual(html.count("<h1"),1)
            self.assertLessEqual(len(re.findall(r" data-focus(?:[ =>])",html)),1)
            if directory:=os.environ.get("WP5_BROWSER_PAGES"):
                dest=Path(directory)
                dest.mkdir(parents=True,exist_ok=True)
                (dest/(name+".html")).write_text(html,encoding="utf-8")
        plan=self.proposal+"/execution-plan"
        capture("preview",plan)
        capture("invalid-ceiling",plan+"?ceiling=0",400)
        grant=self.grant()
        capture("active-grant",grant)
        with patch.object(Director,"start",side_effect=Refusal(503,"storage_unavailable")):
            capture("unavailable",grant+"/runs",503,{"request_key":"f"*32})
        run=self.request(grant+"/runs",{"request_key":"8"*32})[1]
        capture("running",run)
        worker=Director(self.path,"pilot","royal-fit-hub")
        worker.actor="local-worker"
        self.assertNotEqual(self.director.actor,worker.actor)
        now=int(worker.clock())
        worker.clock=lambda:now
        token=worker.claim(1)[0]
        pending=self.request(run)[2]
        self.assertEqual(pending["unknown_attempts"],0)
        self.assertEqual(pending["usage_rows"][0]["input_text"],"—")
        self.assertEqual(pending["usage_rows"][0]["charged_text"],pending["reserved_tokens"])
        worker.complete(1,token,director_fixture.TypedFailure("transient"))
        capture("retrying",run)
        now+=2
        for _ in range(6):
            worker.step(1)
        state=self.request(run)[2]
        self.assertEqual((state["status"],state["unknown_attempts"]),("succeeded",1))
        capture("succeeded-partial",run)
        for page,cursor in enumerate((0,2,len(state["audit_rows"])-1)):
            capture("audit-"+str(page),run+f"?cursor={cursor}&limit=2")
        def start(ceiling):
            preview=self.director.preview(1,1,1,ceiling)
            grant_id=self.director.authorize(1,1,1,preview["digest"],"grant"+str(ceiling),ceiling)["grant_id"]
            key=self.director.start(grant_id,"start"+str(ceiling))
            return key,self.base+"/execution-runs/"+str(key)
        key,url=start(1)
        worker.step(key)
        state=self.request(url)[2]
        self.assertTrue(any(n["failure_reason_label"] for n in state["node_rows"]))
        self.assertTrue(any(n["blocked_by_label"] for n in state["node_rows"]))
        capture("budget-denial",url)
        key,url=start(90000)
        worker.step(key)
        self.request(url+"/cancel",{"request_key":"a"*32})
        capture("cancelled",url)
        key,url=start(80000)
        worker.step(key)
        token=worker.claim(key)[0]
        worker.complete(key,token,director_fixture.TypedFailure("invalid_input"))
        failed=self.request(url+"?limit=1")[2]
        node=next(n for n in failed["node_rows"] if n["state"]=="failed")
        self.assertIn(node["node_label"],failed["run_notice"])
        self.assertIn(str(node["attempt_number"]),failed["run_notice"])
        capture("partial-failure",url)
        key,url=start(70000)
        now+=4000
        worker.step(key)
        capture("expired",url)
        key,url=start(60000)
        gid=self.request(url)[2]["grant_id"]
        self.request(self.base+f"/execution-grants/{gid}/revoke",{"request_key":"b"*32})
        capture("revoked",url)
        fields=dict(request_key="1"*32,version="1",approval="1",ceiling="200",digest="0"*64)
        capture("stale",self.proposal+"/execution-grants",409,fields)

    def test_retry_budget_denial_names_attempted_step(self):
        d = self.director
        preview = d.preview(1,1,1)
        grant = d.authorize(1,1,1,preview["digest"],"measure")
        sample = d.start(grant["grant_id"],"measure")
        worker = Director(self.path,"pilot","royal-fit-hub")
        worker.actor = "local-worker"
        worker.claim(sample)
        reservation = d.inspect(sample)["attempts"][0]["reserved"]
        d.cancel(sample,"stop")
        # The ceiling participates in the content digest: allow a few tokens of headroom.
        ceiling = reservation + 8
        p = d.preview(1,1,1,ceiling)
        grant = d.authorize(1,1,1,p["digest"],"bounded",ceiling)
        run = d.start(grant["grant_id"],"bounded")
        token = worker.claim(run)[0]
        worker.complete(run,token,director_fixture.TypedFailure("transient"))
        now = int(worker.clock()) + 5
        worker.clock = lambda: now
        worker.step(run)
        model = self.request(self.base+f"/execution-runs/{run}?limit=1")[2]
        self.assertEqual(model["status"],"failed")
        self.assertEqual(model["node_rows"][0]["attempt_number"],1)
        self.assertIn("سقف",model["run_notice"])
        self.assertNotIn("قبل المحاولة الأولى",model["run_notice"])

    def test_cli_starts_worker_and_serves_workspace(self):
        import socket
        import subprocess
        import sys
        import time

        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port = sock.getsockname()[1]
        process = subprocess.Popen([sys.executable, "server.py", "--db", str(self.path),
                                    "--port", str(port)], stderr=subprocess.PIPE)
        try:
            for _ in range(100):
                if process.poll() is not None:
                    self.fail(process.stderr.read().decode())
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
                try:
                    conn.request("GET", self.proposal + "/execution-plan")
                    self.assertEqual(conn.getresponse().status,200)
                    break
                except ConnectionRefusedError:
                    time.sleep(0.05)
                finally:
                    conn.close()
            else:
                self.fail("CLI did not start")
        finally:
            process.terminate()
            process.communicate(timeout=5)
