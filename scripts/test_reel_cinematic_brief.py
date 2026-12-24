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
        self.assertEqual(first["spoken_text"],"¿Dos sillas y un plan diferente?")
        self.assertEqual(len(plan["scenes"]),6)
        self.assertTrue(all(s["max_voice_seconds"]>0 for s in plan["scenes"]))
    def test_confirmed_date_no_second_reel(self):
        plan=make_brief(date(2026,12,24),RECEIPTS,[])
        self.assertEqual(plan["reason"],"reel-already-confirmed")
    def test_repeat_hook_variation_and_no_ready(self):
        used=[{"voiceoverText":"¿Dos sillas y un plan diferente? Otra frase."}]
        plan=make_brief(D,RECEIPTS,used)
        self.assertNotEqual(plan["scenes"][0]["spoken_text"],"¿Dos sillas y un plan diferente?")
        self.assertEqual(plan["status"],"awaiting-fresh-approved-opening-and-supplied-voice")
    def test_reservation_collision(self):
        r={"schemaVersion":1,"publicationDate":D.isoformat(),"claims":{"reel":"monsenor","carousel":"monsenor"}}
        self.assertEqual(choose_destination(D,RECEIPTS,r)[1],"reservation-collision")
    def test_used_body_source_without_ranges_blocks_ready(self):
        result=make_brief(D,RECEIPTS,[{"files":["1NXOA-Fr_9Ec0K6cJAXlGiJr3o4Jo_eC3"]}])
        self.assertEqual(result["status"],"blocked-fresh-body-source-map")
        self.assertEqual(result["missing_body_roles"][0]["role"],"chairs-by-reservoir")
        self.assertNotIn("chairs-by-reservoir",[s.get("shot_role") for s in result["scenes"]])
    def test_no_fabricated_paddling(self):
        plan=make_brief(D,RECEIPTS,[])
        kayak=next(s for s in plan["scenes"] if s.get("shot_role")=="kayaks-on-shore")
        self.assertIn("orilla",kayak["spoken_text"])
        self.assertNotIn("remando",kayak["spoken_text"])
if __name__=="__main__":unittest.main()
