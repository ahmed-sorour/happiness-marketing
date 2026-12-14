import json
import tempfile
import unittest
from pathlib import Path

import research
import store
from director import Refusal
from director_fixture import canonical, digest
from test_research import document


class VocabularyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"fixture.db"
        store.initialize(self.path)
        self.scope = ("pilot","royal-fit-hub")

    def save(self, doc, name="winter", previous=0):
        with store.database(self.path) as db:
            return research.save(db,*self.scope,name,previous,doc)

    def preview(self, name="winter"):
        with store.database(self.path) as db:
            return research.preview(db,*self.scope,name,1)

    def test_structured_values_bounds_and_labels(self):
        with store.database(self.path) as db:
            metadata = research.catalog(db,*self.scope)["vocabulary"]
        for field in ("dialect","intended_use"):
            self.assertTrue(all(set(x["labels"])=={"ar","en"} for x in metadata["options"][field]))
        fields = dict(document(),vocabulary_revision=1,dialect="other",dialect_custom=" Paris ",
                      language="fr",intended_use="other",intended_use_custom="e\u0301"*240)
        receipt = self.save(fields)
        brief = self.preview()["plan"]["brief"]
        self.assertEqual((brief["dialect_custom"],brief["intended_use_custom"]),("Paris","é"*240))
        self.assertEqual(self.save(dict(fields,intended_use_custom="é"*240)),receipt)
        for changes in (dict(dialect="gulf"),dict(dialect=["none"]),dict(dialect="none"),
                        dict(dialect_custom=""),dict(dialect_custom="a"*65),
                        dict(intended_use_custom="x"*241),dict(intended_use_custom="a\u202eb"),
                        dict(intended_use="discovery"),dict(intended_use="unknown"),dict(vocabulary_revision=True)):
            with self.subTest(changes=changes), self.assertRaises(Refusal) as err:
                self.save(dict(fields,**changes),previous=1)
            self.assertEqual(err.exception.status,400)

    def test_immutable_legacy_receipt_preview_and_forward_conversion(self):
        original = document()
        first = self.save(original,"structured")
        brief = self.preview("structured")["plan"]["brief"]
        legacy = {k:v for k,v in brief.items() if k not in ("vocabulary_revision","intended_use_custom")}
        legacy.update(brief_id="winter",dialect=original["dialect"],intended_use=original["intended_use"])
        old_digest = digest(legacy)
        with store.database(self.path) as db:
            db.execute("INSERT INTO research_brief_revision VALUES(?,?,?,?,?,?,?)",
                       (*self.scope,"winter",1,first["manifest_digest"],canonical(legacy),old_digest))
        old_preview = self.preview()
        store.initialize(self.path)
        self.assertEqual(self.save(original)["digest"],old_digest)
        self.assertEqual(self.save(original,previous=1)["revision"],2)
        self.assertEqual(self.preview(),old_preview)
        with store.database(self.path) as db:
            rows = db.execute("SELECT payload FROM research_brief_revision WHERE brief_id='winter' ORDER BY revision").fetchall()
        self.assertEqual(rows[0][0],canonical(legacy))
        updated = json.loads(rows[1][0])
        self.assertEqual((updated["vocabulary_revision"],updated["dialect"],updated["intended_use_custom"]),
                         (1,"gulf",original["intended_use"]))
