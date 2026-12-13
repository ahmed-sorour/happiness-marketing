import http.client
import json
import re
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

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
        report=self.request(run)[2]
        self.assertEqual(report["status"],"succeeded")
        self.assertEqual(len(report["artifact_rows"]),6)
        self.assertEqual(report["actual_usd"],"$0")
        self.assertEqual(report["reserved_tokens"],0)
        self.assertEqual(report["unknown_attempts"],0)
        self.assertIn("local-worker",{e["actor_label"] for e in report["audit_rows"]})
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
        self.assertEqual(self.request(run)[2]["run_notice"],"revoked")

    def test_raw_replacement_and_surrogates(self):
        self.grant()
        with sqlite3.connect(self.path) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT OR REPLACE INTO execution_grant SELECT * FROM execution_grant")
        with self.assertRaises(Refusal) as error:
            self.director.start(1,"\ud800")
        self.assertEqual(error.exception.status,400)
