import json
import unittest
from datetime import date, timedelta
from pathlib import Path
from content_strategy import content_plan, editorial_price
from reel_storytelling import storytelling_plan, storytelling_segments, normalize

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / 'worker/catalog.generated.json').read_text())['camps']


class StorytellingTests(unittest.TestCase):
    def test_year_of_publications_never_recycles_monologue_or_recent_opening(self):
        history = json.loads((ROOT / 'automation/reel-history.json').read_text())
        signatures, openings, scripts = set(), [], set()
        for day in range(366):
            camp = CATALOG[day % len(CATALOG)]
            plan = content_plan(camp, history, date(2026, 12, 6) + timedelta(days=day))
            story = storytelling_plan(camp, plan, history)
            ids = story['variants']
            signature = tuple(ids[k] for k in sorted(ids))
            self.assertNotIn(signature, signatures)
            self.assertNotIn(ids['opening'], openings[-30:])
            self.assertNotEqual(ids['closing'], history[-1].get('voiceoverVariants', {}).get('closing'))
            for compact in (False, True):
                plan['voiceover'] = story
                segments = storytelling_segments(camp, plan, compact)
                text = ' '.join(segments)
                self.assertEqual(len(segments), 6)
                self.assertIn(editorial_price(camp), text)
                self.assertIn('INFO', segments[5])
                self.assertIn('disponibilidad', segments[4])
                self.assertIn('condiciones', segments[4])
                self.assertNotIn('imaginate', normalize(text))
                self.assertNotIn(normalize(text), scripts)
                self.assertIn(plan['titles'][3][0], segments[3])
            # Full and compact variants deliberately share the opening and CTA.
            scripts.update(normalize(' '.join(story[k])) for k in ('segments', 'compactSegments'))
            signatures.add(signature)
            openings.append(ids['opening'])
            history.append({'campId': camp['id'], 'contentAngle': plan['contentAngle'],
                            'voiceoverFingerprints': story['fingerprints'],
                            'voiceoverVariants': ids, 'voiceoverText': ' '.join(story['segments'])})

    def test_el_valle_price_reference_in_full_and_compact_narration(self):
        camp = next(c for c in CATALOG if c["id"] == "el-valle")
        for offset in range(8):
            plan = content_plan(camp, day=date(2026,12,22) + timedelta(days=offset))
            story = storytelling_plan(camp, plan)
            for key in ("segments", "compactSegments"):
                self.assertIn("RD$700 por adulto por noche llevando tu carpa", " ".join(story[key]))
                self.assertNotIn(camp["priceNote"], " ".join(story[key]))

    def test_existing_history_without_ids_is_respected(self):
        camp = CATALOG[0]
        plan = content_plan(camp)
        first = storytelling_plan(camp, plan)
        history = [{'voiceoverText': ' '.join(first['segments'])}]
        second = storytelling_plan(camp, content_plan(camp), history)
        for key in first['variants']:
            self.assertNotEqual(first['variants'][key], second['variants'][key], key)

    def test_compact_preserves_selected_opening_and_closing(self):
        camp = CATALOG[0]
        plan = content_plan(camp)
        plan['voiceover'] = storytelling_plan(camp, plan)
        full = storytelling_segments(camp, plan)
        compact = storytelling_segments(camp, plan, True)
        for i in (0, 4, 5):
            self.assertEqual(full[i], compact[i])
        self.assertLess(len(' '.join(compact)), len(' '.join(full)))

    def test_compact_duplicate_is_blocked_even_without_variant_ids(self):
        camp = CATALOG[0]
        first = storytelling_plan(camp, content_plan(camp))
        history = [{'voiceoverFingerprints': [first['fingerprints'][-1]]}]
        second = storytelling_plan(camp, content_plan(camp), history)
        self.assertNotEqual(first['compactSegments'], second['compactSegments'])

    def test_scene_facts_follow_budget_access_and_checklist_order(self):
        camp = CATALOG[0]
        for angle in ('experience', 'budget', 'access', 'checklist'):
            plan = content_plan(camp)
            # Build the original scene order through actual editorial rotation.
            for n in range(15):
                plan = content_plan(camp, day=date(2026, 12, 5) + timedelta(days=n))
                if plan['contentAngle'] == angle:
                    break
            self.assertEqual(plan['contentAngle'], angle)
            story = storytelling_plan(camp, plan)
            price_scene = 1 if angle == 'budget' else 2
            detail_scene = 2 if angle == 'budget' else 1
            self.assertIn(editorial_price(camp), story['segments'][price_scene])
            self.assertIn(plan['titles'][detail_scene][1].rstrip('.'), story['segments'][detail_scene])
            self.assertTrue(all(len(s.split()) < 40 for s in story['segments']))


if __name__ == '__main__':
    unittest.main()
