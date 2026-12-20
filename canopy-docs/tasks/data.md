# Data tasks (Aadarsh's Codex)

Owns: `scripts/data/`, `canopy/ecology`, `configs/reference/`, `configs/{smoke,nilgiris,smartwilds,soundscape,drill}.yaml`, `tests/data/`, `tests/ecology/`.

Purpose: data nobody else on the team has time for, which turns a general demo into a Nilgiris one and makes real multimodal fusion testable. Sources are in DATA §2.6. Task numbers changed on 19 Dec 23:30; the old DAT-02 and DAT-03 are now DAT-05.

Rules for every task: scripts resume after a failed download, cap the total size, write a manifest (file, source URL, licence, author, SHA-1), and never guess a label, date or place. Identify requests with a generic user agent, never a personal name or email.

## DAT-01 Smoke set (Phase A, first, about 45 min)
- READ: DATA §2.4, CONTRACT §4.
- Ask Aryan and Prachi for their smoke zips and combine them. Otherwise rebuild with `scripts/sample_esc50_smoke.py` and `scripts/sample_lila.py`.
- OUTPUTS: `scripts/data/make_smoke.py`, `data/smoke/` with manifest, `configs/smoke.yaml`.
- **Your proposal of 19 Dec is approved (D-031).** Per modality: four animal species with one file from each of three sessions, `holdout_species_per_set: 1`, and a low `holdout_min_units`. That leaves two known species. Audio also needs noise clips from three different sources, so the noise gate can be fitted and checked.
- Do not wait for teammates' zips and do not download whole datasets. Fetch only the chosen files: ESC-50 clips one by one from its GitHub repository, Caltech images one by one as `scripts/sample_lila.py` does. You may write your own selection in `scripts/data/`; leave the samplers alone.
- Audio and images are unrelated here: `linkage.method: none`.
- `.gitignore` no longer hides `scripts/data/` and `tests/data/`.
- ACCEPTANCE: rebuilds from scratch; contents match DATA §2.4; `python -m canopy.pipeline.run --config configs/smoke.yaml --stages ingest,profile` finishes; `profile.md` shows the unreadable file, the duplicate and the missing metadata.

## DAT-02 Nilgiris reference set (Phase A into B)
- READ: DATA §2.2, §2.6; CONTRACT §4, §7.1.
1. `configs/reference/nilgiris_species.csv`: 60 species that live in the Nilgiris, mixed birds, mammals and frogs, with scientific and common name, genus, family, order, class, GBIF key, and photo and recording counts. Prefer species with both. Include Nilgiri langur, Nilgiri tahr and lion-tailed macaque. Start from Aryan's 13 species. **Finish and hand over the first 30 before adding the rest**, so nobody waits.
2. About 60 openly licensed photos per species from GBIF, at least 20 of them dated on or after 2025-09-01 where they exist (DATA §2.6), at most 3 per observer, with date, coordinates, observer, licence and record id. Skip specimens, tracks, droppings and drawings where the record says so.
3. `configs/nilgiris.yaml`, joining photos with Aryan's recordings. Group by observer and date for photos, recording id for audio. Set `linkage.method: none`, `evaluation.unseen_after: 2025-09-01`, and `split.holdout_species_per_set: 10` (4 while there are only 30 species).
4. The audio noise gate needs noise examples. Add the ESC-50 clips whose labels are in `noise_labels`, as separate rows with their own `source` column. Say in the README that noise and wildlife come from different sources, so the gate may partly learn the source (D-029).
- ACCEPTANCE: 20 random photos opened and checked by a person; licences present for every file; a table of recent and older files per species and modality; ingest runs once INT-02 merges.
- Start the download before you sleep. Share the folder with Prachi.

**Merged 20 Dec 18:25.** All points below are fixed: 80 photos removed, 55 refilled, splits disjoint.

First review of PR 12 (20 Dec 04:05): returned, one fix. Licences, checksums, tests, smoke and an exact split rebuild all pass. The species list is already on `main`.
- **Some photos show no animal.** GBIF marks 51 photos as only a track, scat, feather, bone, hair or construction (`dynamicProperties.evidenceOfPresence`), 12 of them tiger. The script reads only the free-text fields. Others carry no mark: in a random 16 tiger photos about half show no tiger. The human check covered 4 bird species, because it was drawn when 260 photos existed.
- Reject records whose `evidenceOfPresence` has no `organism`. Keep the field in the manifest.
- Look at every remaining photo of the mammals, *Eudynamys scolopaceus*, *Pavo cristatus* and *Centropus sinensis*, and at 10 random photos of each other species. List what has no visible animal in `configs/reference/nilgiris_exclusions.csv` (`record_id`, `species`, `reason`). Keep dark, blurred, distant and dead animals: removing hard photos would flatter our results.
- **Never use our own detector or classifier to choose what to remove.** MegaDetector finds no animal in 125 photos, and many of those clearly show a frog or bird.
- Refill from GBIF under the same rules, then rebuild the table, config and split with the same held-out lists.
- Name *Eudynamys scolopaceus* "Asian Koel".

## DAT-03 Linked and field data (Phase B)
- READ: DATA §2.6, §4; CONTEXT §8.
- SmartWilds: use the published tables to find cameras and recorders at the same site and time, then download only matching media, up to 5 GB. Start with TW06. Include times with audio only, camera only and neither, so it is not all easy cases.
- Some published coordinates and clocks were corrected later; use the corrected tables and record which version.
- Kenya soundscapes: download, pick 8–10 hours by recording, convert labels to `configs/soundscape.yaml`. Agree with the manager how timed labels map to windows before converting; the current contract has one label per file.
- ACCEPTANCE: a table of link groups by modality; five groups opened and checked by Aadarsh; a source column separates human labels from model labels.
- FALLBACK: if fewer than 20 groups have both modalities, report it. Do not loosen the time window to raise the count.

## DAT-04 Ecology (Phase B)
- READ: CONTEXT §8, CONTRACT §7.12, DATA §2.6.
- OUTPUTS: `canopy/ecology/stage.py` writing `eco_scores.parquet`; small GBIF count tables by month and grid cell in `configs/reference/`.
- Score a species by its share of all records of its class in the same month and cell, smoothed towards the regional share. This reduces observer bias. Add hour only where enough records have a time. A date without a time is stored as midnight: check `timestamp_raw` before using the hour.
- External GBIF counts may include the very photos in our set. Remove our own record ids from the counts.
- ACCEPTANCE: a test shows an unexpected place lowers plausibility but cannot change the category on its own; no metadata gives no rows; contract check passes.

## DAT-05 Drill set and config assistant (Phase C)
- READ: DATA §3–§5, FOG_RUNBOOK.
- `make_drill.py`: rearrange real files into a messy layout (split tables, odd column names, mixed dates, missing values, conflicting labels, duplicates, wrong extensions, corrupt files) with every fault listed in `expected.json`. Never reported as results.
- `suggest_config.py`: scan an unknown folder and draft a config with evidence for each guess; uncertain fields stay null. This prepares us for an organiser dataset at any time.
- ACCEPTANCE: ingestion matches `expected.json`; the assistant finds file key and label columns on ESC-50, Caltech and the drill set without hints.

## DAT-06 Independent audit (Phase C)
- Recompute five headline numbers from the artifacts without using `canopy/evaluation`, and look for leakage: groups, observers or near-identical files across splits.
- Hand-check 50 random decisions and all top 10 cases. List every one that looks wrong, with file names.
- Write `canopy-docs/CREDITS.md` with every dataset and model, its licence and its citation.
