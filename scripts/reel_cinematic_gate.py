"""Strict production rule: only a verified fresh Google Flow cinematic Reel.

Missing package skips this attempt without legacy generation; existing cron
rechecks on later attempts. No claim is taken until real media is verified.
"""
from datetime import date
from pathlib import Path
from content_receipts import read_receipts, already_published
from publication_support import reel_publication_day,reel_preparation_is_open
from reel_cinematic import STYLE
from reel_cinematic_job import load_pointer,pointer_for,AI_DISCLOSURE_VERSION
from reel_opening_guard import SHA_RE

def slot_decision(root,now,event,requested="",receipt_reader=read_receipts):
    day=reel_publication_day(now)
    if not reel_preparation_is_open(now):
        return {"day":day,"produce":False,"reason":"outside-santo-domingo-window"}
    if already_published(receipt_reader(root),"reel",date.fromisoformat(day)):
        return {"day":day,"produce":False,"reason":"reel-already-confirmed"}
    path=pointer_for(root,day)
    if not path.is_file():
        return {"day":day,"produce":False,"reason":"awaiting-fresh-cinematic-package"}
    try:
        p=load_pointer(path,day,requested)
    except (ValueError,TypeError,KeyError,AttributeError,OSError):
        return {"day":day,"produce":False,"reason":"invalid-ready-pointer"}
    o=p.get("opening") or {}
    if not isinstance(o,dict):
        return {"day":day,"produce":False,"reason":"invalid-ready-pointer"}
    if (o.get("sourceKind")!="google-flow" or o.get("publicationDate")!=day or o.get("campId")!=p.get("camp_id")
        or not o.get("sourceAssetId") or not SHA_RE.fullmatch(str(o.get("sourceOriginalSha256","")))
        or not SHA_RE.fullmatch(str(o.get("sourceSha256","")))):
        return {"day":day,"produce":False,"reason":"fresh-flow-opening-required"}
    return {"day":day,"produce":True,"reason":"fresh-cinematic-package-candidate"}

def validate_requested_format(data,check_only=False):
    if check_only:return
    if (data.get("mode")!="flow-cinematic" or data.get("containsGeneratedOpening") is not True
        or not data.get("scenes") or data["scenes"][0].get("source_kind")!="google-flow"):
        raise ValueError("Production requires a freshly verified Google Flow opening; never use legacy or real-only fallback")

def verify_cinematic_result(result):
    if (result.get("strategyVersion")!=STYLE or result.get("flowUsed") is not True
        or result.get("requiresAIDisclosure") is not True
        or result.get("nativeDisclosureVersion")!=AI_DISCLOSURE_VERSION):
        raise ValueError("Result is not the requested fresh Flow cinematic format")
    o=result.get("openingRecord") or {}
    if (o.get("sourceKind")!="google-flow" or o.get("publicationDate")!=result.get("publicationDate")
        or o.get("campId")!=result.get("campId") or not o.get("sourceAssetId")
        or not SHA_RE.fullmatch(str(o.get("sourceOriginalSha256","")))
        or not SHA_RE.fullmatch(str(o.get("sourceSha256",""))) or not o.get("visualHashes") or not o.get("hookFingerprints")):
        raise ValueError("Missing verified fresh opening evidence")
    body=result.get("sceneSourceRanges") or []
    if len({x.get("sourceId") for x in body if x.get("sourceId")})<3 or any(not SHA_RE.fullmatch(str(x.get("sourceSha256",""))) for x in body):
        raise ValueError("Missing verified original body shot provenance")
    if not SHA_RE.fullmatch(str(result.get("sha256",""))):
        raise ValueError("Missing exact output hash")
    return result
