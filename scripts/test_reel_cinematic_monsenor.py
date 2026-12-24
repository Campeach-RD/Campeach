import unittest
from reel_cinematic_job import VERIFIED_SHOTS,VERIFIED_SHOT_HASHES,check_package,check_ranges
CAMP="monsenor"; DAY="2026-12-25"
KEYS=["1UHtaE5UJDfQUnpP3tWcHb80MmQ5q20Dx",
      "1NcN1-ju9rLkHr-rcBfbHhodjPVgidy3D",
      "1NXOA-Fr_9Ec0K6cJAXlGiJr3o4Jo_eC3",
      "1UAbf_HuKgJy_CpbOCQhGkjs2RvTydAMp"]
def scene(key,role,spoken="Información revisada.",start=0.1,duration=3.3,rate=.5):
    return {"camp_id":CAMP,"source_kind":"drive-original","drive_file_id":key,
            "video_sha256":VERIFIED_SHOT_HASHES[key],"voice_drive_file_id":"1authorized_speech_file",
            "voice_sha256":"b"*64,"shot_role":role,"visual_subject":role,
            "spoken_text":spoken,"reviewed_match":True,"source_start":start,
            "duration":duration,"playback_rate":rate}
def package(scenes):
    return {"camp_id":CAMP,"publication_date":DAY,"mode":"real-footage-cinematic",
            "containsGeneratedOpening":False,"editorial_review_id":"verified-frame-review",
            "voice_provenance":"supplied authorized speech","caption":"Comenta INFO.","scenes":scenes}
class MonsenorVerifiedMapTests(unittest.TestCase):
    def test_roles_ranges_and_exact_originals(self):
        s=[scene(KEYS[0],"tent-close"),scene(KEYS[1],"tent-and-reservoir"),
           scene(KEYS[2],"chairs-by-reservoir"),scene(KEYS[3],"kayaks-on-shore","Kayaks junto a la orilla.",duration=4,rate=1),
           scene(KEYS[0],"campsite-reservoir",start=2.8,duration=4)]
        check_package(package(s),{"camp_id":CAMP},DAY)
        check_ranges({"clips":s})
        # Same Drive ID with changed contents is not the inspected original.
        s[0]["video_sha256"]="a"*64
        with self.assertRaisesRegex(ValueError,"exact inspected bytes"):
            check_package(package(s),{"camp_id":CAMP},DAY)
    def test_no_unverified_tent_view_or_sky(self):
        s=scene(KEYS[0],"tent-close",start=1.8,duration=3.3)
        with self.assertRaisesRegex(ValueError,"inspected"):
            check_ranges({"clips":[s]})
        s=scene(KEYS[0],"campsite-reservoir",start=4.8,duration=3.3)
        with self.assertRaisesRegex(ValueError,"inspected"):
            check_ranges({"clips":[s]})
        s=scene(KEYS[1],"tent-and-reservoir",start=.1,duration=4.5)
        with self.assertRaisesRegex(ValueError,"inspected"):
            check_ranges({"clips":[s]})
    def test_shore_footage_not_active_paddling(self):
        s=scene(KEYS[3],"paddling","Remando por la presa.")
        with self.assertRaisesRegex(ValueError,"Unverified shot"):
            check_package(package([s]),{"camp_id":CAMP},DAY)
        s=scene(KEYS[3],"kayaks-on-shore","Aquí estamos remando por la presa.")
        with self.assertRaisesRegex(ValueError,"do not depict paddling"):
            check_package(package([s]),{"camp_id":CAMP},DAY)
        s=scene(KEYS[3],"kayaks-on-shore","Mira los kayaks junto al agua. Consulta las condiciones.")
        check_package(package([s]),{"camp_id":CAMP},DAY)
if __name__=="__main__":unittest.main()
