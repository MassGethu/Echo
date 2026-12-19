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
