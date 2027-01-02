"""Publishing helpers that do not depend on a full website deployment."""
from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
import re

CAROUSEL_PREPARATION_UTC = (14, 30)
CAROUSEL_TARGET_UTC = (15, 0)


def media_url(path, revision):
    path = str(path).replace('\\', '/')
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Use an immutable full commit SHA for media')
    item = PurePosixPath(path)
    if '..' in item.parts or not path.startswith(('public/reels/', 'public/carousels/')):
        raise ValueError('Expected a generated public media asset')
    return f'https://raw.githubusercontent.com/Campeach-RD/Campeach/{revision}/{path}'


def carousel_target(now, event_name):
    """Daily preparation at 14:30 UTC, publication target at 15:00 UTC."""
    if now.tzinfo is None:
        raise ValueError('An aware UTC timestamp is required')
    now = now.astimezone(timezone.utc)
    if event_name != 'schedule':
        return now
    slot = now.replace(hour=CAROUSEL_PREPARATION_UTC[0], minute=CAROUSEL_PREPARATION_UTC[1], second=0, microsecond=0)
    if now < slot:
        slot -= timedelta(days=1)
    return slot.replace(hour=CAROUSEL_TARGET_UTC[0], minute=CAROUSEL_TARGET_UTC[1])


def carousel_due(now, event_name, history):
    day = reel_publication_day(now)
    utc = now.astimezone(timezone.utc)
    # The publisher also deduplicates by UTC date. Do not consume tomorrow's key.
    if event_name == 'schedule' and carousel_target(now, event_name).date() != utc.date():
        return False
    if utc.date().isoformat() != day:
        return False
    return not any(row.get('date') == day and row.get('instagramMediaId') for row in history)


def reel_publication_day(now):
    """Calendar date in Santo Domingo (UTC-04 year-round), not the render timestamp."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError('An aware timestamp is required')
    return now.astimezone(timezone(timedelta(hours=-4))).date().isoformat()


REEL_PREPARATION_UTC = (14, 30)
REEL_TARGET_UTC = (15, 0)

def reel_target(now):
    reel_publication_day(now)
    return now.astimezone(timezone.utc).replace(hour=REEL_TARGET_UTC[0],minute=REEL_TARGET_UTC[1],second=0,microsecond=0)

def reel_preparation_is_open(now):
    day=reel_publication_day(now)
    utc=now.astimezone(timezone.utc)
    return utc.date().isoformat()==day and (utc.hour,utc.minute)>=REEL_PREPARATION_UTC

def reel_slot_is_open(now, event_name):
    # Manual recovery and scheduled runs use the same owner-approved day/time.
    return reel_preparation_is_open(now) and now.astimezone(timezone.utc)>=reel_target(now)

def reel_wait_seconds(now,expected_day):
    if expected_day!=reel_publication_day(now) or not reel_preparation_is_open(now):
        raise RuntimeError('El Reel no corresponde a la ventana de preparación de hoy')
    delay=max(0,(reel_target(now)-now.astimezone(timezone.utc)).total_seconds())
    if delay>1800:
        raise RuntimeError('Espera superior al límite de 30 minutos')
    return delay

def verify_reel_prepared(result,now,expected_day):
    if expected_day!=reel_publication_day(now) or not reel_preparation_is_open(now):
        raise RuntimeError('El Reel no corresponde a la ventana de hoy en Santo Domingo')
    if (result.get('publicationDate') != expected_day
            or result.get('idempotencyKey') != f'reel:{expected_day}'
            or result.get('output') != f"public/reels/{expected_day}-{result.get('campId')}.mp4"):
        raise RuntimeError('La fecha, el archivo y la clave del Reel no coinciden')

def verify_reel_publication(result, now, event_name, expected_day):
    verify_reel_prepared(result,now,expected_day)
    if not reel_slot_is_open(now,event_name):
        raise RuntimeError('La publicación no puede comenzar antes de las 11:00 en Santo Domingo')
