import json
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from content_receipts import (already_published, canonical_camp, order_new_destinations,
                              publication_days, read_receipts, receipt_day)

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

if __name__ == "__main__": unittest.main()
