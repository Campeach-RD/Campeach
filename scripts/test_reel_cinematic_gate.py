import unittest, tempfile, json
from pathlib import Path
from datetime import datetime, timezone
from reel_cinematic_gate import slot_decision, validate_requested_format, verify_cinematic_result
from reel_cinematic import STYLE
from reel_cinematic_job import AI_DISCLOSURE_VERSION

class GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.day="2026-12-25"; self.now=datetime(2026,12,25,15,10,tzinfo=timezone.utc)
        self.dir=self.root/"automation/cinematic-ready"; self.dir.mkdir(parents=True)
        self.opening={"sourceKind":"google-flow","publicationDate":self.day,"campId":"monsenor",
                      "sourceAssetId":"flow-fresh-asset","sourceOriginalSha256":"a"*64,
                      "sourceSha256":"b"*64,"visualHashes":["a"*16],"hookFingerprints":["c"*64]}
        self.pointer={"status":"ready","publication_date":self.day,"camp_id":"monsenor",
                      "manifest_drive_id":"A"*25,"manifest_sha256":"d"*64,"opening":self.opening}
    def write(self,p=None):
        (self.dir/(self.day+".json")).write_text(json.dumps(self.pointer if p is None else p))
    def slot(self): return slot_decision(self.root,self.now,"schedule")
    def test_no_ready_then_retry(self):
        self.assertFalse(self.slot()["produce"])
        self.assertEqual(self.slot()["reason"],"awaiting-fresh-cinematic-package")
        self.write(); self.assertTrue(self.slot()["produce"])
    def test_duplicate_manual_receipt_blocks_even_ready(self):
        self.write()
        (self.root/"automation/manual-publications.json").write_text(json.dumps([{"format":"reel","publicationDate":self.day,"instagramMediaId":"ok"}]))
        self.assertEqual(self.slot()["reason"],"reel-already-confirmed")
    def test_stale_and_real_only_never_fallback(self):
        self.write({**self.pointer,"publication_date":"2026-12-24"})
        self.assertEqual(self.slot()["reason"],"invalid-ready-pointer")
        self.write({**self.pointer,"opening":{**self.opening,"sourceKind":"drive-original"}})
        self.assertEqual(self.slot()["reason"],"fresh-flow-opening-required")
    def test_production_requires_flow(self):
        real={"mode":"real-footage-cinematic","containsGeneratedOpening":False,"scenes":[{"source_kind":"drive-original"}]}
        validate_requested_format(real,check_only=True)
        with self.assertRaises(ValueError): validate_requested_format(real)
        validate_requested_format({"mode":"flow-cinematic","containsGeneratedOpening":True,"scenes":[{"source_kind":"google-flow"}]})
    def test_result_provenance(self):
        result={"strategyVersion":STYLE,"flowUsed":True,"requiresAIDisclosure":True,"nativeDisclosureVersion":AI_DISCLOSURE_VERSION,
                "openingRecord":self.opening,"publicationDate":self.day,"campId":"monsenor","sha256":"a"*64,
                "sceneSourceRanges":[{"sourceId":str(i),"sourceSha256":str(i)*64} for i in range(3)]}
        self.assertEqual(verify_cinematic_result(result),result)
        for bad in ({"flowUsed":False},{"openingRecord":{}},{"strategyVersion":"legacy"},{"sceneSourceRanges":[]}):
            with self.assertRaises(ValueError): verify_cinematic_result({**result,**bad})
    def test_1030_ast_prep_requires_ready(self):
        now=datetime(2026,12,25,14,30,tzinfo=timezone.utc)
        self.assertEqual(slot_decision(self.root,now,"schedule")["reason"],"awaiting-fresh-cinematic-package")
        self.write()
        self.assertTrue(slot_decision(self.root,now,"schedule")["produce"])
        self.assertFalse(slot_decision(self.root,now.replace(minute=29),"schedule")["produce"])
        self.assertFalse(slot_decision(self.root,datetime(2026,12,26,0,1,tzinfo=timezone.utc),"schedule")["produce"])
    def test_early_schedule_does_not_produce(self):
        self.write()
        self.assertFalse(slot_decision(self.root,datetime(2026,12,25,13,tzinfo=timezone.utc),"schedule")["produce"])

if __name__=="__main__": unittest.main()
