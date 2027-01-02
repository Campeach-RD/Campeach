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


def reel_slot_is_open(now, event_name):
    reel_publication_day(now)  # Validate that the timestamp is aware.
    local = now.astimezone(timezone(timedelta(hours=-4)))
    return event_name != 'schedule' or local.hour >= 11


def verify_reel_publication(result, now, event_name, expected_day):
    if expected_day != reel_publication_day(now) or not reel_slot_is_open(now, event_name):
        raise RuntimeError('El Reel no corresponde a la ventana de hoy en Santo Domingo')
    if (result.get('publicationDate') != expected_day
            or result.get('idempotencyKey') != f'reel:{expected_day}'
            or result.get('output') != f"public/reels/{expected_day}-{result.get('campId')}.mp4"):
        raise RuntimeError('La fecha, el archivo y la clave del Reel no coinciden')
