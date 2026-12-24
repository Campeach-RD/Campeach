import json, tempfile, unittest
from pathlib import Path
from reel_opening_guard import (record_opening,pointer_matches,check_unique,hook_fingerprint,visual_hashes,source_rows,pending_rows,check_body_unique,body_reuse)
OLD="43f3197b-65d3-40e8-b3d3-8ae6e4418982"
NEW="2eac9f9c-3cd7-43e0-8a38-98ccb528a3d0"
def clip(**updates):
    c={"source_kind":"google-flow","approved_asset_id":NEW,"video_sha256":"a"*64,"flow_original_sha256":"b"*64,
       "spoken_text":"¿Dos sillas y un plan diferente?","title":"DOS SILLAS, UN PLAN","source_start":0,"duration":3.7,"playback_rate":1,
       "video_path":"fixture.mp4"}
    c.update(updates);return c
def record(c=None,hashes=None):
    return record_opening(c or clip(),"monsenor","2026-12-25",visual_reader=lambda *args:hashes or ["a"*64,"5"*64])
class OpeningTests(unittest.TestCase):
    def test_lineage_reuse_even_after_crop_reencode(self):
        candidate=record()
        old=dict(candidate,sourceSha256="f"*64,sourceOriginalSha256="e"*64,sourceStart=1,sourceEnd=2,hookTexts=["Anteriores"],hookFingerprints=[],visualHashes=[])
        with self.assertRaisesRegex(ValueError,"reuses"):
            check_unique(candidate,[{"openingRecord":old}])
    def test_original_sha_reuse_after_upload_id_changes(self):
        candidate=record();old=dict(candidate,sourceAssetId=OLD,sourceSha256="e"*64,hookTexts=[],hookFingerprints=[],visualHashes=[])
        with self.assertRaisesRegex(ValueError,"reuses"):
            check_unique(candidate,[{"openingRecord":old}])
    def test_near_visual_match_blocks_two_frames(self):
        candidate=record(hashes=["0"*64,"f"*64])
        old={"sourceKind":"google-flow","sourceAssetId":OLD,"sourceSha256":"e"*64,
             "visualHashes":["0"*63+"1","f"*63+"e"]}
        with self.assertRaisesRegex(ValueError,"reuses"):
            check_unique(candidate,[{"openingRecord":old}])
    def test_normalized_hook_against_legacy_and_pending(self):
        candidate=record()
        with self.assertRaisesRegex(ValueError,"narration hook"):
            check_unique(candidate,[{"voiceoverText":"DOS SILLAS Y UN PLAN DIFERENTE. Mira esta vista."}])
        other=dict(candidate,sourceAssetId=OLD,sourceSha256="e"*64,sourceOriginalSha256="f"*64,visualHashes=[])
        with self.assertRaisesRegex(ValueError,"READY"):
            check_unique(candidate,[],[{"opening":other}])
    def test_gate_rejects_missing_metadata_long_hook_and_unknown_real(self):
        with self.assertRaisesRegex(ValueError,"pre-edit"):
            record(clip(flow_original_sha256=None))
        with self.assertRaisesRegex(ValueError,"five seconds"):
            record(clip(duration=5.1))
        real=record(clip(source_kind="drive-original",drive_file_id="an-existing-original"))
        with self.assertRaisesRegex(ValueError,"Historical source"):
            check_unique(real,[{"files":["an-existing-original"]}])
        with self.assertRaisesRegex(ValueError,"Another READY"):
            check_unique(record(),[],[{}])
    def test_pointer_exact_original_provenance(self):
        r=record();pointer_matches(r,r)
        with self.assertRaisesRegex(ValueError,"differs"):
            pointer_matches(r,dict(r,sourceOriginalSha256="d"*64))
        with self.assertRaisesRegex(ValueError,"frame fingerprints differ"):
            pointer_matches(r,dict(r,visualHashes=["b"*64,"c"*64]))
    def test_known_eco_seed_and_new_candidate(self):
        old={"sourceKind":"google-flow","sourceAssetId":OLD,"hookTexts":["¿Carpa o cabaña?"]}
        candidate=record()
        check_unique(candidate,[{"openingRecord":old}])
        with self.assertRaisesRegex(ValueError,"reuses"):
            check_unique(record(clip(approved_asset_id=OLD)),[{"openingRecord":old}])
    def test_body_unknown_legacy_overlap_and_nonoverlap(self):
        c={"source_kind":"drive-original","drive_file_id":"original-x","source_start":2,"duration":3,"playback_rate":1}
        with self.assertRaisesRegex(ValueError,"unknown"):
            check_body_unique({"clips":[c]},[{"files":["original-x"]}])
        with self.assertRaisesRegex(ValueError,"overlap"):
            check_body_unique({"clips":[c]},[{"files":["original-x"],"sceneSourceRanges":[{"sourceId":"original-x","start":0,"end":2.4}]}])
        check_body_unique({"clips":[c]},[{"files":["original-x"],"sceneSourceRanges":[{"sourceId":"original-x","start":0,"end":1.5}]}])
        with self.assertRaisesRegex(ValueError,"another scene"):
            check_body_unique({"clips":[c,c]},[])
    def test_body_hash_alias_even_if_drive_id_changes(self):
        c={"source_kind":"drive-original","drive_file_id":"alias-id","video_sha256":"a"*64,
           "source_start":1,"duration":3,"playback_rate":1}
        with self.assertRaisesRegex(ValueError,"unknown"):
            check_body_unique({"clips":[c]},[{"files":["old-id"],"sourceHashes":{"old-id":"a"*64}}])
        with self.assertRaisesRegex(ValueError,"overlap"):
            check_body_unique({"clips":[c]},[{"sceneSourceRanges":[{"sourceId":"old-id","sourceSha256":"a"*64,"start":0,"end":2}]}])
    def test_visual_samples_actual_command(self):
        args=[]
        def runner(command):
            args.append(command);return bytes(range(256))+bytes(range(16))
        hashes=visual_hashes("fixture.mp4",0,4,runner=runner)
        self.assertEqual(len(hashes),6)
        self.assertTrue(all("format=gray" in " ".join(c) for c in args))
if __name__=="__main__":unittest.main()
