# Daily Campeach cinematic preparation (staged rollout)

This branch adds a **second preparation route, not another publisher**. The existing
Santo Domingo daily slot, retry window, commit-to-GitHub immutable URL, Worker
publication endpoint, idempotency key, and history remain the same.

A normal day with no exact `automation/cinematic-ready/YYYY-MM-DD.json` pointer
continues the existing preparation. A day with a READY pointer uses the cinematic
path only; verification/render errors fail that attempt rather than quietly changing
to clear cards. No pointer is included in this branch. Do not dispatch production
to test. A private reviewed package must first exist.

## Daily provisioning contract

Dot prepares clips (original Drive camp footage), an actual Google Flow opening
if desired/authorized, and separate complete existing authorized speech clips.
The renderer never generates speech or music, never fetches a soundtrack, and never
substitutes another video generator for Google Flow. Audio assets may be produced
by the user's independently authorized workflow or supplied through an approved
audio generation tool. Do not reuse a published MP4 as a new original. Check exact
visual content of the clips and transcript coverage before marking READY.

1. Select the date/camp once per day. Check existing Reel and carousel receipts
   and any shared daily reservation; Ocoa/Jarabacoa holds remain in the shared
   catalog rules. Do not create another date or posting slot.
2. Stage the **manifest and all prepared speech/Flow assets in an authorized
   private Google Drive folder readable by the existing service account** (no
   public link for raw narration/Flow needed). Existing original shots can be
   referenced by their existing Drive file ID. Compute SHA256 on actual bytes;
   no guessed IDs/digests.
3. Prepare the manifest as below, then run the job's `--check-only` for the
   current local day. To avoid an unattended scheduler choosing half-ready
   media, commit the READY pointer only as the final provisioning step.
   A watch or manual dry-run can use a local checkout copy of the pointer
   before publishing it.
4. The normal scheduler verifies the package and generates the final Reel.
   Keep actual customer caption factual and invite INFO. Native Instagram
   AI disclosure is set for Flow-generated opening only, and the Worker
   version must read `2026-12-24-v1` during preparation and again before publication.
   Real-footage-only does not set the optional AI field.

Pointer fields (illustrative placeholders, **not a runnable READY package**):
```json
{
  "status": "ready",
  "publication_date": "YYYY-MM-DD",
  "camp_id": "villa-altagracia",
  "manifest_drive_id": "<actual private manifest Drive file ID>",
  "manifest_sha256": "<64 lowercase hex characters>"
}
```

Private manifest fields:
- `publication_date` / `camp_id` matching the pointer and local calendar day.
- `mode`: `real-footage-cinematic` or `flow-cinematic`.
- `containsGeneratedOpening`: explicit true iff first scene is Google Flow.
- `editorial_review_id`: evidence/identifier for inspected scene-to-voice review.
- `voice_provenance`: the supplied speech provenance, not a vendor in caption.
- `caption`: exact verified caption, under 2200 characters, including INFO.
- `scenes`: ordered 3–8 scenes; at least 3 distinct original footage assets.
  Each scene contains `camp_id`, `source_kind`, `visual_subject`,
  `reviewed_match: true`, `spoken_text`, `caption_lines` (exact words, each
  line ≤39 chars, max 3), optional `title` (≤25 chars), `source_start`,
  `playback_rate` (1.0 or 0.5), `voice_drive_file_id`, `voice_sha256`,
  `video_sha256`. Original scenes use `drive_file_id` and `shot_role` from
  the verified shot map/range. Opening Flow scene uses
  `flow_drive_file_id`, `approved_asset_id`, `flow_context_reviewed: true`,
  `illustrative: true`, and `location_claim: false`; no pretend amenity.
- Generated footage is currently allowed only in the opening. Existing narration
  must cover every scene; if no prepared voice exists, don't mark READY.

## Current limitations

Eco Aldea (`villa-altagracia`) and Monseñor (`monsenor`) have inspected original shot maps with IDs, roles and permissible visual timestamp ranges. Four original files per destination were reviewed. Monseñor's approved clips are bound to exact SHA256, including tent close, campsite and reservoir, chairs by shore, and kayaks on the grass (no claim of visible paddling). Pending other destinations, actual private package staging
and an unattended successful service-account preparation, the rollout is not
yet complete. No fake generated opening and no repeat-fallback to old clear
cards after READY. The ordinary daily fallback remains until packages exist.
Do not say the new format is running daily until confirmed. 


# Monseñor shot map expansion (after PR #20)

Exact inspected originals and SHA256 are in the proposed script. Five scenes may be assembled using the following roles and **only** the inspected intervals:

- Tent-close 0.1–2.0s, slow 0.5× if needed; visual tent only.
- Campsite-reservoir 2.8–5.4s, do not include the final sky view.
- Tent-and-reservoir 0.1–2.1s, legs visible, tent and reservoir in background.
- Chairs-by-reservoir 0.1–2.3s; two chairs overlooking the water.
- Kayaks-on-shore 0.1–5.6s; no actual paddling or boating is visible.

Illustrative planning only, no generated narration:
"¿Dormir frente a la presa?" / "Despierta con el paisaje de la presa." /
"Dos sillas, una vista que da paz." / "Mira los kayaks junto a la orilla." /
"Comenta INFO y recibe la ficha."
Actual speech must be created/supplied through the approved workflow and its
measured lengths must be checked. The hypothetical lengths (2.5,3.3,3.7,3.3,3.4s)
fit 18.2s with pauses and slow pans. No actual media render or publish.

Guard new map to exact original hashes; a changed same-ID file fails.
Three additional tests pass (map/hash/interval, invalid ranges, no false paddling).

## Fresh opening and body guard (Dec 24 feedback)

Víctor explicitly does not want previously published generated scenes or hooks reused, especially in the first five seconds. New-format preparation fails closed when an opening is not fresh, when any selected body source range overlaps published ranges, or when a prior receipt listed that source ID without exact intervals. Unknown provenance is not proof of novelty. The verified-source planner can block even an eligible destination until new originals are inspected.

Run the text-only no-publish planner with `python scripts/reel_cinematic_brief.py --date YYYY-MM-DD`. It reads confirmed reels/carousels and any immutable local reservation using `automation/daily-reservations/<AST-date>.json`, chooses a verified eligible destination, rotates the hook/title, lists exact body shot roles/time budgets, and returns `blocked-fresh-body-source-map` if no fresh role assets exist. It never generates media or marks READY. On Dec24, confirmed Eco receipt blocks another reel. On Dec25, the verified fresh Monseñor body plan uses five distinct original portrait sources. Six new 4K portrait files were inspected against exact original SHA256 and 46 historical Monseñor source IDs plus hashes; mapped ranges are actual views only (no paddling or restaurant service claims). A fresh Google Flow opening and measured authorized narration are still mandatory.

Future READY pointers must also contain `opening` originality metadata from actual prepared clip: `publicationDate`, `campId`, `sourceKind`, `sourceAssetId` (stable original Google Flow clip ID, not Drive filename), `sourceSha256` (actual exact staged file), `sourceOriginalSha256` (pre-edit original Flow file hash; equal to the staged hash if never edited), `sourceStart`, `sourceEnd`, normalized `hookFingerprints`, `hookTexts`, and measured `visualHashes` (six center-crop frame hashes from `scripts/reel_opening_guard.py`). Generated opening manifests require actual `flow_original_sha256`. Preparation verifies these against all known published/manual history and pending READY pointers; original lineage and original/staged byte hashes catch re-uploads/crops. Frame comparison catches near-identical visual repeats across titles/encodes, conservatively. The seeded `automation/used-cinematic-openings.json` records the known reused Eco tent-rope asset with exact Flow ID and visual-hash evidence from the confirmed final clip; it is not a complete archive of all past generated scenes. New successful Reel receipts retain `openingRecord` and exact `sceneSourceRanges`.

The planner does not create a new voice or music file. It requires a fresh verified actual source package, measured authorized narration and writable private staging; an API with Drive readonly access cannot upload the staged package. Do not work around upload denial or fake READY. The daily scheduler skips a missing, malformed or real-only READY pointer; it never renders the legacy format. The same cron retries later. Production requires a verified fresh Flow opening while check-only real-footage tests remain supported. Confirmed receipt and reservation/CAS protections remain unchanged. Missing package means no reel that day, not falsely reported as published; the carousel runs independently under its own rules.
