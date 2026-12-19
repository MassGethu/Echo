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
