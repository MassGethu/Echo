# CONTRACT.md — Interfaces, Schemas, Layout

**Contract version: 1.10** — only the manager (Claude Code) edits this file. Any change bumps the version, is logged in `DECISIONS.md`, and is announced in `STATUS.md`. Agents that need a change ask; they do not edit.

Everything here is binding. If code and this file disagree, the code is wrong.

---

## 1. Repository layout

```
.
├── AGENTS.md  CLAUDE.md  .gitignore     # entry points, pointing to canopy-docs/
├── canopy-docs/
│   ├── CONTEXT.md  CONTRACT.md  AGENTS.md  CLAUDE.md  EVALUATION.md  DATA.md
│   ├── REFERENCES.md  FOG_RUNBOOK.md  STATUS.md  DECISIONS.md  README.md
│   ├── tasks/<role>.md      # task briefs
│   └── worklogs/<role>.md   # append-only reports for review   [that role]
├── configs/
│   ├── smoke.yaml               # tiny dataset, must run end-to-end in < 5 min
│   ├── proxy_audio.yaml         # public audio proxy
│   ├── proxy_image.yaml         # public image proxy
│   ├── nilgiris.yaml  smartwilds.yaml  soundscape.yaml   # regional, linked, field audio   [Data]
│   ├── organiser.yaml           # written at the Fog
│   └── splits/<dataset_id>_splits.csv   # committed split assignment (small)
├── canopy/                      # python package
│   ├── common/      # config loading, schemas, io helpers, ids, logging, paths   [Integrator]
│   ├── ingest/      # file discovery, decoding checks, table joins, label mapping, dedup, profiler   [Integrator]
│   ├── split/       # grouped splitting, holdout selection   [Brain]
│   ├── audio/       # windowing, Perch/BirdNET embeddings, quality, noise clf, SSL head   [Audio]
│   ├── vision/      # MegaDetector, crops, BioCLIP, DINOv2, quality, taxonomic zero-shot   [Vision]
│   ├── brain/       # probes, calibration, distances, gates, fusion, clustering, priority, fewshot   [Brain]
│   ├── ecology/     # ecological prior, plausibility, biodiversity stats   [Data]
│   ├── evaluation/  # experiments, metrics, baselines, eval.json   [Brain]
│   └── pipeline/    # run.py stage orchestrator   [Integrator]
├── app/             # Django dashboard: manage.py, templates/, static/   [Integrator]
├── scripts/         # modality scripts [owner of the modality]; scripts/data/ [Data]
├── tests/           # pytest; fast tests only
├── data/            # GITIGNORED — raw and interim data
└── artifacts/       # GITIGNORED — all pipeline outputs, per dataset_id
```

Roles (`[Integrator]`, `[Data]`, `[Audio]`, `[Vision]`, `[Brain]`) are owners of folders. The manager maps people to roles in `STATUS.md`. **An agent edits only folders owned by its role**, plus `tests/<its_module>/` and `canopy-docs/worklogs/<role>.md`. `canopy/common/` changes go through the Integrator.

---

## 2. Environments

- Python **3.11**. Each modality may use its own venv if TensorFlow and PyTorch conflict:
  - `.venv-audio` (opensoundscape + bioacoustics-model-zoo with ONNX Runtime or TensorFlow, librosa, soundfile, scikit-learn, pandas, pyarrow)
  - `.venv-vision` (torch, torchvision, PytorchWildlife, open_clip_torch, transformers/timm for DINOv2, opencv-python, pillow)
  - `.venv-core` (pandas, pyarrow, numpy, scikit-learn, hdbscan or sklearn.cluster.HDBSCAN, umap-learn, pyyaml, django, joblib)
- Each venv has a pinned `requirements-<name>.txt` at repo root.
- Because modules talk only through files, the orchestrator may call stages as subprocesses in different venvs.
- CPU is the default device. Code must run without a GPU; use GPU/MPS only if available (`device: auto` in config).

---

## 3. Running

Single entry point:

```bash
python -m canopy.pipeline.run --config configs/<name>.yaml \
       --stages ingest,profile,split,ecology,audio,vision,fit,predict,decide,fuse,cluster,evaluate \
       [--force] [--limit N] [--available]
```

- Every stage is **idempotent**: skips if its outputs exist and are newer than its inputs, unless `--force`.
- Every stage can also run standalone: `python -m <module> --config <cfg>`. The pipeline looks for exactly these modules:

| Stage | Module | Environment |
|---|---|---|
| ingest, profile | `canopy.ingest.stage`, `canopy.ingest.profile` | core |
| split | `canopy.split.stage` | core |
| ecology | `canopy.ecology.stage` | core |
| audio, vision | `canopy.audio.stage`, `canopy.vision.stage` | audio, vision |
| fit | `canopy.audio.fit`, then `canopy.brain.fit` | audio, core |
| predict, decide, fuse, cluster | `canopy.brain.predict`, `.decide`, `.fuse`, `.cluster` | core |
| evaluate | `canopy.evaluation.stage` | core |

- A stage exits with a code other than 0 only for a real failure. Data that gives it nothing to do (no metadata, no noise labels, no unfamiliar units) is a warning and a valid empty or unchanged output.
- `--available` skips stages whose module or environment does not exist yet.
- `--limit N` processes at most N observations per modality (for quick tests). The pipeline writes such a run to `artifacts/<dataset_id>_limitN/`, so it never replaces full results.
- Every stage reads its config with `canopy.common.load_config`, never raw YAML, so defaults and key names are the same everywhere. `.venv-audio`, `.venv-vision` and `.venv-core` all need pandas, pyarrow, numpy and pyyaml for this.
- `audio`, `vision`, `ecology` and `predict` process **every readable observation in every split**, test and held-out included: producing features and predictions is not fitting. Only `evaluate` may compute results from `test` and `holdout_test` (`EVALUATION.md` §3).
- Each stage writes `artifacts/<dataset_id>/logs/<stage>.json` with `{started, finished, seconds, n_in, n_out, warnings[]}`.
- Dashboard: `python app/manage.py migrate`, then `python app/manage.py runserver`, from `.venv-core`. The dataset is part of the URL: `http://127.0.0.1:8000/<dataset_id>/`.

---

## 4. Config schema (`configs/*.yaml`)

```yaml
dataset_id: proxy_audio_v1          # folder name under artifacts/
root: data/raw/proxy_audio          # all paths below relative to root
device: auto                        # auto | cpu | cuda | mps
seed: 42

files:
  audio_glob: ["**/*.wav", "**/*.mp3", "**/*.flac", "**/*.ogg"]
  image_glob: ["**/*.jpg", "**/*.jpeg", "**/*.png"]
  label_from: table                 # table | folder | filename_regex | none
  label_regex: null                 # used if label_from = filename_regex

tables:                             # zero or more metadata tables
  - path: meta.csv
    file_key: filename              # column that matches a file (basename or relative path)
    id_key: null                    # or an observation/event id column
    columns:                        # canonical_name: source_column (omit if absent)
      label: species
      timestamp: datetime
      site_id: location
      session_id: recorder_id
      lat: latitude
      lon: longitude
      habitat: habitat
      elevation_m: elevation
    extra_columns: [temperature, rainfall, vegetation]   # kept in env_json
    timestamp_format: null          # strftime or null for auto-parse
    timezone: Asia/Kolkata

taxonomy:                           # optional
  path: taxonomy.csv
  columns: {species: scientific_name, common: common_name, genus: genus, family: family, order: order, class: class}

labels:
  synonyms: {}                      # raw label -> canonical species name
  noise_labels: [rain, wind, thunderstorm, water_drops, engine, chainsaw]  # canonical labels meaning non-biological
  ignore_labels: []                 # dropped from training and evaluation

linkage:
  method: auto                      # auto | id | site_time | none
  time_window_s: 300

split:                              # see EVALUATION.md
  group_priority: [session_id, site_date, source_file, obs_id]
  holdout_val_species: auto         # list or auto
  holdout_test_species: auto        # list or auto
  holdout_min_units: 20
  holdout_species_per_set: 2        # species in each of holdout_val and holdout_test
  fractions: {train: 0.6, val: 0.2, test: 0.2}

audio:
  model: perch_v2                   # perch_v2 | birdnet
  hop_fraction: 0.5                 # window overlap; window length comes from the model
  top_k: 5

vision:
  detector: MDV6-apa-rtdetr-c       # any MegaDetector V6 variant; check its licence (D-014)
  det_threshold: 0.2
  classifier: bioclip2              # bioclip2 | bioclip1
  ssl_model: dinov2_small
  crop_padding: 0.1
  top_k: 5

decide:
  thresholds: auto                  # auto = fitted on val; or explicit dict
  quality_min: auto
  noise_hi: auto
  noise_lo: auto

fusion:
  eco_lambda: 0.3

cluster:
  min_cluster_size: 5
  min_samples: null
  pca_dims: 32
  method: eom                 # or leaf, which does not merge neighbouring groups
  umap: {n_neighbors: 15, min_dist: 0.1}
  spaces: {}                  # per embedding space, e.g. bioclip: {method: leaf, min_cluster_size: 8}
probe: {}                     # per embedding space, e.g. bioclip: {C: 10, class_weight: balanced}

evaluation:
  unseen_after: null                # YYYY-MM-DD; files dated on or after this are reported separately (E16)

priority_weights:
  bio_reliability: 0.20
  dissimilarity: 0.20
  recurrence: 0.15
  coherence: 0.15
  source_diversity: 0.15
  quality: 0.10
  eco_unexpected: 0.05
  noise_penalty: 0.20
```

Missing keys fall back to defaults in `canopy/common/config.py`. Unknown keys raise an error (no silent typos).

---

## 5. IDs and conventions

- `obs_id` = first 16 hex chars of `sha1(dataset_id + "/" + rel_path)`. Table-only rows: `sha1(dataset_id + "/table/" + table_path + "#" + row_index)`.
- `unit_id` = `"{obs_id}_a{idx:04d}"` for audio windows, `"{obs_id}_i{idx:02d}"` for image detections; empty images get `"{obs_id}_i-1"`.
- `file_sha1` = sha1 of file bytes (exact-duplicate detection).
- Times: `timestamp` stored as timezone-aware UTC (`datetime64[ns, UTC]`); original string kept in `timestamp_raw`.
- Species names: canonical **scientific name** when taxonomy is available, else the canonical label. Lowercase-insensitive matching, stored as given in taxonomy.
- Missing = `null`. **Never** fill missing values with fabricated defaults. Unknown categorical = `null`, not `"unknown"`.
- Category enum (exact strings): `KNOWN`, `UNFAMILIAR`, `NOISE`, `AMBIGUOUS`.
- Scores in `[0,1]` unless named `*_logit`, `*_dist`, or `*_db`.
- JSON-in-parquet columns end in `_json` and hold UTF-8 JSON strings.

---

## 6. Embedding storage

- File: `artifacts/<ds>/embeddings/<space>.npy`, `float32`, shape `(N, D)`, **raw (not normalised)**. Consumers L2-normalise at use.
- Sidecar: `artifacts/<ds>/embeddings/<space>.json` = `{space, model, model_version, dim, n, created_at, normalised: false}`.
- Tables reference rows via integer `*_emb_row` columns.
- Spaces: `perch` (or `birdnet`), `audio_ssl`, `bioclip`, `dinov2`.

---

## 7. Artifact schemas

All under `artifacts/<dataset_id>/`. Parquet via pyarrow. Column order not significant; names and types are.

### 7.1 `observations.parquet` — Integrator (ingest)
| column | type | notes |
|---|---|---|
| obs_id | str | §5 |
| dataset_id | str | |
| modality | str | `audio` \| `image` \| `table` |
| rel_path | str \| null | relative to config root |
| file_sha1 | str \| null | |
| file_format | str \| null | detected from bytes where possible |
| readable | bool | decoded successfully; always true for `table` rows, which have nothing to decode |
| read_error | str \| null | |
| duration_s | float \| null | audio |
| sample_rate | int \| null | audio, native |
| channels | int \| null | audio |
| width, height | int \| null | image |
| timestamp | datetime UTC \| null | if `timestamp_raw` holds only a date, the hour is not real: do not use it |
| timestamp_raw | str \| null | |
| site_id | str \| null | |
| session_id | str \| null | recorder/camera/deployment |
| lat, lon | float \| null | |
| elevation_m | float \| null | |
| habitat | str \| null | |
| env_json | str \| null | extra environmental columns |
| label_raw | str \| null | as found |
| label | str \| null | canonical after synonyms |
| label_source | str | `table` \| `folder` \| `filename` \| `none` |
| label_conflict | bool | sources disagreed |
| is_noise_label | bool \| null | label ∈ noise_labels |
| duplicate_of | str \| null | obs_id of first exact duplicate |
| link_key | str \| null | linkage group (see DATA.md) |

### 7.2 `profile.json` + `profile.md` — Integrator
Counts by modality/format/readability; missing-value rate per column; duplicates; label counts (top + tail); label conflicts; time and site coverage; linkage summary (`n_link_groups`, `n_multimodal_groups`, method used); warnings list. `profile.md` is the human-readable version for the team and the demo.

### 7.3 `splits.parquet` — Brain (split)
| column | type | notes |
|---|---|---|
| obs_id | str | |
| group_id | str | grouping key used |
| split | str | `train` \| `val` \| `test` \| `holdout_val` \| `holdout_test` \| `unlabelled` \| `excluded` |
| role | str | `known` \| `heldout` \| `noise` \| `unlabelled` \| `ignored` |

Also written to `configs/splits/<dataset_id>_splits.csv` (committed) and `splits_summary.json`.

### 7.4 `audio_windows.parquet` — Audio
| column | type |
|---|---|
| unit_id, obs_id | str |
| start_s, end_s | float |
| model | str |
| emb_row | int (row in `perch.npy`) |
| ssl_emb_row | int \| null (row in `audio_ssl.npy`) |
| rms_db, snr_db_est | float |
| clipping_frac | float |
| quality | float [0,1] |
| noise_prob | float [0,1] \| null (filled after fit) |
| pt_top_labels | list[str] (pretrained model labels) |
| pt_top_scores | list[float] (model-native, uncalibrated) |

Spectrogram images are **not** stored; app renders on demand from the file + window.

### 7.5 `image_dets.parquet` — Vision
| column | type |
|---|---|
| unit_id, obs_id | str |
| det_idx | int (-1 = no detection) |
| det_category | str `animal` \| `person` \| `vehicle` \| `empty` |
| det_conf | float |
| bbox_x, bbox_y, bbox_w, bbox_h | float, normalised [0,1] |
| crop_path | str \| null (`artifacts/<ds>/crops/<unit_id>.jpg`) |
| bioclip_emb_row, dino_emb_row | int \| null |
| blur_var, brightness, contrast, bbox_area_frac | float |
| quality | float [0,1] |
| pt_top_labels, pt_top_scores | list (BioCLIP zero-shot over reference species list) |
| taxo_json | str: `{"genus": [name, score], "family": [...], "order": [...]}` |

For `empty` units (`det_idx = -1`) there is no detection: `det_conf`, `bbox_*`, `bbox_area_frac`, `crop_path` and both `*_emb_row` are null, `pt_top_*` are empty lists and `taxo_json` is `{}`. `blur_var`, `brightness`, `contrast` and `quality` describe the whole image.

### 7.6 `models/` — Brain (+ Audio for noise/SSL)
`noise_clf_<space>.joblib`, `probe_<space>.joblib`, `temperature_<space>.json`, `prototypes_<space>.npy` + `.json` (class order), `knn_index_<space>.npy` (train row ids), `ssl_head.pt` (+ `ssl_head.json` with training stats), `thresholds.json`:

```json
{"<space>": {"quality_min": 0.0, "noise_hi": 0.0, "noise_lo": 0.0,
             "p_min": 0.0, "margin_min": 0.0, "d_known": 0.0, "d_unknown": 0.0},
 "primary_spaces": {"audio": "<space>|null", "image": "<space>|null"},
 "fitted_on": "val", "objective": "…", "created_at": "…"}
```

After the animal, quality and noise checks, a unit is `KNOWN` when `top_prob ≥ p_min`, `margin ≥ margin_min` and `knn_dist ≤ d_known`. Otherwise it is `UNFAMILIAR` when `top_prob < p_min` or `knn_dist ≥ d_unknown`, and `AMBIGUOUS` in the remaining cases. A missing value never counts as evidence of being unfamiliar. In fitting, a known unit only counts as right when its species is right too.

`primary_spaces` names, per unit type, the fitted space with the highest validation macro-F1. `fused` and the app take each unit's verdict from that space; if a unit has no row there, from the first other space by name. `decisions` keeps the rows of every space.

`learned_classes.json` (few-shot registry): `[{name, source_cluster_id, support_unit_ids, space, prototype_row, added_at}]`.

### 7.7 `predictions.parquet` — Brain (predict)
`unit_id, obs_id, unit_type (audio|image), space, probe_top_labels (list), probe_top_probs (list, calibrated), margin, entropy, knn_dist, proto_dist, nearest_ref_unit_ids (list[3])`.

### 7.8 `decisions.parquet` — Brain (decide)
| column | type |
|---|---|
| unit_id, obs_id, unit_type, space | str |
| category | enum §5 |
| species | list[str] (≥1 when KNOWN; >1 = overlapping calls) |
| confidence | float [0,1] |
| fallback_rank, fallback_name | str \| null |
| fallback_score | float \| null |
| gate_trace_json | str: `[{"gate","value","threshold","passed"}]` |
| score_breakdown_json | str: `{"probe":…, "distance":…, "quality":…, "noise":…, "ecology":…}` |
| eco_plausibility | float \| null |
| eco_flag | str `consistent` \| `unexpected` \| `no_data` |
| reason | str (template-generated) |

### 7.9 `fused.parquet` — Brain (fuse)
`fusion_group_id, branch (linked|ecological|single), member_unit_ids (list), modalities (list), fused_category, fused_species (list), fused_confidence, weights_json, conflict (bool), conflict_resolution (str|null), reason`.

### 7.10 `clusters.parquet` + `cases.json` — Brain (cluster)
`clusters.parquet`: `unit_id, space, cluster_id (int, -1 = noise), membership_prob, umap_x, umap_y`.
`cases.json`: list of
```json
{"case_id": "A-03", "space": "perch", "cluster_id": 3, "size": 17,
 "status": "pattern|candidate|likely_artefact",
 "coherence": 0.0, "stability": 0.0, "source_entropy": 0.0, "n_sources": 0,
 "nearest_known": "…", "nearest_known_dist": 0.0,
 "fallback": {"rank": "family", "name": "…", "score": 0.0},
 "time_span": ["…","…"], "sites": ["…"],
 "priority": 0.0, "priority_breakdown": {"bio_reliability": 0.0, "…": 0.0},
 "representatives": ["unit_id", "…"], "contradictions": ["…"],
 "next_step": "…"}
```

### 7.11 `eval.json` — Brain (evaluate). Schema in `EVALUATION.md` §6.

### 7.12 `eco_scores.parquet` — Data (ecology)
Runs after `split` and is fitted on `train` known species only. One row per observation and candidate species, for observations that have usable metadata. A missing file or row means `no_data`.

| column | type | notes |
|---|---|---|
| obs_id | str | |
| species | str | known species |
| log_prior | float | smoothed log P(species \| context) |
| eco_plausibility | float [0,1] | relative to the best species for that context |
| n_support | int | training groups behind the estimate |
| context_json | str | context used, e.g. `{"hour_bin": "dawn", "site_id": "…"}` |

`decide` copies `eco_plausibility` for its species and sets `eco_flag`; `fuse` applies `log_prior` scaled by `fusion.eco_lambda`.

### 7.13 Noise and overlap sets — Audio (`canopy.audio.mixtures`)

`python -m canopy.audio.mixtures --config <cfg> --split val|test`, run in `.venv-audio` after `fit`, writes a dataset of its own, `artifacts/<dataset_id>_mix_<split>/`:

- the ordinary `observations`, `audio_windows` and `embeddings/perch.*`, with `noise_prob` from the noise gate fitted on the reference dataset. There is no `splits.parquet`, so `decide_upload(reference, mixtures)` can judge it like an upload. Mixed WAV files stay under the Git-ignored `data/`.
- `mixtures.parquet`, one row per mixed file: `obs_id`, `kind` (`noise` / `overlap`), `snr_db` (target) and `snr_db_measured` (null for overlaps), `source_obs_id`, `source_label`, `other_obs_id` and `other_label` (the noise clip, or the second species), `split`, `seed`.

`evaluate` runs in `.venv-core`, which has no Perch. It therefore reads this folder if it exists, and otherwise reports E4 and E11 as unavailable.

---

## 8. Single-file inference API (for upload + judges)

`canopy.pipeline.infer.infer_file(path: str, dataset_id: str) -> dict` returns a dict shaped like one `decisions.parquet` row per unit plus `{"obs": {...}, "units": [...], "fused": {...}}`. Uses fitted models from `artifacts/<dataset_id>/models/`. Must not write to the main artifact tables (writes to `artifacts/<ds>/adhoc/`).

The app runs in `.venv-core`, which has no Perch or PyTorch. `infer_file` therefore sends model work to one long-running worker process in `.venv-audio` and one in `.venv-vision`, so models load once. The app never imports model code.

An upload is stored as a dataset of one file, `artifacts/<ds>/adhoc/<upload_id>/`, with its own `config.yaml`. The model stages then write the ordinary tables (§7) there.

Brain provides the decision for it, in `.venv-core`:

`canopy.brain.infer.decide_upload(reference: Config, upload: Config) -> None`

- `reference` is the dataset with the fitted models; `upload` is the dataset of one file, with `observations` and `audio_windows` or `image_dets` plus embeddings already written.
- It writes `predictions`, `decisions` and `fused` for `upload`, using the probes, prototypes, kNN vectors and thresholds of `reference`. It never fits anything and never writes to `reference`.
- `nearest_ref_unit_ids` are units of `reference`. The upload has no `splits.parquet`, so nothing may need one.

Until that module and `models/thresholds.json` exist, the app shows what was measured and says that no decision was made.

---

## 9. Contract tests

`tests/test_contract.py` (Integrator) validates every artifact present for a dataset against the schemas above (column names, types, enum values, id formats, null policy). Every agent runs it before asking for review.

---

## 10. The Ghost Population (Fog challenge)

Mission text: `PS2_THE_GHOST_POPULATION_Participant_Mission.pdf` (organiser file, not committed). Synthetic tables of repeated surveys: 120 sites in 3 regions, 10 species, 4 waves (W0 to W3), 12 visits per site and wave, each by camera or audio recorder. True presence is given for the 60 **CAL** sites only; the 60 **BLIND** sites are judged without it. From W2, field effort halves in NORTH and CENTRAL, and firmware F2 (more sensitive, more than twice the false detections) runs in all of SOUTH and at night elsewhere. Raw detection rates therefore mislead: the goal is what is truly disappearing, not what is no longer detected.

It is a separate pipeline in `canopy/ghost/`, with its own dataset folder `artifacts/<dataset_id>/` (normally `ghost_v1`), in `.venv-core`, offline.

### 10.1 Ownership

| Path | Owner |
|---|---|
| `canopy/ghost/{__init__,config,data,run}.py`, `configs/ghost/`, `tests/fixtures/ghost/`, schemas and checks in `canopy/common` | Integrator |
| `canopy/ghost/clean/` | Data |
| `canopy/ghost/occupancy/` | Brain |
| `canopy/ghost/plan/`, `canopy/ghost/evaluate/` | Audio (Aryan) |
| `app/ghost/` (plus one nav link in `app/explorer/templates/explorer/base.html`) | Vision (Prachi) |

Tests go in `tests/ghost/test_<stage>_*.py` (app: `tests/app/test_ghost_*.py`). Each stage folder has a `README.md` listing its config keys and method.

### 10.2 Config, data and fixtures

- `configs/ghost/ghost_v1.yaml` (raw files in `data/raw/ghost/`, Git-ignored) and `configs/ghost/ghost_fixture.yaml`. Loaded with `canopy.ghost.load_ghost_config(path)`, which returns the shared `Config`. Top-level keys are fixed: `dataset_id, raw_dir, seed, waves, early_waves, late_waves, clean, occupancy, plan, evaluate`. Keys inside a stage section belong to that stage's owner.
- `early_waves` (W0, W1) and `late_waves` (W2, W3) define a trend: late against early.
- `canopy.ghost.load_data(cfg, with_truth=True) -> GhostData` reads the clean tables: `.sites .species .surveys .detections .habitat .truth`, with `cal_sites()`, `blind_sites()` and `truth_for(sites)`.
- `python -m tests.fixtures.ghost.make_raw` writes `data/raw/ghost_fixture/`: the six raw CSVs in the organisers' format and with the same kinds of dirt, from a known model (24 sites), plus `fixture_full_truth.csv` with truth for every site. `clean` must ignore that file.
- `python -m tests.fixtures.ghost.make_artifacts` writes `artifacts/ghost_sample/`: every table and JSON file below, contract-valid, with made-up downstream values. Build against it until the real upstream stage exists. Numbers from fixtures are never reported.

### 10.3 Clean tables — Data (`canopy.ghost.clean`)

Reads the six raw CSVs; writes the tables below and `cleaning_report.json`. IDs are trimmed, upper-cased and zero-padded (`SITE-007`, `SP03`, `W2`, `F1`); `modality` and `time_of_day` lower-case. Exact duplicate rows are dropped. Values outside their valid range (indexes and scores outside [0, 1], negative minutes, active above scheduled) become null, or are corrected only where the right value is certain; every change is counted in the report and named in the row's `quality_flags` (`;`-separated codes, empty string if none). Scores written as percentages are divided by 100. A detector row for a survey that does not exist is dropped and counted. A missing detector output stays null: it is not a non-detection.

| table | key | columns |
|---|---|---|
| `ghost_sites` | site_id | region (NORTH/CENTRAL/SOUTH), site_set (CAL if the site is in `reference_occupancy.csv`, else BLIND), elevation_m, initial_canopy, initial_isolation, audit_cost (int ≥ 1) |
| `ghost_species` | species_id | guild, audio_suitability, camera_suitability, conservation_weight (int) |
| `ghost_surveys` | survey_id | site_id, wave, replicate, modality (audio/camera), scheduled_minutes, active_minutes, effort_fraction (active / scheduled, [0, 1]), noise_index, obstruction_index, rain_index, firmware (F1/F2), time_of_day (dawn/day/night), quality_flags |
| `ghost_detections` | survey_id, species_id | site_id, wave, detected (0/1/null), model_score ([0, 1]/null), event_count, quality_flags |
| `ghost_habitat` | site_id, wave | canopy_fraction, fragmentation, disturbance_index, water_availability ([0, 1]/null), quality_flags |
| `ghost_truth` | site_id, species_id, wave | occupied (0/1). **CAL sites only.** |

`cleaning_report.json`: `{"created_at", "inputs": {file: {"rows", "sha1"}}, "fixes": [{"file", "issue", "rows", "action"}], "rows_out": {table: n}}`.

### 10.4 Occupancy — Brain (`canopy.ghost.occupancy`)

Python API (used by `evaluate` for cross-validation):

- `fit(data: GhostData, cfg, truth_sites: list[str]) -> model`. May use survey and detector rows of every site; may use truth **only** through `data.truth_for(truth_sites)`.
- `model.predict(data, sites: list[str]) -> DataFrame` of `ghost_occupancy` rows for those sites.
- `trends(occupancy: DataFrame, cfg) -> DataFrame` of `ghost_trends` rows; `region_trends(occupancy, data, cfg) -> DataFrame` of `ghost_region_trends` rows.
- `run(cfg)`: fit with every CAL site, predict every site, write the three tables.

| table | key | columns |
|---|---|---|
| `ghost_occupancy` | site_id, species_id, wave | site_set, psi (P(present \| all data)), psi_low, psi_high (central interval `occupancy.interval`), p_detect (P(at least one detection in that site and wave \| present)), naive_detected (any detection, 0/1), n_surveys, method |
| `ghost_trends` | site_id, species_id | site_set, psi_early, psi_late (means over the waves), delta = psi_late − psi_early, delta_low, delta_high, p_decline (P(delta < 0)), naive_early, naive_late, naive_delta, label, reason (one plain sentence) |
| `ghost_region_trends` | region, species_id (or ALL), wave, site_set (CAL/BLIND/ALL) | naive_rate, psi_mean, psi_low, psi_high (interval of the mean, not the mean of intervals), n_sites |

`label`, first rule that holds, thresholds in `occupancy` config and chosen on CAL only: `genuine_loss` (confident decline), `genuine_gain` (confident rise), `uncertain` (interval too wide to say), `apparent_loss` (raw detections fell, corrected presence did not clearly fall), `apparent_gain` (raw rose, corrected did not clearly rise), `stable`.

### 10.5 Priority, field plan and evaluation — Aryan (`canopy.ghost.plan`, `canopy.ghost.evaluate`)

- `ghost_priority` (key site_id): region, site_set, audit_cost, priority (higher = more worth a visit), rank (1 = first), breakdown_json (the parts of the score).
- `canopy.ghost.plan.select(priority, sites, budget, min_per_region, candidates) -> dict` returns the `field_plan.json` payload: `{"created_at", "budget", "min_per_region", "candidates", "method", "total_cost", "objective", "selected": [{"site_id", "region", "audit_cost", "priority", "reason"}], "regions": {region: {...}}, "baselines": {name: {"objective", "total_cost", "sites"}}}`. The check enforces total cost ≤ budget, the minimum per region, no repeats and costs equal to `ghost_sites`.
- `ghost_eval.json` from `evaluate`: `{"created_at", "git_sha", "config_hash", "cv", "occupancy", "trends", "regions", "plan", "disclosures"}`. All metrics come from CAL sites held out of `fit`, in folds grouped by site and balanced by region. Each metric is reported next to the raw-detection baseline.
- `ghost_replay.json` from `occupancy`: `{"created_at", "reference_design", "regions": {region: {...}}, "notes"}`. The detection rate each region would have shown if effort and firmware had not changed.
- `survey_design.json` from `python -m canopy.ghost.design --config <cfg>`, run by hand after `occupancy` (not part of `canopy.ghost.run`): `{"created_at", "method", "seed", "psi0", "scenarios": [{"modality", "firmware", "minutes", "visits", "decline", "sites_needed_80", "power_at_40", "power_curve", …}], "ghost_check": [{"decline", "true_change", "naive_change_mean", "designs"}], "recommendation", "disclosures"}`. `decline` is a fraction of sites (0.10 = 10 percentage points). `sites_needed_80` is null when no tested number of sites reaches 80 % power. Simulated planning advice, not a measured result.

Stages run with `python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml [--stages clean,occupancy,plan,evaluate] [--available]`. Each stage module has `run(cfg) -> None`; the runner checks the contract after every stage.

### 10.6 App — Prachi (`app/ghost/`)

Pages under `/ghost/` read `artifacts/<CANOPY_GHOST_DATASET>` (default `ghost_v1`, falling back to `ghost_sample`). They read files only; they never fit or write. Every number shown comes from these artifacts.

### 10.7 Rules

- BLIND sites have no truth: nothing may look for it, guess it or tune on BLIND results. CAL truth may shape the model and thresholds; reported metrics come only from held-out CAL folds.
- Say "corrected for survey effort and detector changes"; do not call BLIND results confirmed. The data is synthetic: say so wherever results are shown.
- `python -m canopy.common <dataset_id>` checks Ghost tables and JSON files like the others.

### 7.x `rotations.json` (optional, 1.10)
Written by `canopy.evaluation.rotate --summarise`: `config_hash`, `folds` (hidden test species per fold) and `experiment`, which `evaluate` copies to `eval.json` as `E13_holdout_rotation` when the hash matches the current config.
