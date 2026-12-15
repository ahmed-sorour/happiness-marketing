import http.client
import json
import sqlite3
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

import lifecycle
import research
import server
import store
from director import Director, Refusal
from director_fixture import canonical, digest


def document():
    return dict(question="Synthetic <offer>?", intended_use="Fixture planning", market="AE",
                language="ar-AE", dialect="Gulf", register="formal", observed_from="2026-12-01",
                observed_to="2026-12-02", products=["market","brand"],
                sources=[dict(source_id="catalog",revision=2),dict(source_id="guide",revision=1)])


class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"local.db"
        self.brand="royal-fit-hub"
        store.initialize(self.path)

    def save(self, fields=None, expected=0, brand=None):
        with store.database(self.path) as db:
            return research.save(db,"pilot",brand or self.brand,"winter",expected,fields or document())

    def preview(self, revision=1):
        with store.database(self.path) as db:
            db.execute("PRAGMA query_only=ON")
            return research.preview(db,"pilot",self.brand,"winter",revision)

    def test_concurrent_save_and_canonical_preview(self):
        with ThreadPoolExecutor(4) as pool:
            receipts=list(pool.map(lambda _:self.save(),range(6)))
        self.assertEqual(len({r["digest"] for r in receipts}),1)
        fields=document()
        fields["sources"].reverse()
        fields["products"].reverse()
        self.assertEqual(self.save(fields),receipts[0])
        first=self.preview()
        self.assertEqual(self.preview(),first)
        self.assertEqual(digest(first["plan"]),first["digest"])
        with patch.object(research,"REGISTRY_REVISION","fixture-graph-v2"):
            self.assertNotEqual(self.preview()["digest"],first["digest"])
        self.assertEqual([n["capability"] for n in first["plan"]["graph"]],["brand-intelligence","market-research"])
        fields["sources"].append(dict(source_id="season",revision=1))
        with self.assertRaises(Refusal) as stale:
            self.save(fields)
        self.assertEqual(stale.exception.status,409)
        updated=self.save(fields,1)
        self.assertNotEqual(updated["manifest_digest"],first["plan"]["manifest_digest"])
        self.assertNotEqual(self.preview(2)["digest"],first["digest"])
        self.assertEqual(self.preview(),first)
        self.assertEqual(self.save(),receipts[0])
        evidence=first["plan"]["sources"][0]
        self.assertEqual(evidence["value"],dict(coefficient=4000,exponent=-2,unit="fixture-currency/pack"))
        self.assertEqual(evidence["freshness_policy"]["validity_days"],7)
        self.assertEqual(evidence["rights"],"synthetic_fixture")
        with self.assertRaises(ValueError):
            canonical({"coefficient":3.0})

    def test_raw_immutability_and_scoped_constraints(self):
        saved=self.save()
        other=self.save(brand="maktab-almotakhasis")
        self.assertNotEqual(saved["manifest_digest"],other["manifest_digest"])
        with sqlite3.connect(self.path) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA recursive_triggers=OFF")
            for table in ("corpus_manifest","research_manifest_entry","research_brief_revision",
                          "freshness_policy_revision","source_revision"):
                for sql in (f"INSERT OR REPLACE INTO {table} SELECT * FROM {table} LIMIT 1",
                            f"UPDATE {table} SET tenant=tenant", f"DELETE FROM {table}"):
                    with self.assertRaises(sqlite3.IntegrityError):
                        db.execute(sql)
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT INTO research_manifest_entry VALUES(?,?,?,?,?)",
                           ("pilot",self.brand,saved["manifest_digest"],"season",1))
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT INTO research_brief_revision VALUES(?,?,?,?,?,?,?)",
                           ("pilot",self.brand,"foreign",1,other["manifest_digest"],"{}","x"))
        self.assertEqual(self.preview()["plan"]["brief_digest"],saved["digest"])

    def test_invalid_inputs_and_atomic_rollback(self):
        for change in (dict(products=["external"]),dict(sources=[{"source_id":"unknown","revision":1}]),
                       dict(sources=[{"tenant":"sample","source_id":"catalog","revision":1}]),
                       dict(rights="licensed"),dict(language="../"),dict(sources=[{"source_id":"guide","revision":1.0}])):
            with self.assertRaises(Refusal):
                self.save(dict(document(),**change))
        with store.database(self.path) as db:
            db.execute("""CREATE TRIGGER injected BEFORE INSERT ON research_brief_revision
                        BEGIN SELECT RAISE(ABORT,'synthetic failure'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.save()
        with store.database(self.path) as db:
            for table in ("research_brief_revision","research_manifest_entry","corpus_manifest"):
                self.assertEqual(db.execute("SELECT count(*) FROM "+table).fetchone()[0],0)
            with self.assertRaises(Refusal) as wrong:
                research.catalog(db,"sample",self.brand)
            self.assertEqual(wrong.exception.status,503)

    def test_upgrade_preserves_approved_proposal_and_started_run(self):
        path=self.path.with_name("wp5.db")
        with patch("research_schema.initialize"):
            store.initialize(path)
        with store.database(path) as db:
            store.create_draft(db,self.brand,"Legacy fixture","Only synthetic data")
            db.commit()
            lifecycle.transition(db,"pilot",self.brand,1,0,"submit",{})
            lifecycle.transition(db,"pilot",self.brand,1,1,"approve",{})
        d=Director(path,"pilot",self.brand)
        grant=d.authorize(1,1,1,d.preview(1,1,1)["digest"],"grant")
        run=d.start(grant["grant_id"],"start")
        d.step(run)
        def snapshot():
            with store.database(path) as db:
                tables=db.execute("""SELECT name FROM sqlite_schema WHERE type='table' AND
                    (name IN ('proposal','proposal_version','approval','production_task','brand','workspace')
                    OR name LIKE 'execution_%') ORDER BY name""").fetchall()
                return {t:[tuple(row) for row in db.execute("SELECT * FROM "+t)] for t, in tables}
        before=snapshot()
        store.initialize(path)
        store.initialize(path)
        self.assertEqual(snapshot(),before)
        self.assertEqual(d.start(grant["grant_id"],"start"),run)

    def test_http_workflow_and_indistinguishable_missing_records(self):
        app=server.WorkspaceServer(("127.0.0.1",0),self.path,"pilot")
        threading.Thread(target=app.serve_forever,daemon=True).start()
        self.addCleanup(app.server_close)
        self.addCleanup(app.shutdown)
        def request(path,fields=None,accept="application/json"):
            conn=http.client.HTTPConnection("127.0.0.1",app.server_port,timeout=5)
            try:
                conn.request("POST" if fields else "GET",path,urlencode(fields) if fields else None,
                             {"Accept":accept,"Origin":f"http://127.0.0.1:{app.server_port}",
                              "Content-Type":"application/x-www-form-urlencoded"})
                response=conn.getresponse()
                return response.status,response.read()
            finally:
                conn.close()
        base="/brands/"+self.brand+"/research"
        self.assertEqual(request(base+"/catalog")[0],200)
        url=base+"/briefs/winter"
        self.assertEqual(request(url,dict(expected_revision="0",document=json.dumps(document())))[0],200)
        preview=url+"/revisions/1/preview"
        code,body=request(preview)
        self.assertEqual(code,200)
        self.assertEqual(json.loads(body),self.preview())
        evidence=json.loads(body)["plan"]["sources"][0]
        code,citation=request(evidence["citation_url"])
        self.assertEqual((code,json.loads(citation)),(200,evidence))
        missing=request(preview.replace("winter","absent"))
        self.assertEqual(missing[0],404)
        self.assertEqual(request(preview.replace(self.brand,"maktab-almotakhasis")),missing)
        self.assertEqual(request(preview.replace(self.brand,"sample-studio")),missing)
        empty=dict(document(),sources=[])
        self.assertEqual(request(url,dict(expected_revision="1",document=json.dumps(empty)))[0],200)
        self.assertEqual(self.preview(2)["plan"]["sources"],[])

        for route in (base+"/briefs",url):
            result=json.loads(request(route+"?page=1")[1])
            self.assertEqual(result["items"][0]["revision"],2)
            self.assertTrue(result["items"][0]["saved_at"].endswith("Z"))
            self.assertEqual(json.loads(request(route+"?page=999")[1])["items"],[])
        for changes,field in ((dict(language="en",dialect="Gulf"),"dialect"),
                              (dict(observed_to="2026-12-06"),"observed_to"),
                              (dict(sources=[dict(source_id="catalog",revision=1)]),"sources")):
            bad=dict(expected_revision="2",document=json.dumps(dict(document(),question="<tag>",**changes)))
            code,body=request(url,bad)
            self.assertEqual(code,400)
            self.assertEqual(json.loads(body)["field"],field)
            code,body=request(url,bad,"text/html")
            self.assertEqual(code,400)
            self.assertIn(b"&lt;tag&gt;",body)
            self.assertNotIn(b"<tag>",body)
        self.assertEqual(request(base+"/briefs/absent",accept="text/html"),missing)
        self.assertEqual(json.loads(request(base+"/catalog")[1])["evaluated_at"],"2026-12-05")

        with store.database(self.path) as db:
            db.execute("""CREATE TRIGGER simulated_storage_failure BEFORE INSERT ON research_brief_revision
                          BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END""")
        submitted=dict(expected_revision="2",document=json.dumps(dict(document(),question="<retained>")))
        status,body=request(url,submitted,"text/html")
        self.assertEqual(status,503)
        self.assertIn(b'&lt;retained&gt;',body)
        self.assertNotIn(b'<retained>',body)
        self.assertIn(b'name="expected_revision" value="2"',body)
        status,body=request(url,submitted)
        self.assertEqual((status,json.loads(body)),(503,dict(error="storage_unavailable",field=None)))
        self.assertEqual(len(json.loads(request(url)[1])["items"]),2)
