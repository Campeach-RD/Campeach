import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from reel_cinematic_job import (load_pointer,check_package,check_receipts,check_ranges,
                                 pointer_for,stage_assets,sha_bytes,make_result,VERIFIED_SHOTS)
D="2026-12-24"
C="villa-altagracia"
V="1Od_B2C7x-n-gAi8uT7jglcBzuC7O_kOX"
VOICE="1voice_approved_existing_asset"
POINTER={"status":"ready","publication_date":D,"camp_id":C,
         "manifest_drive_id":"1manifest_prepared_asset","manifest_sha256":"a"*64}
def scene():
    return {"source_kind":"drive-original","camp_id":C,"reviewed_match":True,
            "drive_file_id":V,"voice_drive_file_id":VOICE,"shot_role":"camping",
            "video_sha256":sha_bytes(b"video"),"voice_sha256":sha_bytes(b"speech")}
def package():
    return {"publication_date":D,"camp_id":C,"mode":"real-footage-cinematic",
            "editorial_review_id":"reviewed-asset-plan","voice_provenance":"authorized speech",
            "caption":"Comenta INFO para recibir la ficha.","scenes":[scene()]}
class JobTests(unittest.TestCase):
    def test_ready_pointer_exact_date_and_camp(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"pointer.json";p.write_text(json.dumps(POINTER))
            self.assertEqual(load_pointer(p,D),POINTER)
            self.assertEqual(pointer_for(d,D).name,D+".json")
            with self.assertRaisesRegex(ValueError,"exact"):
                load_pointer(p,"2026-12-25")
            for c in ("ocoa","jarabacoa","monsenor"):
                with self.assertRaisesRegex(ValueError,"eligible"):
                    load_pointer(p,D,c)
    def test_no_flow_without_native_disclosure(self):
        pack=package(); pack["mode"]="flow-cinematic"
        with self.assertRaisesRegex(ValueError,"AI disclosure"):
            check_package(pack,POINTER,D)
        pack=package(); pack["scenes"][0]["source_kind"]="google-flow"
        with self.assertRaisesRegex(ValueError,"AI footage"):
            check_package(pack,POINTER,D)
    def test_scope_id_role_review(self):
        self.assertEqual(check_package(package(),POINTER,D)["camp_id"],C)
        pack=package(); pack["scenes"][0]["shot_role"]="pool"
        with self.assertRaisesRegex(ValueError,"Unverified shot"):
            check_package(pack,POINTER,D)
    def test_stage_exact_hash_and_reuse(self):
        pack=package();pack["scenes"].append(scene())
        calls=[]
        def fetch(id_,limit):
            calls.append(id_);return b"video" if id_==V else b"speech"
        with tempfile.TemporaryDirectory() as d:
            stage_assets(pack,Path(d),fetch)
            self.assertEqual(calls,[V,VOICE])
            self.assertEqual(pack["scenes"][0]["video"],pack["scenes"][1]["video"])
            self.assertEqual((Path(d)/pack["scenes"][0]["voice"]).read_bytes(),b"speech")
            with self.assertRaisesRegex(ValueError,"SHA256 mismatch"):
                stage_assets(package(),Path(d),lambda *_:b"changed")
    def test_receipt_guards(self):
        check_receipts([("2026-12-23","reel",C)],D,C)
        with self.assertRaisesRegex(ValueError,"Reel already"):
            check_receipts([(D,"reel","santiago")],D,C)
        with self.assertRaisesRegex(ValueError,"Destination already"):
            check_receipts([(D,"carousel",C)],D,C)
    def test_inspected_visual_range(self):
        c=dict(scene(),source_start=3.65,duration=6.7)
        check_ranges({"clips":[c]})
        c["duration"]=8
        with self.assertRaisesRegex(ValueError,"inspected"):
            check_ranges({"clips":[c]})
    def test_publisher_contract(self):
        c=dict(scene(),spoken_text="Campamento",duration=4)
        p={"camp_id":C,"clips":[c],"duration":4}
        with patch("reel_cinematic_job.filehash",return_value="b"*64):
            result=make_result(p,package(),D,Path("output.mp4"))
        self.assertEqual(result["idempotencyKey"],"reel:"+D)
        self.assertEqual(result["output"],f"public/reels/{D}-{C}.mp4")
        self.assertFalse(result["flowUsed"])
        self.assertFalse(result["requiresAIDisclosure"])
if __name__=="__main__": unittest.main()
