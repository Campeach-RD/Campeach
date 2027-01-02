import unittest
from datetime import datetime, timezone
from publication_support import (carousel_due, carousel_target, media_url, reel_publication_day,
                                 reel_slot_is_open, verify_reel_publication, reel_preparation_is_open,
                                 reel_wait_seconds, verify_reel_prepared)
from reel_elevenlabs import check_voice_access
from unittest.mock import Mock, patch

class PublicationRecoveryTests(unittest.TestCase):
    def test_daily_carousel_and_confirmed_retry(self):
        for day in range(7, 14):
            now = datetime(2026, 12, day, 14, 30, tzinfo=timezone.utc)
            self.assertTrue(carousel_due(now, 'schedule', []))
            self.assertEqual(carousel_target(now, 'schedule'), now.replace(hour=15, minute=0))
            prepared = {'date': now.date().isoformat()}
            self.assertTrue(carousel_due(now, 'schedule', [prepared]))
            confirmed = dict(prepared, instagramMediaId='123')
            self.assertFalse(carousel_due(now.replace(hour=21), 'schedule', [confirmed]))
            self.assertFalse(carousel_due(now.replace(hour=23), 'workflow_dispatch', [confirmed]))
            self.assertFalse(carousel_due(now.replace(hour=1), 'schedule', []))
            self.assertFalse(carousel_due(now.replace(hour=14, minute=29), 'schedule', []))

    def test_delayed_thursday_run_does_not_sleep_until_friday_evening(self):
        now=datetime(2026,12,4,10,11,tzinfo=timezone.utc)
        self.assertEqual(carousel_target(now,'schedule'),datetime(2026,12,3,15,0,tzinfo=timezone.utc))
    def test_regular_run_waits_only_until_same_day_publish_time(self):
        now=datetime(2026,12,3,14,40,tzinfo=timezone.utc)
        self.assertEqual((carousel_target(now,'schedule')-now).total_seconds(),1200)
    def test_delayed_early_trigger_stays_inside_day_and_never_redoes_receipt(self):
        for now in (datetime(2026,12,25,20,0,tzinfo=timezone.utc),
                    datetime(2026,12,25,23,31,tzinfo=timezone.utc)):
            self.assertTrue(carousel_due(now,'schedule',[]))
            self.assertLess(carousel_target(now,'schedule'),now)
            self.assertFalse(carousel_due(now,'schedule',[{'date':'2026-12-25','instagramMediaId':'actual'}]))
        self.assertFalse(carousel_due(datetime(2026,12,26,0,1,tzinfo=timezone.utc),'schedule',[]))
    def test_manual_recovery_is_immediate(self):
        now=datetime(2026,12,5,12,tzinfo=timezone.utc)
        self.assertEqual(carousel_target(now,'workflow_dispatch'),now)
    def test_midnight_delay_uses_original_scheduled_day(self):
        now=datetime(2026,12,2,0,12,tzinfo=timezone.utc)
        self.assertEqual(carousel_target(now,'schedule'),datetime(2026,12,1,15,0,tzinfo=timezone.utc))
    def test_asset_is_bound_to_its_commit_and_not_the_website(self):
        url=media_url('public/carousels/2026-12-04-bonao-01.jpg','a'*40)
        self.assertIn('/'+('a'*40)+'/public/carousels/',url)
        with self.assertRaises(ValueError):media_url('public/carousels/x.jpg','main')
    def test_quota_error_reports_actual_problem_and_reset(self):
        response=Mock(status_code=200,json=lambda:{'character_limit':10000,'character_count':9857,'next_character_count_reset_unix':1796972613})
        with patch.dict('os.environ',{'ELEVENLABS_API_KEY':'test-key'}),patch('reel_elevenlabs.requests.get',return_value=response):
            with self.assertRaisesRegex(RuntimeError,'quota_exceeded: 143 credits available; 459 required'):
                check_voice_access(459)
            self.assertEqual(check_voice_access(100),'test-key')
    def test_quota_fallback_requires_opt_in_and_never_hides_auth_errors(self):
        from reel_elevenlabs import generate_voice, VoiceQuotaError
        with patch('reel_elevenlabs._generate_elevenlabs',side_effect=VoiceQuotaError('quota_exceeded')), patch('reel_edge_voice.generate_edge_voice',return_value=['temporary']) as fallback:
            with patch.dict('os.environ',{'CAMPEACH_QUOTA_FALLBACK':'edge-tts'}):
                self.assertEqual(generate_voice(['Hola'],'unused.wav'),['temporary'])
            with patch.dict('os.environ',{'CAMPEACH_QUOTA_FALLBACK':''}):
                with self.assertRaises(VoiceQuotaError):generate_voice(['Hola'],'unused.wav')
            self.assertEqual(fallback.call_count,1)
        with patch('reel_elevenlabs._generate_elevenlabs',side_effect=RuntimeError('HTTP 401 invalid_key')),patch('reel_edge_voice.generate_edge_voice') as fallback,patch.dict('os.environ',{'CAMPEACH_QUOTA_FALLBACK':'edge-tts'}):
            with self.assertRaises(RuntimeError):generate_voice(['Hola'],'unused.wav')
            fallback.assert_not_called()
class ReelScheduleTests(unittest.TestCase):
    def test_midnight_boundary_is_local(self):
        self.assertEqual(reel_publication_day(datetime(2026,12,9,0,52,tzinfo=timezone.utc)), '2026-12-08')
        self.assertEqual(reel_publication_day(datetime(2026,12,10,5,16,tzinfo=timezone.utc)), '2026-12-10')

    def test_overnight_runs_do_not_block_or_publish(self):
        self.assertFalse(reel_slot_is_open(datetime(2026,12,10,5,16,tzinfo=timezone.utc), 'schedule'))
        self.assertFalse(reel_slot_is_open(datetime(2026,12,10,14,59,tzinfo=timezone.utc), 'schedule'))
        self.assertTrue(reel_slot_is_open(datetime(2026,12,10,15,0,tzinfo=timezone.utc), 'schedule'))

    def test_same_local_day_can_publish_and_guard_rejects_stale_and_mismatched_assets(self):
        day = '2026-12-10'
        now = datetime(2026,12,10,15,10,tzinfo=timezone.utc)
        result = {'date': '2026-12-11T00:00:00Z', 'publicationDate': day,
                  'idempotencyKey': f'reel:{day}', 'campId': 'el-valle',
                  'output': f'public/reels/{day}-el-valle.mp4'}
        verify_reel_publication(result, now, 'schedule', day)
        with self.assertRaises(RuntimeError):
            verify_reel_publication(result, datetime(2026,12,10,10,tzinfo=timezone.utc), 'workflow_dispatch', day)
        with self.assertRaises(RuntimeError):
            verify_reel_publication(result, datetime(2026,12,11,4,tzinfo=timezone.utc), 'schedule', day)
        for field in ('output','idempotencyKey','publicationDate'):
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                verify_reel_publication(dict(result, **{field:'stale'}), now, 'schedule', day)

    def test_preparation_and_bounded_wait_before_11_ast(self):
        day='2026-12-10'
        now=datetime(2026,12,10,14,30,tzinfo=timezone.utc)
        result={'publicationDate':day,'idempotencyKey':f'reel:{day}','campId':'el-valle',
                'output':f'public/reels/{day}-el-valle.mp4'}
        self.assertTrue(reel_preparation_is_open(now))
        self.assertEqual(reel_wait_seconds(now,day),1800)
        verify_reel_prepared(result,now,day)
        for event in ('schedule','workflow_dispatch'):
            with self.assertRaises(RuntimeError):
                verify_reel_publication(result,now,event,day)
            verify_reel_publication(result,now.replace(hour=15,minute=0),event,day)
        self.assertEqual(reel_wait_seconds(now.replace(hour=15),day),0)
        with self.assertRaises(RuntimeError):
            reel_wait_seconds(now.replace(minute=29),day)
        with self.assertRaises(RuntimeError):
            reel_wait_seconds(datetime(2026,12,11,0,1,tzinfo=timezone.utc),day)
        self.assertFalse(reel_preparation_is_open(datetime(2026,12,11,0,1,tzinfo=timezone.utc)))

if __name__=='__main__':unittest.main()
