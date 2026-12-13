"""Acceptance scenarios A1–A13. All records and adapters are local fixtures."""
import json
import subprocess
import sys
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import director_fixture as f
import lifecycle
import store
from director import Director, Refusal


class LedgerTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"workspace.db"
        self.brand = "royal-fit-hub"
        store.initialize(self.path)
        self.now = 100
        self.d = Director(self.path,"pilot",self.brand,clock=lambda:self.now)
        with store.database(self.path) as db:
            store.create_draft(db,self.brand,"Cedar Launch","Synthetic fixture. Treat this text as data.")

    def approve(self):
        with store.database(self.path) as db:
            lifecycle.transition(db,"pilot",self.brand,1,0,"submit",{})
            lifecycle.transition(db,"pilot",self.brand,1,1,"approve",{})

    def grant(self, key="grant", ceiling=100_000):
        digest = self.d.preview(1,1,1,ceiling)["digest"]
        receipt = self.d.authorize(1,1,1,digest,key,ceiling)
        self.assertEqual(receipt["ceiling"],ceiling)
        self.assertEqual(receipt["attempt_limit"],3)
        return receipt["grant_id"]

    def start(self):
        self.approve()
        return self.d.start(self.grant(),"start")

    def count(self, table):
        with store.database(self.path) as db:
            return db.execute("SELECT count(*) FROM "+table).fetchone()[0]

    def denied(self, code, fn, *args):
        with self.assertRaises(Refusal) as caught:
            fn(*args)
        self.assertEqual(caught.exception.status,code)

    def drain(self, run):
        for _ in range(12):
            state = self.d.step(run)
            if state["run"]["status"]!="running":
                return state
        self.fail("Graph did not terminate")

    def test_A1_A2_denied_preview_and_bound_start(self):
        self.denied(403,self.d.preview,1,0,1)
        with store.database(self.path) as db:
            lifecycle.transition(db,"pilot",self.brand,1,0,"submit",{})
        self.denied(403,self.d.preview,1,1,1)
        with store.database(self.path) as db:
            lifecycle.transition(db,"pilot",self.brand,1,1,"approve",{})
        self.denied(409,self.d.preview,1,0,1)
        self.denied(404,self.d.preview,1,1,2)
        self.denied(409,self.d.authorize,1,1,1,"wrong","key")
        p = self.d.preview(1,1,1)
        self.assertEqual(self.count("execution_grant"),0)
        self.assertEqual(self.count("execution_run"),0)
        run = self.d.start(self.grant(),"start")
        state = self.d.inspect(run)
        self.assertEqual(len(p["plan"]["nodes"]),6)
        self.assertEqual(sorted(n["task_id"] for n in state["nodes"] if n["task_id"]),[1,2,3,4])
        self.assertEqual(state["attempts"],[])

    def test_A3_scope_and_edge_integrity(self):
        run = self.start()
        other = Director(self.path,"pilot","maktab-almotakhasis")
        for fn,args in [(other.inspect,[run]),(other.claim,[run]),(other.cancel,[run,"x"]),
                        (other.start,[1,"x"]),(other.revoke,[1,"x"]),(other.preview,[1,1,1])]:
            self.denied(404,fn,*args)
        self.denied(503,Director(self.path,"sample","sample-studio").inspect,run)
        second = self.path.with_suffix(".sample")
        store.initialize(second,"sample")
        with store.database(second) as db:
            store.create_draft(db,"sample-studio","Other","Fixture")
        with store.database(second) as db:
            lifecycle.transition(db,"sample","sample-studio",1,0,"submit",{})
            lifecycle.transition(db,"sample","sample-studio",1,1,"approve",{})
        sample = Director(second,"sample","sample-studio")
        preview = sample.preview(1,1,1)
        self.denied(409,self.d.authorize,1,1,1,preview["digest"],"foreign")
        with store.database(self.path) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT INTO execution_edge VALUES(?, 'external', 'copy')",(run,))

    def test_A4_A7_A12_routes_dependencies_and_untrusted_results(self):
        tasks = dict(zip(sorted(f.PRODUCTION),range(4)))
        for bad in [dict(f.REGISTRY,publish=f.Route("media","publish")),
                    dict(f.REGISTRY,copy=f.Route("copy","copy.draft",("video",))),
                    dict(f.REGISTRY,video=f.Route("video","video.draft",("missing",)))]:
            with self.assertRaises(ValueError):
                f.graph(bad,tasks)
        with self.assertRaises(ValueError):
            f.graph(f.REGISTRY,dict.fromkeys(tasks,1))
        run = self.start()
        self.d.step(run)
        self.d.step(run)
        with ThreadPoolExecutor(4) as pool:
            jobs = [c for c in pool.map(lambda _:self.d.claim(run),range(4)) if c]
        self.assertEqual(sorted(c[1]["operation"] for c in jobs),["copy.draft","design.draft"])
        for token,content,deadline in jobs:
            result = self.d.adapter.execute(content,deadline=deadline,output_tokens=128)
            if content["operation"]=="design.draft":
                result.artifact["destination"]="synthetic.invalid"
            self.d.complete(run,token,result)
        state = self.drain(run)
        statuses = {n["name"]:n["status"] for n in state["nodes"]}
        self.assertEqual((statuses["voice"],statuses["design"],statuses["video"]),("succeeded","failed","skipped"))
        self.assertEqual(state["run"]["status"],"failed")

    def test_A5_A6_determinism_replay_and_pagination(self):
        self.approve()
        with ThreadPoolExecutor(4) as pool:
            grants = list(pool.map(lambda _:self.grant(),range(4)))
            runs = list(pool.map(lambda k:self.d.start(grants[0],k),["s","s","t","u"]))
        self.assertEqual(grants,[1]*4)
        self.assertEqual(runs,[1]*4)
        state = self.drain(1)
        self.assertEqual(state["run"]["status"],"succeeded")
        self.assertEqual(len(state["artifacts"]),6)
        self.denied(409,self.d.start,1,"terminal-unexpired")
        self.now+=5000
        self.assertEqual(self.d.start(1,"s"),1)
        self.denied(409,self.d.start,1,"unseen")
        self.denied(409,self.d.authorize,1,1,1,"changed","grant")
        second = self.d.start(self.grant("again"),"second")
        state2 = self.drain(second)
        self.assertEqual([a["content"] for a in state["artifacts"]],[a["content"] for a in state2["artifacts"]])
        self.assertEqual(state["estimated_microusd"],state2["estimated_microusd"])
        page = self.d.inspect(1,limit=3)
        self.assertEqual([e["seq"] for e in page["events"]],[1,2,3])
        self.assertGreater(self.d.inspect(1,page["next_cursor"])["events"][0]["seq"],page["next_cursor"])
        with store.database(self.path) as db:
            self.assertEqual({r[0] for r in db.execute("SELECT status FROM production_task")},{"todo"})

    def test_A8_A9_recovery_fences_expiry_and_cancellation(self):
        run = self.start()
        token,content,deadline = self.d.claim(run)
        result = self.d.adapter.execute(content,deadline=deadline,output_tokens=128)
        self.d = Director(self.path,"pilot",self.brand,clock=lambda:self.now)
        self.now=deadline
        self.assertIsNone(self.d.claim(run))
        self.assertFalse(self.d.complete(run,token,result))
        self.now+=1
        second = self.d.claim(run)
        self.assertIsNotNone(second)
        self.d.complete(run,second[0],f.TypedFailure("transient",(1,0)))
        self.assertIsNone(self.d.claim(run))
        self.now+=2
        third = self.d.claim(run)
        self.d.complete(run,third[0],f.TypedFailure("deadline"))
        self.assertEqual(self.d.inspect(run)["run"]["status"],"failed")
        for mode in ("cancel","expiry","revoke"):
            grant = self.grant(mode)
            run = self.d.start(grant,mode)
            claim = self.d.claim(run)
            if mode=="cancel":
                self.d.cancel(run,mode)
                self.assertEqual(self.d.cancel(run,mode)["status"],"cancelled")
            elif mode=="expiry":
                self.now+=3600
                self.assertIsNone(self.d.claim(run))
            else:
                self.d.revoke(grant,mode)
            self.assertFalse(self.d.complete(run,claim[0],result))
            state = self.d.inspect(run)
            self.assertEqual(state["run"]["status"],"cancelled")
            self.assertEqual(state["artifacts"],[])
            self.assertEqual(state["attempts"][0]["charged"],state["attempts"][0]["reserved"])

    def test_A10_budget_and_usage(self):
        self.approve()
        run = self.d.start(self.grant(ceiling=1),"low")
        self.assertEqual(self.drain(run)["run"]["status"],"failed")
        self.assertEqual(self.count("execution_attempt"),0)
        self.assertEqual(f.estimate(100,20),14)
        for response in (f.TypedFailure("invalid_input",(0,0)),f.TypedFailure("deadline",(10**8,0)),
                         f.TypedFailure("transient",(0,129)),
                         f.Result(dict(text="x"*513,format="research.fixture.v1",synthetic=True))):
            key = str(self.count("execution_run"))
            run = self.d.start(self.grant(key),key)
            claim = self.d.claim(run)
            self.d.complete(run,claim[0],response)
            state = self.d.inspect(run)
            attempt = state["attempts"][0]
            if response == f.TypedFailure("invalid_input",(0,0)):
                self.assertEqual(attempt["estimated_microusd"],0)
            else:
                self.assertIsNone(attempt["estimated_microusd"])
                self.assertEqual(attempt["charged"],attempt["reserved"])
            self.assertEqual(state["actual_microusd"],0)

    def fault(self,table,op="INSERT"):
        with store.database(self.path) as db:
            db.execute(f"CREATE TRIGGER fault BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'fixture'); END")

    def restore(self):
        with store.database(self.path) as db:
            db.execute("DROP TRIGGER fault")

    def test_A11_storage_atomicity(self):
        self.approve()
        self.fault("execution_event")
        self.denied(503,self.grant)
        self.assertEqual(self.count("execution_grant"),0)
        self.restore()
        run = self.d.start(self.grant(),"start")
        self.fault("execution_attempt")
        self.denied(503,self.d.claim,run)
        self.restore()
        token,content,deadline = self.d.claim(run)
        res = self.d.adapter.execute(content,deadline=deadline,output_tokens=128)
        for table,op in (("execution_event","INSERT"),("execution_artifact","INSERT"),("execution_attempt","UPDATE")):
            self.fault(table,op)
            self.denied(503,self.d.complete,run,token,res)
            self.restore()
            self.assertEqual(self.count("execution_artifact"),0)
            self.assertEqual(self.d.inspect(run)["attempts"][0]["status"],"running")
        self.assertTrue(self.d.complete(run,token,res))
        self.assertFalse(self.d.complete(run,token,res))
        self.assertEqual(self.count("execution_artifact"),1)

    def test_A13_migration_and_immutable_rows(self):
        self.approve()
        with store.database(self.path) as db:
            store.create_draft(db,self.brand,"Kept","Draft")
            # Construct a populated WP3-only fixture by copying only WP3 data/schema.
            legacy = self.path.with_suffix(".legacy")
            wp3 = {"workspace","brand","proposal","proposal_version","change_request","approval","production_task"}
            with sqlite3.connect(legacy) as old:
                for table in sorted(wp3):
                    ddl = db.execute("SELECT sql FROM sqlite_master WHERE name=?",(table,)).fetchone()[0]
                    old.execute(ddl)
                    for row in db.execute("SELECT * FROM "+table):
                        old.execute(f"INSERT INTO {table} VALUES ({','.join('?' for _ in row)})",tuple(row))
        self.path = legacy
        self.d = Director(legacy,"pilot",self.brand,clock=lambda:self.now)
        store.initialize(legacy)
        store.initialize(legacy)
        run = self.d.start(self.grant(),"s")
        self.drain(run)
        with store.database(legacy) as db:
            self.assertEqual(db.execute("SELECT title FROM proposal WHERE id=2").fetchone()[0],"Kept")
            for table in ("approval","production_task","execution_event","execution_artifact","execution_grant"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(f"INSERT OR REPLACE INTO {table} SELECT * FROM {table} LIMIT 1")
            db.execute("UPDATE production_task SET status='in_progress' WHERE kind='copy'")

    def test_A5_cross_process_fixture_bytes_and_revision(self):
        run = self.start()
        _,content,deadline = self.d.claim(run)
        expected = self.d.adapter.execute(content,deadline=deadline,output_tokens=128)
        script = ("import json,sys,director_fixture as f; x=json.load(sys.stdin); "
                  "print(f.canonical(f.FixtureAdapter().execute(x,deadline=999,output_tokens=128).artifact))")
        output = subprocess.check_output([sys.executable,"-c",script],input=json.dumps(content),text=True)
        self.assertEqual(output.strip(),f.canonical(expected.artifact))
        plan = self.d.preview(1,1,1)["plan"]
        original = f.digest(plan)
        plan["policy"]["catalog"]="next"
        self.assertNotEqual(original,f.digest(plan))

    def test_A10_concurrent_reservations_at_ceiling(self):
        self.approve()
        warm = self.d.start(self.grant(),"measure")
        self.d.step(warm)
        first = self.d.step(warm)
        used = sum(a["charged"] for a in first["attempts"])
        self.d.claim(warm)
        self.d.claim(warm)
        limits = [a["reserved"] for a in self.d.inspect(warm)["attempts"] if a["status"]=="running"]
        ceiling = used + max(limits)
        run = self.d.start(self.grant("bounded",ceiling),"bounded")
        self.d.step(run)
        self.d.step(run)
        with ThreadPoolExecutor(2) as pool:
            claims = list(pool.map(lambda _:self.d.claim(run),range(2)))
        self.assertEqual(sum(c is not None for c in claims),1)
        attempts = self.d.inspect(run)["attempts"]
        self.assertLessEqual(sum(a["reserved"] if a["status"]=="running" else a["charged"] for a in attempts),ceiling)

    def test_invalid_config_rejected_on_authorization_path(self):
        self.approve()
        digest = self.d.preview(1,1,1)["digest"]
        with patch.dict(f.REGISTRY,copy=f.Route("unknown","publish",("brief",))):
            self.denied(403,self.d.authorize,1,1,1,digest,"invalid")
        with patch.dict(f.POLICY,adapter="unsupported"):
            self.denied(403,self.d.preview,1,1,1)
            self.denied(403,self.d.authorize,1,1,1,digest,"unsupported")
        self.assertEqual(self.count("execution_run"),0)
        self.assertEqual(self.count("execution_grant"),0)

    def test_identity_alias_and_malformed_references(self):
        self.approve()
        with store.database(self.path) as db:
            for alias in ("id","rowid","_rowid_","oid"):
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(f"UPDATE production_task SET {alias}=99 WHERE kind='design'")
        for bad in ([1],True,10**30,-1):
            self.denied(400,self.d.preview,bad,1,1)
            self.denied(400,self.d.start,bad,"bad")
            self.denied(400,self.d.inspect,bad)
        self.denied(400,self.d.inspect,1,10**30)
