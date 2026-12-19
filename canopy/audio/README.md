# Canopy audio

AUD-01 provisions the audio environment and verifies Perch 2.0 ONNX inference on CPU. The probe takes a real audio file and prints the runtime provider, the loaded model's sample rate and window duration, the size of the returned embedding, and the elapsed preprocessing and inference time. It writes no pipeline artifacts.

## Run

```sh
bash scripts/download_esc50.sh
uv venv --python 3.11 .venv-audio
uv pip install --python .venv-audio/bin/python -r requirements-audio.txt
HF_HOME="$PWD/models_cache/huggingface" .venv-audio/bin/python -m canopy.audio.probe \
  data/raw/proxy_audio/ESC-50-master/audio/1-100032-A-0.wav
```

The first probe downloads the classifier-enabled checkpoint and labels via Bioacoustics Model Zoo. Set `HF_HUB_DISABLE_XET=1` if the Xet transfer fails. Use `HF_HUB_OFFLINE=1` after the checkpoint and labels are cached. The probe embeds the first model window. Model load and download are outside the printed timing.

`configs/proxy_audio.yaml` configures the input root, audio glob, ESC-50 metadata mapping (`category` → `label`, `src_file` → `session_id`), label policy, split grouping and future audio stage settings. The one-file probe takes its input from the command line. ESC-50 categories are sound classes, and Xeno-canto is needed for the regionally relevant species proxy.

## Local smoke fixture

```sh
.venv-audio/bin/python scripts/sample_esc50_smoke.py \
  data/raw/proxy_audio/ESC-50-master data/smoke data/esc50-smoke.zip \
  1-100032-A-0.wav 1-110389-A-0.wav 1-26806-A-1.wav 1-27724-A-1.wav \
  1-15689-A-4.wav 1-17367-A-10.wav 1-137296-A-16.wav
```

The fixture contains dog and rooster clips for known-class candidates, frog for a holdout candidate, rain and wind for noise, a duplicate, and an unreadable clip with no metadata. The Integrator owns the smoke config and split assignment. Keep the clips and ZIP local. ESC-50 is by Karol J. Piczak, licensed CC BY-NC 3.0. [ESC-50 repository](https://github.com/karolpiczak/ESC-50)

## Window stage

Run after ingestion has written `artifacts/<dataset_id>/observations.parquet`.

```sh
HF_HOME="$PWD/models_cache/huggingface" HF_HUB_OFFLINE=1 \
  .venv-audio/bin/python -m canopy.audio.stage --config configs/proxy_audio.yaml --limit 20
```

Omit `--limit` for the full input. Use `--force` to rebuild embeddings. The stage reads `dataset_id`, `root`, `device`, `audio.model`, `audio.hop_fraction` and `audio.top_k`. It writes `audio_windows.parquet`, raw float32 `embeddings/perch.npy`, `embeddings/perch.json` and `logs/audio.json`. Unchanged inputs reuse cached windows. Decode failures appear in the log. When split assignments exist, evaluation-only recordings are left for the evaluator.

Perch sample rate, window length and embedding width come from the loaded model. The stage resamples the mono waveform once, center-pads short windows and applies the model's normalization. It records RMS, clipping and an energy-contrast SNR estimate on the original mono samples. The quality score is a heuristic. Pretrained top scores are raw logits. Noise probabilities and SSL rows are populated by later tasks.

While ingestion is unavailable, the Audio fixture can generate matching observations from the proxy metadata. Run this before the stage, with `--include-corrupt` to exercise decode failure handling.

```sh
.venv-audio/bin/python tests/audio/make_observations.py --config configs/proxy_audio.yaml
```

## Regional audio

Use the ignored `.env` with `XENO_CANTO_API_KEY`. The downloader records the contributor, original URL, license and acquisition metadata alongside the local audio. The optional config it generates adds the subset to ESC-50 under a separate artifact dataset ID.

```sh
.venv-audio/bin/python scripts/download_xeno_canto.py \
  --output data/raw/proxy_audio/ESC-50-master/xeno_canto \
  --box 8,73,20,78 --per-species 20 \
  --base-config configs/proxy_audio.yaml --output-config data/proxy_audio_xc.yaml \
  'Psilopogon viridis' 'Pycnonotus jocosus' 'Dicrurus macrocercus'
```

Pass the desired scientific names. Use `--additional-subset` for another downloaded directory under the same proxy root. Use `data/proxy_audio_xc.yaml` in the fixture and stage commands to run the combined proxy. [Xeno-canto API](https://xeno-canto.org/explore/api)
