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
