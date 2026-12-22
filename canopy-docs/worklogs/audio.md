# Audio worklog

Append one entry per task, newest last, in the `AGENTS.md` §7 format. Start each with `## <TASK ID>, <date and time IST>`.

## AUD-01, 19 Dec 2026 21:20 IST

TASK: AUD-01 / Environment, model and data

BRANCH: audio/setup

STATUS: blocked

WHAT CHANGED:
- `requirements-audio.txt` pins the audio and test entry dependencies.
- `canopy/audio/probe.py` probes one clip via Bioacoustics Model Zoo and checks the ONNX CPU provider.
- `scripts/download_esc50.sh` fetches and extracts the ESC-50 archive.
- `scripts/sample_esc50_smoke.py` assembles and packages the local audio fixture.
- `configs/proxy_audio.yaml` maps ESC-50 metadata, labels and source groups.

HOW TO RUN:
```sh
uv venv --python 3.11 .venv-audio
uv pip install --python .venv-audio/bin/python -r requirements-audio.txt
bash scripts/download_esc50.sh
HF_HOME="$PWD/models_cache/huggingface" .venv-audio/bin/python -m canopy.audio.probe data/smoke/audio/1-100032-A-0.wav
.venv-audio/bin/python scripts/sample_esc50_smoke.py data/raw/esc50_smoke_source data/smoke data/esc50-smoke.zip 1-100032-A-0.wav 1-110389-A-0.wav 1-26806-A-1.wav 1-27724-A-1.wav 1-15689-A-4.wav 1-17367-A-10.wav 1-137296-A-16.wav
unzip -tq data/esc50-smoke.zip
```

OUTPUTS: Local `data/esc50-smoke.zip` for the Integrator and files under `data/smoke/`. The ZIP contains 9 WAV paths and 8 metadata rows. The full download is incomplete at `data/raw/proxy_audio/esc50.zip.partial`. Zero embeddings or pipeline artifacts.

CHOICES: The pinned wheel exposes `Perch2ONNX()` with the CPU provider. Retained the pretrained classifier head for the intended model variant. Sample rate and duration come from the loaded preprocessor and dimension comes from the expected embedding output. Group by ESC-50 `src_file` through `session_id`. The proxy config treats 28 environmental or mechanical categories as noise and excludes 10 ambiguous human-sound classes. Recovered the selected WAVs and licence from the incomplete archive using streaming extraction and used the upstream metadata CSV. Kept the ZIP local under DATA §2.1's instruction against redistribution.

RESULTS: `uv venv` reported CPython 3.11.16. Upstream ESC-50 metadata contained 2,000 rows and 50 classes (28 noise, 10 ignored and 12 animal) before split assignment. The smoke ZIP passed its integrity check and Python's WAV reader decoded all 8 expected readable files fully. No split was assigned and no inference timing or dimensions were measured.

TESTS: `bash -n scripts/download_esc50.sh`, `.venv-audio/bin/python -m compileall -q canopy/audio scripts/sample_esc50_smoke.py`, `git diff --check` and `unzip -tq data/esc50-smoke.zip` passed. Pytest 8.4.2 was invoked from the downloaded wheel cache for `tests/test_contract.py tests/audio/`; the contract test path was absent and zero tests ran. The probe failed with `ModuleNotFoundError: No module named 'bioacoustics_model_zoo'`.

NOT TESTED: Real Perch inference, full archive extraction, common config loading and smoke pipeline integration.

REVIEW FIRST: `canopy/audio/probe.py`, noise and ignore policy in `configs/proxy_audio.yaml`.

DOCS UPDATED: `canopy/audio/README.md`, probe and fixture script docstrings.

CONTRACT: Config follows the documented field mapping. Runtime compliance remains unverified.

DEPENDENCIES ADDED: `bioacoustics-model-zoo==0.14.2`, `onnxruntime==1.24.4`, `pytest==8.4.2`. Installation incomplete.

KNOWN ISSUES / RISKS: ESC-50 transfer timed out. The uv install failed on the llvmlite wheel after DNS failures and again on a 90-second network timeout. The Perch HTTP prefetch timed out, followed by a Hugging Face Xet CDN failure on retry. The 30-minute cutoff elapsed. Propose `bmz.BirdNET_V3()` for manager approval after dependency access is restored. Xeno-canto requires an API key, requested separately.

TIME SPENT: 176 minutes elapsed by the workspace clock from 18:24 IST to this report. Missed the 19:15 IST deadline.

## AUD-01, 19 Dec 2026 21:37 IST — retry correction

TASK: AUD-01 / Environment, model and data

BRANCH: audio/setup

STATUS: done

WHAT CHANGED: The probe supplies one explicit time window to the pinned OpenSoundscape dataloader. The requirements pin that API and the array/table dependencies. The README records cache options.

HOW TO RUN:
```sh
uv pip install --python .venv-audio/bin/python -r requirements-audio.txt
bash scripts/download_esc50.sh
HF_HOME="$PWD/models_cache/huggingface" HF_HUB_OFFLINE=1 .venv-audio/bin/python -m canopy.audio.probe data/raw/proxy_audio/ESC-50-master/audio/1-100032-A-0.wav
```

OUTPUTS: Extracted `data/raw/proxy_audio/ESC-50-master/` with 2,000 WAVs matched to 2,000 metadata rows over 50 categories. Regenerated the Integrator's local `data/esc50-smoke.zip` from the complete archive, with 9 audio files and 8 metadata rows. The probe produced one in-memory embedding and wrote no pipeline artifact.

CHOICES: The direct Hugging Face HTTP path (`HF_HUB_DISABLE_XET=1`) completed checkpoint and labels prefetch. After the sandboxed process aborted with `bad err=11 in Xbyak::Error`, ran the cached probe outside the sandbox. The pinned OpenSoundscape dataloader rejected `split_files_into_clips`, so the probe now passes the file, start and end in its supported index format. Perch remains the chosen model.

RESULTS: One ESC-50 clip (`1-100032-A-0.wav`, no split assigned) yielded finite CPU embeddings on two runs. Final output was `provider=CPUExecutionProvider`, `sample_rate_hz=32000`, `window_seconds=5.0`, `embedding_size=1536`, `seconds_per_clip=0.084`. Timing excludes model load and covers the first inference on that process.

TESTS: `UV_CACHE_DIR=/tmp/canopy-uv-cache uv pip check --python .venv-audio/bin/python` checked 121 packages and reported all compatible. The archive download and extraction succeeded, the repeat skipped extraction, and `unzip -tq data/esc50-smoke.zip` found no errors. `bash -n scripts/download_esc50.sh`, `.venv-audio/bin/python -m compileall -q canopy/audio scripts/sample_esc50_smoke.py` and `git diff --check` passed. `.venv-audio/bin/python -m pytest tests/test_contract.py` and `.venv-audio/bin/python -m pytest tests/audio/` exited 4 because both paths were absent. No tests were collected.

NOT TESTED: Pipeline integration, split assignment, Xeno-canto authentication or downloads, and full-dataset inference.

REVIEW FIRST: `canopy/audio/probe.py` uses preprocessor timing and runtime embedding shape. The proxy config preserves ESC-50 recording groups through `src_file`.

DOCS UPDATED: `canopy/audio/README.md` and this correction.

CONTRACT: AUD-01 CPU probe verified. Contract suite unavailable on the current main.

DEPENDENCIES ADDED: `numpy==2.4.6`, `opensoundscape==0.13.5`, `pandas==3.1.2`, `pyarrow==23.0.1`. All pins installed in Python 3.11.16.

KNOWN ISSUES / RISKS: The sandboxed probe aborted during the first retry. The local run outside the sandbox passed. The Xeno-canto key is present in the ignored local environment file. The original 19:15 IST deadline had already passed.

TIME SPENT: About 8 minutes on the authorized retry.

## AUD-02, 19 Dec 2026 22:00 IST

TASK: AUD-02 / Windows, embeddings and quality

BRANCH: audio/perch-embed, based on audio/setup

STATUS: partial — stage and proxy runs verified, team contract suite unavailable

WHAT CHANGED:
- `canopy/audio/stage.py` implements the CPU stage, cache, artifact schema and corruption log.
- `canopy/audio/windows.py` defines sample-aligned window starts and source-signal quality features.
- `tests/audio/make_observations.py` generates marked proxy fixtures until INT-02 is available.
- `tests/audio/test_windows.py` covers tail handling and quality bounds.
- `scripts/download_xeno_canto.py` downloads and attributes regional audio and can write a local combined config.
- `requirements-audio.txt` pins the new direct imports.

HOW TO RUN:
```sh
export HF_HOME="$PWD/models_cache/huggingface"
export HF_HUB_OFFLINE=1
.venv-audio/bin/python tests/audio/make_observations.py --config configs/proxy_audio.yaml --include-corrupt
.venv-audio/bin/python -m canopy.audio.stage --config configs/proxy_audio.yaml --limit 20
.venv-audio/bin/python -m canopy.audio.stage --config configs/proxy_audio.yaml --limit 20
.venv-audio/bin/python tests/audio/make_observations.py --config configs/proxy_audio.yaml
.venv-audio/bin/python -m canopy.audio.stage --config configs/proxy_audio.yaml
.venv-audio/bin/python scripts/download_xeno_canto.py \
  --output data/raw/proxy_audio/ESC-50-master/xeno_canto --box 8,73,20,78 --per-species 20 \
  'Psilopogon viridis' 'Iole indica' 'Pycnonotus jocosus' 'Copsychus saularis' \
  'Psilopogon haemacephalus' 'Centropus sinensis' 'Dicrurus macrocercus' \
  'Leptocoma zeylonica' 'Halcyon smyrnensis' 'Orthotomus sutorius' \
  'Pycnonotus luteolus' 'Acridotheres tristis'
.venv-audio/bin/python scripts/download_xeno_canto.py \
  --output data/raw/proxy_audio/ESC-50-master/xeno_canto_extra --box 8,72,22,80 --per-species 20 \
  --additional-subset data/raw/proxy_audio/ESC-50-master/xeno_canto \
  --base-config configs/proxy_audio.yaml --output-config data/proxy_audio_xc.yaml \
  'Prinia socialis' 'Eudynamys scolopaceus' 'Oriolus xanthornus'
.venv-audio/bin/python tests/audio/make_observations.py --config data/proxy_audio_xc.yaml
.venv-audio/bin/python -m canopy.audio.stage --config data/proxy_audio_xc.yaml
```

OUTPUTS: `artifacts/proxy_audio_v1/` has 2,000 rows in `audio_windows.parquet` and a `(2000, 1536)` float32 `embeddings/perch.npy`. `artifacts/proxy_audio_v1_xc/` has 4,467 rows and a `(4467, 1536)` float32 matrix. Both contain `embeddings/perch.json` and `logs/audio.json`. The unassigned fixture `observations.parquet` remains local for each proxy. Regional audio, attribution CSVs and `data/proxy_audio_xc.yaml` remain local.

CHOICES: Resample once per file, center-pad the tail and use BMZ's Perch normalization. Compute quality before padding and normalization from native-rate mono. The RMS audibility and quantile-energy SNR terms are fixed heuristics, with clipping reducing the result. Batch 16 windows across files and reuse compatible observation rows on expansion. Use a fixed window index in source order. Exclude test and holdout-test audio when assignments are present, per the evaluation ownership rule. Use independent sigmoid scores to meet §5's range and preserve the pretrained class order. Regional selection used quality A/B and licensed derivative-friendly recordings in the stated boxes, capped at 60 seconds.

RESULTS: The corrupt fixture returned 19 windows for 20 selected observations and logged one `NoBackendError`. The repeat printed `audio: skipped (19 cached windows)`. The full ESC-50 run printed `audio: 2000 windows from 2000 observations (0 skipped)`. The combined run printed `audio: 4467 windows from 2215 observations (0 skipped)`, including 215 recorded clips across 13 regional species. Four regional species had fewer than 20 eligible clips in the selected bounds. Both datasets are proxy fixtures with no split assignment. One ESC-50 clip matched the public BMZ embedding path to maximum absolute difference `5.811453e-07`. After switching the score representation, reran ESC-50 and applied the same sigmoid to the combined run's cached logits without rerunning its 4,467 model embeddings. Both final caches skipped and both matrices passed finite-value, dtype, shape, index, label-score and null checks.

TESTS: `.venv-audio/bin/python -m pytest tests/audio/` passed 6 tests. `.venv-audio/bin/python -m pytest tests/test_contract.py` exited 4 because the file is absent from `origin/main`. Checked the produced Parquet schema, unique unit IDs, contiguous embedding row links, dtype, shape, bounded ordered top scores, and null downstream fields with PyArrow and NumPy. `UV_CACHE_DIR=/tmp/canopy-uv-cache uv pip check --python .venv-audio/bin/python` and `git diff origin/main...HEAD --check` passed.

NOT TESTED: INT-02 integration, split-assigned production data, and team contract suite. No classifier fitting or decision metrics.

REVIEW FIRST: Window boundaries and caching in `canopy/audio/stage.py`; quality heuristic in `canopy/audio/windows.py`.

DOCS UPDATED: `canopy/audio/README.md` and public entry-point docstrings.

CONTRACT: §7.4 and §6 outputs checked against local schema and embedding assertions. Team contract test remains pending. The evaluator owns test-split audio under the existing leakage rule.

DEPENDENCIES ADDED: Explicitly pinned installed `pyyaml==6.0.5`, `tqdm==4.70.2`, `requests==2.34.2`, `soundfile==0.14.0`.

KNOWN ISSUES / RISKS: Pretrained sigmoid scores saturate on this proxy. Use them as supporting evidence. Several Xeno-canto media responses failed decoding and were bypassed during sampling. Local ONNX inference ran outside Codex's execution sandbox, as in AUD-01. Fixture-backed verification started after the original 21:00 deadline.

TIME SPENT: About 16 minutes by the workspace clock.

## AUD-03, 19 Dec 2026 23:37 IST

TASK: AUD-03 / Align the stage, then the noise gate

BRANCH: audio/noise-gate

STATUS: partial — alignment verified, real fit blocked on BRN-01b and split artifacts

WHAT CHANGED:
- `canopy/audio/stage.py` embeds all readable observations, loads shared config and schema, uses the new ONNX constructor, and stores its private cache manifest outside the contract log directory.
- `canopy/audio/probe.py` uses the same Perch ONNX constructor and embedding output.
- `canopy/audio/fit.py` implements train-only logistic regression, validation metrics and all-window probability writes.
- `tests/audio/test_noise_split.py` verifies both evaluation splits are embedded, only train rows reach the estimator's fit method, and all windows receive predictions.
- `requirements-audio.txt` pins the upstream Model Zoo archive and the fit dependencies. Updated `canopy/audio/README.md`.

HOW TO RUN:
```sh
uv pip install --python .venv-audio/bin/python -r requirements-audio.txt
export HF_HOME="$PWD/models_cache/huggingface" HF_HUB_OFFLINE=1
.venv-audio/bin/python -m canopy.audio.probe data/raw/proxy_audio/ESC-50-master/audio/1-100032-A-0.wav
.venv-audio/bin/python -m canopy.audio.stage --config configs/proxy_audio.yaml --force
.venv-audio/bin/python -m canopy.audio.stage --config configs/proxy_audio.yaml
.venv-audio/bin/python -m canopy.audio.fit --config configs/proxy_audio.yaml
.venv-audio/bin/python -m pytest tests/test_contract.py
.venv-audio/bin/python -m pytest tests/audio/
.venv-audio/bin/python -m canopy.common proxy_audio_v1
```

OUTPUTS: Updated the local ESC-50 `audio_windows.parquet`, `embeddings/perch.npy` and sidecar with 2,000 rows, plus its stage log. The run used real clips and an existing unassigned observation fixture. The real classifier artifact and noise probabilities are pending.

CHOICES: PyPI 0.14.2 does not expose `Perch2(format="onnx")`. Pin upstream commit `46558928349c53434dcae0024d0b6f55b62258de` (0.14.3 source build) and reuse the classifier-enabled Hugging Face checkpoint. Normalize vectors with `canopy.common.read_embeddings`. Use split roles for labels and config seed for fitting. Validation averages window scores per clip, uses the classifier's 0.5 decision boundary and reports trapezoidal PR-AUC plus clip and group counts. Fixture tests use an estimator spy and do not report synthetic metrics.

RESULTS:
```text
provider=CPUExecutionProvider
sample_rate_hz=32000
window_seconds=5
embedding_size=1536
seconds_per_clip=0.130
audio: 2000 windows from 2000 observations (0 skipped)
audio: skipped (2000 cached windows)
```
Probe timing covers one real ESC-50 clip after model load. Full ESC-50 rerun covers the unsplit proxy. Real train/val clip and group counts, precision, recall and PR-AUC are unavailable. The fit CLI returned `FileNotFoundError: missing input: artifacts/proxy_audio_v1/splits.parquet`. BRN-01b was absent from `origin/main` after the final fetch, so no real fit was attempted on a substitute split.

TESTS:
```text
pytest tests/test_contract.py: 30 passed, 27 warnings in 1.57s
pytest tests/audio/: 8 passed, 2 warnings in 1.42s
artifacts/proxy_audio_v1: contract OK
uv pip check: Checked 121 packages in 8ms; All installed packages are compatible
```
Two early combined runs returned `3 failed, 35 passed` and `1 failed, 37 passed`. The first caught the cache being treated as a stage log (`logs/audio_cache.json: missing keys ['finished', 'n_in', 'seconds', 'started']`) and a fixture call reaching a missing log directory. Shared JSON writes and relocation of the manifest resolved both. The second caught `audio_windows.noise_prob: NaN or infinity; missing values must be null` in the embedding fixture; Arrow row reads preserved its nulls. The first installation attempt failed with `fatal: early EOF` during Git fetch. The first archive URL then failed uv's file-extension check. The commit-addressed GitHub URL ending in `.tar.gz` installed successfully. Pandas timezone deprecation and sandboxed Arrow CPU-information warnings were nonfatal.

NOT TESTED: Real classifier training, model artifact on real data, real all-split probabilities and validation metrics. Integration with BRN-01b is pending.

REVIEW FIRST: `_labelled`, `_fit_train` and `run` in `canopy/audio/fit.py`.

DOCS UPDATED: `canopy/audio/README.md` and new fit entry-point docstrings.

CONTRACT: Audio output passed the shared validator, and fixture tests verified feature and fit split boundaries. Real fit acceptance remains blocked.

DEPENDENCIES ADDED: Pinned Model Zoo 0.14.3 source archive at the commit above, `joblib==1.6.0`, `scikit-learn==1.9.1`.

KNOWN ISSUES / RISKS: The pinned ONNX API is from an upstream commit ahead of the latest published release. Proxy metrics require a real grouped split after BRN-01b merges.

TIME SPENT: About 7 minutes by the workspace clock.

## DAT-02 handoff, 20 Dec 2026 02:26 IST

TASK: Publish the AUD-02 regional audio for Data

BRANCH: audio/review-fixes

STATUS: done

OUTPUTS: [Nilgiris audio v1](https://github.com/MassGethu/Echo/releases/tag/data-nilgiris-audio-v1) lists `nilgiris_audio_v1.zip` (647,470,481 bytes). SHA-1: `7680e7502e5a0a4ce666180c3f3c62e617da0723`. The uploaded asset's SHA-256 matched the local ZIP (`b75aa4dd040c507f63235ea7cfb2b202db5323fe84a2a2e2bcf99a69e9edf392`).

RESULTS: Published 215 of 215 source rows, matching the AUD-02 worklog. The original subsets contain 155 and 60 clips respectively. One recording (`Orthotomus sutorius`) is dated 2025-09-01 or later, and one recording has an unavailable date. Zero files or rows were excluded.

| Species | Clips |
|---|---:|
| Acridotheres tristis | 12 |
| Centropus sinensis | 8 |
| Dicrurus macrocercus | 11 |
| Eudynamys scolopaceus | 20 |
| Halcyon smyrnensis | 20 |
| Leptocoma zeylonica | 20 |
| Oriolus xanthornus | 20 |
| Orthotomus sutorius | 20 |
| Prinia socialis | 20 |
| Psilopogon haemacephalus | 4 |
| Psilopogon viridis | 20 |
| Pycnonotus jocosus | 20 |
| Pycnonotus luteolus | 20 |

CHECKS: Matched every row to the recording ID and WAV, decoded every file, and checked duration, recordist, source URL and allowed licence. ZIP integrity test passed. The 218 ZIP entries are the 215 WAVs, two `recordings.csv` files beside their respective `audio/` folders, and `CREDITS.txt`. The file and metadata checks found no secrets, ESC-50 or unrelated files. Original data and CSVs stayed local; only this worklog entered Git.

TESTS: The first `gh release create` attempt returned `read: connection reset by peer` during upload. The unfinished draft disappeared, and a fresh run of the same command succeeded. `gh release view data-nilgiris-audio-v1 --repo MassGethu/Echo` returned `draft: false` and `asset: nilgiris_audio_v1.zip`. No merge or pull request was made.

## AUD-03b, 20 Dec 2026 02:26 IST

TASK: AUD-03b / Finish the noise gate

BRANCH: audio/review-fixes

STATUS: partial — missing-role behavior verified; real metrics blocked by the split stage on main

WHAT CHANGED: `canopy/audio/fit.py` now warns and exits successfully when a training role is absent, removes the old model, and clears `noise_prob`. When a validation role is absent it fits on train, writes predictions, and reports unavailable precision, recall and PR-AUC as null. `tests/audio/test_noise_split.py` covers each missing role in train and val. Updated `canopy/audio/README.md`.

HOW TO RUN:
```sh
.venv-audio/bin/python -m pytest -q tests/audio tests/test_contract.py
HF_HOME="/Users/aryandixit/Echo/models_cache/huggingface" HF_HUB_OFFLINE=1 \
  .venv-core/bin/python -m canopy.pipeline.run --config configs/proxy_audio.yaml --available
```

OUTPUTS: The fixture checks cover stale model removal, null probabilities, and successful prediction when metrics are unavailable. The real run produced observations and profile artifacts in an isolated export of `origin/main` (`c399483`) with the local Audio code and existing data and environments. It stopped before writing an approved split or fitting a real model. The current branch was not merged.

CHOICES: Keep missing metrics null and list the available clip/group counts. Use only train assignments for fitting. Ran the main pipeline from an isolated export because this handoff explicitly prohibited a merge. The later `origin/main` head `8985600` had no changes under `canopy/split` compared with the tested snapshot.

RESULTS: ESC-50 ingestion matched `2000 of 2000 rows` and finished with `in=2000 out=2000 warnings=0`. The subsequent real split finished with `in=2000 out=0 warnings=1` and raised:
```text
canopy.common.validate.ContractError: splits: holdout splits contain rows that are not held-out species
STOPPED: stage 'split' failed (canopy.split.stage, exit code 1). Full output: artifacts/proxy_audio_v1/logs/output/canopy.split.stage.log
```
No validation precision, recall, PR-AUC, or train/validation counts were computed from a rejected split.

TESTS: `.venv-audio/bin/python -m pytest -q tests/audio tests/test_contract.py` returned `43 passed, 34 warnings in 3.74s`. `git diff --check` passed. The real pipeline command exited 1 at split validation.

NOT TESTED: Real classifier fit and validation with the corrected, merged split.

REVIEW FIRST: Missing-role branches in `canopy/audio/fit.py`.

DOCS UPDATED: Audio README and this worklog.

CONTRACT: Fixture checks pass. The upstream split violates the held-out role rule on real ESC-50 and blocks fit. BRN-01c was not merged at the last fetch.

DEPENDENCIES ADDED: none.

KNOWN ISSUES / RISKS: Real acceptance remains pending until the corrected split reaches main and passes validation.

## AUD-03b / PR 6 review, 20 Dec 2026 02:55 IST

TASK: Handle audio preparation failures and finish real noise-gate validation

BRANCH: audio/review-fixes (PR 6)

STATUS: done

WHAT CHANGED: `canopy/audio/stage.py` records failed observation IDs in the private embedding manifest. `canopy/audio/fit.py` warns for missing windows explained by those failures and rejects unexplained gaps. `tests/audio/test_noise_split.py` exercises a failing `_prepare`, preserves the partial-input regression, and checks both missing-role behaviors for either role.

HOW TO RUN:
```sh
.venv-audio/bin/python -m pytest -q tests/audio
.venv-core/bin/python -m pytest -q --ignore tests/vision
HF_HOME="$PWD/models_cache/huggingface" HF_HUB_OFFLINE=1 .venv-core/bin/python -m canopy.pipeline.run --config configs/proxy_audio.yaml --available
.venv-core/bin/python -m canopy.common proxy_audio_v1
```

OUTPUTS: ESC-50 split has 2,000 observations. Fit wrote local `models/noise_clf_perch.joblib` and populated `noise_prob` for all 2,000 audio windows. The generated split CSV is kept with the local artifacts.

CHOICES: Accept missing observations only when the embedding manifest records their preparation failures. Legacy caches refresh the failure record on their next stage run. Fit metrics cover the known and noise roles in val and use mean probabilities per clip with the existing 0.5 decision boundary.

RESULTS: The pipeline printed the following real ESC-50 counts and metrics:
```json
{"train": {"clips": 873, "groups": 645, "known_clips": 196, "noise_clips": 677, "windows": 873}, "val": {"clips": 285, "groups": 216, "known_clips": 60, "noise_clips": 225, "pr_auc": 0.999158381134797, "precision": 0.9739130434782609, "recall": 0.9955555555555555, "windows": 285}}
```

TESTS: Audio tests returned `14 passed, 8 warnings in 2.80s`. Full tests excluding Vision returned `136 passed in 18.14s`. The first pipeline attempt on the earlier main failed with `ContractError: splits: holdout splits contain rows that are not held-out species`. After merging the updated main with BRN-01c, the same command returned `Available stages finished; artifacts match the contract.` The direct validator returned `artifacts/proxy_audio_v1: contract OK`.

NOT TESTED: Vision model tests and downstream Brain or ecology stages. No results are reported for test or holdout splits.

REVIEW FIRST: `failed_obs_ids` in the stage cache and the missing-window check in `fit.run`.

DOCS UPDATED: This worklog; missing-role behavior remains documented in the Audio README.

CONTRACT: Passed the real proxy artifact check.

DEPENDENCIES ADDED: none.

KNOWN ISSUES / RISKS: These validation results use ESC-50, a proxy dataset.


## AUD-04 / Nilgiris regional audio

TASK: Expand the regional Xeno-canto collection and embed the local audio proxy

BRANCH: audio/regional

STATUS: partial — regional collection and embedding verified; Kenya and manual voice review pending

WHAT CHANGED: `scripts/download_nilgiris_audio.py` adds checklist-driven acquisition with ordered targets, alias queries, local catalogue checkpoints, recording-ID and PCM deduplication, dated-recording preference, attribution metadata and a collection byte budget. `tests/audio/test_nilgiris_download.py` covers candidate ordering, canonical names, resume and duplicate/short-clip handling. Updated the Audio README.

HOW TO RUN:
```sh
git fetch origin
git show origin/data/nilgiris:configs/reference/nilgiris_species.csv > /tmp/nilgiris_species.csv
for target in 10 40; do
  .venv-audio/bin/python -m scripts.download_nilgiris_audio \
    --species-list /tmp/nilgiris_species.csv --output data/raw/nilgiris_audio_v2 \
    --existing data/raw/proxy_audio/ESC-50-master/xeno_canto \
    --existing data/raw/proxy_audio/ESC-50-master/xeno_canto_extra \
    --box 8,72,22,80 --recent-from 2025-09-01 \
    --output-config data/nilgiris_audio_v2.yaml --target "$target"
done
.venv-core/bin/python -m canopy.ingest.stage --config data/nilgiris_audio_v2.yaml --force
export HF_HOME="$PWD/models_cache/huggingface" HF_HUB_OFFLINE=1
.venv-audio/bin/python -m canopy.audio.stage --config data/nilgiris_audio_v2.yaml
.venv-audio/bin/python -m canopy.audio.stage --config data/nilgiris_audio_v2.yaml
.venv-core/bin/python -m canopy.common nilgiris_regional_audio
```

OUTPUTS: Local recordings and attribution CSV under `data/raw/nilgiris_audio_v2/`; local ingest config `data/nilgiris_audio_v2.yaml`; checkpoints and phase reports under `data/raw/.nilgiris_audio_v2-checkpoint/`. The collection is 2,940,503,413 bytes including the manifest, of which 2,940,304,204 bytes are WAVs. The 6,000,000,000-byte stop was not reached.

CHOICES: Used Data's checklist from `adbbe0e28b0f3b1b1a004b0c73d11284c5af18a0` via `git show`. The species CSV was not committed. Queried each canonical name and distinct listed alias in the prior pilot's broader regional box (8–22°N, 72–80°E), then filed each WAV under the checklist's canonical scientific name. The recorded-year query supplements the general search. Recency counts use recording date, not upload date. Selection favours recent clips and spreads requests across recordists and dates, using recording quality as a tie-breaker. Allowed derivative-compatible Creative Commons licences. Saved clips are capped at 60 seconds and compared as decoded PCM, including sample rate and channels. No missing species was replaced with another.

RESULTS: First pass saved 342 clips with 9 recent recordings; 24 species had at least 10 clips, 3 had 1–9, and 15 had none. Final collection has 695 clips from 27 species including 15 recorded on or after 2025-09-01. It spans 125 recordists and 463 dated recordist/day groups; one recording has no exact date. Seven species reached 40 clips. The catalogue column counts matching regional API recording IDs before eligibility checks, not recordings worldwide.

SKIPPED: 13 clips under three seconds; 5 exact decoded-audio duplicates, including XC335670 and XC577886 from the known pairs; 567 licence exclusions; 6 media/decode errors. The retained pair representatives are XC335671 and XC577887. Counts are unique rejected IDs across both passes.

| Species | First pass | Final | From 2025-09-01 | XC catalogue |
|---|---:|---:|---:|---:|
| Psilopogon haemacephalus | 10 | 28 | 0 | 53 |
| Centropus sinensis | 10 | 34 | 0 | 54 |
| Acritillas indica | 10 | 22 | 3 | 44 |
| Copsychus saularis | 0 | 0 | 0 | 0 |
| Pavo cristatus | 10 | 25 | 0 | 42 |
| Duttaphrynus melanostictus | 0 | 0 | 0 | 2 |
| Rhacophorus malabaricus | 0 | 0 | 0 | 6 |
| Spilornis cheela | 10 | 20 | 0 | 34 |
| Pseudophilautus wynaadensis | 0 | 0 | 0 | 0 |
| Passer domesticus | 10 | 13 | 0 | 20 |
| Clinotarsus curtipes | 1 | 1 | 0 | 1 |
| Saxicola caprata | 10 | 11 | 0 | 39 |
| Raorchestes signatus | 0 | 0 | 0 | 0 |
| Pycnonotus cafer | 10 | 22 | 0 | 39 |
| Rhacophorus lateralis | 0 | 0 | 0 | 0 |
| Spilopelia chinensis | 10 | 12 | 1 | 34 |
| Pedostibes tuberculosus | 0 | 0 | 0 | 0 |
| Raorchestes akroparallagi | 0 | 0 | 0 | 0 |
| Motacilla maderaspatensis | 10 | 26 | 1 | 40 |
| Raorchestes ponmudi | 0 | 0 | 0 | 0 |
| Dinopium benghalense | 10 | 17 | 1 | 38 |
| Raorchestes ochlandrae | 0 | 0 | 0 | 0 |
| Acridotheres fuscus | 9 | 9 | 0 | 13 |
| Uperodon triangularis | 0 | 0 | 0 | 0 |
| Ardeola grayii | 4 | 4 | 0 | 10 |
| Polypedates occidentalis | 0 | 0 | 0 | 0 |
| Cyornis tickelliae | 10 | 40 | 2 | 100 |
| Raorchestes anili | 0 | 0 | 0 | 0 |
| Merops orientalis | 10 | 17 | 0 | 27 |
| Micrixalus saxicola | 0 | 0 | 0 | 0 |
| Ghatixalus variabilis | 0 | 0 | 0 | 0 |
| Psilopogon viridis | 20 | 40 | 2 | 107 |
| Pycnonotus jocosus | 19 | 35 | 0 | 63 |
| Dicrurus macrocercus | 11 | 31 | 0 | 55 |
| Leptocoma zeylonica | 20 | 35 | 1 | 58 |
| Halcyon smyrnensis | 20 | 40 | 3 | 61 |
| Orthotomus sutorius | 20 | 40 | 1 | 80 |
| Pycnonotus luteolus | 19 | 31 | 0 | 48 |
| Acridotheres tristis | 11 | 22 | 0 | 32 |
| Prinia socialis | 20 | 40 | 0 | 79 |
| Eudynamys scolopaceus | 19 | 40 | 0 | 97 |
| Oriolus xanthornus | 19 | 40 | 0 | 86 |

EMBEDDING: Ingest printed `695 of 695 rows matched 695 files` and `warnings=0`. CPU Perch wrote 7,734 windows from 695 readable clips with 0 skipped. The initial audio stage took 267.000 seconds for 339.173 minutes of source audio, or **0.787 seconds of processing per source audio minute**. A second run printed `audio: skipped (7734 cached windows)` and logged 0.0175 seconds. The shared validator returned `artifacts/nilgiris_regional_audio: contract OK`.

QUIET WINDOWS: Using a diagnostic cutoff of native mono RMS ≤ −50 dBFS, 629 of 7,734 windows from 95 clips were near-silent. Their quality scores had minimum 0.0000, median 0.0704 and maximum 0.2195. This cutoff is for reporting quiet windows, not a gate threshold.

VOICE CHECK: The audio input interface could not play back the six eight-second excerpts to the reviewer. An offline Whisper screen on XC212061, XC163842, XC196707, XC426341, XC196576 and XC241798 gave ambiguous or invalid transcriptions, so recordist speech remains unverified.

TESTS: `.venv-audio/bin/python -m pytest -q tests/audio` passed 16 tests; the final `.venv-core/bin/python -m pytest -q --ignore tests/vision` passed 161 tests after rebasing onto the latest main. The first API search returned HTTP 400 on an unquoted year comparison. Quoting the comparison resumed successfully. Libsndfile logged some MPEG header warnings during acquisition; corpus ingest subsequently verified every retained WAV. No exact duplicate files remained in ingestion.

NOT TESTED: Kenya field audio, because `configs/soundscape.yaml` was absent on main; direct listening of the speech excerpts; split-specific or detection metrics on the combined Data dataset.

REVIEW FIRST: Candidate eligibility, `_digest`, collection byte accounting and resume in `scripts/download_nilgiris_audio.py`.

DOCS UPDATED: Audio README and this worklog.

CONTRACT: Shared validator passed the local regional artifacts. Data owns the published combined config and source checklist. No recordings, cached responses or credentials entered Git, and no Release was created.

DEPENDENCIES ADDED: none.

### Verification against the merged species list

Merged `origin/main` at `ba8ad04` into `audio/regional`. The checked-in `configs/reference/nilgiris_species.csv` is byte-identical to the checklist used above. Re-ran the 40-clip command with `--species-list configs/reference/nilgiris_species.csv` and the existing checkpoints. It completed all 42 bird and frog entries with the same totals: 695 clips, 27 covered species, 15 clips dated from 2025-09-01, and 15 species with zero eligible regional clips. No new recordings were needed for this verification.

### AUD-04 Nilgiris audio v2 release

TASK: AUD-04 regional audio release
BRANCH: `audio/release-v2`, based on merged main at `148990a`
STATUS: done

OUTPUTS: [GitHub release](https://github.com/MassGethu/Echo/releases/tag/data-nilgiris-audio-v2) · [Download ZIP](https://github.com/MassGethu/Echo/releases/download/data-nilgiris-audio-v2/data-nilgiris-audio-v2.zip)

| Asset | Bytes | SHA-256 |
| --- | ---: | --- |
| `data-nilgiris-audio-v2.zip` | 1,189,779,786 | `70dd3ce98887904c6c84e4e36424bb962cc4480039d34ce4e56c82610d3f2cc9` |

RESULTS: 695 recordings across 27 species. All 695 PCM-16 WAVs were encoded as PCM-16 FLAC and checked for exact decoded samples, sample rates and channels. The source WAVs were retained. The manifest was checked field by field after changing the filename extensions. Its per-recording recordist, source URL and licence provide attribution. Licence counts are 625 CC BY-NC-SA 4.0, 39 CC BY-NC-SA 3.0 and 31 CC BY-SA 4.0. The archive contains 695 FLACs and the manifest, passed the ZIP CRC check and fit below 1.9 GB.

TESTS: `.venv-core/bin/python -m pytest tests/test_contract.py tests/audio -q` passed 47 tests. After approval and publication, `gh release download data-nilgiris-audio-v2 --repo MassGethu/Echo --pattern data-nilgiris-audio-v2.zip --dir "$release_verify_dir"` downloaded the asset into a fresh directory. `shasum -a 256` on the downloaded file matched the SHA-256 above.

HUMAN REVIEW: Silero VAD 6.2.0 (ONNX, 16 kHz mono) ranked clips by their peak mean score across a 0.8-second window. These are listening candidates. Human confirmation is pending.

| Xeno-canto ID | Seconds from start |
| --- | ---: |
| XC489908 | 35.648–36.448 |
| XC676987 | 4.320–5.120 |
| XC198407 | 5.216–6.016 |
| XC195760 | 14.368–15.168 |
| XC195756 | 6.368–7.168 |
| XC575100 | 18.880–19.680 |
| XC565301 | 14.176–14.976 |
| XC571419 | 59.200–60.000 |
| XC358515 | 15.488–16.288 |
| XC684252 | 2.912–3.712 |

DOCS UPDATED: Audio worklog and release notes.
DEPENDENCIES ADDED: None to the repository. Silero VAD was installed locally for the one-off review.

### GHO-03 field priorities and held-out evaluation

TASK: GHO-03
BRANCH: audio/ghost-plan from origin/main
STATUS: partial pending upstream occupancy integration
WHAT CHANGED: `canopy/ghost/plan/` scores, ranks and selects sites.
`canopy/ghost/evaluate/` fits and scores by CAL site fold.
`tests/ghost/test_plan_exact.py` and `tests/ghost/test_evaluate_folds.py`
check exactness, constraints, leakage and deterministic output.
HOW TO RUN: `.venv-core/bin/python -m tests.fixtures.ghost.make_artifacts --dataset-id ghost_fixture`
then `.venv-core/bin/python -m canopy.ghost.run --config configs/ghost/ghost_fixture.yaml --stages plan,evaluate --available`.
OUTPUTS: `ghost_priority.parquet` (one row per site), `field_plan.json`,
`ghost_eval.json`.
CHOICES: Use interval width to scale conservation-weighted decline
probability. Solve the exact budgeted problem with a cost frontier per region.
Baseline visits reserve enough budget for the minimum. Use Git's commit date
to keep artifact bytes stable at a fixed revision.
RESULTS: Both fixture CLI stages printed contract OK, and all three SHA checks
matched on rerun. Fixture model outputs are integration evidence only.
TESTS: `.venv-core/bin/python -m pytest -q tests/ghost tests/test_contract.py`
passed 60 tests. The first CLI attempt found a NumPy integer in the plan JSON.
Casting audit cost to a Python integer fixed serialization.
NOT TESTED: Vani's fit and predictions. No occupancy branch was available at
the first verification. All six source CSVs are present locally under the
ignored `data/raw/ghost/` directory.
REVIEW FIRST: `select`, `_fold_plan`, and the fit/predict truth boundaries.
DOCS UPDATED: Stage READMEs and entry-point docstrings.
CONTRACT: compliant on fixtures.
DEPENDENCIES ADDED: none.
KNOWN ISSUES / RISKS: Small held-out folds can miss the site minimum. Evaluation
records infeasibility without relaxing the constraints.
TIME SPENT: About 15 minutes through fixture verification.

Open questions
- Confirm whether the dashboard wants regional counts over all sites as well
  as the configured candidate set. The plan currently summarizes candidates.
- Confirm how the dashboard should display unavailable occupancy metrics.
  The report carries an explicit disclosure and empty metric objects.

Contract requests
- None.

Final verification update. The fixture priority table has 24 rows.
`.venv-core/bin/python -m pytest -q --ignore=tests/vision --ignore=tests/audio`
passed 250 tests with two ingest warnings. After changing the stand-in's
regional summaries to use only its fold predictions, the two evaluation
tests passed again. PR 27 is open as a draft. The latest fetch found
`data/ghost-clean` but no `brain/ghost-occupancy`, so the model-backed
evaluation remains unverified.

### GHO-03 organiser-data integration

TASK: Run the full Ghost pipeline and verify CAL evaluation
BRANCH: audio/ghost-plan, PR 27
STATUS: done
WHAT CHANGED: Evaluation JSON and README disclose the use of unlabeled
surveys in prior estimation and the limits of reusing CAL-tuned settings.
HOW TO RUN: In an isolated checkout of this branch, add only
`canopy/ghost/clean` from `6afb5e5` and `canopy/ghost/occupancy` from
`d808b8a` with `git archive REV PATH | tar -x`. Link the ignored
`data/raw/ghost` directory. Run
`python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml`
using the core venv and this repository's Git metadata.
OUTPUTS: All four stages passed the contract. The priority table has 120
rows. The BLIND field plan has 18 sites at cost 30, with 6 CENTRAL, 8 NORTH
and 4 SOUTH. Evaluation covers 60 CAL sites in five folds of 12 sites.
CHOICES: Preserve upstream model and configuration. Report that the upstream
trend defaults were chosen using organiser CAL folds. Independently check
the raw baseline against cleaned detections and CAL reference rows.
RESULTS: On 2,400 CAL rows, corrected and raw Brier scores were 0.102 and
0.257, and AUROC was 0.933 and 0.744. On 600 site/species pairs, loss F1 was
0.612 and 0.458. Of 160 raw loss flags, 97 were false. Independent checks
confirmed four held-out sites per region per fold, unique visits and true-loss
weights for every deterministic fold plan and baseline. The configured
0.90 probability interval contained zero of the observed binary outcomes.
This diagnostic does not measure coverage of the underlying probabilities.
TESTS: `python -m pytest -q tests/ghost tests/test_contract.py` passed 60
tests. A second occupancy, plan and evaluation run matched SHA checks for
the priority parquet and both JSON reports at the same revision.
NOT TESTED: BLIND accuracy, since no reference truth is available.
REVIEW FIRST: Evaluation disclosures in `canopy/ghost/evaluate/__init__.py`.
DOCS UPDATED: Evaluate README and this worklog.
CONTRACT: compliant.
DEPENDENCIES ADDED: none.
KNOWN ISSUES / RISKS: Upstream CAL threshold selection limits interpretation
of label and field-plan performance as independent tuning validation.
TIME SPENT: About three minutes.

### GHO-03 regional coverage and field-plan display fixes

TASK: Replace binary coverage and align region summaries with selected visits

BRANCH: audio/ghost-fixes

STATUS: done

WHAT CHANGED: Evaluation uses fold-specific regional occupancy intervals.
The plan reports selected-site statistics and keeps the candidate priority
total separately. Each selected site's reason uses its own breakdown.
The fixture checks both coverage levels, regional sums and reason diversity.

HOW TO RUN: Run `python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml`
in an isolated checkout containing the clean package from `6afb5e5` and the
occupancy package from `d808b8a`, with the six ignored organiser CSVs available
under `data/raw/ghost/`. Main had neither upstream package at verification time.
This branch includes PR 27's existing plan and evaluation commits.

OUTPUTS: `ghost_eval.json` reports regional interval coverage at both levels.
`field_plan.json` describes 18 selected sites at cost 30.

CHOICES: Match the true share to each interval within the same held-out
fold, region, species and wave. For all-species intervals, pool site/species
observations within the region and wave. Count each interval once. Visit
reasons name up to two species with the largest positive priority terms.

RESULTS: Across 60 CAL sites and five folds on organiser synthetic data,
579 of 600 region/species/wave intervals contained the true share (96.5%).
For region/wave intervals across all species, 53 of 60 contained the true
share (88.3%). Nominal coverage was 90% in both comparisons. The selected
priority totals were 23.6245 CENTRAL, 35.2865 NORTH and 10.9700 SOUTH.

TESTS: All four Ghost stages printed contract OK.
`.venv-core/bin/python -m pytest -q --ignore=tests/vision --ignore=tests/audio`
passed 251 tests. Ghost and contract tests passed 61 tests.

NOT TESTED: BLIND coverage because BLIND sites have no reference truth.

REVIEW FIRST: `_interval_checks`, the selected-only region summaries and
`_reason`.

DOCS UPDATED: Evaluation and plan READMEs.

CONTRACT: compliant.

DEPENDENCIES ADDED: none.

KNOWN ISSUES / RISKS: Coverage counts are fold-level interval checks on
synthetic CAL data. The species-level and all-species rates summarize
different sets of intervals.

TIME SPENT: About four minutes.
### AUD-06 split-local noise and overlap mixtures

TASK: AUD-06 noise and overlap tests

BRANCH: `audio/mixtures` from `origin/main` at `cd9dea9`, contract 1.7

STATUS: done for smoke validation

WHAT CHANGED: `canopy/audio/mixtures.py` builds split-local WAVs and provenance, runs the existing Perch audio stage and applies the reference noise gate. `canopy/audio/stage.py` exposes the existing stage under its dataset lock and accepts the Perch model already loaded by the mixture builder. `tests/audio/test_mixtures.py` checks split and role isolation, SNR, deterministic provenance, overlap eligibility and cap, and bad-clip handling.

HOW TO RUN:

```sh
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -m scripts.data.make_smoke
.venv-core/bin/python -m canopy.ingest.stage --config configs/smoke.yaml
.venv-core/bin/python -m canopy.split.stage --config configs/smoke.yaml
export HF_HOME="$PWD/models_cache/huggingface"
export HF_HUB_OFFLINE=1
.venv-audio/bin/python -m canopy.audio.stage --config configs/smoke.yaml
.venv-audio/bin/python -m canopy.audio.fit --config configs/smoke.yaml
.venv-core/bin/python -m canopy.brain.fit --config configs/smoke.yaml
.venv-core/bin/python -m canopy.brain.predict --config configs/smoke.yaml
.venv-core/bin/python -m canopy.brain.decide --config configs/smoke.yaml
.venv-audio/bin/python -m canopy.audio.mixtures --config configs/smoke.yaml --split val
.venv-core/bin/python -m canopy.common smoke_mix_val
.venv-core/bin/python - <<'PY'
from canopy.audio.mixtures import mixture_config
from canopy.brain.infer import decide_upload
from canopy.common import load_config
reference = load_config("configs/smoke.yaml")
decide_upload(reference, mixture_config(reference, "val"))
PY
```

OUTPUTS: `data/smoke_mix_val/` has 17 WAVs. `artifacts/smoke_mix_val/` has 17 rows each in observations, mixtures and audio windows, plus 17 Perch vectors. All 17 windows have reference-gate probabilities. `decide_upload` wrote 17 predictions, 17 decisions and 17 fused rows. The ordinary artifact validator reported `contract OK`.

RESULTS: Three noise mixes each at 20, 10, 5, 0 and −5 dB, plus two overlaps, from three known validation clips and one validation noise clip. Recovered the source and added-noise gains by least squares from the 15 saved validation WAVs and their matched resampled inputs. Maximum absolute SNR error was 0.000000281 dB. SHA-256 lists from a normal run, a cached rerun, and a forced rerun matched for all WAVs, the observations, mixtures and window Parquets, and the Perch array. Stage timings were 5.963 s, 0.038 s and 6.222 s respectively. Upload decisions took 0.020 s.

CHOICES: Mono at Perch's input rate. RMS matching and joint peak scaling preserve relative levels. Overlaps use the shared duration and cap at 100 seeded distinct pairs. SciPy writes float WAV without the timestamped PEAK chunk that caused the first forced-run checksum comparison to fail. The smoke builder initially found the older local audio-only fixture at its destination. It was preserved under `data/smoke-local-backup.3Q334csh/original` before rebuilding the official smoke set. The fit commands above establish the missing smoke reference artifacts; the mixture command performs inference only.

TESTS: `.venv-audio/bin/python -m pytest tests/test_contract.py tests/audio -q` passed 63 tests, with 35 pandas deprecation warnings. `git diff --check` passed.

NOT TESTED: Nilgiris, because `configs/nilgiris.yaml` points to absent `data/raw/nilgiris` and the local release WAVs have a separate layout. Real test-split inference and Kenya were deferred. No test results informed settings.

REVIEW FIRST: `_candidates`, `_pairs`, and the frozen-gate call in `canopy/audio/mixtures.py`.

DOCS UPDATED: Audio README and this worklog.

CONTRACT: Compliant with 1.7 on smoke validation. No mixture split table is written.

DEPENDENCIES ADDED: None. SciPy is already installed through the existing audio dependencies.

TIME SPENT: About four minutes from branch creation to verification.

### AUD-06 overlap balance follow-up, PR 21

Merged `origin/main` at `f0cebc0` into `audio/mixtures`. The seeded selector ranks eligible unused pairs by the larger then smaller endpoint use count, then by species-pair count. The less-used first position breaks orientation bias. Failed mixes do not count toward coverage. Noise selection and the 100-pair cap are unchanged.

TESTS: `.venv-audio/bin/python -m pytest tests/test_contract.py tests/audio -q` passed 64 tests. On the seeded 40-clip, four-species fixture, all 40 clips appeared five times across 100 unique pairs, all 40 appeared first, no clip appeared first more than four times, and each species pair occurred 16 or 17 times. The tests verify reproducibility and variation across seeds.

SMOKE: `.venv-audio/bin/python -m canopy.audio.mixtures --config configs/smoke.yaml --split val` retained 15 noise mixes and two overlaps. `.venv-core/bin/python -m canopy.common smoke_mix_val` passed. WAV and provenance hashes matched throughout. The first rerun reused some windows from the previous algorithm and differed from a forced run in window and embedding bytes. After a clean embedding rebuild, cached and forced runs matched across all checked files.

NOT TESTED: The balanced selector has not been rerun locally on real Nilgiris. The manager's earlier Nilgiris check covered SNR, split isolation and the contract before this follow-up. AUD-05 remains gated on PR 21 merging into main.

### AUD-06 overlap reuse cap

TASK: PR 21 overlap cap  
BRANCH: audio/mixtures  
STATUS: done for local validation  
WHAT CHANGED: Mixture selection checks whether a lower maximum endpoint use
is possible when the seeded coverage pass exceeds the cap. Added a cap regression test.  
HOW TO RUN: `.venv-audio/bin/python -m pytest tests/audio/test_mixtures.py tests/test_contract.py -q`  
OUTPUTS: Existing mixture formats.  
CHOICES: Use both endpoint positions when counting clip reuse. Preserve the
species-balanced pass when it attains the same cap.  
RESULTS: The 100-clip regression produces 100 pairs with at most two uses per clip.  
TESTS: 49 passed.  
NOT TESTED: Full Nilgiris validation regeneration.  
REVIEW FIRST: `_minimum_reuse`.  
DOCS UPDATED: Audio README.  
CONTRACT: compliant.  
DEPENDENCIES ADDED: none.  
KNOWN ISSUES / RISKS: Exact fallback may be slower on very large splits.  
TIME SPENT: About five minutes.

Real-audio follow-up. Joined local FLAC paths to the published
`origin/data/nilgiris-audio-v2:configs/splits/nilgiris_v1_splits.csv`
using the canonical `nilgiris_v1` observation IDs. Ran `_pairs` from the
pushed branch with seed 42 and `_decode` at 32 kHz on the 68 matching
known validation recordings across 15 species. The selector produced 100
cross-species, cross-group overlaps with 68 distinct first clips, 77
species combinations and at most three uses per clip across both
positions. Two uses cannot cover 200 endpoints across 68 clips. This
check covers the locally available FLAC subset. Full-corpus embedding
and inference were outside this check.

### Canopy projector UI polish

TASK: Polish the Survey sheet and Sonagram pages for the demo

BRANCH: audio/ui-polish from origin/main at 5c265a9

STATUS: done

WHAT CHANGED:
- Explorer templates and CSS put the verdict, species, confidence and reason
  before measurements. The audio strip and its playback controls stay together.
- Overview leads to case review and inspection. Discovery groups the selected
  case's support, next step and actions, with a bounded review queue.
- Evaluation uses equally styled comparison columns and scrollable tables.
- Ghost uses the shared header styling and a distinct dashed replay line.
- The case undo test checks the deliberately revised case heading.

HOW TO RUN:
```sh
.venv-core/bin/python app/make_sample.py
.venv-core/bin/python -m tests.fixtures.ghost.make_artifacts
.venv-core/bin/python app/manage.py migrate
CANOPY_GHOST_DATASET=ghost_sample .venv-core/bin/python app/manage.py runserver
.venv-core/bin/python -m pytest -q tests/app
```

OUTPUTS: The PR links 28 before and after screenshots on
`audio/ui-polish-screenshots`. Screenshot assets are separate from the app diff.

CHOICES: Preserve the Survey sheet map, Sonagram evidence and bundled fonts.
Use text labels, borders and line patterns in addition to colour. Test in
temporary checkouts with matching sample artifacts, a 70-case queue, an
evaluation comparison and Ghost replay and survey-design fixtures. The browser
upload uses a stand-in that serves sample decisions.

RESULTS: Chrome checked 12 page states at 1440px, 1024px and 390px.
No page-level horizontal overflow or page console errors were observed.
The browser exercised file selection and submission, audio playback, the
case queue, confirm, set aside and undo. Sample numbers are illustrative.

TESTS: `.venv-core/bin/python -m pytest -q tests/app` passed 56 tests. The
first run exposed a stale heading assertion after undo. The test now checks
the new heading and retains its escaping and action checks.

NOT TESTED: Live model inference, Safari and Firefox, and a physical projector.

REVIEW FIRST: Inspector verdict on mobile, Discovery review queue, and the
Ghost replay legend and chart.

DOCS UPDATED: This worklog entry and the PR screenshot index.

CONTRACT: Compliant. Existing values, baselines and feature endpoints are
preserved. No view changes requested.

DEPENDENCIES ADDED: none.

KNOWN ISSUES / RISKS: Screenshots of the working upload flow use a stand-in
model and made-up results, as marked in the interface.

TIME SPENT: About seven minutes.

### Results first for Evaluation and Ghost Data quality

TASK: Put the judge-facing results before detailed tables and cleaning records

BRANCH: audio/results-first from main at 7e9f687

STATUS: done

WHAT CHANGED: Explorer extracts two headline metrics from the main
unknown-detection report and E13. The summary compares Canopy with the
reported baseline for photos and sound using the existing number format.
Ghost shows held-out comparisons first and folds zero-row cleaning checks
into a closed section. Added app regressions for figures, missing values,
ordering and disclosure behavior.

HOW TO RUN: `CANOPY_GHOST_DATASET=ghost_sample .venv-core/bin/python app/manage.py runserver`.
Open the Evaluation page for a dataset with eval.json and /ghost/quality/.

OUTPUTS: Updated pages. Existing result artifacts are read-only.

CHOICES: Use the reported E13 fold count and means. Preserve the detailed
tables and existing visual styles. Make fixture-only copies in a temporary
checkout to exercise reports with both measured and missing values.

RESULTS: Chrome rendered both pages at 1440px and 390px with no page
overflow or console errors. The zero-row disclosure started closed at
both widths.

TESTS: `.venv-core/bin/python -m pytest -q tests/app` passed 58 tests.
An initial test expected a decimal-formatted zero for an integer value.
The fixture now supplies a float as emitted by the evaluation stage.

NOT TESTED: Physical projector, Safari and Firefox.

REVIEW FIRST: The Evaluation summary and Ghost Data quality section order.

DOCS UPDATED: This worklog.

CONTRACT: Existing metrics and artifact formats are preserved.

DEPENDENCIES ADDED: none.

KNOWN ISSUES / RISKS: The summary uses only metrics present in the chosen
dataset's reports. Absent individual values read “not measured.”

TIME SPENT: About six minutes.
