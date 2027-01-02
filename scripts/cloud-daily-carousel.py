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
from content_receipts import (already_published, canonical_camp, order_new_destinations, read_receipts,
                              ready_for_carousel, receipt_day)
from carousel_editorial import render_slide, exact_crop, editorial, KNOWN
from daily_reservations import (AlreadyPublished, ClaimConflict, acquire_claim, empty_reservation,
                               load_local_reservation, remote_snapshot, validate_reservation, verify_claim)

from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account
from PIL import Image, UnidentifiedImageError
from pillow_heif import register_heif_opener
from carousel_uniqueness import drive_hashes, photo_hashes, similar, used_photos, verify_unique_sources
from carousel_scene_labels import scene_for

register_heif_opener()

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "automation" / "work"
OUTPUT = ROOT / "public" / "carousels"
HISTORY = ROOT / "automation" / "carousel-history.json"
# Only five destinations with vetted original photos, sourced details, and public fichas.
# Ocoa's replacement PDF and live INFO path were verified Dec 24. Jarabacoa remains held.
PRIORITY = ["el-valle", "ocoa", "santiago", "villa-altagracia", "monsenor"]
STRATEGY = "2027-01-02-scene-editorial"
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
                  "pageSize": 1000, "fields": "nextPageToken,files(id,name,mimeType,md5Checksum,sha256Checksum,imageMediaMetadata(time))",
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

def is_heif_name(name):
    return str(name).lower().endswith((".heic", ".heif"))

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
            if (item["mimeType"] in ("image/jpeg", "image/png", "image/heic", "image/heif")
                    or (item["mimeType"]=="application/octet-stream" and is_heif_name(item["name"]))):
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

def generate(client, camps, history, catalog, stamp, *, ficha_available=public_ficha_available, claim_candidate=None):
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
        used_ids, prior = used_photos(history,camp)
        found = list({i["id"]: i for i in list_images(client, FOLDERS[camp])}.values())
        # Historical IDs still in Fotos give us exact Drive checksums even when
        # the old receipt did not record a hash. Deleted/missing files cannot be inferred.
        prior.extend(drive_hashes(i) for i in found if i["id"] in used_ids)
        preferred = {id_: rank for rank, id_ in enumerate(PREFERRED_PHOTOS.get(camp, ()))}
        # Santiago also has archived third-party social exports. Use its actual camera sequence.
        candidates = sorted((i for i in found if i["id"] not in used_ids
                             and not similar(drive_hashes(i),prior)
                             and original_candidate(camp, i["name"])),
                            key=lambda i: (preferred.get(i["id"], len(preferred)), i["name"].casefold(), i["id"]))
        # Prefer new HEIC originals in Eco and recent actual capture time. Unknown
        # dates keep the stable curated/name order rather than assuming upload date.
        candidates.sort(key=lambda i:(i.get("imageMediaMetadata") or {}).get("time") or "",reverse=True)
        if camp=="villa-altagracia":
            candidates.sort(key=lambda i:is_heif_name(i["name"]),reverse=True)
        # Prefer visually inspected sources with known distinct scene groups;
        # unknown sources keep a truthful generic heading if selected later.
        candidates.sort(key=lambda i:scene_for(camp,i["id"]) is not None,reverse=True)
        assets = []
        signatures = {}
        groups = set()
        labels = {}
        for item in candidates:
            if len(assets) == 4:
                break
            scene=scene_for(camp,item["id"])
            group=scene["group"] if scene else None
            if group and group in groups:
                print(f"Se omite otra vista del mismo escenario revisado: {item['id']}")
                continue
            try:
                response = client.get(f"https://www.googleapis.com/drive/v3/files/{item['id']}?alt=media",
                                      params={"supportsAllDrives": "true"}, timeout=180)
                response.raise_for_status()
                with Image.open(BytesIO(response.content)) as photo:
                    if camp in {"santiago", "ocoa"} and not (photo.getexif().get(271) and photo.getexif().get(272)):
                        raise ValueError("No camera metadata")
                    if is_heif_name(item["name"]) and photo.format not in {"HEIF", "HEIC"}:
                        raise ValueError("No parece original HEIF")
                    crop=exact_crop(photo)
                    signature=photo_hashes(response.content,crop)
                    if similar(signature,[*prior,*signatures.values()]):
                        print(f"Se omite foto idéntica o muy parecida: {item['id']}")
                        continue
                    signatures[item["id"]]=signature
                    if group:
                        groups.add(group)
                        labels[item["id"]]=group
                    assets.append((item["id"],crop))
            except (UnidentifiedImageError, OSError, ValueError):
                print(f"Se omite foto incompatible o pequeña: {item['id']}")
        if len(assets) < 4:
            print(f"{camp}: no hay 4 originales nuevos de calidad")
            continue
        if claim_candidate is not None and not claim_candidate(camp):
            print(f"{camp}: otro flujo reservó este campamento; se busca otro original válido")
            continue
        # When review coverage is partial, place inspected scene labels in the
        # two storytelling positions; the generic cover/CTA can use unlabelled originals.
        inspected=[x for x in assets if x[0] in labels]
        unknown=[x for x in assets if x[0] not in labels]
        if len(inspected)==2 and len(unknown)==2:
            assets=[unknown[0],*inspected,unknown[1]]
        elif len(inspected)==1 and len(unknown)==3:
            assets=[unknown[0],inspected[0],unknown[1],unknown[2]]
        plan = editorial(camp, data["name"], data["location"])
        OUTPUT.mkdir(parents=True, exist_ok=True)
        outputs = []
        for index, (original_id, photo) in enumerate(assets, 1):
            path = OUTPUT / f"{stamp}-{camp}-{index:02}.jpg"
            render_slide(photo, plan, index, scene_for(camp,original_id)).save(path, "JPEG", quality=95, subsampling=0, optimize=True)
            outputs.append(path.relative_to(ROOT).as_posix())
        return {"date": stamp, "campId": camp, "files": [i for i, _ in assets], "outputs": outputs,
                "caption": plan["caption"], "contentAngle": "experience", "strategyVersion": STRATEGY,
                "sourcePhotoHashes": signatures,"reviewedSceneGroups":labels}
    raise RuntimeError("Ningún destino tiene ficha pública verificable y 4 originales nuevos de calidad")

def merge_manual_photo_history(history, receipts):
    # Include all newly fetched confirmed automatic and manual photo receipts,
    # without truncating the historical set or rewriting older rows.
    combined=list(history)
    seen={r.get("instagramMediaId") for r in combined if r.get("instagramMediaId")}
    for row in receipts:
        if row.get("format")=="carousel" and row.get("files") and row.get("instagramMediaId") not in seen:
            combined.append(row)
            if row.get("instagramMediaId"):
                seen.add(row["instagramMediaId"])
    return sorted(combined,key=lambda row:receipt_day(row) or date.min)

def eligible_order(receipts, history, day, requested="", *, reservation=None,
                   planned_reel=None, allow_without_reel=False):
    state=validate_reservation(reservation if reservation is not None else empty_reservation(day),day)
    ready=ready_for_carousel(receipts,day)
    if already_published(receipts,"carousel",day) or (not ready and not allow_without_reel):
        return []
    order=order_new_destinations(camp_order(PRIORITY,history,day),receipts,day)
    claims=state["claims"]
    own, other=claims.get("carousel"),claims.get("reel")
    if other:
        order=[c for c in order if c!=other]
    elif not ready and not own and planned_reel:
        # Prefer preserving an existing reviewed cinematic plan, even before
        # a Reel claim/receipt exists. An immutable claim still gates actual POST.
        order=[c for c in order if c!=canonical_camp(planned_reel)]
    if own:
        order=[c for c in order if c==own]
    return [requested] if requested and requested in order else ([] if requested else order)

def verify_candidate(result, receipts, day, *, reservation=None,
                     allow_without_reel=False, require_reservation=False):
    # A remote receipt gate immediately before the actual Worker call also rejects
    # previously rendered legacy assets, stale local dates and late duplicate receipts.
    camp = result.get("campId")
    if result.get("date") != day.isoformat() or result.get("strategyVersion") != STRATEGY:
        raise RuntimeError("Carrusel antiguo o de fecha distinta")
    if camp not in PRIORITY or camp not in order_new_destinations(camp_order(PRIORITY, [], day), receipts, day):
        raise RuntimeError("Campamento no habilitado o repetido hoy/ayer")
    if already_published(receipts,"carousel",day):
        raise RuntimeError("Ya existe carrusel confirmado")
    if not ready_for_carousel(receipts,day) and not allow_without_reel:
        raise RuntimeError("Falta el Reel diario confirmado")
    if require_reservation or allow_without_reel:
        verify_claim(reservation if reservation is not None else empty_reservation(day),receipts,day,"carousel",camp)
    paths = [f"public/carousels/{day.isoformat()}-{camp}-{n:02}.jpg" for n in range(1,5)]
    if result.get("outputs") != paths or len(set(result.get("files") or [])) != 4:
        raise RuntimeError("El carrusel editorial necesita cuatro archivos originales y cuatro láminas")
    selected_groups=[scene_for(camp,id_)["group"] for id_ in result["files"] if scene_for(camp,id_)]
    if len(selected_groups)!=len(set(selected_groups)):
        raise RuntimeError("Carrusel repite un escenario visual revisado")
    verify_unique_sources(result,receipts,require_hashes=require_reservation)
    return True

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--camp", default="")
    parser.add_argument("--publication-day", required=True)
    parser.add_argument("--reserve", action="store_true")
    parser.add_argument("--allow-without-reel", action="store_true", help="Solo ventana autorizada y con reserva atómica")
    args = parser.parse_args()
    if args.camp and args.camp not in PRIORITY:
        raise ValueError(f"Campamento no permitido: {args.camp}")
    history = read_json(HISTORY, [])
    catalog = read_json(ROOT / "worker/catalog.generated.json", {})
    day = local_day()
    if args.publication_day != day.isoformat():
        raise ValueError("La ventana del carrusel ya no corresponde a hoy")
    if args.allow_without_reel and not args.reserve:
        raise ValueError("El intento sin Reel necesita una reserva atómica")
    if args.reserve:
        snapshot=remote_snapshot(ROOT,day)
        receipts,reservation,planned=snapshot.receipts,snapshot.reservation,snapshot.planned_reel
    else:
        receipts=read_receipts(ROOT)
        reservation=load_local_reservation(ROOT,day)
        planned=None
    history=merge_manual_photo_history(history,receipts)
    order=eligible_order(receipts,history,day,args.camp,reservation=reservation,
                         planned_reel=planned,allow_without_reel=args.allow_without_reel)
    if not order:
        raise RuntimeError("Falta el Reel diario confirmado, el carrusel ya salió o no hay destinos sin publicación hoy ni ayer")
    def claim_candidate(camp):
        try:
            acquire_claim(ROOT,day,"carousel",camp)
            return True
        except AlreadyPublished:
            raise
        except ClaimConflict:
            return False
    result=generate(session(),order,history,catalog,day.isoformat(),
                    claim_candidate=claim_candidate if args.reserve else None)
    if args.reserve:
        snapshot=remote_snapshot(ROOT,day)
        receipts,reservation=snapshot.receipts,snapshot.reservation
    verify_candidate(result,receipts,day,reservation=reservation,
                     allow_without_reel=args.allow_without_reel,require_reservation=args.reserve)
    write_json(WORK / "carousel-result.json", result)

if __name__ == "__main__":
    main()


