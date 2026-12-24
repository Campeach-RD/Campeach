import unittest
from datetime import date
from reel_cinematic_brief import make_brief, choose_destination, available_hook
D=date(2026,12,25)
RECEIPTS=[
    {"publicationDate":"2026-12-23","campId":"monsenor","format":"reel","instagramMediaId":"m1"},
    {"publicationDate":"2026-12-24","campId":"villa-altagracia","format":"reel","instagramMediaId":"e1"},
    {"publicationDate":"2026-12-24","campId":"santiago","format":"carousel","instagramMediaId":"c1"},
]
class DailyBriefTests(unittest.TestCase):
    def test_real_receipts_choose_monsenor_not_yesterday(self):
        plan=make_brief(D,RECEIPTS,[])
        self.assertEqual(plan["camp_id"],"monsenor")
        self.assertNotEqual(plan["status"],"ready")
        first=plan["scenes"][0]
        self.assertEqual(first["source_kind"],"google-flow")
        self.assertNotIn("approved_asset_id",first)
        self.assertEqual(first["spoken_text"],"¿Te sentarías aquí todo el fin de semana?")
        self.assertEqual(len(plan["scenes"]),6)
        self.assertTrue(all(s["max_voice_seconds"]>0 for s in plan["scenes"]))
    def test_confirmed_date_no_second_reel(self):
        plan=make_brief(date(2026,12,24),RECEIPTS,[])
        self.assertEqual(plan["reason"],"reel-already-confirmed")
    def test_repeat_hook_variation_and_no_ready(self):
        used=[{"voiceoverText":"¿Te sentarías aquí todo el fin de semana? Otra frase."}]
        plan=make_brief(D,RECEIPTS,used)
        self.assertNotEqual(plan["scenes"][0]["spoken_text"],"¿Te sentarías aquí todo el fin de semana?")
        self.assertEqual(plan["status"],"awaiting-fresh-approved-opening-and-supplied-voice")
    def test_reservation_collision(self):
        r={"schemaVersion":1,"publicationDate":D.isoformat(),"claims":{"reel":"monsenor","carousel":"monsenor"}}
        self.assertEqual(choose_destination(D,RECEIPTS,r)[1],"reservation-collision")
    def test_used_body_source_without_ranges_blocks_ready(self):
        result=make_brief(D,RECEIPTS,[{"files":["1SoDTjsfkkdV2-hUH1BaazVgL0SY4LvV4"]}])
        self.assertEqual(result["status"],"blocked-fresh-body-source-map")
        self.assertEqual(result["missing_body_roles"][0]["role"],"camping-view-reservoir")
        self.assertNotIn("camping-view-reservoir",[s.get("shot_role") for s in result["scenes"]])
    def test_old_map_used_selects_five_distinct_fresh_portrait_originals(self):
        old=[{"files":["1UHtaE5UJDfQUnpP3tWcHb80MmQ5q20Dx","1NcN1-ju9rLkHr-rcBfbHhodjPVgidy3D","1NXOA-Fr_9Ec0K6cJAXlGiJr3o4Jo_eC3","1UAbf_HuKgJy_CpbOCQhGkjs2RvTydAMp"]}]
        plan=make_brief(D,RECEIPTS,old)
        self.assertEqual(plan["missing_body_roles"],[])
        self.assertEqual(plan["status"],"awaiting-fresh-approved-opening-and-supplied-voice")
        self.assertEqual(plan["scenes"][0]["title"],"¿UN FINDE AQUÍ?")
        body=plan["scenes"][1:]
        self.assertEqual(len({s["drive_file_id"] for s in body}),5)
        self.assertTrue(all(s["drive_file_id"] not in old[0]["files"] for s in body))
        self.assertTrue(all(s["video_sha256"] and s["max_voice_seconds"]>2 for s in body))
    def test_no_fabricated_paddling(self):
        plan=make_brief(D,RECEIPTS,[])
        self.assertNotIn("remando"," ".join(s["spoken_text"] for s in plan["scenes"]))
        kitchen=next(s for s in plan["scenes"] if s.get("shot_role")=="kitchen-view")
        self.assertEqual(kitchen["spoken_text"],"Mira este espacio de cocina.")
        self.assertNotIn("restaurante",kitchen["spoken_text"])
if __name__=="__main__":unittest.main()
