"""Fail-closed originality gate for cinematic reel openings.

No generation or external fetch. Stable Flow lineage + exact original hash
blocks reused source assets even when cropped, renamed or re-uploaded.
Center-crop frame hashes are a conservative additional near-duplicate check,
not proof that all historical generated content is known.
"""
import hashlib, json, math, re, subprocess, unicodedata
from pathlib import Path

SHA_RE=re.compile(r"[0-9a-f]{64}")
def normalize_hook(text):
    text=unicodedata.normalize("NFKD",str(text).casefold())
    return " ".join(re.findall(r"[a-z0-9]+",text))
def hook_fingerprint(text):
    norm=normalize_hook(text)
    return hashlib.sha256(norm.encode()).hexdigest() if norm else ""

def visual_hashes(path,start,end,runner=subprocess.check_output):
    """Sample six visual-only frames, ignoring top/lower text areas."""
    if not math.isfinite(start+end) or start<0 or end-start<1:
        raise ValueError("Opening has no usable visual range")
    hashes=[]
    for fraction in (.10,.24,.38,.52,.68,.84):
        at=start+(end-start)*fraction
        data=runner(["ffmpeg","-v","error","-ss",f"{at:.5f}","-i",str(path),
                     "-frames:v","1","-vf",
                     "crop=iw*0.70:ih*0.45:iw*0.15:ih*0.30,scale=17:16:flags=area,format=gray",
                     "-f","rawvideo","-"])
        if len(data)!=272: raise ValueError("Cannot inspect opening frame")
        bits="".join("1" if data[y*17+x]>data[y*17+x+1] else "0" for y in range(16) for x in range(16))
        hashes.append(f"{int(bits,2):064x}")
    return hashes

def record_opening(clip,camp,day,visual_reader=visual_hashes):
    kind=clip.get("source_kind")
    if kind not in ("google-flow","drive-original"):
        raise ValueError("Unapproved opening source kind")
    sid=clip.get("approved_asset_id") if kind=="google-flow" else clip.get("drive_file_id")
    sha=clip.get("video_sha256")
    if not isinstance(sid,str) or not sid.strip() or not isinstance(sha,str) or not SHA_RE.fullmatch(sha):
        raise ValueError("Opening requires stable original asset ID and full source SHA256")
    original=clip.get("flow_original_sha256") if kind=="google-flow" else sha
    if not isinstance(original,str) or not SHA_RE.fullmatch(original):
        raise ValueError("Opening requires original pre-edit Flow source SHA256")
    text=clip.get("spoken_text",""); title=clip.get("title","")
    hooks=list(dict.fromkeys(t for t in (text,title) if normalize_hook(t)))
    if not normalize_hook(text):
        raise ValueError("Opening needs exact reviewed spoken hook")
    start=float(clip.get("source_start",0))
    seconds=float(clip["duration"])
    if not 1<=seconds<=5.0: raise ValueError("Opening hook must fit the first five seconds")
    end=start+seconds*float(clip.get("playback_rate",1))
    hashes=visual_reader(clip["video_path"],start,end)
    if len(hashes)<2 or not all(isinstance(h,str) and SHA_RE.fullmatch(h) for h in hashes):
        raise ValueError("Opening requires measured frame fingerprints")
    return {"publicationDate":day,"campId":camp,"sourceKind":kind,"sourceAssetId":sid,
            "sourceSha256":sha,"sourceOriginalSha256":original,"sourceStart":round(start,6),"sourceEnd":round(end,6),
            "hookTexts":hooks,"hookFingerprints":[hook_fingerprint(t) for t in hooks],
            "visualHashes":hashes}

def pointer_matches(record, declared):
    if not isinstance(declared,dict): raise ValueError("READY pointer lacks opening originality record")
    fields=("publicationDate","campId","sourceKind","sourceAssetId","sourceSha256",
            "sourceOriginalSha256","sourceStart","sourceEnd","hookFingerprints")
    if any(record[k]!=declared.get(k) for k in fields):
        raise ValueError("READY opening declaration differs from inspected asset/hook/range")
    visual=declared.get("visualHashes")
    if not isinstance(visual,list) or len(visual)<2 or not all(isinstance(h,str) and SHA_RE.fullmatch(h) for h in visual):
        raise ValueError("READY pointer lacks actual opening frame fingerprints")
    if visual!=record["visualHashes"]:
        raise ValueError("READY frame fingerprints differ from measured opening")

def close_hash(a,b):
    if not isinstance(a,str) or not isinstance(b,str) or not SHA_RE.fullmatch(a) or not SHA_RE.fullmatch(b):
        return False
    return (int(a,16)^int(b,16)).bit_count()<=24

def visually_repeated(a,b):
    # Two distinct sample positions on both assets, matching near-identical
    # center crops. This guards re-encoded/re-titled repeats; conservative.
    old=b.get("visualHashes",[]); new=a.get("visualHashes",[])
    pairs=[(i,j) for i,x in enumerate(new) for j,y in enumerate(old) if close_hash(x,y)]
    return any(i!=k and j!=l for i,j in pairs for k,l in pairs)

def overlapping(a,b):
    keys=("sourceStart","sourceEnd")
    if any(k not in a or k not in b for k in keys): return True
    return min(a["sourceEnd"],b["sourceEnd"])>max(a["sourceStart"],b["sourceStart"])-.10

def same_opening(a,b):
    aid=a.get("sourceAssetId"); bid=b.get("sourceAssetId")
    ah={h for h in (a.get("sourceSha256"),a.get("sourceOriginalSha256")) if h}
    bh={h for h in (b.get("sourceSha256"),b.get("sourceOriginalSha256")) if h}
    same_source=(aid and bid and aid==bid) or bool(ah & bh)
    if same_source and (a.get("sourceKind")=="google-flow" or b.get("sourceKind")=="google-flow" or overlapping(a,b)):
        return True
    return visually_repeated(a,b)

def fingerprints(record):
    return set(record.get("hookFingerprints",[]))|{hook_fingerprint(t) for t in record.get("hookTexts",[]) if normalize_hook(t)}

def check_unique(candidate,history,pending=()):
    requested=fingerprints(candidate)
    for row in history:
        old=row.get("openingRecord")
        if old:
            if same_opening(candidate,old): raise ValueError("Opening reuses previously published footage or Flow lineage")
            if requested & fingerprints(old): raise ValueError("Opening repeats a previously used hook")
        else:
            spoken=normalize_hook(row.get("voiceoverText",""))
            for t in candidate.get("hookTexts",[]):
                h=normalize_hook(t)
                if h and (spoken==h or spoken.startswith(h+" ")):
                    raise ValueError("Opening repeats a previously published narration hook")
            # Old histories recorded file IDs but not actual opening ranges.
            # They cannot establish a fresh real-footage opener.
            if candidate["sourceKind"]=="drive-original" and candidate["sourceAssetId"] in row.get("files",[]):
                raise ValueError("Historical source usage has no inspected opening range")
    for ready in pending:
        other=ready.get("opening")
        if not other:
            raise ValueError("Another READY package lacks opening originality metadata")
        if same_opening(candidate,other) or requested & fingerprints(other):
            raise ValueError("Opening duplicates another READY package")

def body_reuse(source_id,start,end,history,source_sha=None):
    """Treat older whole-file receipts with no exact ranges as unknown/reused."""
    for row in history:
        ranges=[r for r in row.get("sceneSourceRanges",[]) if r.get("sourceId")==source_id or (source_sha and r.get("sourceSha256")==source_sha)]
        known_hashes=row.get("sourceHashes") or {}
        prior_alias=bool(source_sha and source_sha in known_hashes.values())
        if (source_id in row.get("files",[]) or prior_alias) and not ranges:
            return "historical-source-range-unknown"
        for r in ranges:
            if not all(isinstance(r.get(k),(float,int)) and math.isfinite(r[k]) for k in ("start","end")) or r["end"]<=r["start"]:
                return "historical-source-range-unknown"
            if min(end,r["end"])>max(start,r["start"])-.10:
                return "published-range-overlap"
    return None

def check_body_unique(plan,history):
    used_now=[]
    for clip in plan["clips"]:
        if clip.get("source_kind")!="drive-original":continue
        sid=clip["drive_file_id"]; start=float(clip.get("source_start",0))
        end=start+float(clip["duration"])*float(clip.get("playback_rate",1))
        sha=clip.get("video_sha256")
        reason=body_reuse(sid,start,end,history,sha)
        if reason: raise ValueError(f"Body shot freshness not established: {reason}")
        if any((sid==other["sourceId"] or (sha and sha==other.get("sourceSha256"))) and min(end,other["end"])>max(start,other["start"])-.10 for other in used_now):
            raise ValueError("Body shot overlaps another scene in this reel")
        used_now.append({"sourceId":sid,"sourceSha256":sha,"start":start,"end":end})

def source_rows(root):
    """Read all confirmed and explicitly seeded opening provenance; no writes."""
    base=Path(root)/"automation"; rows=[]
    for name in ("reel-history.json","manual-publications.json"):
        f=base/name
        if not f.exists(): continue
        for row in json.loads(f.read_text(encoding="utf-8")):
            if row.get("instagramMediaId") and row.get("format","reel")=="reel": rows.append(row)
    seed=base/"used-cinematic-openings.json"
    if seed.exists(): rows.extend(json.loads(seed.read_text(encoding="utf-8")))
    else: raise ValueError("Known opening exclusion ledger missing")
    # Metadata-only hashes for historical originals, collected from authorized
    # read-only Drive metadata. They permit detecting re-upload aliases.
    used=base/"known-used-real-source-hashes.json"
    if used.exists(): rows.extend(json.loads(used.read_text(encoding="utf-8")))
    return rows

def pending_rows(root,current_pointer):
    directory=Path(root)/"automation"/"cinematic-ready"
    current=Path(current_pointer).resolve()
    return [row for f in sorted(directory.glob("*.json")) if f.resolve()!=current
            for row in [json.loads(f.read_text(encoding="utf-8"))] if row.get("status")=="ready"]
