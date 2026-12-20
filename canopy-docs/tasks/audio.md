# Audio tasks (Aryan)

Owns: `canopy/audio`, audio scripts in `scripts/`, `tests/audio/`, `configs/proxy_audio.yaml`, `requirements-audio.txt`.

Review of AUD-01 and AUD-02: **merged.** Batching, caching and attribution are solid. One change is required first, below.

## AUD-03 Align the stage, then the noise gate (Phase A)
- READ: CONTRACT §3 (new rules), §7.4, §7.6; EVALUATION §3; CONTEXT §7 gate 2.
- **Fix first:** `stage.py` drops `test` and `holdout_test` recordings when `splits.parquet` exists. Evaluation would then have no audio to test on. Embed every readable recording in every split. The old wording of the rule was unclear; that was our fault.
- Also: read the config with `canopy.common.load_config`; replace the deprecated `Perch2ONNX()` with `Perch2(format="onnx")`.
- Noise gate: `canopy/audio/fit.py` fits logistic regression on `train` (noise vs known wildlife) and writes `models/noise_clf_perch.joblib`. `noise_prob` is filled for all windows.
- ACCEPTANCE: a test proves test-split rows are embedded and that `fit` never receives them; full ESC-50 rerun; precision, recall and PR-AUC on `val` with clip and group counts; contract check passes.

Review of AUD-03 (19 Dec): **merged.** Both fixes and the train-only fit are right. You were blocked only by the split, not by your work.

## AUD-03b Finish the gate (Phase A, small)
- `fit` raises `ValueError` when a dataset has no noise labels, which would stop the whole pipeline. Warn, remove any old noise model, leave `noise_prob` null and exit normally.
- Report it the same way when only `val` lacks one of the two roles: fit, but say the metrics are unavailable.
- Once BRN-01b is merged, run `python -m canopy.pipeline.run --config configs/proxy_audio.yaml --available` and report the real precision, recall and PR-AUC with counts.
- ACCEPTANCE: a test for each missing-role case; real validation numbers in the worklog.

Review of PR 6 (20 Dec 01:15): **returned, not merged.** The file-matching fix, the separate folder for trial runs and the shared helpers are good and stay. Left to do:
1. **One bad recording stops the noise gate.** `fit.run` raises `ValueError` if any readable recording has no windows. But `stage.py` skips a file it cannot decode, and ingest may have marked that file readable. Keep the error for a partial run, but for files listed as decode failures in the audio stage's record, print a warning and continue.
2. The two missing-role cases above are still not done.
- ACCEPTANCE: a test where `_prepare` raises for one recording and `fit.run` still finishes; the existing partial-input test still passes.

Second review of PR 6: **merged.** A failed decode is now a warning, an unexplained gap still stops the run, and each missing-role case has a test. The ESC-50 `val` numbers (precision 0.974, recall 0.996, PR-AUC 0.999 on 285 clips) are reported by Aryan; the manager has not re-run them. Start AUD-04.

## GitHub Actions (D-033)
- The repository and its Actions logs are public. Keys only as repository secrets, never printed. `permissions: contents: read`, triggers `push` and `pull_request`, never `pull_request_target`.
- The test job: Python 3.11, `requirements-core.txt`, `python -m pytest -q --ignore tests/vision`, then the smoke run with `--available`. No model downloads in this job.
- No job commits to a branch, and no recordings or weights are committed or uploaded where the public can fetch them.

Review of PR 8: **merged.** It follows every rule above. The smoke step uses generated audio only, so it does not cover images or any model.

## AUD-04 Regional and field audio (Phase B)
- INPUTS: your 215 Xeno-canto clips; `configs/nilgiris.yaml` from DAT-02; `configs/soundscape.yaml` from DAT-03.
- Regional: extend to the shared species list in `configs/reference/nilgiris_species.csv`, about 40 recordings per species where they exist, frogs included. Ask for recordings dated from 2025-09-01 on as well, and report how many there are per species. Hand clips and metadata to Data, who owns the combined config.
- Field: embed an 8–10 hour sample of the Kenya soundscapes, chosen by recording, not by what scores well. Run it overnight.
- Check whether focal recordings carry the recordist's voice or long silence; report how many windows are near-silent and what `quality` gives them.
- ACCEPTANCE: both sets embedded; seconds per audio minute reported; a second run skips.

Review of PR 13 (first half of AUD-04): **merged.** Resume, licence filter, duplicate check and attribution are right. The manager ran the tests, not the collection: the clips are not shared yet. Xeno-canto's data on GBIF also shows no Copsychus saularis recording in this box; iNaturalist has 78. Left to do: publish the clips for Data, the Kenya sample, and a human listen for recordists' voices.

## AUD-05 Noise-invariant SSL head (Phase B into C)
- READ: CONTEXT §6, EVALUATION E6.
- Positives: one clip mixed with two different real noise recordings. Use only `train` and `unlabelled` clips, with `train` noise. Cache re-embedded mixes and cap the count.
- OUTPUTS: `models/ssl_head.pt` and `.json`, `embeddings/audio_ssl.npy`, `ssl_emb_row`.
- ACCEPTANCE: compare with frozen Perch on `val`: noisy-vs-clean cosine, kNN accuracy and clustering score. Keep it only if it helps on `val`; report it either way. Higher cosine alone is not success, since a collapsed head also gives that.

## AUD-06 Noise and overlap tests (do this before AUD-05)
- READ: EVALUATION E4, E11.
- OUTPUTS: `canopy/audio/mixtures.py`, as in CONTRACT §7.13: seeded noise mixes at 20, 10, 5, 0 and −5 dB and two-species overlaps, using only clips and noise of the requested split. Brain reads the result in `evaluate`.
- On the Kenya set, use real overlapping annotations as well as synthetic mixes.
- ACCEPTANCE: measured SNR is within 0.5 dB of the target; a test proves no clip or noise crosses splits.
