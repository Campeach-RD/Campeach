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

Only Eco Aldea (`villa-altagracia`) has an inspected original shot map with IDs,
roles and permissible visual timestamp ranges. Four real original files were
visually reviewed. Pending other destinations, actual private package staging
and an unattended successful service-account preparation, the rollout is not
yet complete. No fake generated opening and no repeat-fallback to old clear
cards after READY. The ordinary daily fallback remains until packages exist.
Do not say the new format is running daily until confirmed. 
