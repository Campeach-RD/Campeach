import json
import unittest
from datetime import date, timedelta
from pathlib import Path
from PIL import Image
from content_strategy import content_plan, camp_order, editorial_price
from carousel_layout import add_editorial_copy


class EditorialPlanTests(unittest.TestCase):
    def test_catalog_destinations_rotate_and_keep_editorial_prices(self):
        catalog = json.loads((Path(__file__).resolve().parents[1] / 'worker/catalog.generated.json').read_text())
        for camp in catalog['camps']:
            history = []
            for offset in range(8):
                plan = content_plan(camp, history, date(2026, 10, 23) + timedelta(days=offset))
                with self.subTest(camp=camp['id'], offset=offset):
                    self.assertEqual(len(plan['segments']), 6)
                    self.assertEqual(len(plan['titles']), 6)
                    self.assertIn(editorial_price(camp), plan['caption'])
                    self.assertTrue(any(editorial_price(camp) in text for text in plan['segments']))
                    self.assertLessEqual(len(plan['caption']), 2200)
                    self.assertEqual(plan['caption'].count('Comenta INFO'), 1)
                    self.assertNotIn('WhatsApp', plan['caption'])
                    if history:
                        self.assertNotEqual(plan['contentAngle'], history[-1]['contentAngle'])
                    if offset < 4:
                        for i, (title, detail) in enumerate(plan['titles'], 1):
                            add_editorial_copy(Image.new('RGB', (1080, 1350)), title, detail, i)
                history.append({'campId': camp['id'], 'contentAngle': plan['contentAngle']})

    def test_el_valle_explicit_reference_unit(self):
        camp = next(c for c in json.loads((Path(__file__).resolve().parents[1] / 'worker/catalog.generated.json').read_text())['camps'] if c['id'] == 'el-valle')
        price = "RD$700 por adulto por noche llevando tu carpa"
        for offset in range(8):
            plan = content_plan(camp, day=date(2026,12,22) + timedelta(days=offset))
            self.assertIn(price, plan["caption"])
            self.assertTrue(any(price in scene for scene in plan["segments"]))
            self.assertTrue(any(price in row for row in plan["titles"]))
            self.assertNotIn(camp["priceNote"], plan["caption"])
            self.assertIn("Tarifa final", plan["caption"])

    def test_priorities_and_no_consecutive_destination(self):
        priority = ['ocoa', 'el-valle', 'bonao', 'santiago']
        self.assertEqual(camp_order(priority, [], date(2026, 10, 26))[0], 'ocoa')
        self.assertEqual(camp_order(priority, [], date(2026, 10, 30))[0], 'el-valle')
        self.assertNotEqual(camp_order(priority, [{'campId': 'ocoa'}], date(2026, 10, 26))[0], 'ocoa')

    def test_ocoa_reference_entry_not_nightly(self):
        camp = next(c for c in json.loads((Path(__file__).resolve().parents[1] / 'worker/catalog.generated.json').read_text())['camps'] if c['id'] == 'ocoa')
        price = "RD$800 por adulto con equipo propio (entrada a camping)"
        for offset in range(8):
            plan = content_plan(camp, day=date(2026,12,24) + timedelta(days=offset))
            self.assertIn(price, plan['caption'])
            self.assertTrue(any(price in scene for scene in plan['segments']))
            self.assertTrue(any(price in row for row in plan['titles']))
            self.assertNotIn('RD$800 por noche', plan['caption'])
            self.assertIn('Tarifa final', plan['caption'])

    def test_current_hold_preserves_daily_rotation(self):
        priority = ['el-valle','ocoa','bonao','santiago','villa-altagracia','monsenor','jarabacoa','hato-mayor']
        for offset in range(14):
            day = date(2026, 12, 22) + timedelta(days=offset)
            for history in ([], [{'campId':'santiago'}], [{'campId':'ocoa'}], [{'campId':'jarabacoa'}]):
                order = camp_order(priority, history, day)
                self.assertEqual(len(set(order)), 6 if day<date(2026,12,24) else 7)
                if day<date(2026,12,24):
                    self.assertNotIn('ocoa', order)
                else:
                    self.assertIn('ocoa', order)
                self.assertNotIn('jarabacoa', order)
                if history:
                    self.assertNotEqual(order[0], history[-1]['campId'])
        with self.assertRaises(ValueError):
            camp_order(['ocoa','jarabacoa'],[],date(2026,12,22))
        self.assertEqual(camp_order(['ocoa','jarabacoa'],[],date(2026,12,24)), ['ocoa'])
        with self.assertRaises(ValueError):
            camp_order(['jarabacoa'],[],date(2026,12,24))


if __name__ == '__main__':
    unittest.main()
