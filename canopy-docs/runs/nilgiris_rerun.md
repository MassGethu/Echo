# Nilgiris rerun on main: results and upload check

Reference commit: `aa915b6cb533eb989bba5ef306c8a718ef0687a5`. Branch: `data/nilgiris-rerun`. Dataset: `nilgiris_v1` (public proxy data, unlinked modalities).

## Commands and provenance

All commands ran from `/Users/massgethu/sarvamayam-integrator`. Initial `git status --short` was empty; branch was `integrator/merge-34`. No model code or configuration was changed. Previous six requested result files were copied to `artifacts/nilgiris_v1_prev/`; original embeddings stayed in place.

```sh
git status
git fetch origin && git checkout -b data/nilgiris-rerun origin/main
mkdir -p artifacts/nilgiris_v1_prev
cp artifacts/nilgiris_v1/{eval.json,cases.json,decisions.parquet,predictions.parquet,splits_summary.json,profile.json} artifacts/nilgiris_v1_prev/
.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --available 2>&1 | tee artifacts/nilgiris_v1/logs/rerun_0054.log
for stage in fit predict decide fuse cluster evaluate; do
  .venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --force --stages "$stage"
  .venv-core/bin/python -m canopy.common nilgiris_v1
done
PYTHONPATH=. .venv-core/bin/python /tmp/nilgiris_validate.py
.venv-core/bin/python -m pytest -q tests/test_contract.py
.venv-core/bin/python /tmp/nilgiris_upload_check.py
CANOPY_GHOST_DATASET=ghost_v1 .venv-core/bin/python app/manage.py runserver 8777 --noreload
.venv-core/bin/python /tmp/nilgiris_pages.py
```

Helper scripts and machine-readable evidence remain in `/tmp/nilgiris_*.py` and `/tmp/nilgiris_*.json`; pipeline logs remain under `artifacts/nilgiris_v1/logs/`. Commands requiring writes outside the workspace or localhost/network access used sandbox escalation. No secret was printed.

## Pipeline timings

Run `/tmp/nilgiris_pipeline_initial.json`: started 2026-12-21T19:24:44+00:00, finished 2026-12-21T20:35:12+00:00; runner elapsed 2543.76 seconds; UTC timestamp elapsed 4228 seconds.

| Stage / module | Status | Runner elapsed seconds |
|---|---|---|
| ingest / `canopy.ingest.stage` | up to date | 0.92 |
| profile / `canopy.ingest.profile` | up to date | 0.19 |
| split / `canopy.split.stage` | up to date | 0.2 |
| ecology / `canopy.ecology.stage` | missing | 0.0 |
| audio / `canopy.audio.stage` | up to date | 1.24 |
| vision / `canopy.vision.stage` | done | 2511.67 |
| fit / `canopy.audio.fit` | done | 1.2 |
| fit / `canopy.brain.fit` | done | 1.68 |
| predict / `canopy.brain.predict` | done | 17.65 |
| decide / `canopy.brain.decide` | done | 1.15 |
| fuse / `canopy.brain.fuse` | done | 0.4 |
| cluster / `canopy.brain.cluster` | done | 2.33 |
| evaluate / `canopy.evaluation.stage` | done | 4.86 |

Warnings: ['canopy.ecology.stage does not exist yet (owner: Data)']

Run `/tmp/nilgiris_pipeline_forced.json`: started 2026-12-21T20:35:12+00:00, finished 2026-12-21T20:35:46+00:00; sum of stage wall times 28.86 seconds (validator overhead excluded).

| Stage / module | Status | Runner elapsed seconds |
|---|---|---|
| fit / `canopy.audio.fit` | done | 0.77 |
| fit / `canopy.brain.fit` | done | 1.15 |
| predict / `canopy.brain.predict` | done | 18.19 |
| decide / `canopy.brain.decide` | done | 1.19 |
| fuse / `canopy.brain.fuse` | done | 0.41 |
| cluster / `canopy.brain.cluster` | done | 2.22 |
| evaluate / `canopy.evaluation.stage` | done | 4.93 |

Warnings: []

The runner uses `time.perf_counter`; its elapsed time and the UTC timestamps diverged during the vision pass. `logs/vision_embeddings.json` reports start `2026-12-21T19:24:48+00:00`, finish `2026-12-21T20:34:40+00:00`: **4192 seconds by UTC timestamps**, versus **2508.222 seconds** in its timer. The progress log also jumped during that interval. The cause of the clock gap was not established. The tables retain the actual runner measurements rather than silently treating them as full UTC wall time. Other stages ran without an observed timing gap.

## Cache staleness audit

Compared `git log -1 --format=%ci -- <folder>` with each declared output mtime from `canopy/pipeline/stages.py`. These are pre-refresh measurements (local IST). Folder-wide timestamps are conservative; they do not prove that every module changed.

| Stage | Folder latest commit | Output | Output mtime | Older than code? |
|---|---|---|---|---|
| vision | 2026-12-20 18:53:01 +0530 | image_dets.parquet | 2026-12-20T21:26:22.483475 | False |
| predict | 2026-12-21 20:17:32 +0530 | predictions.parquet | 2026-12-20T21:26:28.150773 | True |
| decide | 2026-12-21 20:17:32 +0530 | decisions.parquet | 2026-12-20T21:26:22.489201 | True |
| fuse | 2026-12-21 20:17:32 +0530 | fused.parquet | 2026-12-20T21:26:27.738202 | True |
| cluster | 2026-12-21 20:17:32 +0530 | clusters.parquet | 2026-12-20T21:26:28.157634 | True |
| cluster | 2026-12-21 20:17:32 +0530 | cases.json | 2026-12-20T21:26:28.129366 | True |
| evaluate | 2026-12-20 18:53:20 +0530 | eval.json | 2026-12-20T21:26:28.130089 | False |

Vision detection cache was newer than its folder commit. `det_threshold` is 0.2. The promised three-box cap is absent from current main: PR #25 is OPEN. E8 already exists in the 20 Dec baseline as well as current main, so it is not a newly added experiment in this comparison. PR #29 (file verdict consensus / clearest animal box) is merged.

## Before / after metrics

Before: git `994345a2f9137f354accc860b8cfe572f67fca3f`, created `2026-12-20T15:53:24.207325+00:00`. After: git `aa915b6cb533eb989bba5ef306c8a718ef0687a5`, created `2026-12-21T20:35:40.085533+00:00`.

Values are copied programmatically from each JSON. Changes are decimal subtraction of the reported values, not newly computed evaluation metrics. **FLAG** means absolute change exceeds 0.05. `null` and missing remain explicit. Rows identify experiment, modality/space, k and baseline. E1/E2/E3 use test/holdout_test; E7 uses routed holdout_test; E8 uses grouped support/query episodes; E9 uses test-side cases. E3 stores confusion matrices rather than per-category rates; no new rates were derived.

| Metric / JSON path | Before (20 Dec) | After | Change |
|---|---|---|---|
| `E1_known_recognition/audio/perch/baseline:closed_set_probe/interval` | {"metric":"accuracy","level":0.95,"low":0.511102564102564,"high":0.8602563700263587,"n_resamples":1000,"n_defined":1000} | {"metric":"accuracy","level":0.95,"low":0.511102564102564,"high":0.8602563700263587,"n_resamples":1000,"n_defined":1000} | — |
| `E1_known_recognition/audio/perch/baseline:closed_set_probe/metrics/accuracy` | 0.7047146401985112 | 0.7047146401985112 | 0E-16 |
| `E1_known_recognition/audio/perch/baseline:closed_set_probe/metrics/confusion_labels` | ["Acridotheres tristis","Centropus sinensis","Dicrurus macrocercus","Halcyon smyrnensis","Oriolus xanthornus","Prinia socialis","Psilopogon haemacephalus","Pycnonotus jocosus","Pycnonotus luteolus"] | ["Acridotheres tristis","Centropus sinensis","Dicrurus macrocercus","Halcyon smyrnensis","Oriolus xanthornus","Prinia socialis","Psilopogon haemacephalus","Pycnonotus jocosus","Pycnonotus luteolus"] | — |
| `E1_known_recognition/audio/perch/baseline:closed_set_probe/metrics/confusion_matrix` | [[64,0,4,3,0,0,0,2,3],[0,4,0,0,0,0,0,0,0],[0,0,7,0,0,0,0,0,0],[0,0,0,7,0,0,0,0,0],[2,0,0,1,34,0,0,0,0],[0,1,4,0,0,47,0,3,9],[0,2,1,23,2,0,0,0,0],[4,0,2,6,0,2,0,120,23],[0,4,0,2,0,0,0,16,1]] | [[64,0,4,3,0,0,0,2,3],[0,4,0,0,0,0,0,0,0],[0,0,7,0,0,0,0,0,0],[0,0,0,7,0,0,0,0,0],[2,0,0,1,34,0,0,0,0],[0,1,4,0,0,47,0,3,9],[0,2,1,23,2,0,0,0,0],[4,0,2,6,0,2,0,120,23],[0,4,0,2,0,0,0,16,1]] | — |
| `E1_known_recognition/audio/perch/baseline:closed_set_probe/metrics/macro_f1` | 0.539821404090109 | 0.539821404090109 | 0E-15 |
| `E1_known_recognition/audio/perch/interval` | {"metric":"accuracy","level":0.95,"low":0.2834218549422336,"high":0.6089589466497324,"n_resamples":1000,"n_defined":1000} | {"metric":"accuracy","level":0.95,"low":0.2834218549422336,"high":0.6089589466497324,"n_resamples":1000,"n_defined":1000} | — |
| `E1_known_recognition/audio/perch/metrics/accuracy` | 0.43672456575682383 | 0.43672456575682383 | 0E-17 |
| `E1_known_recognition/audio/perch/metrics/confusion_labels` | ["Acridotheres tristis","Centropus sinensis","Dicrurus macrocercus","Halcyon smyrnensis","Oriolus xanthornus","Prinia socialis","Psilopogon haemacephalus","Pycnonotus jocosus","Pycnonotus luteolus","__rejected__"] | ["Acridotheres tristis","Centropus sinensis","Dicrurus macrocercus","Halcyon smyrnensis","Oriolus xanthornus","Prinia socialis","Psilopogon haemacephalus","Pycnonotus jocosus","Pycnonotus luteolus","__rejected__"] | — |
| `E1_known_recognition/audio/perch/metrics/confusion_matrix` | [[37,0,0,0,0,0,0,0,0,39],[0,2,0,0,0,0,0,0,0,2],[0,0,7,0,0,0,0,0,0,0],[0,0,0,7,0,0,0,0,0,0],[0,0,0,0,34,0,0,0,0,3],[0,0,0,0,0,27,0,0,0,37],[0,0,0,0,0,0,0,0,0,28],[0,0,0,0,0,0,0,62,10,85],[0,0,0,0,0,0,0,0,0,23],[0,0,0,0,0,0,0,0,0,0]] | [[37,0,0,0,0,0,0,0,0,39],[0,2,0,0,0,0,0,0,0,2],[0,0,7,0,0,0,0,0,0,0],[0,0,0,7,0,0,0,0,0,0],[0,0,0,0,34,0,0,0,0,3],[0,0,0,0,0,27,0,0,0,37],[0,0,0,0,0,0,0,0,0,28],[0,0,0,0,0,0,0,62,10,85],[0,0,0,0,0,0,0,0,0,23],[0,0,0,0,0,0,0,0,0,0]] | — |
| `E1_known_recognition/audio/perch/metrics/macro_f1` | 0.604321893471752 | 0.604321893471752 | 0E-15 |
| `E1_known_recognition/audio/perch/n` | 403 | 403 | 0 |
| `E1_known_recognition/audio/perch/n_groups` | 23 | 23 | 0 |
| `E1_known_recognition/audio/perch/status` | "available" | "available" | — |
| `E1_known_recognition/image/bioclip/baseline:closed_set_probe/interval` | {"metric":"accuracy","level":0.95,"low":0.6352049446900047,"high":0.718805496145401,"n_resamples":1000,"n_defined":1000} | {"metric":"accuracy","level":0.95,"low":0.6352049446900047,"high":0.718805496145401,"n_resamples":1000,"n_defined":1000} | — |
| `E1_known_recognition/image/bioclip/baseline:closed_set_probe/metrics/accuracy` | 0.6760048721071864 | 0.6760048721071864 | 0E-16 |
| `E1_known_recognition/image/bioclip/baseline:closed_set_probe/metrics/confusion_labels` | ["Acridotheres fuscus","Acridotheres tristis","Acritillas indica","Axis axis","Bos frontalis","Centropus sinensis","Clinotarsus curtipes","Cyornis tickelliae","Dicrurus macrocercus","Dinopium benghalense","Elephas maximus","Ghatixalus variabilis","Halcyon smyrnensis","Hemitragus hylocrius","Melursus ursinus","Merops orientalis","Micrixalus saxicola","Motacilla maderaspatensis","Muntiacus muntjak","Oriolus xanthornus","Panthera pardus","Panthera tigris","Pedostibes tuberculosus","Prinia socialis","Pseudophilautus wynaadensis","Psilopogon haemacephalus","Pycnonotus jocosus","Pycnonotus luteolus","Raorchestes akroparallagi","Raorchestes anili","Raorchestes ochlandrae","Raorchestes ponmudi","Rhacophorus lateralis","Rhacophorus malabaricus","Rusa unicolor","Saxicola caprata","Semnopithecus hypoleucos","Semnopithecus johnii","Semnopithecus priam","Spilornis cheela"] | ["Acridotheres fuscus","Acridotheres tristis","Acritillas indica","Axis axis","Bos frontalis","Centropus sinensis","Clinotarsus curtipes","Cyornis tickelliae","Dicrurus macrocercus","Dinopium benghalense","Elephas maximus","Ghatixalus variabilis","Halcyon smyrnensis","Hemitragus hylocrius","Melursus ursinus","Merops orientalis","Micrixalus saxicola","Motacilla maderaspatensis","Muntiacus muntjak","Oriolus xanthornus","Panthera pardus","Panthera tigris","Pedostibes tuberculosus","Prinia socialis","Pseudophilautus wynaadensis","Psilopogon haemacephalus","Pycnonotus jocosus","Pycnonotus luteolus","Raorchestes akroparallagi","Raorchestes anili","Raorchestes ochlandrae","Raorchestes ponmudi","Rhacophorus lateralis","Rhacophorus malabaricus","Rusa unicolor","Saxicola caprata","Semnopithecus hypoleucos","Semnopithecus johnii","Semnopithecus priam","Spilornis cheela"] | — |
| `E1_known_recognition/image/bioclip/baseline:closed_set_probe/metrics/confusion_matrix` | [[35,2,0,2,1,3,1,0,1,6,1,0,1,3,0,0,0,2,0,1,0,0,0,0,0,3,0,1,0,0,0,0,0,0,1,1,0,0,0,2],[2,15,0,0,0,0,1,0,0,0,1,0,1,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0],[0,0,46,0,0,0,1,0,0,1,1,0,0,1,0,0,0,0,0,7,0,0,0,0,1,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0],[0,0,1,77,6,1,5,0,0,1,12,0,0,2,0,0,0,2,2,1,0,1,0,1,0,0,0,0,0,0,0,0,0,0,22,0,0,0,1,0],[1,0,0,0,57,0,3,0,0,0,11,0,0,1,0,0,0,0,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0],[0,0,0,0,0,14,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],[1,0,0,0,1,0,64,0,0,0,1,0,1,0,0,0,0,7,0,2,0,0,0,0,2,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0],[0,0,3,0,0,0,4,34,0,0,0,0,0,0,0,0,0,0,0,7,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],[1,1,0,0,0,1,1,0,27,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,1,0,0,0,0,0,0,0,0,0,0,0,0,0],[0,0,1,0,0,2,1,0,1,36,1,0,0,0,0,1,0,0,0,11,0,0,0,1,0,0,0,0,0,0,0,0,0,1,0,0,0,1,0,0],[0,0,0,1,1,0,0,0,0,0,36,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,1,0],[0,0,0,0,0,0,6,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4,0,0,0,0,0,0,0,0,0,3,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,2,1,0,21,0,0,0,0,0,0,9,0,0,0,0,1,1,4,1,0,0,0,0,0,2,1,0,0,0,0,0],[0,0,0,0,6,0,1,0,0,0,0,0,0,21,0,0,0,1,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,4,0,0,0,0,0,0],[1,0,0,0,4,0,0,0,0,2,1,0,0,0,4,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0],[0,0,1,0,0,0,0,1,0,1,1,0,0,0,0,40,0,0,0,2,0,0,0,3,0,0,0,2,1,0,0,0,0,1,0,0,0,0,2,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],[1,0,0,0,0,0,1,0,0,1,2,0,0,0,0,0,0,17,0,2,0,0,0,1,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0],[2,0,1,0,3,0,0,0,1,0,0,0,0,0,0,0,0,0,0,33,0,0,0,0,2,1,1,0,0,0,0,0,0,2,0,0,0,1,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,12,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,19,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,29,0,2,0,0,0,0,0,0,0,0,4,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,24,0,0,0,0,2,0,0,0,1,0,0,0,0,0,0,1],[2,0,0,0,0,0,21,0,0,1,0,0,0,0,0,0,0,1,0,0,0,0,1,0,38,0,0,0,2,0,0,0,0,2,0,0,0,0,0,0],[0,0,0,0,0,0,1,0,2,0,0,0,0,0,0,0,0,1,0,0,0,0,0,1,0,22,5,0,0,0,0,0,0,0,0,0,1,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,28,0,0,0,0,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,3,0,0,0,0,0,0,0,0,0,5,0,0,0,0,1,5,0,39,0,0,0,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,1,0,0,0,0,0,0,1,0,0,0,0,1,0,0,0,0,0,0,5,0,0,0,46,0,0,0,1,3,1,0,0,0,0,0],[0,0,0,0,1,0,1,0,0,0,0,0,1,0,0,0,0,0,0,1,0,0,1,0,5,0,0,0,1,0,0,5,0,0,1,0,0,0,0,0],[0,0,0,0,0,0,2,0,0,2,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,6,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,1,0,0,0,1,0,0,17,1,1,0,0,0,0,0,0],[0,0,0,0,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,1,0,0,0,53,5,0,0,0,0,0,1],[0,1,0,0,0,0,6,0,0,0,1,0,0,2,0,0,0,1,0,1,0,0,0,0,0,0,0,0,2,0,0,0,1,37,0,0,0,0,0,0],[1,0,0,2,5,0,4,1,0,0,5,0,0,5,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,30,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,1,0,0,0,3,0,0,0,0,0,0,0,0,1,1,0,30,0,0,0,2],[0,0,1,2,2,0,2,0,0,6,1,0,0,3,0,0,0,1,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,3,0,14,2,9,0],[0,0,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,30,0,0],[0,0,0,1,1,1,2,0,0,1,8,0,0,0,0,0,0,1,0,4,0,0,0,0,0,1,0,0,0,0,0,0,0,0,2,0,3,0,35,0],[0,0,3,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,16]] | [[35,2,0,2,1,3,1,0,1,6,1,0,1,3,0,0,0,2,0,1,0,0,0,0,0,3,0,1,0,0,0,0,0,0,1,1,0,0,0,2],[2,15,0,0,0,0,1,0,0,0,1,0,1,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0],[0,0,46,0,0,0,1,0,0,1,1,0,0,1,0,0,0,0,0,7,0,0,0,0,1,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0],[0,0,1,77,6,1,5,0,0,1,12,0,0,2,0,0,0,2,2,1,0,1,0,1,0,0,0,0,0,0,0,0,0,0,22,0,0,0,1,0],[1,0,0,0,57,0,3,0,0,0,11,0,0,1,0,0,0,0,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0],[0,0,0,0,0,14,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],[1,0,0,0,1,0,64,0,0,0,1,0,1,0,0,0,0,7,0,2,0,0,0,0,2,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0],[0,0,3,0,0,0,4,34,0,0,0,0,0,0,0,0,0,0,0,7,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],[1,1,0,0,0,1,1,0,27,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,1,0,0,0,0,0,0,0,0,0,0,0,0,0],[0,0,1,0,0,2,1,0,1,36,1,0,0,0,0,1,0,0,0,11,0,0,0,1,0,0,0,0,0,0,0,0,0,1,0,0,0,1,0,0],[0,0,0,1,1,0,0,0,0,0,36,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,1,0],[0,0,0,0,0,0,6,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4,0,0,0,0,0,0,0,0,0,3,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,2,1,0,21,0,0,0,0,0,0,9,0,0,0,0,1,1,4,1,0,0,0,0,0,2,1,0,0,0,0,0],[0,0,0,0,6,0,1,0,0,0,0,0,0,21,0,0,0,1,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,4,0,0,0,0,0,0],[1,0,0,0,4,0,0,0,0,2,1,0,0,0,4,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0],[0,0,1,0,0,0,0,1,0,1,1,0,0,0,0,40,0,0,0,2,0,0,0,3,0,0,0,2,1,0,0,0,0,1,0,0,0,0,2,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],[1,0,0,0,0,0,1,0,0,1,2,0,0,0,0,0,0,17,0,2,0,0,0,1,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0],[2,0,1,0,3,0,0,0,1,0,0,0,0,0,0,0,0,0,0,33,0,0,0,0,2,1,1,0,0,0,0,0,0,2,0,0,0,1,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,12,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,19,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,29,0,2,0,0,0,0,0,0,0,0,4,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,24,0,0,0,0,2,0,0,0,1,0,0,0,0,0,0,1],[2,0,0,0,0,0,21,0,0,1,0,0,0,0,0,0,0,1,0,0,0,0,1,0,38,0,0,0,2,0,0,0,0,2,0,0,0,0,0,0],[0,0,0,0,0,0,1,0,2,0,0,0,0,0,0,0,0,1,0,0,0,0,0,1,0,22,5,0,0,0,0,0,0,0,0,0,1,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,28,0,0,0,0,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,3,0,0,0,0,0,0,0,0,0,5,0,0,0,0,1,5,0,39,0,0,0,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,1,0,0,0,0,0,0,1,0,0,0,0,1,0,0,0,0,0,0,5,0,0,0,46,0,0,0,1,3,1,0,0,0,0,0],[0,0,0,0,1,0,1,0,0,0,0,0,1,0,0,0,0,0,0,1,0,0,1,0,5,0,0,0,1,0,0,5,0,0,1,0,0,0,0,0],[0,0,0,0,0,0,2,0,0,2,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,6,0,0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,1,0,0,0,1,0,0,17,1,1,0,0,0,0,0,0],[0,0,0,0,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,1,0,0,0,53,5,0,0,0,0,0,1],[0,1,0,0,0,0,6,0,0,0,1,0,0,2,0,0,0,1,0,1,0,0,0,0,0,0,0,0,2,0,0,0,1,37,0,0,0,0,0,0],[1,0,0,2,5,0,4,1,0,0,5,0,0,5,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,30,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,1,0,0,0,3,0,0,0,0,0,0,0,0,1,1,0,30,0,0,0,2],[0,0,1,2,2,0,2,0,0,6,1,0,0,3,0,0,0,1,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,3,0,14,2,9,0],[0,0,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,30,0,0],[0,0,0,1,1,1,2,0,0,1,8,0,0,0,0,0,0,1,0,4,0,0,0,0,0,1,0,0,0,0,0,0,0,0,2,0,3,0,35,0],[0,0,3,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,16]] | — |
| `E1_known_recognition/image/bioclip/baseline:closed_set_probe/metrics/macro_f1` | 0.6509281878818282 | 0.6509281878818282 | 0E-16 |
| `E1_known_recognition/image/bioclip/interval` | {"metric":"accuracy","level":0.95,"low":0.3627763200421869,"high":0.4522705053037134,"n_resamples":1000,"n_defined":1000} | {"metric":"accuracy","level":0.95,"low":0.3627763200421869,"high":0.4522705053037134,"n_resamples":1000,"n_defined":1000} | — |
| `E1_known_recognition/image/bioclip/metrics/accuracy` | 0.4062119366626066 | 0.4062119366626066 | 0E-16 |
| `E1_known_recognition/image/bioclip/metrics/confusion_labels` | ["Acridotheres fuscus","Acridotheres tristis","Acritillas indica","Axis axis","Bos frontalis","Centropus sinensis","Clinotarsus curtipes","Cyornis tickelliae","Dicrurus macrocercus","Dinopium benghalense","Elephas maximus","Ghatixalus variabilis","Halcyon smyrnensis","Hemitragus hylocrius","Melursus ursinus","Merops orientalis","Micrixalus saxicola","Motacilla maderaspatensis","Muntiacus muntjak","Oriolus xanthornus","Panthera pardus","Panthera tigris","Pedostibes tuberculosus","Prinia socialis","Pseudophilautus wynaadensis","Psilopogon haemacephalus","Pycnonotus jocosus","Pycnonotus luteolus","Raorchestes akroparallagi","Raorchestes anili","Raorchestes ochlandrae","Raorchestes ponmudi","Rhacophorus lateralis","Rhacophorus malabaricus","Rusa unicolor","Saxicola caprata","Semnopithecus hypoleucos","Semnopithecus johnii","Semnopithecus priam","Spilornis cheela","__rejected__"] | ["Acridotheres fuscus","Acridotheres tristis","Acritillas indica","Axis axis","Bos frontalis","Centropus sinensis","Clinotarsus curtipes","Cyornis tickelliae","Dicrurus macrocercus","Dinopium benghalense","Elephas maximus","Ghatixalus variabilis","Halcyon smyrnensis","Hemitragus hylocrius","Melursus ursinus","Merops orientalis","Micrixalus saxicola","Motacilla maderaspatensis","Muntiacus muntjak","Oriolus xanthornus","Panthera pardus","Panthera tigris","Pedostibes tuberculosus","Prinia socialis","Pseudophilautus wynaadensis","Psilopogon haemacephalus","Pycnonotus jocosus","Pycnonotus luteolus","Raorchestes akroparallagi","Raorchestes anili","Raorchestes ochlandrae","Raorchestes ponmudi","Rhacophorus lateralis","Rhacophorus malabaricus","Rusa unicolor","Saxicola caprata","Semnopithecus hypoleucos","Semnopithecus johnii","Semnopithecus priam","Spilornis cheela","__rejected__"] | — |
| `E1_known_recognition/image/bioclip/metrics/confusion_matrix` | [[16,0,0,2,1,1,1,0,0,3,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,41],[0,11,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,9],[0,0,27,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,29],[0,0,0,71,5,1,0,0,0,0,6,0,0,0,0,0,0,1,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,17,0,0,0,0,0,33],[0,0,0,0,44,0,0,0,0,0,8,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,23],[0,0,0,0,0,13,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],[0,0,0,0,1,0,11,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,67],[0,0,2,0,0,0,0,21,0,0,0,0,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,24],[0,0,0,0,0,1,0,0,15,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,19],[0,0,0,0,0,1,0,0,1,21,1,0,0,0,0,1,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,30],[0,0,0,1,0,0,0,0,0,0,28,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,13],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,12],[0,0,0,0,0,0,0,0,0,1,1,0,14,0,0,0,0,0,0,2,0,0,0,0,0,0,3,1,0,0,0,0,0,0,1,0,0,0,0,0,20],[0,0,0,0,6,0,0,0,0,0,0,0,0,11,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,16],[0,0,0,0,2,0,0,0,0,1,0,0,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,7],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,28,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,25],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,18],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0],[1,0,0,0,1,0,0,0,1,0,0,0,0,0,0,0,0,0,0,16,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,27],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,9,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,15,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,12,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,26],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,21,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,7],[2,0,0,0,0,0,3,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,11,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,51],[0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,13,0,0,0,0,0,0,0,0,0,0,1,0,0,0,17],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,14,0,0,0,0,0,0,0,0,0,0,0,0,0,14],[0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,27,0,0,0,0,0,0,0,0,0,0,0,0,24],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,1,0,0,0,14,0,0,0,0,0,1,0,0,0,0,0,42],[0,0,0,0,0,0,1,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,3,0,0,1,0,0,0,0,0,11],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,3,0,0,0,0,0,0,0,0,0,8],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,0,0,0,0,0,0,0,0,14],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,34,0,0,0,0,0,0,0,30],[0,0,0,0,0,0,2,0,0,0,1,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,14,0,0,0,0,0,0,33],[0,0,0,0,3,0,0,0,0,0,1,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,23,0,0,0,0,0,27],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,0,0,0,0,31],[0,0,0,2,1,0,1,0,0,3,1,0,0,2,0,0,0,1,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,0,8,0,4,0,22],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,24,0,0,8],[0,0,0,1,1,1,0,0,0,1,4,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,30,0,22],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,13,7],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]] | [[16,0,0,2,1,1,1,0,0,3,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,41],[0,11,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,9],[0,0,27,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,29],[0,0,0,71,5,1,0,0,0,0,6,0,0,0,0,0,0,1,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,17,0,0,0,0,0,33],[0,0,0,0,44,0,0,0,0,0,8,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,23],[0,0,0,0,0,13,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],[0,0,0,0,1,0,11,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,67],[0,0,2,0,0,0,0,21,0,0,0,0,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,24],[0,0,0,0,0,1,0,0,15,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,19],[0,0,0,0,0,1,0,0,1,21,1,0,0,0,0,1,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,30],[0,0,0,1,0,0,0,0,0,0,28,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,13],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,12],[0,0,0,0,0,0,0,0,0,1,1,0,14,0,0,0,0,0,0,2,0,0,0,0,0,0,3,1,0,0,0,0,0,0,1,0,0,0,0,0,20],[0,0,0,0,6,0,0,0,0,0,0,0,0,11,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,16],[0,0,0,0,2,0,0,0,0,1,0,0,0,0,3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,7],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,28,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,25],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,18],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0],[1,0,0,0,1,0,0,0,1,0,0,0,0,0,0,0,0,0,0,16,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,27],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,9,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,15,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,4],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,12,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,26],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,21,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,7],[2,0,0,0,0,0,3,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,11,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,51],[0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,13,0,0,0,0,0,0,0,0,0,0,1,0,0,0,17],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,14,0,0,0,0,0,0,0,0,0,0,0,0,0,14],[0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,27,0,0,0,0,0,0,0,0,0,0,0,0,24],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,1,0,0,0,14,0,0,0,0,0,1,0,0,0,0,0,42],[0,0,0,0,0,0,1,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,3,0,0,1,0,0,0,0,0,11],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,3,0,0,0,0,0,0,0,0,0,8],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,0,0,0,0,0,0,0,0,14],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,34,0,0,0,0,0,0,0,30],[0,0,0,0,0,0,2,0,0,0,1,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,14,0,0,0,0,0,0,33],[0,0,0,0,3,0,0,0,0,0,1,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,23,0,0,0,0,0,27],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,8,0,0,0,0,31],[0,0,0,2,1,0,1,0,0,3,1,0,0,2,0,0,0,1,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,0,8,0,4,0,22],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,24,0,0,8],[0,0,0,1,1,1,0,0,0,1,4,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,30,0,22],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,13,7],[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]] | — |
| `E1_known_recognition/image/bioclip/metrics/macro_f1` | 0.5173990509008218 | 0.5173990509008218 | 0E-16 |
| `E1_known_recognition/image/bioclip/n` | 1642 | 1642 | 0 |
| `E1_known_recognition/image/bioclip/n_groups` | 331 | 331 | 0 |
| `E1_known_recognition/image/bioclip/status` | "available" | "available" | — |
| `E2_unknown_detection/audio/perch/baseline:max_softmax_probability/interval` | {"metric":"auroc","level":0.95,"low":0.626773133745122,"high":0.8552391613404351,"n_resamples":1000,"n_defined":1000} | {"metric":"auroc","level":0.95,"low":0.626773133745122,"high":0.8552391613404351,"n_resamples":1000,"n_defined":1000} | — |
| `E2_unknown_detection/audio/perch/baseline:max_softmax_probability/metrics/auroc` | 0.7510876943106076 | 0.7510876943106076 | 0E-16 |
| `E2_unknown_detection/audio/perch/baseline:max_softmax_probability/metrics/f1` | 0.7285861713106295 | 0.7285861713106295 | 0E-16 |
| `E2_unknown_detection/audio/perch/baseline:max_softmax_probability/metrics/false_acceptance_rate` | 0.2085201793721973 | 0.2085201793721973 | 0E-16 |
| `E2_unknown_detection/audio/perch/baseline:max_softmax_probability/metrics/fpr_at_95_tpr` | 0.6029776674937966 | 0.6029776674937966 | 0E-16 |
| `E2_unknown_detection/audio/perch/baseline:max_softmax_probability/metrics/known_accuracy_after_rejection` | 0.944206008583691 | 0.944206008583691 | 0E-15 |
| `E2_unknown_detection/audio/perch/baseline:max_softmax_probability/metrics/known_coverage` | 0.5781637717121588 | 0.5781637717121588 | 0E-16 |
| `E2_unknown_detection/audio/perch/baseline:max_softmax_probability/metrics/precision` | 0.6749521988527725 | 0.6749521988527725 | 0E-16 |
| `E2_unknown_detection/audio/perch/baseline:max_softmax_probability/metrics/recall` | 0.7914798206278026 | 0.7914798206278026 | 0E-16 |
| `E2_unknown_detection/audio/perch/interval` | {"metric":"auroc","level":0.95,"low":0.6803317056067522,"high":0.9048153541436826,"n_resamples":1000,"n_defined":1000} | {"metric":"auroc","level":0.95,"low":0.6803317056067522,"high":0.9048153541436826,"n_resamples":1000,"n_defined":1000} | — |
| `E2_unknown_detection/audio/perch/metrics/auroc` | 0.7937998642468482 | 0.7937998642468482 | 0E-16 |
| `E2_unknown_detection/audio/perch/metrics/f1` | 0.7953667953667953 | 0.7953667953667953 | 0E-16 |
| `E2_unknown_detection/audio/perch/metrics/false_acceptance_rate` | 0.04484304932735426 | 0.04484304932735426 | 0E-17 |
| `E2_unknown_detection/audio/perch/metrics/fpr_at_95_tpr` | 0.47642679900744417 | 0.47642679900744417 | 0E-17 |
| `E2_unknown_detection/audio/perch/metrics/known_accuracy_after_rejection` | 0.946236559139785 | 0.946236559139785 | 0E-15 |
| `E2_unknown_detection/audio/perch/metrics/known_coverage` | 0.46153846153846156 | 0.46153846153846156 | 0E-17 |
| `E2_unknown_detection/audio/perch/metrics/precision` | 0.6983050847457627 | 0.6983050847457627 | 0E-16 |
| `E2_unknown_detection/audio/perch/metrics/recall` | 0.9237668161434978 | 0.9237668161434978 | 0E-16 |
| `E2_unknown_detection/audio/perch/n` | 849 | 849 | 0 |
| `E2_unknown_detection/audio/perch/n_groups` | 57 | 57 | 0 |
| `E2_unknown_detection/audio/perch/status` | "available" | "available" | — |
| `E2_unknown_detection/image/bioclip/baseline:max_softmax_probability/interval` | {"metric":"auroc","level":0.95,"low":0.7006452871731141,"high":0.768864654297486,"n_resamples":1000,"n_defined":1000} | {"metric":"auroc","level":0.95,"low":0.7006439932360915,"high":0.7688645948609738,"n_resamples":1000,"n_defined":1000} | changed |
| `E2_unknown_detection/image/bioclip/baseline:max_softmax_probability/metrics/auroc` | 0.7340497408664509 | 0.7340486395763998 | -0.0000011012900511 |
| `E2_unknown_detection/image/bioclip/baseline:max_softmax_probability/metrics/f1` | 0.7937447168216399 | 0.7937447168216399 | 0E-16 |
| `E2_unknown_detection/image/bioclip/baseline:max_softmax_probability/metrics/false_acceptance_rate` | 0.15099457504520797 | 0.15099457504520797 | 0E-17 |
| `E2_unknown_detection/image/bioclip/baseline:max_softmax_probability/metrics/fpr_at_95_tpr` | 0.4701583434835566 | 0.4701583434835566 | 0E-16 |
| `E2_unknown_detection/image/bioclip/baseline:max_softmax_probability/metrics/known_accuracy_after_rejection` | 0.953 | 0.953 | 0.000 |
| `E2_unknown_detection/image/bioclip/baseline:max_softmax_probability/metrics/known_coverage` | 0.6090133982947625 | 0.6090133982947625 | 0E-16 |
| `E2_unknown_detection/image/bioclip/baseline:max_softmax_probability/metrics/precision` | 0.7452380952380953 | 0.7452380952380953 | 0E-16 |
| `E2_unknown_detection/image/bioclip/baseline:max_softmax_probability/metrics/recall` | 0.849005424954792 | 0.849005424954792 | 0E-15 |
| `E2_unknown_detection/image/bioclip/interval` | {"metric":"auroc","level":0.95,"low":0.7206863673780177,"high":0.8093001034582804,"n_resamples":1000,"n_defined":1000} | {"metric":"auroc","level":0.95,"low":0.7206868927971576,"high":0.80929980856007,"n_resamples":1000,"n_defined":1000} | changed |
| `E2_unknown_detection/image/bioclip/metrics/auroc` | 0.7664367540136516 | 0.7664367540136516 | 0E-16 |
| `E2_unknown_detection/image/bioclip/metrics/f1` | 0.7027522935779816 | 0.7027522935779816 | 0E-16 |
| `E2_unknown_detection/image/bioclip/metrics/false_acceptance_rate` | 0.17314647377938516 | 0.17314647377938516 | 0E-17 |
| `E2_unknown_detection/image/bioclip/metrics/fpr_at_95_tpr` | 0.6096224116930572 | 0.6096224116930572 | 0E-16 |
| `E2_unknown_detection/image/bioclip/metrics/known_accuracy_after_rejection` | 0.8084848484848485 | 0.8084848484848485 | 0E-16 |
| `E2_unknown_detection/image/bioclip/metrics/known_coverage` | 0.502436053593179 | 0.502436053593179 | 0E-15 |
| `E2_unknown_detection/image/bioclip/metrics/precision` | 0.7132216014897579 | 0.7132216014897579 | 0E-16 |
| `E2_unknown_detection/image/bioclip/metrics/recall` | 0.6925858951175407 | 0.6925858951175407 | 0E-16 |
| `E2_unknown_detection/image/bioclip/n` | 3854 | 3854 | 0 |
| `E2_unknown_detection/image/bioclip/n_groups` | 832 | 832 | 0 |
| `E2_unknown_detection/image/bioclip/status` | "available" | "available" | — |
| `E3_four_category/audio/perch/baseline:msp_only/interval` | {"metric":"macro_f1","level":0.95,"low":0.2377392805772105,"high":0.3402056217244178,"n_resamples":1000,"n_defined":1000} | {"metric":"macro_f1","level":0.95,"low":0.2377392805772105,"high":0.3402056217244178,"n_resamples":1000,"n_defined":1000} | — |
| `E3_four_category/audio/perch/baseline:msp_only/metrics/confusion_labels` | ["KNOWN","UNFAMILIAR","NOISE","AMBIGUOUS"] | ["KNOWN","UNFAMILIAR","NOISE","AMBIGUOUS"] | — |
| `E3_four_category/audio/perch/baseline:msp_only/metrics/confusion_matrix` | [[233,170,0,0],[93,353,0,0],[30,204,0,0],[0,0,0,0]] | [[233,170,0,0],[93,353,0,0],[30,204,0,0],[0,0,0,0]] | — |
| `E3_four_category/audio/perch/baseline:msp_only/metrics/macro_f1` | 0.2953964194373402 | 0.2953964194373402 | 0E-16 |
| `E3_four_category/audio/perch/baseline:msp_only/metrics/misidentified_known` | 13 | 13 | 0 |
| `E3_four_category/audio/perch/interval` | {"metric":"macro_f1","level":0.95,"low":0.533201774305445,"high":0.6441184841097399,"n_resamples":1000,"n_defined":1000} | {"metric":"macro_f1","level":0.95,"low":0.533201774305445,"high":0.6441184841097399,"n_resamples":1000,"n_defined":1000} | — |
| `E3_four_category/audio/perch/metrics/confusion_labels` | ["KNOWN","UNFAMILIAR","NOISE","AMBIGUOUS"] | ["KNOWN","UNFAMILIAR","NOISE","AMBIGUOUS"] | — |
| `E3_four_category/audio/perch/metrics/confusion_matrix` | [[186,178,0,39],[20,412,1,13],[0,1,233,0],[0,0,0,0]] | [[186,178,0,39],[20,412,1,13],[0,1,233,0],[0,0,0,0]] | — |
| `E3_four_category/audio/perch/metrics/macro_f1` | 0.5920807546975538 | 0.5920807546975538 | 0E-16 |
| `E3_four_category/audio/perch/metrics/misidentified_known` | 10 | 10 | 0 |
| `E3_four_category/audio/perch/n` | 1083 | 1083 | 0 |
| `E3_four_category/audio/perch/n_groups` | 229 | 229 | 0 |
| `E3_four_category/audio/perch/status` | "available" | "available" | — |
| `E3_four_category/image/bioclip/interval` | null | null | — |
| `E3_four_category/image/bioclip/n` | 0 | 0 | 0 |
| `E3_four_category/image/bioclip/n_groups` | 0 | 0 | 0 |
| `E3_four_category/image/bioclip/status` | "unavailable" | "unavailable" | — |
| `E7_clustering/bioclip/baseline:oracle_kmeans/interval` | {"metric":"ari","level":0.95,"low":0.3457712063404975,"high":0.44384831420640153,"n_resamples":1000,"n_defined":1000} | {"metric":"ari","level":0.95,"low":0.3457712063404975,"high":0.44384831420640153,"n_resamples":1000,"n_defined":1000} | — |
| `E7_clustering/bioclip/baseline:oracle_kmeans/metrics/ari` | 0.38155865697523184 | 0.38155865697523184 | 0E-17 |
| `E7_clustering/bioclip/baseline:oracle_kmeans/metrics/coverage` | 1.0 | 1.0 | 0.0 |
| `E7_clustering/bioclip/baseline:oracle_kmeans/metrics/n_clusters` | 10 | 10 | 0 |
| `E7_clustering/bioclip/baseline:oracle_kmeans/metrics/n_species` | 10 | 10 | 0 |
| `E7_clustering/bioclip/baseline:oracle_kmeans/metrics/nmi` | 0.5760105743451971 | 0.5760105743451971 | 0E-16 |
| `E7_clustering/bioclip/baseline:oracle_kmeans/metrics/purity` | 0.608355091383812 | 0.608355091383812 | 0E-15 |
| `E7_clustering/bioclip/interval` | {"metric":"ari","level":0.95,"low":0.8450801601208997,"high":0.9433782304109319,"n_resamples":1000,"n_defined":1000} | {"metric":"ari","level":0.95,"low":0.8450801601208997,"high":0.9433782304109319,"n_resamples":1000,"n_defined":1000} | — |
| `E7_clustering/bioclip/metrics/ari` | 0.8959861131135327 | 0.8959861131135327 | 0E-16 |
| `E7_clustering/bioclip/metrics/coverage` | 0.5032637075718016 | 0.5032637075718016 | 0E-16 |
| `E7_clustering/bioclip/metrics/n_clusters` | 27 | 27 | 0 |
| `E7_clustering/bioclip/metrics/n_species` | 10 | 10 | 0 |
| `E7_clustering/bioclip/metrics/nmi` | 0.9029937947135707 | 0.9029937947135707 | 0E-16 |
| `E7_clustering/bioclip/metrics/purity` | 0.9844357976653697 | 0.9844357976653697 | 0E-16 |
| `E7_clustering/bioclip/n` | 1532 | 1532 | 0 |
| `E7_clustering/bioclip/n_groups` | 458 | 458 | 0 |
| `E7_clustering/bioclip/status` | "available" | "available" | — |
| `E7_clustering/perch/baseline:oracle_kmeans/interval` | {"metric":"ari","level":0.95,"low":0.8685761621004842,"high":0.9819057958993457,"n_resamples":1000,"n_defined":1000} | {"metric":"ari","level":0.95,"low":0.8685761621004842,"high":0.9819057958993457,"n_resamples":1000,"n_defined":1000} | — |
| `E7_clustering/perch/baseline:oracle_kmeans/metrics/ari` | 0.9330305734521223 | 0.9330305734521223 | 0E-16 |
| `E7_clustering/perch/baseline:oracle_kmeans/metrics/coverage` | 1.0 | 1.0 | 0.0 |
| `E7_clustering/perch/baseline:oracle_kmeans/metrics/n_clusters` | 2 | 2 | 0 |
| `E7_clustering/perch/baseline:oracle_kmeans/metrics/n_species` | 2 | 2 | 0 |
| `E7_clustering/perch/baseline:oracle_kmeans/metrics/nmi` | 0.8921976236719525 | 0.8921976236719525 | 0E-16 |
| `E7_clustering/perch/baseline:oracle_kmeans/metrics/purity` | 0.9830097087378641 | 0.9830097087378641 | 0E-16 |
| `E7_clustering/perch/interval` | {"metric":"ari","level":0.95,"low":0.5257201296014515,"high":1.0,"n_resamples":1000,"n_defined":1000} | {"metric":"ari","level":0.95,"low":0.5257201296014515,"high":1.0,"n_resamples":1000,"n_defined":1000} | — |
| `E7_clustering/perch/metrics/ari` | 0.8476442758765886 | 0.8476442758765886 | 0E-16 |
| `E7_clustering/perch/metrics/coverage` | 0.7402912621359223 | 0.7402912621359223 | 0E-16 |
| `E7_clustering/perch/metrics/n_clusters` | 3 | 3 | 0 |
| `E7_clustering/perch/metrics/n_species` | 2 | 2 | 0 |
| `E7_clustering/perch/metrics/nmi` | 0.8585276722467002 | 0.8585276722467002 | 0E-16 |
| `E7_clustering/perch/metrics/purity` | 1.0 | 1.0 | 0.0 |
| `E7_clustering/perch/n` | 412 | 412 | 0 |
| `E7_clustering/perch/n_groups` | 34 | 34 | 0 |
| `E7_clustering/perch/status` | "available" | "available" | — |
| `E8_fewshot/audio/perch/k=1/baseline:no_new_class/interval` | {"metric":"query_accuracy","level":0.95,"low":0.3833263557109787,"high":0.5442868636165823,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.3833263557109787,"high":0.5442868636165823,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/audio/perch/k=1/baseline:no_new_class/metrics/known_accuracy` | 0.43672456575682383 | 0.43672456575682383 | 0E-17 |
| `E8_fewshot/audio/perch/k=1/baseline:no_new_class/metrics/n_known` | 806 | 806 | 0 |
| `E8_fewshot/audio/perch/k=1/baseline:no_new_class/metrics/n_other_unknown` | 446 | 446 | 0 |
| `E8_fewshot/audio/perch/k=1/baseline:no_new_class/metrics/other_unknown_rejection` | 0.9551569506726457 | 0.9551569506726457 | 0E-16 |
| `E8_fewshot/audio/perch/k=1/baseline:no_new_class/metrics/per_class_recall` | {"Leptocoma zeylonica":{"recall":0.0,"n":212},"Orthotomus sutorius":{"recall":0.0,"n":201}} | {"Leptocoma zeylonica":{"recall":0.0,"n":212},"Orthotomus sutorius":{"recall":0.0,"n":201}} | — |
| `E8_fewshot/audio/perch/k=1/baseline:no_new_class/metrics/query_accuracy` | 0.45885885885885885 | 0.45885885885885885 | 0E-17 |
| `E8_fewshot/audio/perch/k=1/interval` | {"metric":"query_accuracy","level":0.95,"low":0.4081009471776149,"high":0.5849647329591359,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.4081009471776149,"high":0.5849647329591359,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/audio/perch/k=1/metrics/known_accuracy` | 0.43672456575682383 | 0.43672456575682383 | 0E-17 |
| `E8_fewshot/audio/perch/k=1/metrics/known_accuracy_change` | 0.0 | 0.0 | 0.0 |
| `E8_fewshot/audio/perch/k=1/metrics/n_known` | 806 | 806 | 0 |
| `E8_fewshot/audio/perch/k=1/metrics/n_other_unknown` | 446 | 446 | 0 |
| `E8_fewshot/audio/perch/k=1/metrics/other_unknown_rejection` | 0.9551569506726457 | 0.9551569506726457 | 0E-16 |
| `E8_fewshot/audio/perch/k=1/metrics/per_class_recall` | {"Leptocoma zeylonica":{"recall":0.2641509433962264,"n":212},"Orthotomus sutorius":{"recall":0.014925373134328358,"n":201}} | {"Leptocoma zeylonica":{"recall":0.2641509433962264,"n":212},"Orthotomus sutorius":{"recall":0.014925373134328358,"n":201}} | — |
| `E8_fewshot/audio/perch/k=1/metrics/query_accuracy` | 0.4942942942942943 | 0.4942942942942943 | 0E-16 |
| `E8_fewshot/audio/perch/k=1/n` | 1665 | 1665 | 0 |
| `E8_fewshot/audio/perch/k=1/n_groups` | 57 | 57 | 0 |
| `E8_fewshot/audio/perch/k=1/status` | "available" | "available" | — |
| `E8_fewshot/audio/perch/k=3/baseline:no_new_class/interval` | {"metric":"query_accuracy","level":0.95,"low":0.387788683778359,"high":0.5575667369027407,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.387788683778359,"high":0.5575667369027407,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/audio/perch/k=3/baseline:no_new_class/metrics/known_accuracy` | 0.43672456575682383 | 0.43672456575682383 | 0E-17 |
| `E8_fewshot/audio/perch/k=3/baseline:no_new_class/metrics/n_known` | 806 | 806 | 0 |
| `E8_fewshot/audio/perch/k=3/baseline:no_new_class/metrics/n_other_unknown` | 446 | 446 | 0 |
| `E8_fewshot/audio/perch/k=3/baseline:no_new_class/metrics/other_unknown_rejection` | 0.9551569506726457 | 0.9551569506726457 | 0E-16 |
| `E8_fewshot/audio/perch/k=3/baseline:no_new_class/metrics/per_class_recall` | {"Leptocoma zeylonica":{"recall":0.0,"n":189},"Orthotomus sutorius":{"recall":0.0,"n":191}} | {"Leptocoma zeylonica":{"recall":0.0,"n":189},"Orthotomus sutorius":{"recall":0.0,"n":191}} | — |
| `E8_fewshot/audio/perch/k=3/baseline:no_new_class/metrics/query_accuracy` | 0.4681372549019608 | 0.4681372549019608 | 0E-16 |
| `E8_fewshot/audio/perch/k=3/interval` | {"metric":"query_accuracy","level":0.95,"low":0.45067926045016077,"high":0.6470831403427513,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.45067926045016077,"high":0.6470831403427513,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/audio/perch/k=3/metrics/known_accuracy` | 0.43672456575682383 | 0.43672456575682383 | 0E-17 |
| `E8_fewshot/audio/perch/k=3/metrics/known_accuracy_change` | 0.0 | 0.0 | 0.0 |
| `E8_fewshot/audio/perch/k=3/metrics/n_known` | 806 | 806 | 0 |
| `E8_fewshot/audio/perch/k=3/metrics/n_other_unknown` | 446 | 446 | 0 |
| `E8_fewshot/audio/perch/k=3/metrics/other_unknown_rejection` | 0.9551569506726457 | 0.9551569506726457 | 0E-16 |
| `E8_fewshot/audio/perch/k=3/metrics/per_class_recall` | {"Leptocoma zeylonica":{"recall":0.3439153439153439,"n":189},"Orthotomus sutorius":{"recall":0.3089005235602094,"n":191}} | {"Leptocoma zeylonica":{"recall":0.3439153439153439,"n":189},"Orthotomus sutorius":{"recall":0.3089005235602094,"n":191}} | — |
| `E8_fewshot/audio/perch/k=3/metrics/query_accuracy` | 0.5441176470588235 | 0.5441176470588235 | 0E-16 |
| `E8_fewshot/audio/perch/k=3/n` | 1632 | 1632 | 0 |
| `E8_fewshot/audio/perch/k=3/n_groups` | 57 | 57 | 0 |
| `E8_fewshot/audio/perch/k=3/status` | "available" | "available" | — |
| `E8_fewshot/audio/perch/k=5/baseline:no_new_class/interval` | {"metric":"query_accuracy","level":0.95,"low":0.4095220455069314,"high":0.5903831382214006,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.4095220455069314,"high":0.5903831382214006,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/audio/perch/k=5/baseline:no_new_class/metrics/known_accuracy` | 0.43672456575682383 | 0.43672456575682383 | 0E-17 |
| `E8_fewshot/audio/perch/k=5/baseline:no_new_class/metrics/n_known` | 806 | 806 | 0 |
| `E8_fewshot/audio/perch/k=5/baseline:no_new_class/metrics/n_other_unknown` | 446 | 446 | 0 |
| `E8_fewshot/audio/perch/k=5/baseline:no_new_class/metrics/other_unknown_rejection` | 0.9551569506726457 | 0.9551569506726457 | 0E-16 |
| `E8_fewshot/audio/perch/k=5/baseline:no_new_class/metrics/per_class_recall` | {"Leptocoma zeylonica":{"recall":0.0,"n":162},"Orthotomus sutorius":{"recall":0.0,"n":132}} | {"Leptocoma zeylonica":{"recall":0.0,"n":162},"Orthotomus sutorius":{"recall":0.0,"n":132}} | — |
| `E8_fewshot/audio/perch/k=5/baseline:no_new_class/metrics/query_accuracy` | 0.49417852522639066 | 0.49417852522639066 | 0E-17 |
| `E8_fewshot/audio/perch/k=5/interval` | {"metric":"query_accuracy","level":0.95,"low":0.49446218421744165,"high":0.7099048797945903,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.49446218421744165,"high":0.7099048797945903,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/audio/perch/k=5/metrics/known_accuracy` | 0.43672456575682383 | 0.43672456575682383 | 0E-17 |
| `E8_fewshot/audio/perch/k=5/metrics/known_accuracy_change` | 0.0 | 0.0 | 0.0 |
| `E8_fewshot/audio/perch/k=5/metrics/n_known` | 806 | 806 | 0 |
| `E8_fewshot/audio/perch/k=5/metrics/n_other_unknown` | 446 | 446 | 0 |
| `E8_fewshot/audio/perch/k=5/metrics/other_unknown_rejection` | 0.9551569506726457 | 0.9551569506726457 | 0E-16 |
| `E8_fewshot/audio/perch/k=5/metrics/per_class_recall` | {"Leptocoma zeylonica":{"recall":0.5,"n":162},"Orthotomus sutorius":{"recall":0.6287878787878788,"n":132}} | {"Leptocoma zeylonica":{"recall":0.5,"n":162},"Orthotomus sutorius":{"recall":0.6287878787878788,"n":132}} | — |
| `E8_fewshot/audio/perch/k=5/metrics/query_accuracy` | 0.6002587322121604 | 0.6002587322121604 | 0E-16 |
| `E8_fewshot/audio/perch/k=5/n` | 1546 | 1546 | 0 |
| `E8_fewshot/audio/perch/k=5/n_groups` | 57 | 57 | 0 |
| `E8_fewshot/audio/perch/k=5/status` | "available" | "available" | — |
| `E8_fewshot/image/bioclip/k=1/baseline:no_new_class/interval` | {"metric":"query_accuracy","level":0.95,"low":0.4996766335881281,"high":0.5641065716316465,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.4996766335881281,"high":0.5641065716316465,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/image/bioclip/k=1/baseline:no_new_class/metrics/known_accuracy` | 0.4062119366626066 | 0.4062119366626066 | 0E-16 |
| `E8_fewshot/image/bioclip/k=1/baseline:no_new_class/metrics/n_known` | 16420 | 16420 | 0 |
| `E8_fewshot/image/bioclip/k=1/baseline:no_new_class/metrics/n_other_unknown` | 19908 | 19908 | 0 |
| `E8_fewshot/image/bioclip/k=1/baseline:no_new_class/metrics/other_unknown_rejection` | 0.8268535262206148 | 0.8268535262206148 | 0E-16 |
| `E8_fewshot/image/bioclip/k=1/baseline:no_new_class/metrics/per_class_recall` | {"Cuon alpinus":{"recall":0.0,"n":265},"Herpestes vitticollis":{"recall":0.0,"n":128},"Leptocoma zeylonica":{"recall":0.0,"n":230},"Orthotomus sutorius":{"recall":0.0,"n":283},"Passer domesticus":{"recall":0.0,"n":184},"Pycnonotus cafer":{"recall":0.0,"n":217},"Raorchestes signatus":{"recall":0.0,"n":168},"Spilopelia chinensis":{"recall":0.0,"n":139},"Sus scrofa":{"recall":0.0,"n":425},"Uperodon triangularis":{"recall":0.0,"n":132}} | {"Cuon alpinus":{"recall":0.0,"n":265},"Herpestes vitticollis":{"recall":0.0,"n":128},"Leptocoma zeylonica":{"recall":0.0,"n":230},"Orthotomus sutorius":{"recall":0.0,"n":283},"Passer domesticus":{"recall":0.0,"n":184},"Pycnonotus cafer":{"recall":0.0,"n":217},"Raorchestes signatus":{"recall":0.0,"n":168},"Spilopelia chinensis":{"recall":0.0,"n":139},"Sus scrofa":{"recall":0.0,"n":425},"Uperodon triangularis":{"recall":0.0,"n":132}} | — |
| `E8_fewshot/image/bioclip/k=1/baseline:no_new_class/metrics/query_accuracy` | 0.5313904257253436 | 0.5313904257253436 | 0E-16 |
| `E8_fewshot/image/bioclip/k=1/interval` | {"metric":"query_accuracy","level":0.95,"low":0.5034936906953793,"high":0.5688544671168478,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.5034936906953793,"high":0.5688544671168478,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/image/bioclip/k=1/metrics/known_accuracy` | 0.4062119366626066 | 0.4062119366626066 | 0E-16 |
| `E8_fewshot/image/bioclip/k=1/metrics/known_accuracy_change` | 0.0 | 0.0 | 0.0 |
| `E8_fewshot/image/bioclip/k=1/metrics/n_known` | 16420 | 16420 | 0 |
| `E8_fewshot/image/bioclip/k=1/metrics/n_other_unknown` | 19908 | 19908 | 0 |
| `E8_fewshot/image/bioclip/k=1/metrics/other_unknown_rejection` | 0.8268032951577255 | 0.8268032951577255 | 0E-16 |
| `E8_fewshot/image/bioclip/k=1/metrics/per_class_recall` | {"Cuon alpinus":{"recall":0.052830188679245285,"n":265},"Herpestes vitticollis":{"recall":0.0078125,"n":128},"Leptocoma zeylonica":{"recall":0.0,"n":230},"Orthotomus sutorius":{"recall":0.18021201413427562,"n":283},"Passer domesticus":{"recall":0.21739130434782608,"n":184},"Pycnonotus cafer":{"recall":0.0,"n":217},"Raorchestes signatus":{"recall":0.011904761904761904,"n":168},"Spilopelia chinensis":{"recall":0.33093525179856115,"n":139},"Sus scrofa":{"recall":0.002352941176470588,"n":425},"Uperodon triangularis":{"recall":0.0,"n":132}} | {"Cuon alpinus":{"recall":0.052830188679245285,"n":265},"Herpestes vitticollis":{"recall":0.0078125,"n":128},"Leptocoma zeylonica":{"recall":0.0,"n":230},"Orthotomus sutorius":{"recall":0.18021201413427562,"n":283},"Passer domesticus":{"recall":0.21739130434782608,"n":184},"Pycnonotus cafer":{"recall":0.0,"n":217},"Raorchestes signatus":{"recall":0.011904761904761904,"n":168},"Spilopelia chinensis":{"recall":0.33093525179856115,"n":139},"Sus scrofa":{"recall":0.002352941176470588,"n":425},"Uperodon triangularis":{"recall":0.0,"n":132}} | — |
| `E8_fewshot/image/bioclip/k=1/metrics/query_accuracy` | 0.5353905296241461 | 0.5353905296241461 | 0E-16 |
| `E8_fewshot/image/bioclip/k=1/n` | 38499 | 38499 | 0 |
| `E8_fewshot/image/bioclip/k=1/n_groups` | 832 | 832 | 0 |
| `E8_fewshot/image/bioclip/k=1/status` | "available" | "available" | — |
| `E8_fewshot/image/bioclip/k=3/baseline:no_new_class/interval` | {"metric":"query_accuracy","level":0.95,"low":0.5002131613426574,"high":0.5652940936727394,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.5002131613426574,"high":0.5652940936727394,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/image/bioclip/k=3/baseline:no_new_class/metrics/known_accuracy` | 0.4062119366626066 | 0.4062119366626066 | 0E-16 |
| `E8_fewshot/image/bioclip/k=3/baseline:no_new_class/metrics/n_known` | 16420 | 16420 | 0 |
| `E8_fewshot/image/bioclip/k=3/baseline:no_new_class/metrics/n_other_unknown` | 19900 | 19900 | 0 |
| `E8_fewshot/image/bioclip/k=3/baseline:no_new_class/metrics/other_unknown_rejection` | 0.8267839195979899 | 0.8267839195979899 | 0E-16 |
| `E8_fewshot/image/bioclip/k=3/baseline:no_new_class/metrics/per_class_recall` | {"Cuon alpinus":{"recall":0.0,"n":259},"Herpestes vitticollis":{"recall":0.0,"n":125},"Leptocoma zeylonica":{"recall":0.0,"n":222},"Orthotomus sutorius":{"recall":0.0,"n":278},"Passer domesticus":{"recall":0.0,"n":181},"Pycnonotus cafer":{"recall":0.0,"n":207},"Raorchestes signatus":{"recall":0.0,"n":165},"Spilopelia chinensis":{"recall":0.0,"n":131},"Sus scrofa":{"recall":0.0,"n":412},"Uperodon triangularis":{"recall":0.0,"n":127}} | {"Cuon alpinus":{"recall":0.0,"n":259},"Herpestes vitticollis":{"recall":0.0,"n":125},"Leptocoma zeylonica":{"recall":0.0,"n":222},"Orthotomus sutorius":{"recall":0.0,"n":278},"Passer domesticus":{"recall":0.0,"n":181},"Pycnonotus cafer":{"recall":0.0,"n":207},"Raorchestes signatus":{"recall":0.0,"n":165},"Spilopelia chinensis":{"recall":0.0,"n":131},"Sus scrofa":{"recall":0.0,"n":412},"Uperodon triangularis":{"recall":0.0,"n":127}} | — |
| `E8_fewshot/image/bioclip/k=3/baseline:no_new_class/metrics/query_accuracy` | 0.5321778957503839 | 0.5321778957503839 | 0E-16 |
| `E8_fewshot/image/bioclip/k=3/interval` | {"metric":"query_accuracy","level":0.95,"low":0.5122136066431592,"high":0.5795681469250361,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.5122136066431592,"high":0.5795681469250361,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/image/bioclip/k=3/metrics/known_accuracy` | 0.4062119366626066 | 0.4062119366626066 | 0E-16 |
| `E8_fewshot/image/bioclip/k=3/metrics/known_accuracy_change` | 0.0 | 0.0 | 0.0 |
| `E8_fewshot/image/bioclip/k=3/metrics/n_known` | 16420 | 16420 | 0 |
| `E8_fewshot/image/bioclip/k=3/metrics/n_other_unknown` | 19900 | 19900 | 0 |
| `E8_fewshot/image/bioclip/k=3/metrics/other_unknown_rejection` | 0.8265829145728644 | 0.8265829145728644 | 0E-16 |
| `E8_fewshot/image/bioclip/k=3/metrics/per_class_recall` | {"Cuon alpinus":{"recall":0.5096525096525096,"n":259},"Herpestes vitticollis":{"recall":0.232,"n":125},"Leptocoma zeylonica":{"recall":0.16666666666666666,"n":222},"Orthotomus sutorius":{"recall":0.302158273381295,"n":278},"Passer domesticus":{"recall":0.3867403314917127,"n":181},"Pycnonotus cafer":{"recall":0.0966183574879227,"n":207},"Raorchestes signatus":{"recall":0.04242424242424243,"n":165},"Spilopelia chinensis":{"recall":0.549618320610687,"n":131},"Sus scrofa":{"recall":0.05825242718446602,"n":412},"Uperodon triangularis":{"recall":0.11811023622047244,"n":127}} | {"Cuon alpinus":{"recall":0.5096525096525096,"n":259},"Herpestes vitticollis":{"recall":0.232,"n":125},"Leptocoma zeylonica":{"recall":0.16666666666666666,"n":222},"Orthotomus sutorius":{"recall":0.302158273381295,"n":278},"Passer domesticus":{"recall":0.3867403314917127,"n":181},"Pycnonotus cafer":{"recall":0.0966183574879227,"n":207},"Raorchestes signatus":{"recall":0.04242424242424243,"n":165},"Spilopelia chinensis":{"recall":0.549618320610687,"n":131},"Sus scrofa":{"recall":0.05825242718446602,"n":412},"Uperodon triangularis":{"recall":0.11811023622047244,"n":127}} | — |
| `E8_fewshot/image/bioclip/k=3/metrics/query_accuracy` | 0.5448252530772634 | 0.5448252530772634 | 0E-16 |
| `E8_fewshot/image/bioclip/k=3/n` | 38427 | 38427 | 0 |
| `E8_fewshot/image/bioclip/k=3/n_groups` | 832 | 832 | 0 |
| `E8_fewshot/image/bioclip/k=3/status` | "available" | "available" | — |
| `E8_fewshot/image/bioclip/k=5/baseline:no_new_class/interval` | {"metric":"query_accuracy","level":0.95,"low":0.5012009878644522,"high":0.5662617316562292,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.5012009878644522,"high":0.5662617316562292,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/image/bioclip/k=5/baseline:no_new_class/metrics/known_accuracy` | 0.4062119366626066 | 0.4062119366626066 | 0E-16 |
| `E8_fewshot/image/bioclip/k=5/baseline:no_new_class/metrics/n_known` | 16420 | 16420 | 0 |
| `E8_fewshot/image/bioclip/k=5/baseline:no_new_class/metrics/n_other_unknown` | 19898 | 19898 | 0 |
| `E8_fewshot/image/bioclip/k=5/baseline:no_new_class/metrics/other_unknown_rejection` | 0.8267665091969042 | 0.8267665091969042 | 0E-16 |
| `E8_fewshot/image/bioclip/k=5/baseline:no_new_class/metrics/per_class_recall` | {"Cuon alpinus":{"recall":0.0,"n":242},"Herpestes vitticollis":{"recall":0.0,"n":123},"Leptocoma zeylonica":{"recall":0.0,"n":212},"Orthotomus sutorius":{"recall":0.0,"n":274},"Passer domesticus":{"recall":0.0,"n":178},"Pycnonotus cafer":{"recall":0.0,"n":196},"Raorchestes signatus":{"recall":0.0,"n":154},"Spilopelia chinensis":{"recall":0.0,"n":127},"Sus scrofa":{"recall":0.0,"n":393},"Uperodon triangularis":{"recall":0.0,"n":121}} | {"Cuon alpinus":{"recall":0.0,"n":242},"Herpestes vitticollis":{"recall":0.0,"n":123},"Leptocoma zeylonica":{"recall":0.0,"n":212},"Orthotomus sutorius":{"recall":0.0,"n":274},"Passer domesticus":{"recall":0.0,"n":178},"Pycnonotus cafer":{"recall":0.0,"n":196},"Raorchestes signatus":{"recall":0.0,"n":154},"Spilopelia chinensis":{"recall":0.0,"n":127},"Sus scrofa":{"recall":0.0,"n":393},"Uperodon triangularis":{"recall":0.0,"n":121}} | — |
| `E8_fewshot/image/bioclip/k=5/baseline:no_new_class/metrics/query_accuracy` | 0.5333611560331786 | 0.5333611560331786 | 0E-16 |
| `E8_fewshot/image/bioclip/k=5/interval` | {"metric":"query_accuracy","level":0.95,"low":0.5145819947458959,"high":0.5820756437087773,"n_resamples":1000,"n_defined":1000} | {"metric":"query_accuracy","level":0.95,"low":0.5145819947458959,"high":0.5820756437087773,"n_resamples":1000,"n_defined":1000} | — |
| `E8_fewshot/image/bioclip/k=5/metrics/known_accuracy` | 0.4062119366626066 | 0.4062119366626066 | 0E-16 |
| `E8_fewshot/image/bioclip/k=5/metrics/known_accuracy_change` | 0.0 | 0.0 | 0.0 |
| `E8_fewshot/image/bioclip/k=5/metrics/n_known` | 16420 | 16420 | 0 |
| `E8_fewshot/image/bioclip/k=5/metrics/n_other_unknown` | 19898 | 19898 | 0 |
| `E8_fewshot/image/bioclip/k=5/metrics/other_unknown_rejection` | 0.826565483968238 | 0.826565483968238 | 0E-15 |
| `E8_fewshot/image/bioclip/k=5/metrics/per_class_recall` | {"Cuon alpinus":{"recall":0.5537190082644629,"n":242},"Herpestes vitticollis":{"recall":0.3333333333333333,"n":123},"Leptocoma zeylonica":{"recall":0.25,"n":212},"Orthotomus sutorius":{"recall":0.3102189781021898,"n":274},"Passer domesticus":{"recall":0.4044943820224719,"n":178},"Pycnonotus cafer":{"recall":0.04081632653061224,"n":196},"Raorchestes signatus":{"recall":0.09740259740259741,"n":154},"Spilopelia chinensis":{"recall":0.5669291338582677,"n":127},"Sus scrofa":{"recall":0.10178117048346055,"n":393},"Uperodon triangularis":{"recall":0.24793388429752067,"n":121}} | {"Cuon alpinus":{"recall":0.5537190082644629,"n":242},"Herpestes vitticollis":{"recall":0.3333333333333333,"n":123},"Leptocoma zeylonica":{"recall":0.25,"n":212},"Orthotomus sutorius":{"recall":0.3102189781021898,"n":274},"Passer domesticus":{"recall":0.4044943820224719,"n":178},"Pycnonotus cafer":{"recall":0.04081632653061224,"n":196},"Raorchestes signatus":{"recall":0.09740259740259741,"n":154},"Spilopelia chinensis":{"recall":0.5669291338582677,"n":127},"Sus scrofa":{"recall":0.10178117048346055,"n":393},"Uperodon triangularis":{"recall":0.24793388429752067,"n":121}} | — |
| `E8_fewshot/image/bioclip/k=5/metrics/query_accuracy` | 0.5476029005164589 | 0.5476029005164589 | 0E-16 |
| `E8_fewshot/image/bioclip/k=5/n` | 38338 | 38338 | 0 |
| `E8_fewshot/image/bioclip/k=5/n_groups` | 832 | 832 | 0 |
| `E8_fewshot/image/bioclip/k=5/status` | "available" | "available" | — |
| `E9_prioritisation/audio/perch/baseline:lowest_confidence/interval` | {"metric":"precision_at_3","level":0.95,"low":0.6666666666666666,"high":1.0,"n_resamples":1000,"n_defined":1000} | {"metric":"precision_at_3","level":0.95,"low":0.6666666666666666,"high":1.0,"n_resamples":1000,"n_defined":1000} | — |
| `E9_prioritisation/audio/perch/baseline:lowest_confidence/metrics/mean_rank` | 2.0 | 2.0 | 0.0 |
| `E9_prioritisation/audio/perch/baseline:lowest_confidence/metrics/n_cases` | 4 | 4 | 0 |
| `E9_prioritisation/audio/perch/baseline:lowest_confidence/metrics/precision_at_10` | 0.75 | 0.75 | 0.00 |
| `E9_prioritisation/audio/perch/baseline:lowest_confidence/metrics/precision_at_3` | 1.0 | 1.0 | 0.0 |
| `E9_prioritisation/audio/perch/baseline:lowest_confidence/metrics/precision_at_5` | 0.75 | 0.75 | 0.00 |
| `E9_prioritisation/audio/perch/baseline:random/interval` | {"metric":"precision_at_3","level":0.95,"low":0.6666666666666666,"high":1.0,"n_resamples":1000,"n_defined":1000} | {"metric":"precision_at_3","level":0.95,"low":0.6666666666666666,"high":1.0,"n_resamples":1000,"n_defined":1000} | — |
| `E9_prioritisation/audio/perch/baseline:random/metrics/mean_rank` | 2.0 | 2.0 | 0.0 |
| `E9_prioritisation/audio/perch/baseline:random/metrics/n_cases` | 4 | 4 | 0 |
| `E9_prioritisation/audio/perch/baseline:random/metrics/precision_at_10` | 0.75 | 0.75 | 0.00 |
| `E9_prioritisation/audio/perch/baseline:random/metrics/precision_at_3` | 1.0 | 1.0 | 0.0 |
| `E9_prioritisation/audio/perch/baseline:random/metrics/precision_at_5` | 0.75 | 0.75 | 0.00 |
| `E9_prioritisation/audio/perch/interval` | {"metric":"precision_at_3","level":0.95,"low":0.6666666666666666,"high":1.0,"n_resamples":1000,"n_defined":1000} | {"metric":"precision_at_3","level":0.95,"low":0.6666666666666666,"high":1.0,"n_resamples":1000,"n_defined":1000} | — |
| `E9_prioritisation/audio/perch/metrics/mean_rank` | 2.0 | 2.0 | 0.0 |
| `E9_prioritisation/audio/perch/metrics/n_cases` | 4 | 4 | 0 |
| `E9_prioritisation/audio/perch/metrics/precision_at_10` | 0.75 | 0.75 | 0.00 |
| `E9_prioritisation/audio/perch/metrics/precision_at_3` | 1.0 | 1.0 | 0.0 |
| `E9_prioritisation/audio/perch/metrics/precision_at_5` | 0.75 | 0.75 | 0.00 |
| `E9_prioritisation/audio/perch/n` | 325 | 325 | 0 |
| `E9_prioritisation/audio/perch/n_groups` | 28 | 28 | 0 |
| `E9_prioritisation/audio/perch/status` | "available" | "available" | — |
| `E9_prioritisation/image/bioclip/baseline:lowest_confidence/interval` | {"metric":"precision_at_3","level":0.95,"low":0.0,"high":1.0,"n_resamples":1000,"n_defined":1000} | {"metric":"precision_at_3","level":0.95,"low":0.0,"high":1.0,"n_resamples":1000,"n_defined":1000} | — |
| `E9_prioritisation/image/bioclip/baseline:lowest_confidence/metrics/mean_rank` | 18.130434782608695 | 18.130434782608695 | 0E-15 |
| `E9_prioritisation/image/bioclip/baseline:lowest_confidence/metrics/n_cases` | 46 | 46 | 0 |
| `E9_prioritisation/image/bioclip/baseline:lowest_confidence/metrics/precision_at_10` | 0.5 | 0.5 | 0.0 |
| `E9_prioritisation/image/bioclip/baseline:lowest_confidence/metrics/precision_at_3` | 0.3333333333333333 | 0.3333333333333333 | 0E-16 |
| `E9_prioritisation/image/bioclip/baseline:lowest_confidence/metrics/precision_at_5` | 0.2 | 0.2 | 0.0 |
| `E9_prioritisation/image/bioclip/baseline:random/interval` | {"metric":"precision_at_3","level":0.95,"low":0.6666666666666666,"high":1.0,"n_resamples":1000,"n_defined":1000} | {"metric":"precision_at_3","level":0.95,"low":0.6666666666666666,"high":1.0,"n_resamples":1000,"n_defined":1000} | — |
| `E9_prioritisation/image/bioclip/baseline:random/metrics/mean_rank` | 23.217391304347824 | 23.217391304347824 | 0E-15 |
| `E9_prioritisation/image/bioclip/baseline:random/metrics/n_cases` | 46 | 46 | 0 |
| `E9_prioritisation/image/bioclip/baseline:random/metrics/precision_at_10` | 0.6 | 0.6 | 0.0 |
| `E9_prioritisation/image/bioclip/baseline:random/metrics/precision_at_3` | 0.6666666666666666 | 0.6666666666666666 | 0E-16 |
| `E9_prioritisation/image/bioclip/baseline:random/metrics/precision_at_5` | 0.8 | 0.8 | 0.0 |
| `E9_prioritisation/image/bioclip/interval` | {"metric":"precision_at_3","level":0.95,"low":1.0,"high":1.0,"n_resamples":1000,"n_defined":1000} | {"metric":"precision_at_3","level":0.95,"low":1.0,"high":1.0,"n_resamples":1000,"n_defined":1000} | — |
| `E9_prioritisation/image/bioclip/metrics/mean_rank` | 22.043478260869566 | 21.956521739130434 | -0.086956521739132 **FLAG** |
| `E9_prioritisation/image/bioclip/metrics/n_cases` | 46 | 46 | 0 |
| `E9_prioritisation/image/bioclip/metrics/precision_at_10` | 0.8 | 0.8 | 0.0 |
| `E9_prioritisation/image/bioclip/metrics/precision_at_3` | 1.0 | 1.0 | 0.0 |
| `E9_prioritisation/image/bioclip/metrics/precision_at_5` | 1.0 | 1.0 | 0.0 |
| `E9_prioritisation/image/bioclip/n` | 874 | 873 | -1 **FLAG** |
| `E9_prioritisation/image/bioclip/n_groups` | 406 | 405 | -1 **FLAG** |
| `E9_prioritisation/image/bioclip/status` | "available" | "available" | — |

Flagged rows: 3. Attribution is discussed below; changes are not causal experiments.

## Dataset, decision, cluster and case counts

| Quantity | Before | After |
|---|---|---|
| Observations | 4543 | 4543 |
| Observations by modality | {"image":3208,"audio":1335} | {"image":3208,"audio":1335} |
| Clusters excluding -1 by space | {"bioclip":82,"perch":5} | {"bioclip":82,"perch":5} |
| Cases | 87 | 87 |
| Decisions audio / perch / AMBIGUOUS | 158 | 158 |
| Decisions audio / perch / KNOWN | 974 | 974 |
| Decisions audio / perch / NOISE | 1118 | 1118 |
| Decisions audio / perch / UNFAMILIAR | 1337 | 1337 |
| Decisions image / bioclip / AMBIGUOUS | 1 | 1 |
| Decisions image / bioclip / KNOWN | 5098 | 5098 |
| Decisions image / bioclip / NOISE | 1945 | 1945 |
| Decisions image / bioclip / UNFAMILIAR | 6461 | 6461 |
| Decisions image / dinov2 / AMBIGUOUS | 2 | 2 |
| Decisions image / dinov2 / KNOWN | 4732 | 4732 |
| Decisions image / dinov2 / UNFAMILIAR | 6826 | 6826 |

Decisions count every stored space; these totals differ from the app, which selects one primary-space decision per unit. Clusters are distinct `(space, cluster_id)` with `cluster_id >= 0`.

Whole-file fused verdicts (one per observation), showing PR #29 aggregation separately:

| Category | Before | After |
|---|---|---|
| KNOWN | 2091 | 1717 |
| UNFAMILIAR | 1224 | 1588 |
| NOISE | 1226 | 1226 |
| AMBIGUOUS | 2 | 12 |

## Upload → verdict with real models

Selected the first lexicographic readable train examples for known/noise, and the first holdout-validation species present in both modalities (`Eudynamys scolopaceus`). Samples were not selected by model performance. They demonstrate API execution, not independent accuracy on unseen files. d is two separate, unlinked uploads. First image/audio calls include cold worker loading; `measure` combines loading and inference because the API does not expose a separate load timer. Workers were stopped in `finally`.

| Case | Copied source / ground truth | Upload ID | Finished / wall seconds | Category; species; confidence | Expectation | API stage seconds |
|---|---|---|---|---|---|---|
| a | data/raw/nilgiris/images/1572327749.jpg; Panthera tigris | `7844dc2e822c` | done; 11.733131207991391 | KNOWN; ['Panthera tigris']; 0.9947537085293421 | PASS | {"read":0.02,"measure":10.78,"decide":0.92} |
| b | data/raw/nilgiris/audio/XC147634.wav; Centropus sinensis | `3c44a0457ef4` | done; 5.067112625110894 | KNOWN; ['Centropus sinensis']; 0.9999991445510931 | PASS | {"read":0.02,"measure":4.98,"decide":0.06} |
| c | data/raw/nilgiris/noise/1-101296-A-19.wav; thunderstorm | `79a170847088` | done; 0.1021402080077678 | NOISE; []; 0.9759365320205688 | PASS | {"read":0.01,"measure":0.05,"decide":0.03} |
| d_photo | data/raw/nilgiris/images/5036846202.jpg; Eudynamys scolopaceus | `f9cdd5c1ef3f` | done; 2.7700008749961853 | UNFAMILIAR; []; 0.06351443952699701 | PASS | {"read":0.01,"measure":2.63,"decide":0.11} |
| d_audio | data/raw/nilgiris/audio/XC189420.wav; Eudynamys scolopaceus | `0858cb9440ff` | done; 0.6288614170625806 | KNOWN; ['Halcyon smyrnensis']; 0.9657980326909399 | **FAIL** | {"read":0.01,"measure":0.56,"decide":0.04} |
| e | random 1024 bytes saved as broken_random.jpg; None | `bb0353ec465e` | failed; 0.09534016693942249 | None; None; None | PASS | null |

## App page check

HTTP checks followed redirects. Pages were also opened in the browser: all six Nilgiris navigation destinations, all six upload overviews and all six dedicated upload-result pages. No sample-decision banner appeared. Missing ecology fields say “not enough data”; this is expected while ecology is absent.

| Page | HTTP | Real data or placeholder / unavailable text |
|---|---|---|
| `/nilgiris_v1/` | 200 | Real Nilgiris artifacts |
| `/nilgiris_v1/inspector/` | 200 | Real Nilgiris artifacts |
| `/nilgiris_v1/map/` | 200 | Real Nilgiris artifacts |
| `/nilgiris_v1/evaluation/` | 200 | Real Nilgiris artifacts |
| `/nilgiris_v1/upload/` | 200 | Working upload form and real upload history |
| `/ghost/` | 200 | Real ghost_v1 artifacts; explicitly synthetic survey data, not Nilgiris |
| `/nilgiris_v1~7844dc2e822c/` | 200 | Real Nilgiris artifacts; **Some results are not ready** / Still to run: cluster |
| `/nilgiris_v1/upload/7844dc2e822c/` | 200 | Real upload verdict/evidence |
| `/nilgiris_v1~3c44a0457ef4/` | 200 | Real Nilgiris artifacts; **Some results are not ready** / Still to run: cluster |
| `/nilgiris_v1/upload/3c44a0457ef4/` | 200 | Real upload verdict/evidence |
| `/nilgiris_v1~79a170847088/` | 200 | Real Nilgiris artifacts; **Some results are not ready** / Still to run: cluster; **misleading known headline for pure noise** |
| `/nilgiris_v1/upload/79a170847088/` | 200 | Real upload verdict/evidence |
| `/nilgiris_v1~f9cdd5c1ef3f/` | 200 | Real Nilgiris artifacts; **Some results are not ready** / Still to run: cluster |
| `/nilgiris_v1/upload/f9cdd5c1ef3f/` | 200 | Real upload verdict/evidence |
| `/nilgiris_v1~0858cb9440ff/` | 200 | Real Nilgiris artifacts; **Some results are not ready** / Still to run: cluster |
| `/nilgiris_v1/upload/0858cb9440ff/` | 200 | Real upload verdict/evidence |
| `/nilgiris_v1~bb0353ec465e/` | 200 | Real Nilgiris artifacts; **Some results are not ready** / Still to run: decide, cluster |
| `/nilgiris_v1/upload/bb0353ec465e/` | 200 | Clear damaged-file error; no verdict expected |

## Broken or suspicious

1. **Held-out recording falsely accepted as known (Brain).** Preliminary and final upload outcomes are distinguished below. Source locations: `canopy/brain/decide.py::decision_rows` and `canopy/brain/fusion_rows.py::_audio_verdict`; owner folder `canopy/brain` = Brain. The audio worker finished successfully, so there is no processing exception to attribute to Audio.

   Before refitting: `data/raw/nilgiris/audio/XC189420.wav` labelled `Eudynamys scolopaceus` → `KNOWN`, `['Halcyon smyrnensis']`, confidence `0.9657980326909399`. Last result line: `8 of 12 non-noise clips agreed on Halcyon smyrnensis. Probability, margin, and distance support a known match.`. Upload `1bb2c30791cd`.

   After forced refresh: `data/raw/nilgiris/audio/XC189420.wav` labelled `Eudynamys scolopaceus` → `KNOWN`, `['Halcyon smyrnensis']`, confidence `0.9657980326909399`. Last result line: `8 of 12 non-noise clips agreed on Halcyon smyrnensis. Probability, margin, and distance support a known match.`. Upload `0858cb9440ff`.

2. **Promised three-box cap is not on main (Vision).** PR [#25](https://github.com/MassGethu/Echo/pull/25) remains OPEN; it was not merged during this check. `det_threshold = 0.2` is present. Existing detection output contains 13,505 boxes, 1,413 photos over three boxes, maximum 190 per photo; the preliminary tiger upload itself produced six boxes. Last observed output: `[vision] up to date: artifacts/nilgiris_v1/image_dets.parquet`, then embeddings for all 13,505 crops. File/function: `canopy/vision/stage.py::_process` / `run_stage`; owner folder `canopy/vision` = Vision. This is a brief-versus-merged-code mismatch, not a reason to change configuration or merge another PR.

3. **Cache portability / timestamp mismatch (Vision; artifact provenance also Integrator).** All four cached embedding product timestamp pairs differed from the files at start, despite matching sizes. Example BioCLIP array: marker `[41487488, 1797781974292801953]`; actual `[41487488, 1797782182454521417]`. Last output: `[vision_embeddings] nilgiris_v1` followed by full crop progress instead of reuse. `canopy/vision/embeddings.py::run_stage` clears its cache on this mismatch; owner folder `canopy/vision` = Vision. Cause of the earlier timestamp changes is unknown; the cache was not patched. The long CPU re-embedding pass is therefore part of the measured rerun.

4. **Completed upload overviews report unfinished pipeline work (Integrator).** Every valid `/nilgiris_v1~<id>/` page renders real decisions but says `Some results are not ready for this dataset. Still to run: cluster.` Upload inference does not create cases/clusters. The suggested command uses `<upload_id>/config.yaml`, which is not the actual repo-relative upload config path. The broken-file overview says `Still to run: decide, cluster` rather than showing its stored failed status; its dedicated result page does show the clear damaged-file error. Files/functions: `app/explorer/views.py::overview`, `app/explorer/templates/explorer/_waiting.html`, `canopy/pipeline/infer.py::run_upload`; owner folders `app`, `canopy/pipeline` = Integrator.

5. **Noise-only overview claims a known match (Integrator).** The noise upload overview says `Every clear detection matches something we know` while the category count is `1 Noise` and no species is recognised. The dedicated result page correctly says `Noise, not an animal`. File/function: `app/explorer/templates/explorer/overview.html` headline condition, context from `app/explorer/views.py::overview`; owner folder `app` = Integrator.

6. **Evaluation page shows only top-level headlines (Integrator).** HTTP 200 and real JSON-backed results, but `app/explorer/views.py::evaluation` iterates only each experiment’s top-level `metrics`. It does not render `by_space`, E8 `by_k`, group intervals or additional E9 baselines. Nested dictionaries/matrices appear as raw text; absent baseline fields show `not measured`. Last visible E8 section showed only one query-accuracy headline with no k selector, despite several k entries in JSON. Owner folder `app` = Integrator. The report table includes the modality/k/baseline values that the page omits.

7. **Freshness checks omit source-code inputs (Brain / Vision).** `canopy/brain/predict.py::run`, `canopy/brain/decide.py::run`, `canopy/brain/cluster.py::run` and `canopy/vision/stage.py::run_stage` compare data/config outputs rather than Git source changes. Pre-run Brain outputs were older than the folder’s 21 Dec code change. The ordinary run refreshed its data dependencies, and an explicit forced fit/predict/decide/fuse/cluster/evaluate pass was also run to remove ambiguity. No stale final output is being accepted. Owners: `canopy/brain` = Brain, `canopy/vision` = Vision.

8. **Expected unavailable ecology (Data).** Last output: `missing: canopy.ecology.stage does not exist yet (owner: Data)`. File/function: missing `canopy/ecology/stage.py`, detected by `canopy/pipeline/stages.py::Step.problem`; owner folder `canopy/ecology` = Data. Expected under `--available`; not a regression. Ecology fields remain explicitly unavailable.

9. **Expected corrupt-file rejection (Integrator, passes the requested behavior).** `canopy/pipeline/infer.py::_read` raised `InferError: This file could not be opened. It may be damaged or not what its name says.` It stored state `failed`, the test helper caught the documented error and continued, and the dedicated app result returned HTTP 200 with the same readable error. Owner folder `canopy/pipeline` = Integrator.

Execution-only diagnostics: initial unprivileged `gh auth status` failed DNS inside the sandbox; the escalated GitHub check succeeded. Initial pytest emitted a cache-write permission warning but all 44 tests passed. An optional `ps` inspection was sandbox-denied. Exploratory searches used nonexistent source/template paths before the actual `app/explorer/...` paths were found. These did not alter artifacts or model results.

10. **Negative baseline comparisons remain (Brain).** Real evaluation results, with no exception: image E2 (`n=3854`) FPR@95TPR is `0.6096224116930572` versus MSP `0.4701583434835566`; false acceptance is `0.17314647377938516` versus `0.15099457504520797`. Image E1 (`n=1642`) accuracy is `0.4062119366626066` versus closed-set `0.6760048721071864`, macro-F1 `0.5173990509008218` versus `0.6509281878818282`. Image E9 (`n=873`, 46 cases) mean rank is `21.956521739130434` versus lowest-confidence `18.130434782608695`, although Canopy has higher precision@3/5/10. These are tradeoffs/negative results, not new regressions to hide. Evidence’s last line is the corresponding `eval.json` metrics object, reproduced in the table. Files/functions: `canopy/evaluation/stage.py::_known`, `_unknown`, `_priority`; underlying gate decisions in `canopy/brain/decide.py::decision_rows`. Owner folders `canopy/evaluation`, `canopy/brain` = Brain.

### Change attribution

PR #29 changes whole-file fusion, not the per-unit decision metrics in E1/E2/E3/E7/E8/E9. The three-box change cannot explain this rerun because PR #25 is not merged. E8 was already present in the baseline; PR #23 being open does not mean its earlier cherry-picked implementation is absent. Feature/model byte changes recorded during the run: ["embeddings/dinov2.json", "embeddings/bioclip.npy", "embeddings/dinov2.npy", "embeddings/bioclip.json", "models/probe_dinov2.joblib", "models/temperature_bioclip.json", "models/thresholds.json", "models/prototypes_bioclip.npy", "models/temperature_dinov2.json", "models/prototypes_dinov2.npy", "models/probe_bioclip.joblib"]. The only flagged headline metric is image E9 mean rank: `22.043478260869566` → `21.956521739130434` (delta `-0.086956521739132`). Its test-side member count changes `874` → `873` and groups `406` → `405` (also flagged). The only case-size change is `bioclip-043`, `10` → `9`, with priority `0.4504955071442638` → `0.44147678742602814`. There are zero category changes when old/new decisions are joined by `(unit_id, space)`. BioCLIP and DINOv2 array hashes changed; Perch array bytes match. The likely cause is numerical sensitivity from CPU re-embedding and repeated clustering/refitting, rather than a newly merged unit-metric algorithm. This cannot be proved causal from one rerun. No relevant merged change beyond PR #29 was found after the baseline, and that PR changes file aggregation rather than these metrics. Whole-file counts do change substantially (KNOWN `2091` → `1717`, UNFAMILIAR `1224` → `1588`, AMBIGUOUS `2` → `12`, NOISE stays `1226`), consistent with PR #29’s more conservative aggregation. All other requested headline metrics are unchanged.

## Verification and limits

`pytest -q tests/test_contract.py`: 44 passed in 3.63s. One sandbox cache-write warning; no test failed. Full model regression suites were not run: this is a pipeline and upload check, not a code-change task. No manual threshold choices, model switching, unrelated branch merges, data additions or source fixes were performed. Held-out species / older public files may have appeared in pretrained-model training. No ecological or linked multimodal result is claimed.

Final explicit per-stage validator output:

```text
ingest / canopy.ingest.stage: contract OK
profile / canopy.ingest.profile: contract OK
split / canopy.split.stage: contract OK
ecology: expected unavailable: canopy.ecology.stage does not exist yet (owner: Data)
audio / canopy.audio.stage: contract OK
vision / canopy.vision.stage: contract OK
fit / canopy.audio.fit: contract OK
fit / canopy.brain.fit: contract OK
predict / canopy.brain.predict: contract OK
decide / canopy.brain.decide: contract OK
fuse / canopy.brain.fuse: contract OK
cluster / canopy.brain.cluster: contract OK
evaluate / canopy.evaluation.stage: contract OK
artifacts match the contract
```

The app server and both helper-owned model workers were stopped after the checks. No artifacts, raw data, models, .env or helper scripts are committed.
