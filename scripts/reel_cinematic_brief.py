"""Deterministic daily cinematic brief; no generation, uploads or publication."""
import argparse, hashlib, json, math, textwrap
from datetime import date, timedelta
from pathlib import Path

from content_receipts import read_receipts, already_published, order_new_destinations, canonical_camp
from content_strategy import DAILY_HOLD
from reel_cinematic_job import VERIFIED_SHOTS, VERIFIED_SHOT_HASHES
from reel_opening_guard import source_rows, normalize_hook, hook_fingerprint, fingerprints, body_reuse
ROOT=Path(__file__).resolve().parents[1]

# Exact, inspected shot-role facts; no unverifiable availability or price claims.
# Each hook and title is independently varied, and never reused as an opening.
HOOKS={
 "monsenor":[
    ("¿Te sentarías aquí todo el fin de semana?","¿UN FINDE AQUÍ?"),
    ("¿Y si hacemos una pausa aquí?","UNA PAUSA JUNTO AL AGUA"),
    ("¿Qué tal una pausa junto al agua?","PAUSA JUNTO AL AGUA"),
    ("¿Un fin de semana frente a la presa?","ESCAPA A BONAO"),
    ("¿Con quién compartirías esta vista?","ESCAPADA FRENTE AL AGUA"),
    ("¿Acamparías cerca de una presa?","ACAMPA EN BONAO"),
 ],
 "villa-altagracia":[
    ("¿Un día lejos del ruido?","LEJOS DEL RUIDO"),
    ("¿Qué tal perderte entre árboles?","ENTRE ÁRBOLES"),
    ("¿Con quién harías una escapada?","UN PLAN PARA DOS"),
    ("¿Listo para despertar en la naturaleza?","DESPIERTA EN VERDE"),
 ],
}
# Sources reference the inspected map by role, not random file assignment.
# Distinct body phrasing rotates alongside the opening and visible subject.
SCENES={
 "monsenor":[
    ("camping-view-reservoir",.1,1,["Mira esta vista frente a la presa.","Qué paisaje junto al agua."],"FRENTE A LA PRESA"),
    ("tent-close",.1,.5,["En Monseñor, Bonao, puedes acampar.","Un lugar para montar tu carpa."],"MONSEÑOR · BONAO"),
    ("tent-and-reservoir",.1,.5,["Entre árboles y junto al agua.","El agua y los árboles te acompañan."],"EL PAISAJE"),
    ("kitchen-view",.1,1,["Mira este espacio de cocina.","Así se ve el área de cocina."],"ESPACIO DE COCINA"),
    ("campsite-reservoir",2.8,.5,["Comenta INFO y recibe la ficha.","Escribe INFO y te mandamos la ficha."],"COMENTA INFO"),
 ],
 "villa-altagracia":[
    ("camping",.05,1,["Eco Aldea, en Villa Altagracia.","Mira este espacio entre los árboles."],"ECO ALDEA"),
    ("swing-to-camp-pan",0,.5,["Mira ese columpio entre árboles.","Un columpio en medio del verde."],"ENTRE ÁRBOLES"),
    ("cabin",3.65,1,["También puedes consultar las cabañas.","Pregunta por las cabañas del lugar."],"CABAÑAS"),
    ("cabin-and-tents",4.15,1,["Comenta INFO y recibe la ficha.","Escribe INFO y te mandamos la ficha."],"COMENTA INFO"),
 ],
}
FLOW_REQUEST={
 "monsenor": "New 4-second 9:16 cinematic macro of hands unfolding the fabric of a portable camping chair on grass. Natural daylight and subtle motion. Keep camera tight on the equipment, no fabricated reservoir view, no implied facility, no tent zipper, rope or paddle. Use a frame of the real chairs by the Monseñor reservoir only for color/context, then cut to the real shot. No audio, no speech, no music.",
 "villa-altagracia": "New 4-second 9:16 cinematic macro of a camping lantern being placed on grass beside a backpack. Natural green daylight and gentle motion. Generic portable equipment, no fabricated view or implied facility. No tent rope or zipper, no reused asset. No audio, no speech, no music.",
}
CAPTIONS={
 "monsenor":"¿Con quién te irías de camping frente a la Presa de Rincón? 🌿 Monseñor, Bonao, es una opción para disfrutar entre árboles y junto al agua. Comenta INFO y consulta la ficha, condiciones, tarifa final y disponibilidad antes de viajar. #CampeachRD #CampingRD #Bonao",
 "villa-altagracia":"Un plan entre árboles en Eco Aldea, Villa Altagracia. Puedes consultar las opciones de camping y cabañas. Comenta INFO para recibir la ficha; confirma condiciones, tarifa final y disponibilidad antes de viajar. #CampeachRD #CampingRD #VillaAltagracia",
}

def choose_destination(day,receipts,reserved=None,requested=None):
    if already_published(receipts,"reel",day): return None,"reel-already-confirmed"
    options=[c for c in VERIFIED_SHOTS if c in SCENES and c not in DAILY_HOLD]
    order=order_new_destinations(options,receipts,day)
    if reserved:
        if reserved.get("publicationDate")!=day.isoformat() or reserved.get("schemaVersion")!=1: return None,"reservation-date-conflict"
        # Exact schema from shared immutable per-format CAS reservation.
        assignments=reserved.get("claims") or {}
        candidate=assignments.get("reel")
        carousel=assignments.get("carousel")
        if candidate and carousel and canonical_camp(candidate)==canonical_camp(carousel):
            return None,"reservation-collision"
        if candidate and (candidate not in order or requested and canonical_camp(requested)!=candidate):
            return None,"reservation-not-eligible"
        if candidate:return candidate,None
        if carousel:order=[c for c in order if c!=canonical_camp(carousel)]
    if requested:
        c=canonical_camp(requested)
        return (c,None) if c in order else (None,"requested-destination-not-eligible")
    return (order[0],None) if order else (None,"no-verified-fresh-destination")

def available_hook(camp,history,pending=()):
    used=set(); prefixes=[]
    for row in history:
        old=row.get("openingRecord") or {}
        used|=fingerprints(old)
        p=normalize_hook(row.get("voiceoverText",""))
        if p:prefixes.append(p)
    for ready in pending: used|=fingerprints(ready.get("opening") or {})
    for i,(spoken,title) in enumerate(HOOKS[camp]):
        hooks=(spoken,title)
        if any(hook_fingerprint(t) in used or any(p==normalize_hook(t) or p.startswith(normalize_hook(t)+" ") for p in prefixes) for t in hooks):
            continue
        return i,spoken,title
    return None

def caption_lines(text):
    lines=textwrap.wrap(text,39,break_long_words=False,break_on_hyphens=False)
    if not lines or len(lines)>3 or max(map(len,lines))>39:
        raise ValueError("Editorial caption exceeds mobile-safe limits")
    return lines

def match_roles(camp,role):
    return [(id_,lo,hi) for id_,roles in VERIFIED_SHOTS[camp].items() for name,(lo,hi) in roles.items() if name==role]


def body_plan(camp,index,day,history):
    result=[]; missing=[]
    for role,wanted,rate,choices,title in SCENES[camp]:
        candidates=[]
        for id_,lo,hi in match_roles(camp,role):
            start=max(lo,wanted)
            if start>=hi:continue
            reason=body_reuse(id_,start,hi,history,VERIFIED_SHOT_HASHES.get(id_))
            if not reason: candidates.append((id_,start,hi))
        if not candidates:
            missing.append({"role":role,"reason":"no-confirmed-fresh-verified-source-range"})
            continue
        id_,start,hi=min(candidates)
        spoken=choices[index%len(choices)]
        max_clip=math.floor((hi-start)/rate*30)/30
        budget=round(max_clip-.27,3)
        if budget<1.5: raise ValueError("Inspected source cannot hold planned speech")
        result.append({"camp_id":camp,"source_kind":"drive-original","drive_file_id":id_,
          "video_sha256":VERIFIED_SHOT_HASHES.get(id_),"shot_role":role,"visual_subject":role,
          "source_start":start,"playback_rate":rate,"max_source_end":hi,"max_voice_seconds":budget,
          "spoken_text":spoken,"caption_lines":caption_lines(spoken),"title":title})
    return result,missing

def make_brief(day,receipts,opening_history,reserved=None,requested=None,pending=()):
    camp,reason=choose_destination(day,receipts,reserved,requested)
    if not camp:return {"publication_date":day.isoformat(),"status":"blocked","reason":reason}
    chosen=available_hook(camp,opening_history,pending)
    if not chosen:return {"publication_date":day.isoformat(),"camp_id":camp,"status":"blocked","reason":"fresh-hook-bank-exhausted"}
    index,spoken,title=chosen
    opening={"camp_id":camp,"source_kind":"google-flow","visual_subject":"generic original gear macro",
             "spoken_text":spoken,"caption_lines":caption_lines(spoken),"title":title,"source_start":0,
             "playback_rate":1,"max_source_end":4,"max_voice_seconds":3.7,
             "flow_request":FLOW_REQUEST[camp],"illustrative":True,"location_claim":False}
    body,missing=body_plan(camp,index,day,opening_history)
    brief={"publication_date":day.isoformat(),"camp_id":camp,
           "status":"blocked-fresh-body-source-map" if missing else "awaiting-fresh-approved-opening-and-supplied-voice",
           "missing_body_roles":missing,
           "mode":"flow-cinematic","containsGeneratedOpening":True,
           "caption":CAPTIONS[camp],"scenes":[opening]+body,
           "review_required":["fresh Google Flow lineage and original SHA","actual voice clips and transcript/duration",
                              "actual source bytes and shot match; all historical body ranges must be verified fresh"],
           "opening_hook_fingerprint":hook_fingerprint(spoken)}
    brief["brief_sha256"]=hashlib.sha256(json.dumps(brief,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    return brief

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date",required=True);parser.add_argument("--camp")
    parser.add_argument("--reservation",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args();day=date.fromisoformat(args.date)
    reservation_path=args.reservation or ROOT/"automation"/"daily-reservations"/f"{day.isoformat()}.json"
    reservation=json.loads(reservation_path.read_text()) if reservation_path.exists() else None
    pending_dir=ROOT/"automation"/"cinematic-ready"
    pending=[r for f in pending_dir.glob("*.json") for r in [json.loads(f.read_text())] if r.get("status")=="ready"]
    brief=make_brief(day,read_receipts(ROOT),source_rows(ROOT),reservation,args.camp,pending)
    result=json.dumps(brief,ensure_ascii=False,indent=2)+"\n"
    if args.output:
        if args.output.exists(): raise ValueError("Refusing to overwrite a prepared brief")
        args.output.write_text(result,encoding="utf-8")
    else:print(result,end="")
if __name__=="__main__":main()
