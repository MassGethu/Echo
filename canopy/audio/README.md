# Canopy audio

The audio stage reads `artifacts/<dataset_id>/observations.parquet` and writes `audio_windows.parquet`, raw float32 `embeddings/perch.npy`, its JSON sidecar, and `logs/audio.json`.

```sh
bash scripts/download_esc50.sh
.venv-core/bin/python -m canopy.ingest.stage --config configs/proxy_audio.yaml
uv venv --python 3.11 .venv-audio
uv pip install --python .venv-audio/bin/python -r requirements-audio.txt
export HF_HOME="$PWD/models_cache/huggingface"
.venv-audio/bin/python -m canopy.audio.probe \
  data/raw/proxy_audio/ESC-50-master/audio/1-100032-A-0.wav
.venv-audio/bin/python -m canopy.audio.stage --config configs/proxy_audio.yaml --limit 20
```

The first model load downloads the checkpoint and labels. Set `HF_HUB_DISABLE_XET=1` if the Xet transfer fails, or `HF_HUB_OFFLINE=1` once the model is cached. The probe times one model window after model load. Limited runs write to `artifacts/<dataset_id>/audio-preview/<limit>/`. Omit `--limit` to build the full dataset artifacts for fitting, and use `--force` to rebuild embeddings.

The stage uses the shared config loader and reads `dataset_id`, `root`, `device`, `audio.model`, `audio.hop_fraction` and `audio.top_k`. It derives dimensions from Perch 2.0 and batches ONNX inference on CPU for readable recordings in every split. It logs decode failures and reuses windows for unchanged inputs. RMS, clipping and energy-contrast SNR are calculated before model normalization. Quality is heuristic, and pretrained scores are uncalibrated sigmoid values.

## Noise gate

After splitting, run `.venv-audio/bin/python -m canopy.audio.fit --config configs/proxy_audio.yaml`. The seeded logistic regression uses L2-normalized Perch embeddings from the `noise` and `known` roles in `train`. It writes `models/noise_clf_perch.joblib` and fills `noise_prob` for all windows. Validation uses mean window probability per clip and reports precision, recall, PR-AUC, and clip/group counts. If a training role is missing, the stage warns, clears probabilities, and removes any stale model. If a validation role is missing, the trained gate still writes predictions and reports metrics as unavailable.

## Proxy inputs

ESC-50 metadata maps `category` to `label` and `src_file` to `session_id`. Run ingestion in the [core environment](../ingest/README.md) to generate `observations.parquet`. See the [worklog](../../canopy-docs/worklogs/audio.md) for the smoke ZIP command. Keep ESC-50 clips local. [ESC-50 by Karol J. Piczak, CC BY-NC 3.0](https://github.com/karolpiczak/ESC-50)

For the regional proxy, set `XENO_CANTO_API_KEY` in the ignored `.env` and run `scripts/download_xeno_canto.py` with the region and scientific names. `--base-config configs/proxy_audio.yaml --output-config data/proxy_audio_xc.yaml` writes a combined config. Pass `--additional-subset` for another local subset. The downloader retains recordist, license, source URL and recording metadata, and caps clips at 60 seconds. The worklog lists the exact selection commands. [Xeno-canto API](https://xeno-canto.org/explore/api)

For AUD-04, run `python -m scripts.download_nilgiris_audio --help` with the Audio environment. Pass Data's species list and the existing attributed subsets. Run `--target 10` before `--target 40`, using the same output directory to resume. The generated audio-only config is for local ingestion and embedding checks. Data owns the combined regional config.

## Noise and overlap sets

After the reference dataset has audio embeddings, splits and a fitted Perch noise gate, run:

```sh
.venv-audio/bin/python -m canopy.audio.mixtures --config configs/smoke.yaml --split val
.venv-core/bin/python -m canopy.common smoke_mix_val
```

Use `--split test` to prepare inputs for evaluation. Only readable known and noise recordings from the requested split are eligible. Each noise series uses one selected noise clip at 20, 10, 5, 0 and −5 dB. Field recordings already contain background noise, so the target SNR compares the original recording with the added noise. Both are resampled to the model's mono input rate. Overlaps use different species and recording groups, with equal RMS over the shared duration and at most 100 pairs per split. Pair selection prioritizes clips used least often, then species pairs used least often.

WAVs are written under `data/<dataset_id>_mix_<split>/`. The sibling artifact dataset contains observations, mixture provenance, Perch windows and embeddings, and probabilities from the reference noise gate. No models are fitted by this command. Identical inputs reuse the existing files. Pass `--force` to rebuild.

For overlap pairs, the seeded selector balances total uses across both sides
and spreads species combinations. If the balanced pass exceeds two uses per
clip and the counting lower bound, a fixed-size optimization checks whether
a smaller maximum is feasible among distinct, mixable cross-species,
cross-group pairs.
