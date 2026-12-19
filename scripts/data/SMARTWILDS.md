# DAT-03 tables-only proposal

Source: [SmartWilds corrected metadata](https://huggingface.co/datasets/ABC-Center/smartwilds_metadata),
CC0, pinned revision `4aa375975186c7045e82ab61f11acfbc110e6ae6`.
The source labels its release build 2026-10-22, with camera/merged tables updated
2026-11-08. Local manifest records each table URL, SHA-1, author and licence.
Use `corrected_timestamp`, never embedded camera clocks or `raw_timestamp`.
Published corrected deployment coordinates are retained verbatim.

Run from the repository root:

```sh
.venv-core/bin/python -m scripts.data.smartwilds --fetch-tables
.venv-core/bin/python -m scripts.data.smartwilds
```

`scripts/data/smartwilds_sources.yaml` pins the revision, site, timezone,
campaigns, 300-second window, 300 MB metadata-cache cap and 5,000,000,000-byte
media proposal cap. Table downloads reuse complete cached responses and retry
failures; partial downloads are not published. This script cannot fetch media.
Local outputs are `data/raw/smartwilds_tw06_plan/{groups.csv,proposal_groups.csv,
proposal_media.json,summary.json}`. Nothing under data/ is committed.

Groups are fixed half-open five-minute UTC slots, localized from source clocks
in America/New_York, within the two source campaign date intervals (inclusive
calendar days). Audio file start times and corrected image capture times must
fall in the same slot, site code and campaign. Durations are not guessed or
expanded. The full image inventory includes captures without animal labels.
Boundary-adjacent files may be omitted conservatively. Neither means no listed
file in that slot, including possible sensor downtime; it is not animal absence.

The generated summary and the manager review table below are metadata results,
not recognition or linkage accuracy. June TW06-SM03 has no paired camera in the
corrected inventory. August candidates involve TW06-SM05 and CT04/CT05.

**Linkage blocker:** the published August audio point (39.82870, -81.73756)
and camera point (39.83553983, -81.72999900) differ by 997.64 m. Same-site-code
matches are provisional, not verified linked evidence. Zero groups are verified
for linked fusion, fewer than 20; do not widen the time window or repair the
coordinates by guessing. Manager resolution and five human-inspected groups are
required before linked fusion. Camera correction confidence also remains a limit.
`include=true` in a manifest is package intent, not proof the media are publicly
available. No media has been downloaded. No human/model labels were converted;
BirdNET and most camera species labels must remain explicitly model-sourced.

## Kenya timed-label proposal — manager decision required

Keep original recordings and timed human labels unchanged. After selecting
8–10 hours by recording, read window length and hop from the loaded audio model.
For each model window [start, end), attach the set of species whose annotated
call centres lie inside it. Collapse repeated centres of the same species to one
species label; a centre may belong to multiple overlapping windows. Do not invent
call duration around a centre or copy the species to the whole recording.
A window with no centre stays unlabelled: faint calls were not fully annotated,
so absence of an annotation is not a noise or negative label.

Recommended proposal: a separate window-level evaluation sidecar keyed by
recording ID, start/end and species set, with `label_source=human`, original
annotation IDs and source version. Single-species windows can support single-label
recognition; multiple-species windows require multi-label evaluation, rather than
choosing a dominant species. This requires manager agreement on the sidecar schema
and evaluation support because the current observation contract has one label per
file. Until that decision, do not crop audio, create a soundscape config, convert
labels or report Kenya metrics. An alternative is a single-species-only pilot,
with overlapping and unlabelled windows explicitly excluded from labelled metrics.

## TW06 review table (generated from pinned metadata)

| Availability | Candidate groups | Proposed groups | Proposed bytes |
|---|---:|---:|---:|
| both | 123 | 20 | 1,940,837,553 |
| audio_only | 427 | 20 | 864,022,720 |
| camera_only | 1,619 | 20 | 1,452,019,955 |
| neither | 6,183 | 20 | 0 |

Proposal: 1,146 distinct files, 4,256,880,228 bytes (4.257 GB decimal). Full TW06 inventory: 116,272,775,933 bytes. No unknown sizes.
Camera clock confidence: 40,907 medium, 84 high. Excluded 35 audio inventory rows not released as AudioRecording events (duplicates/transfers/outside-window dispositions). These are not claimed missing animal events.
