"""ElevenLabs narration with character alignment and credential-free cache."""
import base64
import hashlib
import json
import os
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import subprocess
import requests

class VoiceQuotaError(RuntimeError):
    pass


DEFAULT_VOICE = 'FGY2WhTYpPnrIDTdsKH5'  # Laura, standard multilingual voice; narration requested in Spanish.


def aligned_segments(texts, alignment):
    chars = alignment['characters']
    starts = alignment['character_start_times_seconds']
    ends = alignment['character_end_times_seconds']
    full_text = ' '.join(texts)
    if ''.join(chars) != full_text or len(chars) != len(starts) or len(chars) != len(ends):
        raise RuntimeError('Voice alignment does not match the complete script')
    result, cursor = [], 0
    for text in texts:
        if not text:
            raise ValueError('Narration segments cannot be empty')
        end = cursor + len(text)
        result.append({'text': text, 'start': starts[cursor], 'end': ends[end-1],
                       'duration': ends[end-1] - starts[cursor]})
        cursor = end + 1
    return result


def check_voice_access(required_characters=0):
    key = os.environ.get('ELEVENLABS_API_KEY')
    if not key:
        raise RuntimeError('Configure ELEVENLABS_API_KEY; publication stopped')
    response = requests.get('https://api.elevenlabs.io/v1/user/subscription',
                            headers={'xi-api-key':key},timeout=30)
    if response.status_code != 200:
        raise RuntimeError(f'Cannot verify ElevenLabs account: HTTP {response.status_code}')
    subscription = response.json()
    limit, used = subscription.get('character_limit'), subscription.get('character_count')
    if required_characters and isinstance(limit, int) and isinstance(used, int):
        remaining = max(0, limit - used)
        if remaining < required_characters:
            reset = subscription.get('next_character_count_reset_unix')
            when = datetime.fromtimestamp(reset, ZoneInfo('America/Santo_Domingo')).isoformat() if reset else 'unknown'
            raise VoiceQuotaError(f'ElevenLabs quota_exceeded: {remaining} credits available; {required_characters} required. Reset (Santo Domingo): {when}')
    return key



def _generate_elevenlabs(texts, output):
    voice = os.environ.get('ELEVENLABS_VOICE_ID', DEFAULT_VOICE)
    payload = {'text': ' '.join(texts), 'model_id': 'eleven_multilingual_v2', 'language_code': 'es',
               'voice_settings': {'stability': .43, 'similarity_boost': .75,
                                  'style': .25, 'use_speaker_boost': True, 'speed': 1.04}}
    digest = hashlib.sha256(json.dumps([voice,payload], sort_keys=True).encode()).hexdigest()
    cache = Path(os.environ.get('CAMPEACH_VOICE_CACHE', '/tmp/campeach-voice')) / 'elevenlabs'
    cache.mkdir(parents=True, exist_ok=True)
    cached = cache / (digest + '.json')
    if cached.exists():
        data = json.loads(cached.read_text())
    else:
        key = check_voice_access(required_characters=len(payload['text']))
        headers = {'xi-api-key': key}
        response = requests.post(f'https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps',
                                 params={'output_format':'mp3_44100_128'}, headers=headers,
                                 json=payload, timeout=120)
        if response.status_code != 200:
            # Do not log provider response bodies or request headers containing credentials.
            try:
                detail = response.json().get('detail', {})
                reason = detail.get('status') or detail.get('code') or 'unknown'
                message = re.sub(r'sk_[A-Za-z0-9_-]+', '[redacted]', str(detail.get('message', '')))[:300]
            except (ValueError, AttributeError):
                reason, message = 'unknown', ''
            error = VoiceQuotaError if reason == 'quota_exceeded' else RuntimeError
            raise error(f'ElevenLabs HTTP {response.status_code} ({reason}): {message}')
        data = response.json()
        aligned_segments(texts, data['alignment'])
        cached.write_text(json.dumps(data))
    timings = aligned_segments(texts, data['alignment'])
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    mp3 = output.with_suffix('.mp3')
    mp3.write_bytes(base64.b64decode(data['audio_base64'], validate=True))
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(mp3),'-ar','48000','-ac','1',str(output)], check=True)
    output.with_suffix('.json').write_text(json.dumps(timings, ensure_ascii=False))
    output.with_suffix('.provider.json').write_text(json.dumps({'profile':'elevenlabs-spanish-storytelling','voice':voice,'temporary':False}))
    return timings


def generate_voice(texts, output):
    try:
        return _generate_elevenlabs(texts,output)
    except VoiceQuotaError:
        if os.environ.get('CAMPEACH_QUOTA_FALLBACK') != 'edge-tts':
            raise
        from reel_edge_voice import generate_edge_voice
        print('ElevenLabs quota exhausted; using the authorized temporary Spanish voice')
        return generate_edge_voice(texts,output)


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--preflight',action='store_true',required=True)
    parser.parse_args()
    check_voice_access()
    print('ElevenLabs credentials verified; script credit budget is checked before generation')
