# STATUS.md — Live Team Status

Updated by the manager at every checkpoint. Agents may append only inside their own role section.

**Contract version:** 1.3 (19 Dec 23:30: all splits are embedded and predicted, `holdout_species_per_set` added, shared config loader required; artifact schemas unchanged)
**Phase:** A, Foundation. Gate: Sun 20 Dec 13:00
**Feature freeze:** Mon 21 Dec 22:00, provisional. Exact Tuesday deadline not confirmed
**Current tag on main:** none
**Smoke on main:** not yet run (ingest works; pipeline not written, no smoke set)
**Last updated:** 19 Dec 23:50 IST by manager

## Roles

| Role | Person | Codex | Owns |
|---|---|---|---|
| Integrator + manager | Claude Code, directed by Aadarsh (lead) | — | common, ingest, pipeline, app |
| Data | Aadarsh | yes | scripts/data, ecology, smoke, drill and Xeno-canto configs, reference tables |
| Audio | Aryan | | audio, scripts (audio) |
| Vision | Prachi | | vision, scripts (vision) |
| Brain | Vani | | split, brain, evaluation |

## Checkpoint log

| Time | What works | Red / blocked | Decisions |
|---|---|---|---|
| 19 Dec 18:12 | Docs and task briefs only | Nothing blocked | D-012, D-013 |
| 19 Dec 23:30 | Shared config, schemas and validator. Audio embedding, reported by Aryan on 2,000 ESC-50 and 215 regional recordings; the manager ran its unit tests, not the model | No vision model has run. Split returned for fixes. No smoke set. No ingest | D-020 to D-025 |

## Integrator
- Done: INT-02 ingest and profile
- Current: INT-03 pipeline and smoke
- Next: INT-04 inference API and design board

## Data
- Current: DAT-01 smoke set
- Next: DAT-02 Nilgiris reference set

## Audio
- Done: AUD-01, AUD-02 (merged)
- Current: AUD-03, fixing test-split embedding first
- Next: AUD-04 regional and field audio

## Vision
- Partial: VIS-01 (merged; models not yet run, 245 of 500 images)
- Current: VIS-01b models running
- Next: VIS-02 detections and crops

## Brain
- Returned: BRN-01
- Current: BRN-01b split fixes on `brain/split`
- Next: BRN-02 probes and predict

## Fog challenge (parked; paste verbatim if it arrives)

_(paste here)_

## Demo script

_(manager fills in Phase D; the 7 steps are in `tasks/README.md`)_
