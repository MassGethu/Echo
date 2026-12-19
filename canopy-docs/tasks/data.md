# Data tasks

Owns: `scripts/data/`, `canopy/ecology`, `configs/reference/`, `configs/smoke.yaml`, `configs/proxy_xc.yaml`, `configs/drill.yaml`, `tests/data/`, `tests/ecology/`.

Purpose: give the team more and harder data than it would otherwise have, and make organiser data usable within minutes at the Fog. ESC-50 stays with Audio and the LILA proxy set stays with Vision; do not repeat those full downloads.

## Starting prompt
```
Run git pull on main first. You are the Data agent for Canopy. Read canopy-docs/AGENTS.md, then in canopy-docs/ read CONTEXT.md, CONTRACT.md, DATA.md, FOG_RUNBOOK.md, STATUS.md, section 2 of REFERENCES.md, and tasks/data.md.
Do DAT-01 only, on branch data/smoke, and finish by 19:30 IST. Other roles test against the smoke set, so a small correct set matters more than variety.
Use only real public files whose licence allows this use, and record source and licence for each. Never invent species labels, dates or locations. Deliberately broken files must be listed in the manifest.
Edit only what the Data role owns. If a source needs an account or API key, stop and ask me; keep keys in .env.
Run the acceptance commands and commit in small steps under my git identity with no AI co-author trailers. Never commit data files.
Document the work as AGENTS.md section 7 requires: append the report to canopy-docs/worklogs/data.md and update scripts/data/README.md. Undocumented work will not be reviewed.
Push the branch, then wait for me to say "DAT-02".
```

## DAT-01 Smoke dataset (60 min, due 19:30)
- READ: DATA §2.4, CONTRACT §4.
- OUTPUTS: `scripts/data/make_smoke.py`, `data/smoke/`, `configs/smoke.yaml`, `data/smoke/manifest.csv` (file, source, licence, purpose).
- Contents exactly as DATA §2.4. Audio and Vision are already picking smoke clips and images (AUD-01, VIS-01): ask Aryan and Prachi for their files and use them. Until they arrive, use a few individual ESC-50 clips and LILA images. Do not ask them to redo or change anything.
- ACCEPTANCE: the script rebuilds the set from scratch; `load_config("configs/smoke.yaml")` from `canopy.common` passes once INT-01 is merged; counts match DATA §2.4.
- Share `data/smoke/` with everyone as a zip.

## DAT-02 Fog intake assistant (75 min, due 20:45)
- READ: FOG_RUNBOOK, CONTRACT §4, DATA §3–§5.
- OUTPUTS: `scripts/data/suggest_config.py`, which scans an unknown folder and writes a draft config plus a short report: file types, tables, likely file key, label, time, site and session columns, label vocabulary, likely noise labels, possible links between audio and images.
- Suggestions carry the evidence (match rate, examples). Anything uncertain is left null with a note; a human confirms it. Also write the SHA-1 manifest the runbook asks for.
- ACCEPTANCE: on ESC-50 and on the smoke set it finds the correct file key and label column without hints; it never modifies the input folder.

## DAT-03 Messy drill dataset (60 min, due 21:45)
- READ: CONTEXT §2 (dataset environment), DATA §3.
- OUTPUTS: `scripts/data/make_drill.py`, `data/drill/`, `configs/drill.yaml`, `data/drill/expected.json`.
- Rearrange real proxy files into a different layout: split tables, other column names, mixed date formats, missing values, conflicting labels, duplicates, wrong extensions, corrupt files, class imbalance. Record every injected fault in `expected.json`.
- This is an ingestion test. Its numbers are never reported as results, and audio and images are not presented as linked.
- ACCEPTANCE: ingestion results match `expected.json`; used for the 00:30 new-dataset drill.

## DAT-04 Western Ghats species and ecology (120 min, due 23:45)
- READ: DATA §2.2, CONTEXT §8, CONTRACT §7.12.
- OUTPUTS: Xeno-canto subset script and `configs/proxy_xc.yaml` (10–15 Nilgiris-plausible species, with metadata); `configs/reference/taxonomy.csv` with a source per row; `canopy/ecology/stage.py` writing `eco_scores.parquet`.
- Aryan was asked to request the Xeno-canto API key in AUD-01: check with them first. If they have already started the subset, build on it. Hand the finished subset to Audio for embedding.
- ACCEPTANCE: the prior uses `train` labels only, with smoothing; observations without metadata get no rows; contract test passes.
- FALLBACK: without Xeno-canto access, build the ecology stage on LILA date and location metadata.

## Optional: linked data (only if everything above is done)
A small SmartWilds subset for an honest linked-fusion test (DATA §2.5). Check size and licence first.
