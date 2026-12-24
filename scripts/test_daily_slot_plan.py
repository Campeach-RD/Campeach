import unittest
from datetime import date,timedelta
from daily_slot_plan import allocate_plan,reserved_destination
from content_receipts import order_new_destinations

class PlanTests(unittest.TestCase):
    def test_completed_only_selection_can_collide_and_plan_does_not(self):
        a=["el-valle","santiago","monsenor","villa-altagracia"]
        day=date(2026,12,21)
        naive_reel=order_new_destinations(list(a),[],day)[0]
        naive_carousel=order_new_destinations(list(a),[],day)[0]
        self.assertEqual(naive_reel,naive_carousel) # independent jobs see no completed receipt
        plan=allocate_plan(day,[],{"reel":a,"carousel":a})
        reel=reserved_destination(plan,"reel",[],day)
        carousel_before_receipt=reserved_destination(plan,"carousel",[],day)
        self.assertNotEqual(reel,carousel_before_receipt)
        late=[{"campId":reel,"format":"reel","date":day.isoformat(),"instagramMediaId":"r1"}]
        self.assertEqual(reserved_destination(plan,"carousel",late,day),carousel_before_receipt)
        self.assertIsNone(reserved_destination(plan,"reel",late,day))

    def test_two_days_four_camps(self):
        a=["el-valle","santiago","monsenor","villa-altagracia"]
        eligible={f:a for f in ("reel","carousel")};rows=[]
        day=date(2026,12,21)
        first=allocate_plan(day,rows,eligible)
        rows=[{"campId":c,"format":f,"date":day.isoformat(),"instagramMediaId":f+"1"}
              for f,c in first["assignments"].items()]
        second=allocate_plan(day+timedelta(days=1),rows,eligible)
        self.assertEqual(len(set(first["assignments"].values())|set(second["assignments"].values())),4)
        self.assertNotIn(None,second["assignments"].values())

    def test_three_camps_cannot_fill_both_days(self):
        a=["el-valle","santiago","monsenor"]
        eligible={f:a for f in ("reel","carousel")};day=date(2026,12,21)
        first=allocate_plan(day,[],eligible)
        rows=[{"campId":c,"format":f,"date":day.isoformat(),"instagramMediaId":f}
              for f,c in first["assignments"].items()]
        second=allocate_plan(day+timedelta(days=1),rows,eligible)
        self.assertIn(None,second["assignments"].values())

    def test_format_specific_eligibility_and_manual_collision(self):
        day=date(2026,12,21)
        plan=allocate_plan(day,[],{"reel":["el-valle","santiago"],"carousel":["el-valle"]})
        self.assertEqual(plan["assignments"],{"reel":"santiago","carousel":"el-valle"})
        manual=[{"campId":"el-valle","format":"reel","publicationDate":day.isoformat(),"instagramMediaId":"m"}]
        self.assertIsNone(reserved_destination(plan,"carousel",manual,day))
        self.assertIsNone(reserved_destination(plan,"carousel",[],day+timedelta(days=1)))


    def test_december_22_actual_duplicate_destination_regression(self):
        # Replay receipts recorded by the actual legacy jobs in AST. Reel receipt
        # was on main before carousel preparation, yet both chose El Valle.
        day = date(2026, 12, 22)
        prior = [
            {"campId": "el-valle", "format": "carousel", "date": "2026-12-18", "instagramMediaId": "18083384285735310"},
            {"campId": "santiago", "format": "carousel", "date": "2026-12-19", "instagramMediaId": "18108106328562126"},
            {"campId": "villa-altagracia", "format": "carousel", "date": "2026-12-20", "instagramMediaId": "18047163479841599"},
            {"campId": "monsenor", "format": "reel", "date": "2026-12-20T19:29:22.042821+00:00", "publicationDate": "2026-12-20", "instagramMediaId": "18100661267689675"},
            {"campId": "ocoa", "format": "reel", "date": "2026-12-21T22:45:26.799402+00:00", "publicationDate": "2026-12-21", "instagramMediaId": "18027813134929602"},
        ]
        eligible = {f: ["el-valle", "santiago", "villa-altagracia", "monsenor"] for f in ("reel", "carousel")}
        reel = {"campId": "el-valle", "format": "reel", "date": "2026-12-22T21:00:11.054762+00:00", "publicationDate": "2026-12-22", "instagramMediaId": "17961472089301918"}
        carousel = {"campId": "el-valle", "format": "carousel", "date": "2026-12-22", "instagramMediaId": "18120196754115447"}
        plan = allocate_plan(day, prior, eligible)
        self.assertEqual(plan["assignments"], {"reel": "el-valle", "carousel": "santiago"})
        self.assertEqual(reserved_destination(plan, "carousel", prior, day), "santiago")
        self.assertEqual(reserved_destination(plan, "carousel", prior + [reel], day), "santiago")
        self.assertIsNone(reserved_destination(plan, "reel", prior + [reel], day))
        self.assertEqual(allocate_plan(day, prior + [reel], eligible)["assignments"], {"reel": None, "carousel": "santiago"})
        self.assertEqual(allocate_plan(day, prior + [reel, carousel], eligible)["assignments"], {"reel": None, "carousel": None})
        tomorrow = allocate_plan(day + timedelta(days=1), prior + [reel, carousel], eligible)
        self.assertNotIn("el-valle", tomorrow["assignments"].values())
        self.assertEqual(len(set(tomorrow["assignments"].values())), 2)

if __name__=="__main__":unittest.main()
