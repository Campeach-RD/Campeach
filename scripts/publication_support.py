"""Publishing helpers that do not depend on a full website deployment."""
from datetime import datetime, timedelta, timezone
from pathlib import PurePosixPath
import re


def media_url(path, revision):
    path = str(path).replace('\\', '/')
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Use an immutable full commit SHA for media')
    item = PurePosixPath(path)
    if '..' in item.parts or not path.startswith(('public/reels/', 'public/carousels/')):
        raise ValueError('Expected a generated public media asset')
    return f'https://raw.githubusercontent.com/Campeach-RD/Campeach/{revision}/{path}'


def carousel_target(now, event_name):
    """A delayed scheduled run belongs to the most recent Tue/Thu 19:30 UTC slot.

    Do not roll it forward to the next day's 20:00 UTC and sleep for hours.
    Manual runs publish as soon as the images are ready.
    """
    if now.tzinfo is None:
        raise ValueError('An aware UTC timestamp is required')
    now = now.astimezone(timezone.utc)
    if event_name != 'schedule':
        return now
    for days in range(8):
        slot = (now - timedelta(days=days)).replace(hour=19, minute=30, second=0, microsecond=0)
        if slot.weekday() in (1, 3) and slot <= now:
            return slot.replace(hour=20, minute=0)
    raise RuntimeError('No scheduled carousel slot found')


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
