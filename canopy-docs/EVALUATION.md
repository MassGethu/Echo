# EVALUATION.md — Splits, Leakage Rules, Experiments, Metrics

Goal: every number we show is produced by `python -m canopy.pipeline.run --stages evaluate`, on data the models never trained or tuned on. We run the **same protocol on proxy data before the Fog** and **on organiser data after it**.

---

## 1. Why the split must be grouped

Random file-level splits leak. Clips cut from the same recording, images from the same camera burst, or the same file duplicated under two names will land in both train and test, and accuracy will look far better than it is. Judges who know the field will ask about this.

## 2. Split procedure (`canopy/split`)

Run in this order. Seeded (`config.seed`). Output: `splits.parquet`, `configs/splits/<dataset_id>_splits.csv`, `splits_summary.json`.

1. **Exclude** unreadable files and `ignore_labels` → `split = excluded`.
2. **Deduplicate.** Exact duplicates (`file_sha1`) share the group of the first copy. (Near-duplicates by embedding cosine ≥ 0.98 are merged into one group when embeddings exist — re-run split after embedding if needed; record this in the summary.)
3. **Assign `group_id`** using the first available key in `split.group_priority`:
   `session_id` → `site_id + date` → source file / burst / sequence id (e.g. ESC-50 source clip id, LILA `seq_id`) → `obs_id`.
   All units of an observation share its group. All observations of a group share a split.
4. **Roles.**
   - `noise`: `is_noise_label = true`.
   - `unlabelled`: `label is null` → `split = unlabelled` (used for SSL and clustering only, never for metrics needing labels).
   - `heldout`: species chosen in step 5.
   - `known`: every other labelled species.
5. **Choose held-out species** (if `auto`): among species with ≥ `holdout_min_units` units and ≥ 3 groups, pick **two disjoint sets**:
   - `holdout_val_species` — used to tune unknown-detection thresholds.
   - `holdout_test_species` — used **only** in final evaluation.
   Prefer mid-frequency species (not the most common, not singletons), spread across taxonomic families where possible. Target ≥ 2 species per set; if there are too few species for disjoint sets, use one shared set split by group and **mark the summary `holdout_mode: shared_species_weaker`**.
6. **Mixed groups.** If a group holds any held-out species, its held-out rows go to that held-out split and all its other rows become `excluded` (role kept), so held-out splits contain only held-out species. Report how many rows this costs. If one group holds species from both held-out sets, choose a different species pair; never fail. Unlabelled rows follow the split of their group if it has labelled `train`, `val` or `test` rows (role stays `unlabelled`). Ignored rows are always `excluded`.
   In `shared_species_weaker` mode, divide the shared species' groups between `holdout_val` and `holdout_test`, so both are non-empty.
7. **Known species** → `train / val / test` by group with stratification on label (`StratifiedGroupKFold`-style). Species with < 3 groups go entirely to `train` and are flagged.
8. **Noise** → `train / val / test` by group, same fractions.
9. **Held-out species** → all their groups to `holdout_val` or `holdout_test` per step 5. They never appear in `train`.
10. Write `splits_summary.json`: counts per split × role × modality, species lists per split, holdout mode, group key used, warnings.

## 3. Leakage rules (hard)

- `fit` uses **train** only (plus `unlabelled` for SSL head and for clustering density).
- Threshold fitting, temperature scaling, fusion weight selection, priority weight sanity checks use **val + holdout_val** only.
- **Embedding and predicting test rows is allowed and required**; fitting, tuning, choosing or reporting on them is not. Feature and predict stages never filter out test rows.
- **test + holdout_test results are read only by `evaluate`.** No parameter, threshold, model choice or prompt wording is changed because of a test number. If we must iterate after seeing test, record it in `DECISIONS.md` and report it.
- Pretrained label scores (Perch, BioCLIP) are never used as the open-set decision variable (they may know held-out species).
- Few-shot support examples come from `holdout_test` groups that are then **excluded** from the few-shot query set.
- Augmented/synthetic data (noise mixtures, degradations, overlap mixtures) are built only from the split they are evaluated in.
- Every `eval.json` records `git_sha`, config hash, and split file hash.

## 4. Threshold fitting (on val + holdout_val)

Per embedding space, grid search the gate thresholds to maximise **macro-F1 over the four categories** on `val ∪ holdout_val ∪ val-noise ∪ val-degraded`, subject to **known-class false-acceptance of held-out samples ≤ 20 %** (configurable). Store the chosen values and the objective in `models/thresholds.json`.
Temperature scaling of each probe: minimise NLL on `val` known species.

## 5. Experiments

Each experiment writes one entry in `eval.json`. Baselines are mandatory where listed.

| # | Name | Data | Metrics | Baseline |
|---|---|---|---|---|
| E1 | known_recognition | test (known) | accuracy, macro-F1, per-class P/R, confusion matrix; multi-label mAP for audio windows if multi-labels exist | closed-set probe without gates |
| E2 | unknown_detection | test (known) + holdout_test | AUROC (known vs held-out) for the unknown score, FPR@95TPR, unknown P/R/F1, **false-acceptance rate** (held-out predicted KNOWN), known accuracy after rejection | max-softmax-probability (MSP) threshold |
| E3 | four_category | test known + holdout_test + test noise + test degraded | 4×4 confusion matrix, macro-F1; for degraded inputs: **safe-outcome rate** = correct KNOWN or AMBIGUOUS (confident-wrong is the failure) | MSP-only rule |
| E4 | noise_resilience (audio) | test known clips mixed with test-split real noise at SNR ∈ {20,10,5,0,−5} dB | accuracy and safe-outcome rate vs SNR; noise-gate precision/recall on pure noise | frozen embeddings, no noise gate |
| E5 | image_degradation | test crops with blur σ ∈ {1,3,6}, brightness ×{0.6,0.3}, occlusion {25,50}% | accuracy, safe-outcome rate, mean quality score per level (quality should fall as degradation rises) | no quality gate |
| E6 | ssl_head | test known + holdout_test, clean and noisy | kNN accuracy, clustering ARI/NMI, noisy-vs-clean embedding cosine | frozen Perch embeddings |
| E7 | clustering | holdout_test units routed to UNFAMILIAR | ARI, NMI, purity, coverage (non −1 fraction), number of clusters vs true species; silhouette as diagnostic only; for images compare BioCLIP vs DINOv2 space | k-means with k = true count (oracle reference) |
| E8 | fewshot | holdout_test species: support k ∈ {1,3,5,10} groups, query = remaining groups | per-class recall and overall accuracy on query, known accuracy retained, unknown rejection retained | no new class added |
| E9 | prioritisation | all test-side cases | precision@k (k=3,5,10) of held-out-species clusters among cases; mean rank | (a) lowest-confidence ranking, (b) random |
| E10 | fusion (only if linkage exists) | linked test groups | accuracy for audio-only, image-only, fixed-weight fusion, reliability-weighted fusion; with one modality removed; with one modality degraded | audio-only, image-only, fixed weights |
| E11 | overlap (audio) | test mixtures of two labelled clips from different species | recall of both species, recall of at least one | single-label argmax |
| E13 | holdout_rotation | 5 folds over species, each hidden once (D-045); split, fit, thresholds and clusters redone each time, embeddings reused | E1, E2, E3 and E7 metrics as mean, min and max over rotations | the same baselines per rotation |
| E14 | ablation | validation-chosen full system with one part removed: quality gate, noise gate, distance rule, cluster promotion, artefact check, ecology | change in E3 macro-F1, false acceptance and E9 precision@k | full system |
| E15 | domain_shift | fit on one source, test on another: camera locations unseen in train; focal recordings → field soundscapes | E1 and E2 metrics, change against in-domain | in-domain result |
| E16 | unseen_files | test and holdout_test rows with `timestamp` on or after `evaluation.unseen_after`, against older rows | E1 and E2 metrics for both groups, with n per species | older files, which pretrained models may have seen |
| E12 | runtime | full dataset | seconds per stage, per-file inference latency, peak memory (approx.), time to add a few-shot class | — |

Ground truth for E3:
- known test sample → `KNOWN` (correct only if species matches)
- held-out sample → `UNFAMILIAR` (AMBIGUOUS counted separately, not as correct)
- noise sample / empty image → `NOISE`
- degraded known sample → acceptable `KNOWN`(correct species) or `AMBIGUOUS`

## 6. `eval.json` schema

```json
{
  "dataset_id": "…", "pipeline_version": "v1-prefog", "git_sha": "…",
  "config_hash": "…", "splits_hash": "…", "created_at": "…",
  "split_summary": {"…": "…"},
  "holdout": {"val_species": ["…"], "test_species": ["…"], "mode": "disjoint|shared_species_weaker"},
  "experiments": {
    "E1_known_recognition": {
      "space": "perch",
      "metrics": {"accuracy": 0.0, "macro_f1": 0.0},
      "baseline": {"name": "closed_set_probe", "metrics": {"accuracy": 0.0}},
      "n": 0, "artifacts": ["eval/E1_confusion_perch.png"], "notes": "…"
    }
  },
  "disclosures": ["Held-out species may appear in pretrained model training data.", "…"]
}
```

Plots go to `artifacts/<ds>/eval/`. The Evaluation Lab page renders only from `eval.json` + these plots.

## 7. Reporting rules

- Every metric shown in the app or slides traces to an `eval.json` key. No hand-typed numbers.
- Pretrained models probably learned from Xeno-canto, iNaturalist and GBIF, so they may have seen our exact older files. Show E16 next to any Nilgiris headline number. Species can still be familiar to the models; only the files are new.
- Always show `n` and the baseline next to our number, with a 95% interval from a bootstrap over **groups**, not units (1,000 resamples).
- Report each dataset separately and label it. Never pool datasets into one headline number.
- Labels made by a model (for example BirdNET detections in SmartWilds) are not ground truth. Report agreement with them, never accuracy.
- Negative or neutral results (e.g. SSL head does not help) are reported, not hidden.
