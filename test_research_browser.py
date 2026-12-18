"""Real HTTP discovery binding regressions on the bilingual workspace."""
import http.client
import threading
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlencode

import server
import store


class ResearchBrowserTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path=Path(tmp.name)/"fixture.db"
        store.initialize(path)
        self.app=server.WorkspaceServer(("127.0.0.1",0),path,"pilot",lang="en")
        threading.Thread(target=self.app.serve_forever,daemon=True).start()
        self.addCleanup(self.app.server_close)
        self.addCleanup(self.app.shutdown)
        self.base="/brands/royal-fit-hub/research/briefs"
        self.fields=dict(brief_id="fixture",expected_revision="0",vocabulary_revision="1",
                         question="Synthetic <scope>",market="AE",language="en",dialect="none",
                         intended_use="other",intended_use_custom="Test <form>",register="formal",
                         observed_from="2026-12-01",observed_to="2026-12-02",
                         products=["market","brand"],sources=["guide@1","catalog@2"])

    def req(self,path,fields=None):
        c=http.client.HTTPConnection("127.0.0.1",self.app.server_port)
        try:
            c.request("POST" if fields else "GET",path,urlencode(fields,doseq=True) if fields else None,
                      {"Origin":f"http://127.0.0.1:{self.app.server_port}","Accept":"text/html",
                       "Content-Type":"application/x-www-form-urlencoded"})
            r=c.getresponse()
            return r.status,r.getheader("Location"),r.read().decode()
        finally:
            c.close()

    def test_navigation_and_immutable_create_retry(self):
        self.assertIn('name="dialect_custom"',self.req(self.base+"/new")[2])
        status,url,_=self.req(self.base,self.fields)
        self.assertEqual((status,url),(303,self.base+"/fixture/revisions/1"))
        self.assertEqual(self.req(self.base,self.fields)[:2],(303,url))
        status,_,body=self.req(url)
        self.assertEqual(status,200)
        self.assertIn("Synthetic &lt;scope&gt;",body)
        self.assertIn("guide/revisions/1?from=fixture@1",body)
        self.assertIn('value="Test &lt;form&gt;"',self.req(self.base+"/fixture/revise")[2])
        status,_,body=self.req(self.base,dict(self.fields,question="changed"))
        self.assertEqual(status,409)
        self.assertIn('href="#brief_id"',body)
        status,_,body=self.req(self.base,dict(self.fields,question=""))
        self.assertEqual(status,400)
        self.assertIn('href="#question"',body)
        self.assertEqual(self.req(self.base+"/fixture/revisions/9"),self.req(self.base+"/absent"))
        self.assertIn("Page not found",self.req(self.base+"/absent")[2])

    def test_revise_keeps_a_valid_market_outside_the_list(self):
        status,url,_=self.req(self.base,dict(self.fields,market="US"))
        self.assertEqual((status,url),(303,self.base+"/fixture/revisions/1"))
        form=self.req(self.base+"/fixture/revise")[2]
        self.assertRegex(form,r'<option value="US"[^>]*\bselected\b')
        values=dict(self.fields,market="US",expected_revision="1",question="revised")
        del values["brief_id"]
        self.assertEqual(self.req(self.base+"/fixture",values)[:2],(303,self.base+"/fixture/revisions/2"))

    def test_reserved_new_slug_retains_distinct_navigation(self):
        status,url,_=self.req(self.base,dict(self.fields,brief_id="new"))
        self.assertEqual((status,url),(303,self.base+"/new/revisions/1"))
        self.assertIn('href="'+self.base+'/new/latest"',self.req(self.base)[2])
        self.assertIn('data-view="brief"',self.req(self.base+"/new/latest")[2])
        self.assertIn('name="brief_id"',self.req(self.base+"/new")[2])
        values=dict(self.fields)
        del values["brief_id"]
        for revision in range(1,26):
            values["expected_revision"]=str(revision)
            self.assertEqual(self.req(self.base+"/new",values)[0],303)
        page2=self.base+"/new/latest?page=2"
        self.assertIn('href="'+page2+'"',self.req(self.base+"/new/latest")[2])
        status,_,history=self.req(page2)
        self.assertEqual(status,200)
        self.assertIn('href="'+self.base+'/new/revisions/1"',history)
