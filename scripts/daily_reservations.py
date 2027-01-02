"""Immutable daily campground claims for the two automatic publishers.

Only date, format and canonical campground are stored. No media, credentials
or customer data. Git's ordinary non-force push is the compare-and-swap:
two candidates based on the same main commit cannot both update main. A
rejected writer re-reads the remote tree before trying again. Claims survive
an ambiguous publish response; the same format may retry only the same camp.
"""
from dataclasses import dataclass
from datetime import date, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

if __package__:
    from .publication_support import CAROUSEL_PREPARATION_UTC
    from .content_receipts import (AST, already_published, canonical_camp, receipt_day,
                                   read_git_receipts)
else:
    from publication_support import CAROUSEL_PREPARATION_UTC
    from content_receipts import (AST, already_published, canonical_camp, receipt_day,
                                  read_git_receipts)

CAROUSEL_SCHEDULE_CRONS = frozenset({"00 15 * * *", "17 16,21 * * *", "30 17 * * *", "05 19,23 * * *"})
CAROUSEL_MANUAL_RECOVERY_UTC = (19, 30)

FORMATS = ("reel", "carousel")
CAMP_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
HASH_RE = re.compile(r"[0-9a-f]{64}")
DRIVE_ID_RE = re.compile(r"[A-Za-z0-9_-]{20,100}")

class ClaimConflict(RuntimeError):
    """A campground or format has an incompatible published/claimed slot."""

class AlreadyPublished(ClaimConflict):
    """The format has a confirmed receipt for this date; never publish again."""

def _day(day):
    return day if isinstance(day, date) else date.fromisoformat(day)

def _camp(camp):
    if not isinstance(camp,str) or not CAMP_RE.fullmatch(canonical_camp(camp)):
        raise ValueError("Campamento de reserva inválido")
    return canonical_camp(camp)

def final_carousel_attempt(now,event_name,cron,manual_recovery=False):
    """Configured schedule or explicitly authorized recovery; same Worker date."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Timestamp con zona requerido")
    utc=now.astimezone(timezone.utc)
    eligible=((event_name=="schedule" and cron in CAROUSEL_SCHEDULE_CRONS
               and (utc.hour,utc.minute)>=CAROUSEL_PREPARATION_UTC)
              or (event_name=="workflow_dispatch" and manual_recovery is True
                  and (utc.hour,utc.minute)>=CAROUSEL_MANUAL_RECOVERY_UTC))
    return eligible and utc.date()==now.astimezone(AST).date()

def reservation_path(day):
    return f"automation/daily-reservations/{_day(day).isoformat()}.json"

def empty_reservation(day):
    return {"schemaVersion":1,"publicationDate":_day(day).isoformat(),"claims":{}}

def validate_reservation(value,day):
    if (not isinstance(value,dict) or set(value)!={"schemaVersion","publicationDate","claims"}
            or value["schemaVersion"] != 1 or value["publicationDate"] != _day(day).isoformat()
            or not isinstance(value["claims"],dict)
            or any(f not in FORMATS or _camp(c)!=c for f,c in value["claims"].items())
            or len(set(value["claims"].values())) != len(value["claims"])):
        raise ValueError("Reserva diaria inválida o con campamentos en conflicto")
    return value

def load_local_reservation(root,day):
    path=Path(root)/reservation_path(day)
    return validate_reservation(json.loads(path.read_text(encoding="utf-8")),day) if path.exists() else empty_reservation(day)

def _git(repo,*args,data=None,env=None):
    return subprocess.run(["git",*args],cwd=repo,input=data,env=env,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout

def _read_git_json(repo,commit,path):
    # A missing file is distinct from a malformed file or a bad commit.
    _git(repo,"rev-parse","--verify",f"{commit}^{{commit}}")
    if not _git(repo,"ls-tree","--name-only",commit,"--",path).strip():
        return None
    return json.loads(_git(repo,"show",f"{commit}:{path}"))

def read_git_reservation(ref="FETCH_HEAD",day=None,cwd=None):
    if day is None:
        raise ValueError("Fecha requerida")
    raw=_read_git_json(cwd,ref,reservation_path(day))
    return empty_reservation(day) if raw is None else validate_reservation(raw,day)

def planned_reel_from_git(ref,day,cwd=None):
    """A valid READY pointer is a preference only, never a publication receipt."""
    path=f"automation/cinematic-ready/{_day(day).isoformat()}.json"
    try:
        raw=_read_git_json(cwd,ref,path)
        if (not isinstance(raw,dict) or raw.get("status")!="ready"
                or raw.get("publication_date")!=_day(day).isoformat()
                or not DRIVE_ID_RE.fullmatch(str(raw.get("manifest_drive_id","")))
                or not HASH_RE.fullmatch(str(raw.get("manifest_sha256","")))):
            return None
        return _camp(raw.get("camp_id"))
    except (TypeError,ValueError):
        return None

@dataclass(frozen=True)
class RemoteSnapshot:
    commit: str
    reservation: dict
    receipts: list
    planned_reel: str | None

def remote_snapshot(repo,day):
    # All reads are pinned to the same fetched commit, not a moving ref.
    _git(repo,"fetch","--no-tags","origin","main")
    commit=_git(repo,"rev-parse","FETCH_HEAD").decode().strip()
    return RemoteSnapshot(commit,read_git_reservation(commit,day,repo),
                          read_git_receipts(commit,repo),planned_reel_from_git(commit,day,repo))

def _check_receipts(rows,day,fmt,camp):
    if already_published(rows,fmt,_day(day)):
        raise AlreadyPublished(f"{fmt}: ya existe recibo confirmado para {_day(day)}")
    for row in rows:
        if (row.get("instagramMediaId") and receipt_day(row)==_day(day)
                and isinstance(row.get("campId"),str) and canonical_camp(row["campId"])==camp):
            raise ClaimConflict(f"{camp}: ya publicado hoy en otro formato")

def proposed_claim(reservation,rows,day,fmt,camp):
    if fmt not in FORMATS:
        raise ValueError("Formato inválido")
    camp=_camp(camp)
    state=validate_reservation(reservation,day)
    _check_receipts(rows,day,fmt,camp)
    claims=state["claims"]
    if claims.get(fmt) not in (None,camp):
        raise ClaimConflict(f"{fmt}: ya tiene otro campamento reservado hoy")
    if any(f!=fmt and c==camp for f,c in claims.items()):
        raise ClaimConflict(f"{camp}: reservado para el otro formato")
    return {**state,"claims":{**claims,fmt:camp}}

def verify_claim(reservation,rows,day,fmt,camp):
    camp=_camp(camp)
    state=validate_reservation(reservation,day)
    if state["claims"].get(fmt)!=camp:
        raise ClaimConflict("No existe una reserva coincidente en main")
    proposed_claim(state,rows,day,fmt,camp)
    return True

def _blob_commit(repo,base,path,raw,message):
    # A separate temporary index preserves all untracked renders and the runner's
    # working tree/HEAD. Only this exact JSON blob is added to the fresh main tree.
    blob=_git(repo,"hash-object","-w","--stdin",data=raw).decode().strip()
    with tempfile.TemporaryDirectory(prefix="camp-claim-") as temp:
        env={**os.environ,"GIT_INDEX_FILE":str(Path(temp)/"index"),
             "GIT_AUTHOR_NAME":"Campeach Automation","GIT_AUTHOR_EMAIL":"campingsrd@gmail.com",
             "GIT_COMMITTER_NAME":"Campeach Automation","GIT_COMMITTER_EMAIL":"campingsrd@gmail.com"}
        _git(repo,"read-tree",base,env=env)
        _git(repo,"update-index","--add","--cacheinfo",f"100644,{blob},{path}",env=env)
        tree=_git(repo,"write-tree",env=env).decode().strip()
        return _git(repo,"commit-tree",tree,"-p",base,"-m",message,env=env).decode().strip()

def _claim_commit(repo,base,day,reservation):
    raw=(json.dumps(reservation,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode()
    return _blob_commit(repo,base,reservation_path(day),raw,f"Reserva editorial diaria ({_day(day)})")

def _push_commit(repo,commit):
    # Never force or reset main; a concurrent writer makes this push non-fast-forward.
    return subprocess.run(["git","push","--porcelain","origin",f"{commit}:refs/heads/main"],
                          cwd=repo,stdout=subprocess.PIPE,stderr=subprocess.PIPE).returncode==0

def acquire_claim(repo,day,fmt,camp,max_attempts=6):
    day=_day(day); camp=_camp(camp)
    for attempt in range(max_attempts):
        try:
            snap=remote_snapshot(repo,day)
        except (OSError,subprocess.CalledProcessError):
            if attempt+1==max_attempts: raise RuntimeError("No se pudo verificar main; no publicar")
            time.sleep(min(.5*(attempt+1),2))
            continue
        proposed=proposed_claim(snap.reservation,snap.receipts,day,fmt,camp)
        if proposed==snap.reservation:
            return snap.reservation
        commit=_claim_commit(repo,snap.commit,day,proposed)
        if _push_commit(repo,commit):
            # The next pre-publish check reads main again. The accepted commit is
            # already durable; return the exact immutable claim.
            return proposed
        # A rejection may be a genuine CAS collision or an uncertain network
        # response. Re-read the authoritative remote tree; never blind retry.
        time.sleep(min(.5*(attempt+1),2))
    # Handle a potentially accepted final push whose response was lost.
    snap=remote_snapshot(repo,day)
    verify_claim(snap.reservation,snap.receipts,day,fmt,camp)
    return snap.reservation

def _confirmed_matches(rows,day,fmt,camp,media_id):
    existing=[row for row in rows if row.get("format")==fmt
              and receipt_day(row)==day and row.get("instagramMediaId")]
    if not existing:
        return False
    if all(str(row["instagramMediaId"])==str(media_id)
           and canonical_camp(row.get("campId") or "")==camp for row in existing):
        return True
    raise ClaimConflict("Otro recibo confirmado ya existe para el formato de hoy; conservar evidencia, no sobrescribir")

def record_confirmed_receipt(repo,day,fmt,result,max_attempts=8):
    """Persist the exact successful Worker result, not a second API submission.

    Append only, on a fresh immutable main tree. Both formats may finish at
    once; a competing claim or receipt commit rejects a stale push and is
    preserved by retry. An already-recorded matching media ID is idempotent.
    """
    day=_day(day)
    if fmt not in FORMATS or not isinstance(result,dict):
        raise ValueError("Formato o recibo inválido")
    camp=_camp(result.get("campId"))
    media_id=result.get("instagramMediaId")
    if not isinstance(media_id,str) or not media_id or receipt_day(result)!=day:
        raise ValueError("El recibo debe contener ID de Instagram y fecha local exacta")
    path=f"automation/{fmt}-history.json"
    for attempt in range(max_attempts):
        try:
            snap=remote_snapshot(repo,day)
        except (OSError,subprocess.CalledProcessError):
            if attempt+1==max_attempts:
                raise RuntimeError("No se pudo registrar el recibo confirmado en main; se conserva el diagnóstico")
            time.sleep(min(.5*(attempt+1),2));continue
        if _confirmed_matches(snap.receipts,day,fmt,camp,media_id):
            return False
        verify_claim(snap.reservation,snap.receipts,day,fmt,camp)
        history=_read_git_json(repo,snap.commit,path)
        if not isinstance(history,list):
            raise ValueError("Historial confirmado inválido; no sobrescribir")
        # Do not delete even render-only or older receipt rows.
        raw=(json.dumps([*history,result],ensure_ascii=False,indent=2)+"\n").encode()
        commit=_blob_commit(repo,snap.commit,path,raw,f"Registra {fmt} confirmado ({day})")
        if _push_commit(repo,commit):
            return True
        time.sleep(min(.5*(attempt+1),2))
    snap=remote_snapshot(repo,day)
    if _confirmed_matches(snap.receipts,day,fmt,camp,media_id):
        return False
    raise RuntimeError("Recibo confirmado no quedó en main tras reintentos; se conserva el diagnóstico, no volver a publicar")
