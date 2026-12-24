import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from content_receipts import (already_published, canonical_camp, order_new_destinations,
                              publication_days, read_receipts, receipt_day, ready_for_carousel, read_git_receipts)

class ReceiptTests(unittest.TestCase):
    def test_eco_aldea_alias_and_next_day(self):
        data = [
            {"campId":"Eco Aldea","format":"reel","publicationDate":"2026-12-18","instagramMediaId":"18121244075186970"},
            {"campId":"villa-altagracia","format":"carousel","publicationDate":"2026-12-18","instagramMediaId":"18082231961749181"},
            {"campId":"ocoa","format":"reel","date":"2026-12-18T22:24:34+00:00","instagramMediaId":"18087560819721825"},
        ]
        day = date(2026,12,19)
        self.assertEqual(order_new_destinations(["villa-altagracia","ocoa","monsenor"],data,day),["monsenor"])
        self.assertFalse(already_published(data,"reel",day))
        self.assertTrue(already_published(data,"carousel",date(2026,12,18)))

    def test_utc_offset_and_authoritative_publication_date(self):
        self.assertEqual(receipt_day({"date":"2026-12-19T03:50:00Z"}),date(2026,12,18))
        self.assertEqual(receipt_day({"publicationDate":"2026-12-17","date":"2026-12-19T03:50:00Z"}),date(2026,12,17))
        self.assertIsNone(receipt_day({"date":"2026-12-18T10:30:00"}))

    def test_render_only_future_and_duplicates(self):
        data = [{"campId":"santiago","date":"2026-12-19"},
                {"campId":"bonao","date":"2026-12-21","instagramMediaId":"future"},
                {"campId":"monseñor","date":"2026-12-19","instagramMediaId":"same"},
                {"campId":"monsenor","date":"2026-12-19","instagramMediaId":"same"}]
        day = date(2026,12,20)
        self.assertEqual(publication_days(data,day),{"monsenor":date(2026,12,19)})
        self.assertEqual(order_new_destinations(["santiago","bonao","monsenor"],data,day),["santiago","bonao"])

    def test_reads_separate_histories_and_exact_format_guard(self):
        with TemporaryDirectory() as d:
            root = Path(d) / "automation"
            root.mkdir()
            for name, rows in {
                "reel-history.json": [{"campId":"ocoa","date":"2026-12-19","instagramMediaId":"1"}],
                "carousel-history.json": [{"campId":"bonao","date":"2026-12-19"}],
                "manual-publications.json": [{"campId":"eco-aldea","publicationDate":"2026-12-19","format":"carousel","instagramMediaId":"2"}],
            }.items():
                (root / name).write_text(json.dumps(rows))
            data=read_receipts(root.parent)
            day=date(2026,12,19)
            self.assertEqual(len(data),2)
            self.assertTrue(already_published(data,"reel",day))
            self.assertTrue(already_published(data,"carousel",day))
            self.assertFalse(already_published(data,"carousel",date(2026,12,20)))

    def test_scheduled_reel_required_and_manual_extra_does_not_close_reel_slot(self):
        day=date(2026,12,24)
        manual={"format":"reel","campId":"santiago","date":day.isoformat(),
                "instagramMediaId":"manual","receiptSource":"manual-publications.json"}
        self.assertFalse(ready_for_carousel([manual],day))
        reel=dict(manual,instagramMediaId="official",receiptSource="reel-history.json")
        self.assertTrue(ready_for_carousel([manual,reel],day))
        self.assertFalse(ready_for_carousel([manual,reel,dict(manual,format="carousel")],day))
        self.assertFalse(ready_for_carousel([dict(reel,date="2026-12-23")],day))
        self.assertFalse(ready_for_carousel([dict(reel,instagramMediaId=None)],day))

    def test_read_remote_immutable_ref(self):
        day=date(2026,12,24)
        outputs={
            "FETCH_HEAD:automation/reel-history.json":
                [{"campId":"eco-aldea","publicationDate":day.isoformat(),"instagramMediaId":"confirmed"}],
            "FETCH_HEAD:automation/carousel-history.json": [],
            "FETCH_HEAD:automation/manual-publications.json": [],
        }
        def output(cmd,cwd=None):
            return json.dumps(outputs[cmd[-1]]).encode()
        with patch("content_receipts.subprocess.check_output", side_effect=output):
            self.assertTrue(ready_for_carousel(read_git_receipts(),day))
        del outputs["FETCH_HEAD:automation/manual-publications.json"]
        with patch("content_receipts.subprocess.check_output", side_effect=output):
            with self.assertRaises(KeyError):
                read_git_receipts()

if __name__ == "__main__": unittest.main()
