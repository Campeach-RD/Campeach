import unittest
from datetime import datetime, timezone
from publication_support import carousel_target, media_url
from reel_elevenlabs import check_voice_access
from unittest.mock import Mock, patch

class PublicationRecoveryTests(unittest.TestCase):
    def test_delayed_thursday_run_does_not_sleep_until_friday_evening(self):
        now=datetime(2026,12,4,10,11,tzinfo=timezone.utc)
        self.assertEqual(carousel_target(now,'schedule'),datetime(2026,12,3,20,tzinfo=timezone.utc))
    def test_regular_run_waits_only_until_same_day_publish_time(self):
        now=datetime(2026,12,3,19,40,tzinfo=timezone.utc)
        self.assertEqual((carousel_target(now,'schedule')-now).total_seconds(),1200)
    def test_manual_recovery_is_immediate(self):
        now=datetime(2026,12,5,12,tzinfo=timezone.utc)
        self.assertEqual(carousel_target(now,'workflow_dispatch'),now)
    def test_midnight_delay_uses_original_scheduled_day(self):
        now=datetime(2026,12,2,0,12,tzinfo=timezone.utc)
        self.assertEqual(carousel_target(now,'schedule'),datetime(2026,12,1,20,tzinfo=timezone.utc))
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
if __name__=='__main__':unittest.main()
