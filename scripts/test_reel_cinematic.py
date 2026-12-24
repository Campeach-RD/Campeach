import unittest
from pathlib import Path
from reel_cinematic import make_plan, ass_text, command
def meta(path):
    if str(path).endswith(".wav"):
        return {"streams":[{"codec_type":"audio"}],"format":{"duration":"4.2"}}
    return {"streams":[{"codec_type":"video","width":2160,"height":3840}],"format":{"duration":"12"}}
def scene(i,kind="drive-original"):
    return {"camp_id":"villa-altagracia","source_kind":kind,"video":f"clip{i}.mp4","voice":f"clip{i}.wav",
            "drive_file_id":f"drive{i}","approved_asset_id":"flow-approved" if kind=="google-flow" else "",
            "illustrative":kind=="google-flow","location_claim":False,"visual_subject":"trees",
            "spoken_text":"Texto de prueba.","caption_lines":["Texto de prueba."],"reviewed_match":True}
def fixture():
    return {"camp_id":"villa-altagracia","scenes":[scene(0,"google-flow"),scene(1),scene(2),scene(3)]}
class TestCinematic(unittest.TestCase):
    def test_exact_alignment_no_remote_fetch_or_music(self):
        plan=make_plan(fixture(),"/tmp",probe_fn=meta)
        self.assertTrue(plan["requires_ai_disclosure"])
        self.assertAlmostEqual(plan["duration"],18)
        cmd=" ".join(command(plan,"/tmp/subtitles.ass","/tmp/output.mp4"))
        self.assertNotIn("stream_loop",cmd)
        self.assertNotIn("music",cmd)
        self.assertIn("lanczos",cmd)
        self.assertIn("concat=n=4",cmd)
        self.assertEqual(ass_text(plan).count("Dialogue:"),4)
    def test_invalid_cross_destination_fails_closed(self):
        data=fixture();data["scenes"][1]["camp_id"]="monsenor"
        with self.assertRaisesRegex(ValueError,"Cross-camp"):
            make_plan(data,"/tmp",probe_fn=meta)
    def test_flow_opening_required_and_nonmisleading(self):
        data=fixture();data["scenes"][0]["source_kind"]="drive-original"
        with self.assertRaisesRegex(ValueError,"Flow opening"):
            make_plan(data,"/tmp",probe_fn=meta)
        data=fixture();data["scenes"][0]["location_claim"]=True
        with self.assertRaisesRegex(ValueError,"AI sequence"):
            make_plan(data,"/tmp",probe_fn=meta)
    def test_voice_never_truncated(self):
        data=fixture();data["scenes"][1]["source_start"]=10
        with self.assertRaisesRegex(ValueError,"Insufficient footage"):
            make_plan(data,"/tmp",probe_fn=meta)
    def test_caption_cannot_invent_words(self):
        data=fixture();data["scenes"][1]["caption_lines"]=["Other words"]
        with self.assertRaisesRegex(ValueError,"exactly"):
            make_plan(data,"/tmp",probe_fn=meta)
    def test_manual_semantic_review_required(self):
        data=fixture();data["scenes"][1]["reviewed_match"]=False
        with self.assertRaisesRegex(ValueError,"inspected"):
            make_plan(data,"/tmp",probe_fn=meta)
    def test_path_cannot_escape_staged_root(self):
        data=fixture();data["scenes"][1]["video"]="../private.mp4"
        with self.assertRaisesRegex(ValueError,"outside prepared"):
            make_plan(data,"/tmp",probe_fn=meta)
if __name__=="__main__": unittest.main()
