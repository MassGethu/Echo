# Audio tasks

Owns: `canopy/audio`, audio scripts in `scripts/`, `tests/audio/`, `configs/proxy_audio.yaml`, `requirements-audio.txt`.

## Starting prompt
```
You are the Audio agent for Canopy. Read AGENTS.md, CONTEXT.md, CONTRACT.md, DATA.md, STATUS.md, your module's rows in REFERENCES.md, and tasks/audio.md.
Do AUD-01 only, on branch audio/setup, and finish by 19:15 IST. Start the ESC-50 download first and let it run while you set up the environment.
Edit only what the Audio role owns. Read sample rate, window length and embedding size from the loaded model; never hard-code them.
If Perch 2.0 is not producing embeddings on this laptop after 30 minutes, stop and propose the BirdNET fallback.
Run the acceptance commands, commit in small steps under my git identity with no AI co-author trailers, and document the work as AGENTS.md section 7 requires: append the report to canopy-docs/worklogs/audio.md and update the module README. Undocumented work will not be reviewed. Then wait for me to say "AUD-02".
```

## AUD-01 Environment, model and data (60 min, due 19:15)
- READ: CONTEXT §6, CONTRACT §2 and §4, DATA §2.
- OUTPUTS: `.venv-audio` on Python 3.11 (`uv venv --python 3.11 .venv-audio`), pinned `requirements-audio.txt`, an ESC-50 download script, `configs/proxy_audio.yaml`, smoke audio clips per DATA §2.4.
- Load the model with `bioacoustics_model_zoo` (`bmz.Perch2()`), using ONNX Runtime on CPU; try TensorFlow only if that fails. `opensoundscape` does not support Python 3.11.0 exactly, so use a later 3.11 patch.
- Map ESC-50 `src_file` to `session_id`, so clips from one recording stay in one split.
- Send the smoke clips to the Integrator as a zip.
- Request a Xeno-canto API key now if one is needed. Keep it in `.env`, never in git.
- ACCEPTANCE: a script embeds one real clip on CPU and prints the model's sample rate, window length, embedding size and time per clip.
- FALLBACK: BirdNET through the same library (`bmz.BirdNET_V3()`). ESC-50 alone if Xeno-canto access is slow.

## AUD-02 Windows, embeddings and quality (105 min, due 21:00)
- READ: CONTRACT §5–§6, §7.4; CONTEXT §7 gate 1.
- INPUTS: `observations.parquet`; use a fixture until INT-02 merges.
- OUTPUTS: `audio_windows.parquet`, `embeddings/perch.npy` with its `.json` sidecar.
- ACCEPTANCE: `python -m canopy.audio.stage --config configs/proxy_audio.yaml --limit 20` works; a second run skips; a corrupt file is logged and skipped; contract test passes.
- Then start the full ESC-50 embedding run in the background, and add the Xeno-canto subset (10–15 species) when it is available.

## AUD-03 Noise classifier (75 min, due 22:15)
- READ: CONTEXT §7 gate 2, CONTRACT §7.6, EVALUATION §3.
- INPUTS: `splits.parquet`, embeddings.
- OUTPUTS: `canopy/audio/fit.py`, `models/noise_clf_perch.joblib`, and `noise_prob` filled in `audio_windows.parquet`.
- ACCEPTANCE: fits on `train` only; prints precision and recall on `val` with n. Never reads `test` or `holdout_test`.

## AUD-04 Noise-invariant SSL head (90 min, due 00:15, P1)
- READ: CONTEXT §6 (Audio SSL), EVALUATION E6.
- OUTPUTS: `models/ssl_head.pt` and `.json`, `embeddings/audio_ssl.npy`, `ssl_emb_row`.
- Positives are the same clip mixed with two different real noise recordings, from training-allowed splits only. Mixed clips must be re-embedded, so cache them and cap the count.
- ACCEPTANCE: training loss falls; noisy-vs-clean cosine on `val` reported against frozen embeddings, including if it is worse.
- FALLBACK: cut it, keep frozen embeddings and disclose that.
