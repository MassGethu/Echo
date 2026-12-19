# STATUS.md — Live Team Status

Updated by the manager at every checkpoint. Agents may append only inside their own role section.

**Contract version:** 1.2 (19 Dec 18:28: `eco_scores.parquet` and `ecology` stage added, nulls for empty images defined). Earlier: 1.1 (19 Dec 18:18: docs layout, worklogs, detector default, audio loader; artifact schemas unchanged)
**Current tag on main:** —
**Smoke on main:** not yet run (no code yet)
**Last updated:** 19 Dec 18:28 IST by manager

## Roles

| Role | Person | Codex | Owns |
|---|---|---|---|
| Integrator + manager | Claude Code, directed by Aadarsh (lead) | — | common, ingest, pipeline, app |
| Data | Aadarsh | yes | scripts/data, ecology, smoke, drill and Xeno-canto configs, reference tables |
| Audio | Aryan | | audio, scripts (audio) |
| Vision | Prachi | | vision, scripts (vision) |
| Brain | Vani | | split, brain, evaluation |

## Checkpoint log

| Time | What works end-to-end | Red / blocked | Decisions |
|---|---|---|---|
| 19 Dec 18:12 | Docs and task briefs only | Nothing blocked; ecology interface defined in contract 1.2 | D-012, D-013 |

## Integrator
- Current: INT-02 ingest + profile (due 20:30)
- Next: INT-03 orchestrator + smoke (due 22:15)
- Notes: INT-01 done. Usage in `canopy/common/README.md`. Slow venue network: set `UV_HTTP_TIMEOUT=900` for uv, and share model weights by AirDrop or USB instead of downloading them on every laptop.

## Data
- Current: DAT-01 smoke set (due 19:30)
- Next: DAT-02 Fog intake assistant (due 20:45)
- Notes:

## Audio
- Current: AUD-01 env, model, data (due 19:15)
- Next: AUD-02 windows + embeddings (due 21:00)
- Notes:

## Vision
- Current: VIS-01 env, models, data (due 19:15)
- Next: VIS-02 detections + crops (due 21:00)
- Notes:

## Brain
- Current: BRN-01 grouped split (due 19:45)
- Next: BRN-02 probes + predict (due 21:30)
- Notes:

## Fog challenge (verbatim, filled at 01:30)

_(paste here)_

## Demo script

_(manager fills by 09:00)_
