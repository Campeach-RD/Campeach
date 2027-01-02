"""Conservative original-photo identity gates. Old receipts may have IDs only."""
import hashlib
import re
from PIL import Image
from content_receipts import canonical_camp

NEAR_DISTANCE = 5
HEX = {"sha256":64,"md5":32,"dhash":16}

def valid_hash(value, key):
    return isinstance(value,str) and re.fullmatch(r"[0-9a-f]{%d}" % HEX[key],value) is not None

def photo_hashes(data, crop):
    pixels=list(crop.convert("L").resize((9,8),Image.Resampling.LANCZOS).getdata())
    code=0
    for y in range(8):
        for x in range(8):
            code=(code<<1) | (pixels[y*9+x] > pixels[y*9+x+1])
    return {"sha256":hashlib.sha256(data).hexdigest(),
            "md5":hashlib.md5(data,usedforsecurity=False).hexdigest(),
            "dhash":f"{code:016x}"}

def used_photos(history,camp):
    ids=set(); signatures=[]
    for row in history:
        if row.get("format") not in (None,"carousel") or canonical_camp(row.get("campId",""))!=canonical_camp(camp):
            continue
        ids.update(x for x in (row.get("files") or []) if isinstance(x,str))
        recorded=row.get("sourcePhotoHashes") or {}
        for v in (recorded.values() if isinstance(recorded,dict) else []):
            if isinstance(v,dict):
                signatures.append({k:v[k] for k in HEX if valid_hash(v.get(k),k)})
    return ids, signatures

def drive_hashes(item):
    return {k:item[name].lower() for k,name in (("sha256","sha256Checksum"),("md5","md5Checksum"))
            if isinstance(item.get(name),str) and valid_hash(item[name].lower(),k)}

def similar(signature,others):
    for other in others:
        for k in ("sha256","md5"):
            if valid_hash(signature.get(k),k) and signature[k]==other.get(k):
                return True
        if valid_hash(signature.get("dhash"),"dhash") and valid_hash(other.get("dhash"),"dhash"):
            if (int(signature["dhash"],16)^int(other["dhash"],16)).bit_count()<=NEAR_DISTANCE:
                return True
    return False

def verify_unique_sources(result,history,require_hashes=False):
    ids, prior=used_photos(history,result["campId"])
    current=result.get("files") or []
    if ids.intersection(current):
        raise RuntimeError("Foto original ya utilizada anteriormente")
    signatures=result.get("sourcePhotoHashes")
    if signatures is None and not require_hashes:
        return
    if not isinstance(signatures,dict) or set(signatures)!=set(current):
        raise RuntimeError("Faltan huellas de las fotos originales")
    selected=[]
    for id_ in current:
        signature=signatures[id_]
        if not isinstance(signature,dict) or not all(valid_hash(signature.get(k),k) for k in HEX):
            raise RuntimeError("Huella de foto original inválida")
        if similar(signature,[*prior,*selected]):
            raise RuntimeError("Foto idéntica o demasiado parecida a una ya utilizada")
        selected.append(signature)
