# STATUS.md — Live Team Status

Updated by the manager at every checkpoint. Agents may append only inside their own role section.

**Contract version:** 1.7 (20 Dec 18:30: noise and overlap sets, see CONTRACT §7.13; 1.6, 20 Dec 07:50: `thresholds.json` names the primary space per unit type, see CONTRACT §7.6; 1.5, 20 Dec 03:20: an upload is a dataset of one file, judged by `decide_upload`, see CONTRACT §8; 1.4, 20 Dec 00:15: stage module names fixed, trial runs kept apart, see CONTRACT §3; 1.3, 19 Dec 23:30: all splits are embedded and predicted, `holdout_species_per_set` added, shared config loader required; artifact schemas unchanged)
**Phase:** B, upload to verdict. Gate: Sun 20 Dec 23:00
**Feature freeze:** Mon 21 Dec 22:00, provisional. Exact Tuesday deadline not confirmed
**Current tag on main:** none
**Real data:** the sound half of `nilgiris_v1` ran from files to `eval.json`. Only two unknown species in the sound test, so preliminary; do not quote numbers yet. Photo verdicts not tested yet
**Last updated:** 20 Dec 19:40 IST by manager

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
- To review: `data/ecology` (PR 14), `data/smartwilds` (PR 15)

## Data
- Done: DAT-01 smoke set (merged)
- Done: DAT-02 Nilgiris reference set (merged through PR 12): 3,208 photos, 215 recordings, 1,120 noise clips
- Current: add the 695 recordings of release `data-nilgiris-audio-v2`
- Next: DAT-03 linked and field data

## Audio
- Done: AUD-01, AUD-02, AUD-03, AUD-03b (merged through PR 6) and GitHub Actions (PR 8). 215 regional recordings published and checked
- Partial: AUD-04 (PR 13). The regional downloader is merged; 695 clips of 27 species are in the release `data-nilgiris-audio-v2`
- Waiting: the Kenya field sample (needs `configs/soundscape.yaml`); a person listening for voices at the 10 times in the worklog
- Current: AUD-06 (PR 21), works on real clips; overlap pairs reuse too few recordings, fix requested
- Next: AUD-05

## Vision
- Done: 1,200 Caltech images, 240 of them empty
- Partial: VIS-01b and VIS-02 (merged through PR 4 and PR 7). The code and fixture tests are ready; the manager has run the detector on a few smoke photos on a Mac, about 0.15 s each once loaded, not measured as accuracy
- Current: model weights are in the GitHub Release `vision-weights-v1`; then the benchmark, the 20-image look and the `val` counts
- Done: VIS-03 embeddings (PR 17, merged before the manager reviewed it), tested on fixtures
- Done: VIS-03b, animal boxes win over person and vehicle (PR 22). It recovered all 200 Nilgiris photos that had lost their animal
- Current: at most 3 boxes per photo, then VIS-05. `det_threshold` stays 0.2: at 0.4, 50 of 381 val photos lose their animal
- Next: VIS-04 full runs

## Brain
- Done: BRN-01 split stage with all fixes (BRN-01c merged). Splits may now be used for training
- Done: BRN-02 probes and predict (merged through PR 9), tested on fixtures only
- Done: temperature floor (merged through PR 10)
- Done: BRN-03 gates, thresholds, fusion and `decide_upload` (merged through PR 11), tested on fixtures
- Done: BRN-04 clusters, BRN-05 evaluation (PR 18), few-shot part of BRN-06 (PR 23); run on the real Nilgiris recordings
- Current: E4, E11 and the degraded part of E3
- Next: BRN-07

## Fog challenge (parked; paste verbatim if it arrives)

_(paste here)_

## Demo script

_(manager fills in Phase D; the 7 steps are in `tasks/README.md`)_
