"""Prepare a date-specific cinematic reel for the EXISTING daily publisher.

This CLI does not generate voice, music, or Flow footage and does not publish.
A READY pointer is committed only when a private, reviewed media package with
pre-existing narration and inspected Drive originals has been prepared.
Missing pointers skip the scheduled attempt. A corrupt pointer or media
package stops this attempt rather than switching to clear cards.
Flow-containing packages preflight the Worker's native AI disclosure version
and propagate the explicit boolean through the existing publisher.
"""
import argparse, hashlib, json, os, re, subprocess
from datetime import date, datetime, timezone
from pathlib import Path

from content_strategy import DAILY_HOLD
from publication_support import reel_publication_day, verify_reel_publication
from reel_cinematic import make_plan, ass_text, command, probe, filehash, STYLE
from reel_opening_guard import (record_opening, pointer_matches, check_unique, check_body_unique, source_rows, pending_rows)

ROOT=Path(__file__).resolve().parents[1]
# Ground truth: actual Dec18 Eco Aldea footage inspected on the original timeline.
# Add other destinations only after verifying original file ID, role and visible range.
VERIFIED_SHOTS={"villa-altagracia":{
    "1GPtUEzliL9uHjLNJKj_zezLiG84WJ9hR": {"swing-to-camp-pan":(0,2.5)},
    "1Od_B2C7x-n-gAi8uT7jglcBzuC7O_kOX": {"camping":(0,10.4)},
    "1Zz7EltKfGrmz94HmebUmtFf-jeFcEbVS": {"cabin":(1.6,8.6)},
    "1YM3JzUlp1S9uJf87XVqJWe-3il-eSNmb": {"cabin-and-tents":(4.15,7.62)},
},
"monsenor":{
    # Original 4K frames inspected Dec 24; do not extend into the sky.
    "1UHtaE5UJDfQUnpP3tWcHb80MmQ5q20Dx": {
        "tent-close":(0.1,2.0), "campsite-reservoir":(2.8,5.4)},
    "1NcN1-ju9rLkHr-rcBfbHhodjPVgidy3D": {"tent-and-reservoir":(0.1,2.1)},
    "1NXOA-Fr_9Ec0K6cJAXlGiJr3o4Jo_eC3": {"chairs-by-reservoir":(0.1,2.3)},
    # Kayaks are on land. Never represent this as footage of paddling.
    "1UAbf_HuKgJy_CpbOCQhGkjs2RvTydAMp": {"kayaks-on-shore":(0.1,5.6)},
    # New portrait originals inspected Dec24, absent from all 46 prior
    # Monseñor source IDs and SHA256 metadata; no rotation override required.
    "1SoDTjsfkkdV2-hUH1BaazVgL0SY4LvV4": {"camping-view-reservoir":(0.1,7.9)},
    "1QkuoEoH2VXgqxn46R_O4Dgm-6Ht2qMnv": {"tent-close":(0.1,2.75)},
    "1T9nGupNyxshO_8a8S6xHCCwHS-NQxOR1": {"tent-and-reservoir":(3.2,6.0)},
    "1T5UK0kQdpzWgf3U69IyBG-XbHBmQvq2z": {"kitchen-view":(0.1,5.1)},
    "1QSe5EYG2tdlDH2bMYpuSdQd0QBBMj4X4": {"covered-swing-tents":(0.1,3.05)},
    "1SIyTIaN5Mc4H7UXFt66VQhcawSfBhFld": {"campsite-reservoir":(6.5,8.5)},
}}
# Hashes bind the new map to the exact inspected original bytes, even if a
# same-ID file were subsequently replaced in Drive.
VERIFIED_SHOT_HASHES={
    "1UHtaE5UJDfQUnpP3tWcHb80MmQ5q20Dx":"861ce4e263033e3638e6db026298b9253aeb755fe402bc9d52dbfa9882545692",
    "1NcN1-ju9rLkHr-rcBfbHhodjPVgidy3D":"117a5feea407cc76237d7fe6aa9e087875e4bbe5d4286538c68cb6fca2197221",
    "1NXOA-Fr_9Ec0K6cJAXlGiJr3o4Jo_eC3":"baa8cfcae2bdbc1537a069586ab64fb713ae0b325199faff3b2fd67e3075fc64",
    "1UAbf_HuKgJy_CpbOCQhGkjs2RvTydAMp":"b2c188544673bb7f8c7c2d1f543dcc9599dae63bedcff5feaaf16bf8ca99afcf",
    "1QkuoEoH2VXgqxn46R_O4Dgm-6Ht2qMnv":"d18e839d9e6c8022bb1f118ec6ae1462911aed54ec93dd4a04a4e2f39d0aaf30",
    "1QSe5EYG2tdlDH2bMYpuSdQd0QBBMj4X4":"a4dca100b167f3b11e7f1ca1797f131cd5619ab57af4b5c571e06b57ab938f17",
    "1T9nGupNyxshO_8a8S6xHCCwHS-NQxOR1":"eeb4fd7028be3b70047ee84ee827a7b212274dd6be8049d3c140b4e103213c8c",
    "1T5UK0kQdpzWgf3U69IyBG-XbHBmQvq2z":"03a002327258f686679054c6c08c7d32c8e79cdb27eb53f07ba5313a6d9e1f7c",
    "1SoDTjsfkkdV2-hUH1BaazVgL0SY4LvV4":"f8545906e9c809453c5c46c03958016d4562230a9f5eb279ddc6f7d647c3cd22",
    "1SIyTIaN5Mc4H7UXFt66VQhcawSfBhFld":"2213a74d8e0f4c0005d112cd579eab2fd93f323ea997e8d7eacf51868156b796",
}
HASH_RE=re.compile(r"[0-9a-f]{64}")
ID_RE=re.compile(r"[A-Za-z0-9_-]{20,100}")
AI_DISCLOSURE_VERSION="2026-12-24-v1"

def sha_bytes(data): return hashlib.sha256(data).hexdigest()
def check_id(value):
    if not isinstance(value,str) or not ID_RE.fullmatch(value): raise ValueError("Invalid Drive asset ID")
    return value
def check_hash(value):
    if not isinstance(value,str) or not HASH_RE.fullmatch(value): raise ValueError("Missing exact asset SHA256")
    return value

def pointer_for(root, day):
    date.fromisoformat(day)
    return Path(root)/"automation"/"cinematic-ready"/f"{day}.json"

def load_pointer(path, day, requested=""):
    p=json.loads(Path(path).read_text(encoding="utf-8"))
    if p.get("status")!="ready" or p.get("publication_date")!=day:
        raise ValueError("READY pointer must be for this exact Santo Domingo day")
    camp=p.get("camp_id")
    if camp in DAILY_HOLD or camp not in VERIFIED_SHOTS or (requested and camp!=requested):
        raise ValueError("Camp not eligible or conflicts with requested camp")
    check_id(p.get("manifest_drive_id")); check_hash(p.get("manifest_sha256"))
    return p

def read_receipts(root):
    root=Path(root); rows=[]
    for name in ("reel-history.json","carousel-history.json","manual-publications.json"):
        f=root/"automation"/name
        if not f.exists(): continue
        for x in json.loads(f.read_text(encoding="utf-8")):
            if not x.get("instagramMediaId"): continue
            day=x.get("publicationDate") or x.get("date")
            if day and "T" in day:
                try: day=reel_publication_day(datetime.fromisoformat(day.replace("Z","+00:00")))
                except ValueError: continue
            fmt=x.get("format") or ("carousel" if name=="carousel-history.json" else "reel")
            rows.append((day,fmt,str(x.get("campId","")).replace("ñ","n")))
    return rows

def check_receipts(rows,day,camp):
    if any(d==day and fmt=="reel" for d,fmt,c in rows):
        raise ValueError("Reel already published on this Santo Domingo date")
    if any(d==day and c==camp for d,fmt,c in rows):
        raise ValueError("Destination already published today in another format")

def check_package(data,pointer,day):
    if data.get("publication_date")!=day or data.get("camp_id")!=pointer["camp_id"]:
        raise ValueError("Manifest date/camp mismatch")
    mode=data.get("mode")
    generated=data.get("containsGeneratedOpening",False)
    if not isinstance(generated,bool) or mode not in ("real-footage-cinematic","flow-cinematic") or generated!=(mode=="flow-cinematic"):
        raise ValueError("Manifest must explicitly distinguish real footage from Flow opening")
    if not data.get("editorial_review_id") or not data.get("voice_provenance"):
        raise ValueError("Prepared source and voice review required")
    text=data.get("caption","")
    if not isinstance(text,str) or len(text)>2200 or "INFO" not in text or "elevenlabs" in text.lower():
        raise ValueError("Missing validated customer caption")
    scenes=data.get("scenes",[])
    if not scenes or (scenes[0].get("source_kind")=="google-flow")!=generated:
        raise ValueError("Flow declaration must match the actual opening")
    for idx,s in enumerate(scenes):
        if s.get("camp_id")!=pointer["camp_id"] or not s.get("reviewed_match"):
            raise ValueError("Scene must be reviewed against the correct campground")
        if s.get("source_kind")=="google-flow":
            if not generated or idx!=0 or not s.get("illustrative") or s.get("location_claim") or not s.get("flow_context_reviewed") or not s.get("approved_asset_id"):
                raise ValueError("Flow opening must be authorized, context-reviewed and nonmisleading")
            check_id(s.get("flow_drive_file_id"))
        elif s.get("source_kind")=="drive-original":
            roles=VERIFIED_SHOTS[pointer["camp_id"]].get(check_id(s.get("drive_file_id")),{})
            if s.get("shot_role") not in roles:
                raise ValueError("Unverified shot or visual role")
            expected_hash=VERIFIED_SHOT_HASHES.get(s["drive_file_id"])
            if expected_hash and s.get("video_sha256")!=expected_hash:
                raise ValueError("Original differs from exact inspected bytes; re-review required")
            if s["shot_role"]=="kayaks-on-shore":
                # Conservative guard for explicit motion/action claims; reviewed_match
                # still requires visual/editorial review, not automatic language inference.
                text=s.get("spoken_text","").casefold()
                if re.search(r"\b(?:rem(?:amos|ando|an|a|ar|o)|naveg(?:amos|ando|an|a|ar|o)|surc(?:amos|ando|an|a|ar|o)|paseo en kayak)\b",text):
                    raise ValueError("Kayaks on shore do not depict paddling")
        else:
            raise ValueError("Unexpected source kind")
        check_id(s.get("voice_drive_file_id"))
        check_hash(s.get("video_sha256")); check_hash(s.get("voice_sha256"))
    return data

def ensure_ai_disclosure(data, health_reader=None):
    if not data.get("containsGeneratedOpening"):
        return
    if health_reader is None:
        import requests
        def health_reader():
            url=os.environ.get("CAMPEACH_WORKER_URL","https://campeach-instagram.nomanychat.workers.dev").rstrip("/")+"/health"
            response=requests.get(url,timeout=15)
            response.raise_for_status()
            return response.json()
    health=health_reader()
    if health.get("reelAiDisclosureVersion")!=AI_DISCLOSURE_VERSION:
        raise ValueError("Native Instagram AI disclosure version unavailable; no publish")

def check_ranges(plan):
    for s in plan["clips"]:
        if s["source_kind"]=="google-flow": continue
        lo,hi=VERIFIED_SHOTS[s["camp_id"]][s["drive_file_id"]][s["shot_role"]]
        start=float(s.get("source_start",0))
        if start<lo-.001 or start+s["duration"]*float(s.get("playback_rate",1))>hi+.001:
            raise ValueError("Narration cut extends beyond inspected original shot range")

def drive_session():
    # Same existing service account, existing readonly scope; no writes/uploads.
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account
    return AuthorizedSession(service_account.Credentials.from_service_account_info(
        json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"]), scopes=["https://www.googleapis.com/auth/drive.readonly"]))

def get_bytes(session, drive_id, limit):
    check_id(drive_id)
    url=f"https://www.googleapis.com/drive/v3/files/{drive_id}"
    with session.get(url,params={"alt":"media","supportsAllDrives":"true"},stream=True,timeout=120) as r:
        r.raise_for_status()
        data=bytearray()
        for chunk in r.iter_content(1024*1024):
            data.extend(chunk)
            if len(data)>limit: raise ValueError("Prepared asset exceeds bounded read size")
    return bytes(data)

def stage_assets(data,directory,fetch):
    directory.mkdir(parents=True,exist_ok=True)
    copied={}
    for index,s in enumerate(data["scenes"]):
        for media,idkey,hashkey,limit,ext in (
            ("video","flow_drive_file_id" if s["source_kind"]=="google-flow" else "drive_file_id","video_sha256",500_000_000,".mp4"),
            ("voice","voice_drive_file_id","voice_sha256",25_000_000,".wav"),
        ):
            ident=s[idkey]; digest=s[hashkey]; key=(ident,digest,media)
            if key not in copied:
                raw=fetch(ident,limit)
                if sha_bytes(raw)!=digest: raise ValueError("Prepared asset SHA256 mismatch")
                filename=f"{media}-{index}{ext}"
                (directory/filename).write_bytes(raw)
                copied[key]=filename
            s[media]=copied[key]
    return data

def make_result(plan,data,day,output,opening=None):
    # Match the existing upload/publication_support contract exactly.
    text=" ".join(c["spoken_text"] for c in plan["clips"])
    fingerprint=sha_bytes(text.encode("utf-8"))
    generated=plan["requires_ai_disclosure"]
    result={"date":datetime.now(timezone.utc).isoformat(),"publicationDate":day,
            "idempotencyKey":f"reel:{day}","campId":plan["camp_id"],
            "files":list(dict.fromkeys(c["drive_file_id"] for c in plan["clips"] if c["source_kind"]=="drive-original")),
            "duration":plan["duration"],"voiceoverText":text,
            "voiceoverStyle":"cinematic-matched-original","voiceProfile":data["voice_provenance"],
            "voiceoverFingerprint":fingerprint,"voiceoverFingerprints":[fingerprint],
            "strategyVersion":STYLE,"flowUsed":generated,"requiresAIDisclosure":generated,
            "nativeDisclosureVersion":AI_DISCLOSURE_VERSION if generated else None,
            "caption":data["caption"],"output":f"public/reels/{day}-{plan['camp_id']}.mp4",
            "sha256":filehash(output)}
    if opening is not None:
        result["openingRecord"]=opening
        result["sceneSourceRanges"]=[{"sourceId":c["drive_file_id"],"sourceSha256":c["video_sha256"],"role":c["shot_role"],
            "start":round(float(c.get("source_start",0)),6),
            "end":round(float(c.get("source_start",0))+c["duration"]*float(c.get("playback_rate",1)),6)}
            for c in plan["clips"] if c["source_kind"]=="drive-original"]
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publication-day",required=True)
    parser.add_argument("--camp",default="")
    parser.add_argument("--check-only",action="store_true")
    args=parser.parse_args()
    day=args.publication_day
    if day!=reel_publication_day(datetime.now(timezone.utc)):
        raise RuntimeError("Prepared package not for today in Santo Domingo")
    path=pointer_for(ROOT,day)
    pointer=load_pointer(path,day,args.camp)
    check_receipts(read_receipts(ROOT),day,pointer["camp_id"])
    session=drive_session()
    fetch=lambda id_,limit:get_bytes(session,id_,limit)
    body=fetch(pointer["manifest_drive_id"],250_000)
    if sha_bytes(body)!=pointer["manifest_sha256"]: raise ValueError("Prepared manifest SHA256 mismatch")
    data=check_package(json.loads(body),pointer,day)
    from reel_cinematic_gate import validate_requested_format
    validate_requested_format(data,check_only=args.check_only)
    ensure_ai_disclosure(data)
    work=ROOT/"automation"/"work"
    assets=work/"cinematic-assets"
    stage_assets(data,assets,fetch)
    plan=make_plan(data,assets,require_flow=data.get("containsGeneratedOpening",False))
    check_ranges(plan)
    if plan["requires_ai_disclosure"]!=data.get("containsGeneratedOpening",False): raise ValueError("Generated content disclosure mismatch")
    opening=record_opening(plan["clips"][0],plan["camp_id"],day)
    pointer_matches(opening,pointer.get("opening"))
    history_openings=source_rows(ROOT)
    check_unique(opening,history_openings,pending_rows(ROOT,path))
    check_body_unique(plan,history_openings)
    # No fresh verified opening means no render or publication of this package.
    if args.check_only:
        print(json.dumps({"camp":plan["camp_id"],"duration":plan["duration"],"mode":data["mode"],"opening":opening},ensure_ascii=False))
        return
    rel=f"public/reels/{day}-{plan['camp_id']}.mp4"
    output=ROOT/rel; output.parent.mkdir(parents=True,exist_ok=True)
    subtitles=work/"cinematic.ass"; subtitles.write_text(ass_text(plan),encoding="utf-8")
    candidate=work/"cinematic-render.mp4"
    subprocess.run(command(plan,subtitles,candidate),check=True)
    info=probe(candidate); v=next(s for s in info["streams"] if s["codec_type"]=="video")
    if (v["width"],v["height"],v["codec_name"])!=(1080,1920,"h264") or not any(s["codec_type"]=="audio" and s["codec_name"]=="aac" for s in info["streams"]):
        raise ValueError("Invalid Instagram media encoding")
    if abs(float(info["format"]["duration"])-plan["duration"])>.12 or candidate.stat().st_size>=95_000_000:
        raise ValueError("Invalid duration or size")
    # Do not remove a confirmed output; receipt check prevents this. The existing
    # scheduler owns this date/camp output and its idempotency key.
    candidate.replace(output)
    result=make_result(plan,data,day,output,opening)
    verify_reel_publication(result,datetime.now(timezone.utc),os.environ.get("GITHUB_EVENT_NAME","workflow_dispatch"),day)
    (work/"result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (work/"cinematic-audit.json").write_text(json.dumps({"strategy":STYLE,"render_sha256":result["sha256"],
        "opening":opening,"shots":[{"source":c.get("drive_file_id") or c.get("approved_asset_id"),"role":c.get("shot_role") or "flow-opening","start":c.get("source_start",0),
                  "duration":c["duration"],"voice_duration":c["voice_duration"],"spoken_text":c["spoken_text"]} for c in plan["clips"]]},
        ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("Prepared verified cinematic reel; publication handled separately by existing workflow.")
if __name__=="__main__": main()
