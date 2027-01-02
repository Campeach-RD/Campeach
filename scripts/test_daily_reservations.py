import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timezone
from unittest.mock import patch

from daily_reservations import (AlreadyPublished,ClaimConflict,acquire_claim,empty_reservation,
    final_carousel_attempt,load_local_reservation,planned_reel_from_git,proposed_claim,read_git_reservation,
    record_confirmed_receipt,
    remote_snapshot,reservation_path,validate_reservation,verify_claim)
import daily_reservations as reservations

DAY=date(2026,12,25)

class ReservationUnitTests(unittest.TestCase):
    def test_fallback_any_configured_schedule_same_worker_day(self):
        for hour,minute,event,cron in ((14,29,"schedule","30 14,17 * * *"),
              (23,5,"workflow_dispatch","05 19,23 * * *"),(0,5,"schedule","30 14,17 * * *"),
              (23,31,"schedule","unknown"),(23,31,"schedule",""),(23,31,"schedule","30 19,21 * * *")):
            self.assertFalse(final_carousel_attempt(datetime(2026,12,25,hour,minute,tzinfo=timezone.utc),event,cron))
        for hour,minute,cron in ((14,30,"30 14,17 * * *"),(16,17,"17 16,21 * * *"),
              (17,30,"30 14,17 * * *"),(19,5,"05 19,23 * * *"),
              (20,0,"30 14,17 * * *"),(23,31,"30 14,17 * * *"),(23,55,"05 19,23 * * *")):
            self.assertTrue(final_carousel_attempt(datetime(2026,12,25,hour,minute,tzinfo=timezone.utc),"schedule",cron))

    def test_workflow_cron_labels_match_reservation_eligibility(self):
        import re
        workflow=Path(__file__).resolve().parents[1]/".github/workflows/daily-carousel.yml"
        # Isolated sparse-checkout validation may intentionally omit workflow YAML.
        if workflow.exists():
            self.assertEqual(set(re.findall(r'- cron: "([^"]+)"',workflow.read_text())),
                             reservations.CAROUSEL_SCHEDULE_CRONS)

    def test_explicit_manual_recovery_same_worker_day(self):
        for hour,minute,flag,expected in ((19,29,True,False),(19,30,True,True),
              (21,30,False,False),(21,30,True,True),(23,55,True,True),(0,5,True,False)):
            self.assertEqual(final_carousel_attempt(datetime(2026,12,25,hour,minute,tzinfo=timezone.utc),"workflow_dispatch","",flag),expected)
        self.assertFalse(final_carousel_attempt(datetime(2026,12,25,21,30,tzinfo=timezone.utc),"push","",True))

    def test_empty_fallback_and_immutable_distinct_claims(self):
        state=empty_reservation(DAY)
        carousel=proposed_claim(state,[],DAY,"carousel","ocoa")
        self.assertEqual(carousel["claims"],{"carousel":"ocoa"})
        self.assertEqual(proposed_claim(carousel,[],DAY,"carousel","ocoa"),carousel)
        for fmt,camp in (("reel","ocoa"),("carousel","el-valle")):
            with self.assertRaises(ClaimConflict):
                proposed_claim(carousel,[],DAY,fmt,camp)
        pair=proposed_claim(carousel,[],DAY,"reel","Monseñor")
        self.assertEqual(pair["claims"],{"carousel":"ocoa","reel":"monsenor"})
        self.assertTrue(verify_claim(pair,[],DAY,"reel","monseñor"))
        with self.assertRaises(ClaimConflict):
            verify_claim(state,[],DAY,"carousel","ocoa")

    def test_manual_and_actual_old_format_receipts_block(self):
        # Genuine receipts, regardless editorial strategy or origin, close format
        # and prevent a same-day duplicate destination in the other format.
        state=empty_reservation(DAY)
        manual={"format":"carousel","campId":"villa-altagracia","publicationDate":DAY.isoformat(),
                "instagramMediaId":"TEST-MANUAL","receiptSource":"manual-publications.json",
                "strategyVersion":"2026-12-18-photo-editorial"}
        legacy={"format":"reel","campId":"ocoa","publicationDate":DAY.isoformat(),
                "instagramMediaId":"TEST-OLD","receiptSource":"reel-history.json",
                "strategyVersion":"2026-10-31-clear-cards"}
        with self.assertRaises(AlreadyPublished):
            proposed_claim(state,[manual],DAY,"carousel","el-valle")
        with self.assertRaises(ClaimConflict):
            proposed_claim(state,[manual],DAY,"reel","Eco Aldea")
        with self.assertRaises(AlreadyPublished):
            proposed_claim(state,[legacy],DAY,"reel","el-valle")
        with self.assertRaises(ClaimConflict):
            proposed_claim(state,[legacy],DAY,"carousel","ocoa")
        yesterday=dict(manual,publicationDate="2026-12-24")
        self.assertEqual(proposed_claim(state,[yesterday],DAY,"reel","ocoa")["claims"],{"reel":"ocoa"})

    def test_malformed_reservation_fails_closed(self):
        for bad in ({},dict(empty_reservation(DAY),publicationDate="2026-12-24"),
                    dict(empty_reservation(DAY),claims={"reel":"ocoa","carousel":"ocoa"}),
                    dict(empty_reservation(DAY),claims={"bogus":"ocoa"}),
                    dict(empty_reservation(DAY),claims={"reel":"Monseñor"})):
            with self.assertRaises(ValueError): validate_reservation(bad,DAY)

class GitCasTests(unittest.TestCase):
    def setUp(self):
        if subprocess.run(["git","--version"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode:
            self.skipTest("Git no disponible")
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.remote=self.base/"remote.git"
        self.a=self.base/"a";self.b=self.base/"b"
        self.git(self.base,"init","--bare",str(self.remote))
        self.git(self.base,"clone",str(self.remote),str(self.a))
        self.git(self.a,"checkout","-b","main")
        self.git(self.a,"config","user.name","Campeach test")
        self.git(self.a,"config","user.email","test@example.invalid")
        (self.a/"automation").mkdir()
        for name in ("reel-history.json","carousel-history.json","manual-publications.json"):
            (self.a/"automation"/name).write_text("[]\n")
        self.git(self.a,"add","automation")
        self.git(self.a,"commit","-m","TEST baseline only")
        self.git(self.a,"push","-u","origin","main")
        self.git(self.base,"clone","-b","main",str(self.remote),str(self.b))
        self.git(self.b,"config","user.name","Campeach test")
        self.git(self.b,"config","user.email","test@example.invalid")

    def git(self,cwd,*args):
        return subprocess.check_output(["git",*args],cwd=cwd,stderr=subprocess.STDOUT).decode().strip()

    def race(self,left,right):
        # Force two writers to base their first CAS on the same immutable tree,
        # not just hope thread scheduling happens to stage a race.
        barrier=threading.Barrier(2,timeout=15)
        original=reservations._push_commit
        count={}
        lock=threading.Lock()
        def delayed(repo,commit):
            with lock:
                key=str(repo); count[key]=count.get(key,0)+1
                first=count[key]==1
            if first: barrier.wait()
            return original(repo,commit)
        def attempt(repo,fmt,camp):
            try:
                return acquire_claim(repo,DAY,fmt,camp)
            except ClaimConflict as exc:
                return exc
        with patch.object(reservations,"_push_commit",side_effect=delayed):
            with ThreadPoolExecutor(max_workers=2) as pool:
                a=pool.submit(attempt,self.a,*left)
                b=pool.submit(attempt,self.b,*right)
                return a.result(timeout=30),b.result(timeout=30)

    def test_concurrent_same_camp_only_one_claim_wins(self):
        results=self.race(("reel","ocoa"),("carousel","ocoa"))
        self.assertEqual(sum(isinstance(v,ClaimConflict) for v in results),1)
        snap=remote_snapshot(self.a,DAY)
        self.assertEqual(list(snap.reservation["claims"].values()),["ocoa"])

    def test_concurrent_different_camps_preserve_both_and_worktree(self):
        head_a=self.git(self.a,"rev-parse","HEAD"); head_b=self.git(self.b,"rev-parse","HEAD")
        (self.a/"untracked-render.mp4").write_text("TEST-only")
        results=self.race(("reel","ocoa"),("carousel","el-valle"))
        self.assertTrue(all(isinstance(v,dict) for v in results))
        snap=remote_snapshot(self.a,DAY)
        self.assertEqual(snap.reservation["claims"],{"reel":"ocoa","carousel":"el-valle"})
        self.assertEqual(self.git(self.a,"rev-parse","HEAD"),head_a)
        self.assertEqual(self.git(self.b,"rev-parse","HEAD"),head_b)
        self.assertEqual((self.a/"untracked-render.mp4").read_text(),"TEST-only")
        self.assertFalse((self.a/reservation_path(DAY)).exists())
        self.assertEqual(load_local_reservation(self.a,DAY),empty_reservation(DAY))
        with self.assertRaises(ClaimConflict):
            acquire_claim(self.b,DAY,"reel","monsenor")

    def test_late_retry_and_new_manual_receipt(self):
        # Fallback carousel locks Ocoa first. Later Reel cannot collide, but
        # is free to claim another camp. An uncertain response retries same slot.
        first=acquire_claim(self.a,DAY,"carousel","ocoa")
        self.assertEqual(acquire_claim(self.b,DAY,"carousel","ocoa"),first)
        with self.assertRaises(ClaimConflict):
            acquire_claim(self.b,DAY,"reel","ocoa")
        second=acquire_claim(self.b,DAY,"reel","el-valle")
        self.assertTrue(verify_claim(second,[],DAY,"reel","el-valle"))
        # A manual publication received before the next POST closes the slot.
        self.git(self.a,"pull","--ff-only","origin","main")
        path=self.a/"automation"/"manual-publications.json"
        path.write_text(json.dumps([{"format":"carousel","campId":"ocoa",
             "publicationDate":DAY.isoformat(),"instagramMediaId":"TEST-RECEIPT"}]))
        self.git(self.a,"add",str(path.relative_to(self.a)))
        self.git(self.a,"commit","-m","TEST manual confirmed receipt")
        self.git(self.a,"push","origin","main")
        snap=remote_snapshot(self.b,DAY)
        with self.assertRaises(AlreadyPublished):
            verify_claim(snap.reservation,snap.receipts,DAY,"carousel","ocoa")

    def test_both_confirmed_receipts_race_preserves_old_rows_and_claims(self):
        older_reel={"publicationDate":"2026-12-23","campId":"monsenor","instagramMediaId":"TEST-old-reel","idempotencyKey":"reel:2026-12-23"}
        old_draft={"date":"2026-12-24","campId":"santiago","files":["old-original"]}
        (self.a/"automation/reel-history.json").write_text(json.dumps([older_reel]))
        (self.a/"automation/carousel-history.json").write_text(json.dumps([old_draft]))
        self.git(self.a,"add","automation")
        self.git(self.a,"commit","-m","TEST old receipt and draft")
        self.git(self.a,"push","origin","main")
        acquire_claim(self.a,DAY,"reel","ocoa")
        acquire_claim(self.b,DAY,"carousel","el-valle")
        reel={"campId":"ocoa","publicationDate":DAY.isoformat(),"instagramMediaId":"TEST-actual-reel",
              "idempotencyKey":f"reel:{DAY}","caption":"INFO"}
        carousel={"campId":"el-valle","date":DAY.isoformat(),"instagramMediaId":"TEST-actual-carousel",
                  "files":["a","b","c","d"],"caption":"INFO"}
        barrier=threading.Barrier(2,timeout=15)
        original=reservations._push_commit
        count={};lock=threading.Lock()
        def race_push(repo,commit):
            with lock:
                key=str(repo);count[key]=count.get(key,0)+1;first=count[key]==1
            if first: barrier.wait()
            return original(repo,commit)
        with patch.object(reservations,"_push_commit",side_effect=race_push):
            with ThreadPoolExecutor(max_workers=2) as pool:
                a=pool.submit(record_confirmed_receipt,self.a,DAY,"reel",reel)
                b=pool.submit(record_confirmed_receipt,self.b,DAY,"carousel",carousel)
                self.assertTrue(a.result(timeout=30))
                self.assertTrue(b.result(timeout=30))
        self.assertTrue(any(n>=2 for n in count.values()),"One stale writer must retry")
        snap=remote_snapshot(self.a,DAY)
        self.assertEqual(snap.reservation["claims"],{"reel":"ocoa","carousel":"el-valle"})
        self.assertEqual(json.loads(self.git(self.a,"show",f"{snap.commit}:automation/reel-history.json")),[older_reel,reel])
        self.assertEqual(json.loads(self.git(self.a,"show",f"{snap.commit}:automation/carousel-history.json")),[old_draft,carousel])
        before=snap.commit
        self.assertFalse(record_confirmed_receipt(self.b,DAY,"reel",reel))
        self.assertFalse(record_confirmed_receipt(self.b,DAY,"carousel",carousel))
        self.assertEqual(remote_snapshot(self.a,DAY).commit,before)
        with self.assertRaises(ClaimConflict):
            record_confirmed_receipt(self.b,DAY,"reel",dict(reel,instagramMediaId="TEST-different-id"))

    def test_receipt_uncertain_push_response_is_verified_not_republished(self):
        acquire_claim(self.a,DAY,"carousel","ocoa")
        receipt={"campId":"ocoa","date":DAY.isoformat(),"instagramMediaId":"TEST-actual-media"}
        original=reservations._push_commit
        calls=[]
        def uncertain(repo,commit):
            calls.append(commit)
            self.assertTrue(original(repo,commit))
            return False  # remote accepted, but runner lost the push response
        with patch.object(reservations,"_push_commit",side_effect=uncertain):
            self.assertFalse(record_confirmed_receipt(self.a,DAY,"carousel",receipt))
        self.assertEqual(len(calls),1)
        snap=remote_snapshot(self.b,DAY)
        self.assertEqual([r["instagramMediaId"] for r in snap.receipts],["TEST-actual-media"])

    def test_ready_pointer_preference_and_missing_ledger(self):
        # A READY pointer is only an avoidance preference: no synthetic receipt.
        ptr=self.a/"automation"/"cinematic-ready"/f"{DAY.isoformat()}.json"
        ptr.parent.mkdir(parents=True)
        ptr.write_text(json.dumps({"status":"ready","publication_date":DAY.isoformat(),
                                   "camp_id":"monsenor","manifest_drive_id":"a"*25,
                                   "manifest_sha256":"b"*64}))
        self.git(self.a,"add",str(ptr.relative_to(self.a)))
        self.git(self.a,"commit","-m","TEST pointer")
        self.git(self.a,"push","origin","main")
        snap=remote_snapshot(self.b,DAY)
        self.assertEqual(snap.planned_reel,"monsenor")
        self.assertEqual(snap.receipts,[])
        self.assertEqual(snap.reservation,empty_reservation(DAY))
        self.assertEqual(read_git_reservation(snap.commit,DAY,self.b),empty_reservation(DAY))

if __name__=="__main__": unittest.main()
