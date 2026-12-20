"""Read confirmed Instagram publication receipts across formats, without rewriting history."""
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import unicodedata
import re

AST = ZoneInfo("America/Santo_Domingo")

def canonical_camp(value):
    value = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().casefold()
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return {"eco-aldea": "villa-altagracia", "ecoaldea": "villa-altagracia"}.get(value, value)

def receipt_day(row):
    # A publicationDate is the scheduler's authoritative local date. Older receipts may have
    # only a date or an ISO timestamp. Never treat a render-only entry as published.
    value = row.get("publicationDate") or row.get("date")
    if not value:
        return None
    try:
        if len(value) == 10:
            return date.fromisoformat(value)
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return stamp.astimezone(AST).date() if stamp.tzinfo is not None else None
    except (ValueError, TypeError, AttributeError):
        return None

def read_receipts(root):
    rows = []
    for name, format_ in (("reel-history.json", "reel"), ("carousel-history.json", "carousel"),
                          ("manual-publications.json", None)):
        path = Path(root) / "automation" / name
        if not path.exists():
            continue
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row.get("instagramMediaId") and receipt_day(row):
                rows.append({**row, "format": format_ or row.get("format")})
    return rows

def publication_days(rows, day):
    latest = {}
    seen_ids = set()
    for row in rows:
        media = str(row.get("instagramMediaId") or "")
        camp = canonical_camp(row.get("campId") or "")
        when = receipt_day(row)
        if not media or not camp or when is None or when > day or media in seen_ids:
            continue
        seen_ids.add(media)
        latest[camp] = max(when, latest.get(camp, date.min))
    return latest

def order_new_destinations(priority, rows, day):
    """Avoid same-day/yesterday repeats across reels and carousels; stable tie order."""
    latest = publication_days(rows, day)
    eligible = [c for c in priority if latest.get(canonical_camp(c), date.min) < day - timedelta(days=1)]
    return sorted(eligible, key=lambda c: latest.get(canonical_camp(c), date.min))

def already_published(rows, format_, day):
    return any(row.get("instagramMediaId") and row.get("format") == format_
               and receipt_day(row) == day for row in rows)
