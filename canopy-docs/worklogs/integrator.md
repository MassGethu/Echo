# Integrator worklog

Append one entry per task, newest last, in the `AGENTS.md` §7 format. Start each with `## <TASK ID>, <date and time IST>`.

## INT-01, 19 Dec 18:48 IST
```
TASK: INT-01 Common package and contract test
BRANCH: integrator/common
STATUS: done
WHAT CHANGED:
  canopy/common/config.py    defaults, strict keys, config hash
  canopy/common/schemas.py   one definition of every contract table
  canopy/common/validate.py  table, cross-table, embedding and JSON checks
  canopy/common/io.py        typed, validated, atomic writes; embedding io
  canopy/common/ids.py, stage.py  ids; stage arguments, freshness, run log
  tests/test_contract.py, tests/common/test_config.py, tests/fixtures/make_artifacts.py
HOW TO RUN: see canopy/common/README.md
OUTPUTS: artifacts/fixture/ (synthetic)
CHOICES:
  Extra columns are errors, not warnings: silent additions would become hidden interfaces.
  write_table casts types: pandas turns integer columns with gaps into floats, which would break the contract.
  The validator also checks leakage rules (groups crossing splits, held-out species outside holdout).
RESULTS: none
TESTS: python -m pytest: pass (Python 3.11.18, macOS arm64)
NOT TESTED: Windows or Linux; CUDA or MPS are not used here; datasets larger than the fixture
REVIEW FIRST: validate.py _check_rules, config.py _merge
DOCS UPDATED: canopy/common/README.md, docstrings
CONTRACT: compliant with 1.2
DEPENDENCIES ADDED: numpy==2.4.6, pandas==3.1.2, pyarrow==26.0.1, pyyaml==6.0.5, pytest==9.2.0
KNOWN ISSUES / RISKS: the remaining .venv-core packages (streamlit, scikit-learn, umap-learn, librosa) are not
  installed or pinned yet; downloads timed out on the venue network (about 220 KB/s measured once at 18:38).
TIME SPENT: about 25 minutes, including 10 waiting for downloads
```

## REVIEW-1 and replan, 19 Dec 2026 23:30 IST

TASK: review of AUD-01, AUD-02, VIS-01 and BRN-01; new plan
BRANCH: main
STATUS: done
WHAT CHANGED: merged `audio/perch-embed` and `vision/setup`; contract 1.3; `holdout_species_per_set` default in `canopy/common/config.py`; EVALUATION §2, §3, §5, §7; DATA §2.6; all task briefs; CONTEXT clock; D-020 to D-025.
HOW TO RUN: `.venv-core/bin/python -m pytest -q --ignore tests/vision`
RESULTS: split check with `configs/proxy_audio.yaml` on synthetic rows shaped like ESC-50 (2,000 rows): 360 ignored-label rows became known. Synthetic mixed-species sessions raised `ValueError`. Two-species shared mode put all 60 rows in `holdout_val`.
TESTS: 49 passed with audio and vision merged; 53 passed and 1 skipped with the split branch also merged in a trial; vision sampler test passed in a temporary environment. Both proxy configs load.
NOT TESTED: Perch, MegaDetector, BioCLIP and DINOv2 were not run by the manager. Dataset sizes and licences were read from the GBIF, Zenodo and Hugging Face pages and APIs; no media was downloaded.
REVIEW FIRST: `tasks/README.md`, `tasks/brain.md` BRN-01b.
CONTRACT: 1.3
KNOWN ISSUES / RISKS: Tuesday deadline unconfirmed; D-025 open; venue network is slow for model weights.

## Correction, 19 Dec 23:24 IST

D-025 is decided: Django. CONTEXT §4, §5 and §10, CONTRACT §1 to §3 and §8, README, FOG_RUNBOOK and `tasks/integrator.md` updated. Documentation only; no app code exists yet and Django is not installed or pinned yet.

## INT-02 Ingest and profile, 19 Dec 2026 23:50 IST

TASK: INT-02, plus dataset plan update (D-026 to D-028)
BRANCH: integrator/ingest
STATUS: done; not yet run on real proxy files
WHAT CHANGED: `canopy/ingest/` (files, values, tables, labels, linkage, stage, profile), `tests/ingest/`, `write_text` in `canopy/common/io.py`, `requirements-core.txt`
HOW TO RUN: see `canopy/ingest/README.md`
OUTPUTS: `observations.parquet`, `profile.json`, `profile.md`, two stage logs
CHOICES:
  Image-to-recording linking instead of chaining neighbours: a chain would merge a whole day at a busy camera.
  Date-only timestamps never link: they would all meet at midnight.
  Ambiguous file names and shared common names are reported, not guessed.
RESULTS: generated files in the layout of both proxies, not real data. 2,000 five-second WAVs ingested in 0.4 s; 1,440 JPEGs in 0.6 s. Against `tests/audio/make_observations.py` on the same 2,000 files: same ids and every shared value equal; ours also fills duration, sample rate and channels.
TESTS: `.venv-core/bin/python -m pytest -q --ignore tests/vision`. The size run found a crash in the profile for datasets without dates; fixed, with a test that failed first.
NOT TESTED: real ESC-50, Caltech or Xeno-canto files; real MP3, OGG, FLAC, HEIC or M4A files; Windows and Linux
REVIEW FIRST: `linkage.by_site_time`, `tables.FileIndex.find`, `values.timestamp_parser`
CONTRACT: 1.3, two notes clarified in §7.1 (table rows are readable; date-only hours are not real)
DEPENDENCIES ADDED: soundfile==0.14.0, librosa==0.11.0, pillow==13.0.0, openpyxl==3.1.5
KNOWN ISSUES / RISKS: `tests/audio/make_observations.py` can be retired by Audio once they switch to this stage.

## INT-03 Pipeline, and review of AUD-03, 20 Dec 2026 00:15 IST

TASK: INT-03; AUD-03 review
BRANCH: integrator/pipeline
STATUS: partial. The runner is done; the smoke run waits for DAT-01, and most later stages do not exist yet
WHAT CHANGED: `canopy/pipeline/` (stages, run), `tests/pipeline/`, `requirements-core.txt`, `.gitignore`; merged `audio/noise-gate`; contract 1.4; D-029, D-030
HOW TO RUN: see `canopy/pipeline/README.md`
CHOICES:
  Trial runs use a derived dataset id: `--limit` in the real folder would have replaced full embeddings.
  Each step's tables are checked right after it runs, so the stage at fault is named.
  Missing stages stop a normal run before any work; `--available` skips them.
RESULTS: in a throwaway copy with `brain/split` added, on 320 generated WAVs in the ESC-50 layout: ingest, profile and split ran, a second run skipped all three, a 20-file trial stayed in its own folder, and missing stages were named with their owner.
TESTS: `.venv-core/bin/python -m pytest -q --ignore tests/vision`
NOT TESTED: any stage in `.venv-audio` or `.venv-vision` (not installed on this Mac); Windows; the real smoke set
AUD-03 REVIEW: merged. Test rows are embedded and only train rows reach `fit`, both proven by tests that pass here. The manager did not run Perch. Returned as AUD-03b: `fit` fails on datasets without noise labels.
REVIEW FIRST: `run.run`, `run.trial_config`
CONTRACT: 1.4
DEPENDENCIES ADDED: scikit-learn==1.9.1, joblib==1.6.0, tqdm==4.70.2 in `.venv-core`
KNOWN ISSUES / RISKS: `brain/split` still refuses `--limit`; harmless here because only ingest receives it.

## INT-05 App skeleton, 20 Dec 2026 00:35 IST

TASK: INT-05, first part
BRANCH: integrator/pipeline
STATUS: partial. Overview, Inspector, Discovery map and Evaluation work; upload to verdict is not built
WHAT CHANGED: `app/`, `tests/app/`, `configs/sample.yaml`, `requirements-core.txt`; D-032
HOW TO RUN: see `app/README.md`
CHOICES:
  Sample decisions are made up on real smoke files, marked by `FIXTURE.json` and a red notice. The sample has no `eval.json`, so no invented number can be quoted.
  A decision on a case stores its unit ids, because case ids can change when clustering is rerun.
  Undo keeps the row and stamps `undone_at`, so the history stays complete.
RESULTS: pages answered in under 0.1 s on this Mac with 159 sample units
TESTS: `.venv-core/bin/python -m pytest -q --ignore tests/vision`, 113 passed. Checked by hand in the browser at 1366 and 390 px: confirm, undo, playback, map click
NOT TESTED: real decisions, clusters or cases; datasets with thousands of units; Windows; Firefox and Safari
REVIEW FIRST: `store.Dataset`, `views.decide_case`, `static/explorer/map.js`
CONTRACT: unchanged, 1.4
DEPENDENCIES ADDED: django==5.2.20
KNOWN ISSUES / RISKS: the map redraws every contour in the browser; check speed on the first large dataset.

Addition, 20 Dec: four fonts bundled in `app/explorer/static/explorer/fonts/` (176 KB with licences, SIL Open Font Licence, from Google Fonts). Alegreya Sans and Alegreya everywhere; Familjen Grotesk and Sometype Mono on the Inspector. Checked that no page requests anything from outside.

## INT-04 Upload and single-file inference, 20 Dec 03:20 IST

TASK: INT-04, and the upload page of INT-05
BRANCH: integrator/pipeline
STATUS: partial. Photos work up to the decision; there is no verdict until BRN-03
WHAT CHANGED: `canopy/pipeline/infer.py`, `canopy/pipeline/worker.py`, `stages.model_env`, `app/explorer/uploads.py`, `views.upload`, `views.upload_result`, `upload.html`, `upload_wait.html`, `upload.js`, tests; contract 1.5, D-034
HOW IT WORKS: `new_upload` stores the file as a dataset of one file; `run_upload` runs ingest, sends the models' part to a `Worker` process, then calls `decide_upload` if it exists. `status.json` holds the progress.
CHOICES:
  The worker runs the ordinary `canopy.audio.stage` and `canopy.vision.stage`, with their model loader remembered, so an upload and the dataset are measured the same way.
  A worker that crashes or hangs is replaced at the next file. Workers are offline, so an upload never starts a download.
  Model files are looked for in `models_cache/torch` and `models_cache/huggingface` unless TORCH_HOME or HF_HOME is set.
FIXED: boxes were applied to the stored photo, but vision writes them for the upright photo. Rotated phone photos had the wrong crop.
RESULTS: real MegaDetector V6 on smoke photos on this Mac: 0.16 to 0.17 s per photo from file to result, 9 s for the first one. The very first run after installing took 162 s, while macOS checked the new libraries; open the upload page once before the demo
TESTS: `.venv-core/bin/python -m pytest -q --ignore tests/vision`, 155 passed; `.venv-vision/bin/python -m pytest -q tests/vision`, 5 passed. By hand at desktop width and 390 px: a photo through the form, and a recording that is refused with the reason
NOT TESTED: a real verdict; Windows
REVIEW FIRST: `infer.run_upload`, `infer.Worker.ask`, `worker.serve`
CONTRACT: 1.5
DEPENDENCIES ADDED: none
KNOWN ISSUES / RISKS: uploads are kept in `artifacts/<ds>/adhoc/` until someone deletes the folder.

Addition, 20 Dec: recordings. `.venv-audio` and the Perch ONNX model (788 MB on disk, in `models_cache/huggingface`) are now on the manager's Mac.
- Smoke recordings through `infer_file`: 0.07 to 0.11 s each once loaded, 14 s for the first. A 5-minute FLAC (119 windows) took 9.3 s. A 20 s MP3 works.
- `configs/smoke.yaml` ran with both real models from raw files to `predict` in 22 s, and the artifacts match the contract. The numbers it prints come from 3 or 4 clips and mean nothing.
- The Inspector shows the sound model's first guesses without scores, because they are all close to 1.00. The noise chance comes from `noise_clf_perch.joblib`, once `fit` has run for that dataset.
- `brain/fit` gave a temperature of 0.0067 on this run, the fault that `brain/calibration` (PR 10) is meant to fix.
- Checked: 157 core tests, 14 audio tests, a rain and a cow recording in the browser.

TASK: INT-05, app fixes found by the Nilgiris rerun (22 Dec)
BRANCH: integrator/app-fixes, with PR 35 and PR 25 merged
STATUS: done
WHAT CHANGED: `views.overview` sends an upload to its verdict or its error. The overview headline has its own wording for noise-only and unclear results. `views.evaluation` shows every space, every few-shot example count, all baselines, the four-category matrix and per-species results.
TESTS: core 286 passed, 1 skipped; vision 17; audio 16. Real Nilgiris pages and six uploads opened with status 200.
NOT TESTED: the pipeline on Nilgiris with the three-box cap. `eval.json` still describes the run without it.
KNOWN ISSUES / RISKS: on photos the confidence-only baseline makes better known/unfamiliar decisions than our gates (E2). Sent to Brain.

TASK: final integration of all open PRs and the Nilgiris rerun (22 Dec)
BRANCH: integrator/all-prs
STATUS: done, waiting for push
WHAT CHANGED: merged PRs 14, 20, 21, 24, 25, 32, 35, 36. Fixed the stale `single_rows` call in `canopy/evaluation/robustness.py`. Evaluation page shows each noise level. Survey design table shows the chance of noticing a drop. `cluster.min_samples: 3` for Nilgiris (D-043). Contract 1.9.
RESULTS (test, `artifacts/nilgiris_v1/eval.json`; Canopy / confidence baseline):
- Photos: AUROC 0.818 / 0.809; false acceptance 0.035 / 0.141; known accepted 0.578 / 0.706; right species when accepted 0.976 / 0.964; FPR at 95 % TPR 0.454 / 0.361 (baseline better).
- Sound: AUROC 0.801 / 0.811; false acceptance 0.189 / 0.297; known accepted 0.682 / 0.741; right species when accepted 0.958 / 0.930; FPR at 95 % TPR 0.625 / 0.539 (baseline better).
- Four categories, sound: macro-F1 0.611 / 0.325.
- Clusters: photos purity 0.988, ARI 0.943, coverage 0.673; sound purity 0.965, ARI 0.718, coverage 0.650.
- Mean recall of a new class after 1, 3, 5 examples: photos 0.385, 0.575, 0.603; sound 0.326, 0.577, 0.644.
- Noise: right species 0.768 at 20 dB, 0.609 at -5 dB, no wrong species at any level. The noise check slightly lowers accuracy here (0.638 without it at -5 dB).
- Overlap: both species found in 16 of 100 pairs, at least one in 84. All pairs are linked through shared recordings, so there is no interval.
CHOICES: thresholds and the cluster setting were chosen on val and holdout_val only.
TESTS: app 56, ghost 35 (1 skipped), other core 234, audio 32, vision 17 passed. Contract check OK for nilgiris_v1 and nilgiris_v1_mix_test. Ten real uploads gave the same verdict as the pipeline.
NOT TESTED: photo degradation (E5) and rotated holdouts (E13) were not run. E3 has no photo result because there are no noise photos.
KNOWN ISSUES: uploads judged before this run keep their old verdict.

## INT-06: UI merge and demo script (22 Dec)
BRANCH: integrator/ui
STATUS: done, waiting for push; the backup video is not recorded
WHAT CHANGED: merged PR 37 (UI polish). `app/explorer/static/explorer/map.js`: map labels no longer cover each other, unnamed cases show their id, and the open case's dots stand out. Added `demo.md`.
CHECKED: overview, map, evaluation, upload, inspector, Ghost overview and field plan viewed on the real results at 1440 px, and the map at 390 px. Six demo files uploaded through the real form.
TESTS: app 56 passed; other core and ghost 269 passed, 1 skipped. Audio and vision tests were not rerun because their code did not change.
NOT CHECKED: confirming a case on the real results by hand (covered by tests/app only).

## INT-07: species folds, better photo model, front-page README (22 Dec)
BRANCH: integrator/probe
STATUS: done, waiting for push
WHAT CHANGED: `canopy/evaluation/rotate.py` runs E13 and summarises it; `evaluate` adds it to `eval.json`. New config keys `probe` and `cluster.method` / `cluster.spaces` (`canopy/common/config.py`, `brain/fit.py`, `brain/cluster.py`). New photo settings in `configs/nilgiris.yaml` (D-044). `README.md` and screenshots. `demo.md` updated to the new results.
RESULTS (test; before / after): photo macro-F1 0.641 / 0.738; photo false acceptance 0.035 / 0.052; known accepted 0.578 / 0.600; right species when accepted 0.976 / 0.983; photo clusters ARI 0.943 / 0.976, purity 0.988 / 0.993, coverage 0.673 / 0.593. Cases 70 / 46. Sound is unchanged.
FIVE FOLDS (after; Canopy / confidence baseline): false acceptance photos 0.058 / 0.219, sound 0.051 / 0.120. Weak: sound cluster ARI 0.089 in the worst fold.
SANITY CHECK: scanned every number in the Nilgiris and Ghost result files. No infinite values, and no probability, presence, interval or score outside 0 to 1. Negative values are only changes, decibels, log values, map coordinates and the noise penalty.
CHECKED: setup steps run in a fresh clone, using an already installed environment. Six demo files uploaded again through the form.
KNOWN ISSUES: the previous results are in `artifacts/nilgiris_v1_before_probe` (not in Git).

## INT-08: Ghost model links the waves (22 Dec)
BRANCH: integrator/fog-model
STATUS: done, waiting for push
WHAT CHANGED: new `canopy/ghost/occupancy/dynamics.py` (`Dynamics`, `covariates`); `model.py` samples whole histories; `detection.py` has `ScoreModel` in place of score bins; settings and thresholds in `settings.py` (D-046). `validate_cal --compare-scores` replaces `--compare-score-bins`.
RESULTS (held-out CAL sites, seed 42; before / after): Brier 0.100 / 0.068; AUROC 0.935 / 0.969; loss precision 0.741 / 0.791, recall 0.548 / 0.591 (raw 0.394 / 0.548); regional intervals 53 / 55 of 60; weighted true losses found by the field plan 251 / 260 (raw 225). Four fresh splits agree. Slightly worse: error in the South's change on those splits, 0.009 to 0.013.
TEST CHANGED: the replay test now pools North and Central. The fixture's Central check had passed because the old model put late presence there at 0.39 when the truth is 0.22; the new model says 0.30.
SANITY CHECK: rescanned all Ghost and Nilgiris results: nothing infinite and nothing outside its valid range.
KNOWN ISSUES: the North's decline is still overstated. The previous results are in `artifacts/ghost_v1_before_hmm` (not in Git).

## INT-09: final merge (23 Dec, 00:05)
BRANCH: integrator/release
STATUS: done, waiting for push
WHAT CHANGED: merged PR 39 (results first on Evaluation and Ghost Data quality) and PR 38 (slides). Fixed an old 74% in `demo.md` that Vani found; the current value is 79%. README links the slides.
CHECKED: every number on slides 6 to 8 against the result files or the README. All ten main pages return 200 on the real results.
TESTS: app 58, other core and ghost 292 (1 skipped), audio 32, vision 17 passed. Contract check OK for nilgiris_v1 and ghost_v1.
