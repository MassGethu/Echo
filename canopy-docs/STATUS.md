# STATUS.md — Live Team Status

Updated by the manager at every checkpoint. Agents may append only inside their own role section.

**Contract version:** 1.6 (20 Dec 07:50: `thresholds.json` names the primary space per unit type, see CONTRACT §7.6; 1.5, 20 Dec 03:20: an upload is a dataset of one file, judged by `decide_upload`, see CONTRACT §8; 1.4, 20 Dec 00:15: stage module names fixed, trial runs kept apart, see CONTRACT §3; 1.3, 19 Dec 23:30: all splits are embedded and predicted, `holdout_species_per_set` added, shared config loader required; artifact schemas unchanged)
**Phase:** A, Foundation. Gate: Sun 20 Dec 13:00
**Feature freeze:** Mon 21 Dec 22:00, provisional. Exact Tuesday deadline not confirmed
**Current tag on main:** none
**Smoke on main:** set merged; ingest, profile and split pass. Full run waits for the model stages
**Last updated:** 20 Dec 03:42 IST by manager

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
- Done: INT-02 ingest and profile; INT-03 pipeline (full smoke run waits for split and model stages); design board (D-032)
- Done: INT-04 up to the decision. Photos and recordings can be uploaded, the real models run, and the page shows what they found. The smoke pipeline ran with both real models up to `predict`
- Waiting: `decide_upload` is merged. An upload gets a verdict once a dataset has fitted models; not yet tried with the real models
- Current: INT-05 app. The other pages work on made-up sample decisions; not yet seen with real ones
- To review: `data/ecology`. PR 12 (`data/nilgiris`) returned: photos without an animal, see `tasks/data.md`

## Data
- Done: DAT-01 smoke set (merged)
- Current: DAT-02 Nilgiris reference set
- Next: DAT-03 linked and field data

## Audio
- Done: AUD-01, AUD-02, AUD-03, AUD-03b (merged through PR 6) and GitHub Actions (PR 8). 215 regional recordings published and checked
- Partial: AUD-04 (PR 13). The regional downloader is merged; 695 clips of 27 species are reported embedded but exist only on Aryan's computer
- Current: publish those clips for Data, then the Kenya field sample (waits for `configs/soundscape.yaml`)
- Next: AUD-05

## Vision
- Done: 1,200 Caltech images, 240 of them empty
- Partial: VIS-01b and VIS-02 (merged through PR 4 and PR 7). The code and fixture tests are ready; the manager has run the detector on a few smoke photos on a Mac, about 0.15 s each once loaded, not measured as accuracy
- Current: model weights are in the GitHub Release `vision-weights-v1`; then the benchmark, the 20-image look and the `val` counts
- Next: VIS-03 embeddings

## Brain
- Done: BRN-01 split stage with all fixes (BRN-01c merged). Splits may now be used for training
- Done: BRN-02 probes and predict (merged through PR 9), tested on fixtures only
- Done: temperature floor (merged through PR 10)
- Done: BRN-03 gates, thresholds, fusion and `decide_upload` (merged through PR 11), tested on fixtures
- Current: BRN-04 clusters and cases
- Next: BRN-05 evaluation

## Fog challenge (parked; paste verbatim if it arrives)

_(paste here)_

## Demo script

_(manager fills in Phase D; the 7 steps are in `tasks/README.md`)_
