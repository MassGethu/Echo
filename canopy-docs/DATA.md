# DATA.md — Data Sources, Ingestion Rules, Linkage, Fog-Time Intake

## 1. Situation

The organiser dataset is expected **at the Fog (20 Dec 01:30 IST)**. Before that we build and validate on **public proxy data**. Therefore:
- **No code may assume a specific dataset layout.** All dataset specifics live in `configs/<name>.yaml`.
- Every learned component (noise classifier, probes, temperature, prototypes, SSL head, thresholds, held-out species) is **re-fitted by one pipeline run**.
- Proxy metrics are rehearsal numbers. Final claims use organiser data.
- If organisers share even a sample or column list earlier, write `configs/organiser.yaml` immediately and log it in `DECISIONS.md`.

## 2. Proxy datasets (pre-Fog)

Keep proxy data small enough to embed on a laptop in < 1 h per modality. Download scripts live in `scripts/` and write to `data/raw/<dataset_id>/` (gitignored).

### 2.1 Audio — environmental + animal sounds: ESC-50
- 2,000 five-second clips, 50 classes, 5 predefined folds; metadata `meta/esc50.csv` (`filename, fold, target, category, src_file, take`).
- Contains animal classes (e.g. dog, rooster, frog, crow, insects, hen, crickets, chirping_birds) **and** natural/human noise (rain, wind, sea_waves, thunderstorm, water_drops, crackling_fire, engine, chainsaw, helicopter, train …).
- Use: noise-vs-biological gate, noise mixing source, four-category rehearsal.
- Licence: CC BY-NC (non-commercial). Credit it and do not redistribute the clips.
- Grouping: `src_file` (clips cut from the same source recording) → group.
- `noise_labels` in config = the non-biological categories. Ambiguous categories (e.g. human sounds) → `ignore_labels` or noise, decided once in `DECISIONS.md`.

### 2.2 Audio — regionally relevant species: Xeno-canto subset
- 10–15 bird/frog species plausible for the Nilgiris / Western Ghats, ~20–40 recordings each, quality A/B. Check the current Xeno-canto API terms (a free key may be required).
- Keep metadata: species (scientific), recordist, date, time, lat/lon, location → `site_id`, recording id → group.
- Long recordings: crop to the first ≤ 60 s to bound compute.
- Use: known/held-out species, real date/time/location for the ecological prior, open-set rehearsal.

### 2.3 Images — camera traps: one LILA BC dataset subset
- Choose one LILA dataset in COCO Camera Traps JSON format with `location`, `seq_id`, `datetime` per image (e.g. ENA24-detection or Missouri Camera Traps). Sample ~1,000–2,000 images across ~10–15 classes **plus empty images**.
- Grouping: `seq_id` (burst) and `location`.
- Use: detection, multiple animals, empty-image false triggers, known/held-out species, degradation tests.

### 2.4 Smoke dataset
`data/smoke/` — ≤ 20 audio + ≤ 20 images + a small CSV, drawn from the proxies, with at least: 2 known species per modality, 1 held-out species, 2 noise clips, 2 empty images, 1 unreadable file, 1 duplicate file, 1 row with missing metadata. `configs/smoke.yaml` must run end-to-end in < 5 min. This is our regression test.

### 2.5 Optional linked data: SmartWilds
Public audio and camera-trap data joined by location and time (`REFERENCES.md` §2). Use a small subset to test linked fusion honestly, only if P0 is on time and bandwidth allows. Not a pre-Fog task by default.

### 2.6 Disclosure
ESC-50, Xeno-canto and LILA audio and images are **not linked** (different sources, places, times). Before the Fog, multimodal fusion is demonstrated only through the ecological-context branch and per-modality evidence. **Never pair unrelated audio and images to fake linkage.** If a linked-fusion demo is needed before organiser data, it must be labelled "synthetic linkage test" and excluded from headline claims.

## 3. Ingestion rules (`canopy/ingest`)

1. **Discover** files by globs; detect format from bytes (magic numbers), not only extensions.
2. **Decode check** every file: audio via soundfile → librosa fallback; images via Pillow. Failures → `readable = false`, `read_error` set. Never crash the stage on one bad file.
3. **Load tables** (CSV, TSV, XLSX, JSON, Parquet). Normalise column names (strip, lowercase, spaces → `_`) *before* applying the config mapping.
4. **Join** tables to files by `file_key` (match on basename, then relative path, case-insensitive) or by `id_key`. Unmatched rows stay as `modality = table` observations; unmatched files keep null metadata. Report both counts.
5. **Labels:** trim, unify case/whitespace/underscores, apply `synonyms`, then taxonomy lookup (scientific ↔ common). If folder/filename/table labels disagree → `label_conflict = true`, keep the table label, report it.
6. **Missing values:** stay null. Numeric parse failures → null + warning. **No imputation in ingestion.** (A module that needs a value handles absence explicitly, e.g. ecology prior returns `no_data`.)
7. **Timestamps:** parse with config format or auto; localise with config timezone; store UTC. Implausible years (< 1990 or > now+1) → null + warning.
8. **Duplicates:** exact by `file_sha1` → `duplicate_of`. Duplicate metadata rows → keep first, report count.
9. **Profile** after ingestion (`profile.json`, `profile.md`).

## 4. Linkage check (decides the fusion branch)

`linkage.method: auto` tries, in order:
1. **id** — a shared observation/event id column across audio, image and table records.
2. **site_time** — same `site_id` (or lat/lon within ~50 m) and timestamps within `time_window_s`.
3. **none**.

Write `link_key` and a linkage summary into the profile: number of groups containing ≥ 2 modalities, sample groups for manual inspection. **A human inspects 5 linked groups before the linked fusion branch is used.** Decision recorded in `DECISIONS.md`.

## 5. Data at the Fog

Follow `FOG_RUNBOOK.md`. In short: copy organiser data to `data/raw/organiser/` untouched (read-only originals), write `configs/organiser.yaml`, run `ingest,profile`, inspect profile + linkage, then the full pipeline. Keep a SHA list of the received files for provenance.

## 6. Sensitivity

Precise locations of threatened species can be sensitive. The dashboard shows site IDs / coarse coordinates by default; exact coordinates only in the inspector.
