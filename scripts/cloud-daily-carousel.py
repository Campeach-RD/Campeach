import argparse
import json
import os
import re
import requests
from urllib3.exceptions import HTTPError
from io import BytesIO
from datetime import date
import unicodedata

from pathlib import Path
from content_strategy import camp_order, local_day
from content_receipts import (canonical_camp, order_new_destinations, read_receipts, ready_for_carousel, receipt_day)
from carousel_editorial import render_slide, exact_crop, editorial, KNOWN

from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account
from PIL import Image, UnidentifiedImageError

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "automation" / "work"
OUTPUT = ROOT / "public" / "carousels"
HISTORY = ROOT / "automation" / "carousel-history.json"
# Only five destinations with vetted original photos, sourced details, and public fichas.
# Ocoa's replacement PDF and live INFO path were verified Dec 24. Jarabacoa remains held.
PRIORITY = ["el-valle", "ocoa", "santiago", "villa-altagracia", "monsenor"]
STRATEGY = "2026-12-18-photo-editorial"
# Curated, visually inspected originals from the respective Fotos folders, not screenshots.
PREFERRED_PHOTOS = {
    "el-valle": ("1CfiQwED8-MSZ3lEkrye57cbPwRyBPwm-", "1MOEBWFSyOTDWWB-OPU48o5CbkFL10WXp",
                 "1LRs7kd2hiZG1caKUNHIG-2RQbPrLAuMx", "1QHWRGMPPmNyM19gC39TKFY9N6Ve8THCp"),
    "ocoa": ("1S0UpDVqCnKOlzsCEhYJLzkcrlAG47HYo", "1dYUcjvbWd3E5-zeXtOtJrdAWQfHPzoS-",
             "1Ifte-0oh_sLL_N29YrbyJvtZ7ko6svdN", "1b8ddcIb416aY988XB-peNuomCCtal_x_"),
    "santiago": ("1a-dGbTms27Zb34L6rJqTod-eBaMRxNeW", "1SbCfAtCjV8XhG3RbQhiVV1Yc0HXcZD4x",
                 "1LI7oEoYkhOgOSmQH6oIXqBDA9FyAJzyU", "1BVM77K2TC6FGxnMyUNQKKBozc0vKmqG3"),
}
FOLDERS = {
    "el-valle": "1MxEuhPn_xT4q5C83Wr_y38v3EJcMf6DN", "ocoa": "1ryIJvw-N6qZWXXDqMI5K4Z6_6_9B1oap",
    "bonao": "1qCeYOLNWdsNMVytow_tEBC3iiSaWktkV", "santiago": "1dNr9CiGktTvu0qGhdRgrR4tggbOS_8eg",
    "villa-altagracia": "1Sj0DrXzfZBrkIEDOYaYXNub6Dxc6oRWY", "monsenor": "1bJfkVd1G9odkm7Yr1HTREV19b0PQBRns",
    "jarabacoa": "1YXKJG5a2ZTJypNdlX2HYsEHBsQAFsZGQ", "hato-mayor": "1FOJipb6kI_BfCAqqjEKGz6f3kqOGPo7Q",
}

def read_json(path, fallback):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else fallback

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def session():
    credentials = service_account.Credentials.from_service_account_info(
        json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]),
        scopes=["https://www.googleapis.com/auth/drive.readonly"],
    )
    return AuthorizedSession(credentials)

def children(client, folder):
    token = None
    while True:
        params = {"q": f"'{folder}' in parents and trashed = false",
                  "pageSize": 1000, "fields": "nextPageToken,files(id,name,mimeType)",
                  "supportsAllDrives": "true", "includeItemsFromAllDrives": "true"}
        if token:
            params["pageToken"] = token
        r = client.get("https://www.googleapis.com/drive/v3/files", params=params, timeout=60)
        r.raise_for_status()
        page = r.json()
        yield from page.get("files", [])
        token = page.get("nextPageToken")
        if not token:
            return

def list_images(client, root_folder):
    folder_type = "application/vnd.google-apps.folder"
    queue = [(x["id"], 0) for x in children(client, root_folder)
             if x["mimeType"] == folder_type and unicodedata.normalize("NFC", x["name"]).strip().casefold() == "fotos"]
    seen = set()
    while queue:
        folder, depth = queue.pop(0)
        if folder in seen:
            continue
        seen.add(folder)
        for item in children(client, folder):
            if item["mimeType"] in ("image/jpeg", "image/png"):
                yield item
            elif item["mimeType"] == folder_type and depth < 2:
                queue.append((item["id"], depth + 1))

def public_ficha_available(url):
    # Test without the scheduler's Drive credentials. A sign-in/error page can return 200.
    if not isinstance(url, str):
        return False
    match = re.fullmatch(r"https://drive\.google\.com/file/d/([A-Za-z0-9_-]+)/(?:preview|view)", url)
    if not match:
        return False
    try:
        with requests.get(
            "https://drive.google.com/uc",
            params={"export": "download", "id": match[1]},
            headers={"Range": "bytes=0-4"},
            timeout=(4, 10),
            stream=True,
        ) as response:
            return response.status_code in (200, 206) and response.raw.read(5, decode_content=True) == b"%PDF-"
    except (requests.RequestException, OSError, HTTPError):
        return False

def original_candidate(camp, name):
    # Ocoa's Fotos folder contains duplicate "Copia de ..." files. Restrict it
    # to the observed Samsung and Panasonic camera names, not exported or copied media.
    if camp == "ocoa":
        return bool(re.fullmatch(r"(?:\d{8}_\d{6}|P\d+(?: \(\d+\))?)\.jpe?g", name, re.I))
    if camp == "santiago":
        return bool(re.fullmatch(r"P[0-9]+\.JPG", name, re.I))
    return True

def generate(client, camps, history, catalog, stamp, *, ficha_available=public_ficha_available):
    if any(r.get("date") == stamp and r.get("instagramMediaId") for r in history):
        raise ValueError(f"Ya hay un carrusel registrado para {stamp}")
    for camp in camps:
        if camp not in PRIORITY or camp not in KNOWN:
            print(f"{camp}: falta portada y caption con datos verificados; se omite")
            continue
        data = next((c for c in catalog["camps"] if c["id"].replace("ñ", "n") == camp), None)
        if not data:
            continue
        if not ficha_available(data.get("pdfUrl")):
            print(f"{camp}: ficha pública no verificable; se omite el carrusel con INFO")
            continue
        recently_used = {f for r in history[-20:] if canonical_camp(r.get("campId") or "") == camp for f in r.get("files", [])}
        found = list({i["id"]: i for i in list_images(client, FOLDERS[camp])}.values())
        preferred = {id_: rank for rank, id_ in enumerate(PREFERRED_PHOTOS.get(camp, ()))}
        # Santiago also has archived third-party social exports. Use its actual camera sequence.
        candidates = sorted((i for i in found if i["id"] not in recently_used
                             and original_candidate(camp, i["name"])),
                            key=lambda i: (preferred.get(i["id"], len(preferred)), i["name"].casefold(), i["id"]))
        assets = []
        for item in candidates:
            if len(assets) == 4:
                break
            try:
                response = client.get(f"https://www.googleapis.com/drive/v3/files/{item['id']}?alt=media",
                                      params={"supportsAllDrives": "true"}, timeout=180)
                response.raise_for_status()
                with Image.open(BytesIO(response.content)) as photo:
                    if camp in {"santiago", "ocoa"} and not (photo.getexif().get(271) and photo.getexif().get(272)):
                        raise ValueError("No camera metadata")
                    assets.append((item["id"], exact_crop(photo)))
            except (UnidentifiedImageError, OSError, ValueError):
                print(f"Se omite foto incompatible o pequeña: {item['id']}")
        if len(assets) < 4:
            print(f"{camp}: no hay 4 originales nuevos de calidad")
            continue
        plan = editorial(camp, data["name"], data["location"])
        OUTPUT.mkdir(parents=True, exist_ok=True)
        outputs = []
        for index, (_, photo) in enumerate(assets, 1):
            path = OUTPUT / f"{stamp}-{camp}-{index:02}.jpg"
            render_slide(photo, plan, index).save(path, "JPEG", quality=95, subsampling=0, optimize=True)
            outputs.append(path.relative_to(ROOT).as_posix())
        return {"date": stamp, "campId": camp, "files": [i for i, _ in assets], "outputs": outputs,
                "caption": plan["caption"], "contentAngle": "experience", "strategyVersion": STRATEGY}
    raise RuntimeError("Ningún destino tiene ficha pública verificable y 4 originales nuevos de calidad")

def merge_manual_photo_history(history, receipts):
    # Explicit Dot posts use the separate manual ledger. Their image IDs must also
    # participate in the original-photo recency window, not merely the date guard.
    extras = [row for row in receipts if row.get("receiptSource") == "manual-publications.json"
              and row.get("format") == "carousel" and row.get("files")]
    return sorted(list(history) + extras, key=lambda row: receipt_day(row) or date.min)

def eligible_order(receipts, history, day, requested=""):
    if not ready_for_carousel(receipts, day):
        return []
    order = order_new_destinations(camp_order(PRIORITY, history, day), receipts, day)
    return [requested] if requested and requested in order else ([] if requested else order)

def verify_candidate(result, receipts, day):
    # A remote receipt gate immediately before the actual Worker call also rejects
    # previously rendered legacy assets, stale local dates and late duplicate receipts.
    camp = result.get("campId")
    if result.get("date") != day.isoformat() or result.get("strategyVersion") != STRATEGY:
        raise RuntimeError("Carrusel antiguo o de fecha distinta")
    if camp not in PRIORITY or camp not in order_new_destinations(camp_order(PRIORITY, [], day), receipts, day):
        raise RuntimeError("Campamento no habilitado o repetido hoy/ayer")
    if not ready_for_carousel(receipts, day):
        raise RuntimeError("Falta el Reel diario confirmado o ya hay carrusel")
    paths = [f"public/carousels/{day.isoformat()}-{camp}-{n:02}.jpg" for n in range(1,5)]
    if result.get("outputs") != paths or len(set(result.get("files") or [])) != 4:
        raise RuntimeError("El carrusel editorial necesita cuatro archivos originales y cuatro láminas")
    return True

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--camp", default="")
    parser.add_argument("--publication-day", required=True)
    args = parser.parse_args()
    if args.camp and args.camp not in PRIORITY:
        raise ValueError(f"Campamento no permitido: {args.camp}")
    history = read_json(HISTORY, [])
    catalog = read_json(ROOT / "worker/catalog.generated.json", {})
    day = local_day()
    if args.publication_day != day.isoformat():
        raise ValueError("La ventana del carrusel ya no corresponde a hoy")
    receipts = read_receipts(ROOT)
    history = merge_manual_photo_history(history, receipts)
    order = eligible_order(receipts, history, day, args.camp)
    if not order:
        raise RuntimeError("Falta el Reel diario confirmado, el carrusel ya salió o no hay destinos sin publicación hoy ni ayer")
    result = generate(session(), order, history, catalog, day.isoformat())
    verify_candidate(result, receipts, day)
    write_json(WORK / "carousel-result.json", result)

if __name__ == "__main__":
    main()


