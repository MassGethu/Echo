# DAT-02 preparation

Run from the repository root in `.venv-core`:

```sh
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -m scripts.data.nilgiris --size 30
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -m scripts.data.nilgiris --size 30 --photos
.venv-core/bin/python -m scripts.data.nilgiris --size 30 --assemble
.venv-core/bin/python -m scripts.data.nilgiris --size 60 --audit
.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile,split --force
.venv-core/bin/python -m canopy.common nilgiris_v1
.venv-core/bin/python -m pytest tests/data tests/test_contract.py
```

Hand off the first 30 reference species before running `--size 60`. At 30 species,
there are four held-out species per set; at 60, there are ten. The reference CSV
is configuration; never commit raw metadata, media, cached API responses, manifests
or artifacts. Photo downloads remain under `data/raw/nilgiris/` for Prachi.

`scripts/data/nilgiris_sources.yaml` controls source API, cache, region, required
species, audio candidates, output paths, class mix, licence filters, quotas,
observer cap, timeouts, workers and byte limits. Candidate names are the 15 names
requested in AUD-02; the exact 13 successful recording species and recordings
are now supplied by Aryan’s published release. Download and verify it with:

```sh
gh release download data-nilgiris-audio-v1 --repo MassGethu/Echo --pattern nilgiris_audio_v1.zip --dir data/raw/nilgiris_audio_handoff
.venv-core/bin/python -m scripts.data.import_audio_handoff
.venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble
```

The importer verifies the configured archive size, SHA-1 and SHA-256, bounds
extraction, rejects unsafe paths, resumes verified members, and fully decodes every
recording before registering the two source tables. All 215 recordings across
13 species are WAV. Generated `audio_glob` follows actual suffixes; currently
`audio/*.wav` and `noise/*.wav`. Source CSVs remain unchanged.
No absent recordings are manufactured. `recording_count` now counts this inventory;
`gbif_sound_count` is a separate count of GBIF sound-bearing occurrences, not
Xeno-canto recordings downloaded locally.

Each reference row has GBIF taxonomy, common-name and count query URLs. English
common names prefer explicitly preferred names, then names corroborated by the
most records. The configured override keeps Eudynamys scolopaceus as Asian Koel
on both taxonomy and table/config rebuilds. Regional evidence uses the configured Nilgiris-area bounding box;
this is occurrence evidence, not a verified distribution or endemicity claim.
The wider photo collection box is the Western Ghats region specified in DATA.
GBIF photo counts are occurrence counts filtered by record licence; downloaded
media are independently checked for their own explicit open licence.

The target is 60 photos per species, reserving 20 recent photos where obtainable.
Missing date/observer records are skipped because quotas and grouping cannot be
verified. At most three records per supplied observer name are selected globally.
Group IDs encode the source observer and date. Xeno-canto audio groups use
`["Xeno-canto", recordist, date]`, keeping one person’s recordings from one day
together across species. Missing or invalid source dates (including `0000-00-00`)
fall back to `["Xeno-canto", recording_id]`; recording_id remains a separate
column. `split.group_priority` explicitly starts with session_id.
Specimens, declared tracks/droppings/drawings and spectrogram URLs are excluded.
Source labels are not independently verified identifications. Failed media are
logged and skipped, valid cache entries reused; the download cache is capped at
5 GiB with a 15 MiB per-file cap. Media are also copied into the dataset folder.
`manifest.json` contains successful photo URLs/licences/authors/SHA-1s; missing
media authors remain null. `coverage.csv` separates recent, older and undated
files per species/modality, keeping unavailable dates separate from older records. The supplied wildlife
audio has 1 recent, 213 older and 1 undated recording.

`configs/nilgiris.yaml` uses the shared loader, keeps modalities unlinked, and
sets the required September 2025 cutoff. The complete configured ESC-50 noise subset is prepared with `--noise` (1,120
clips selected by the 28 noise labels in proxy_audio.yaml). All 1,120 clips are available; a 1 GiB noise cache cap applies.
One upstream credit has a mismatched clip stem; its unique original source ID
resolves attribution without changing the source label. Ambiguous credits fail. Wildlife and noise sources differ, so the noise gate may partly
learn the source. Original noise licences/authors/SHA-1s and the `source` column
are preserved in noise_manifest.json and noise.csv.
Twenty random downloaded photos must be inspected by a person before DAT-02 is
reported done. Preparation and decoding checks cannot substitute for that review.

Sources: [GBIF API](https://techdocs.gbif.org/en/openapi/), source record and media
URLs in the local manifest; individual media licence/creator attribution is kept.

Current handoff: the first 30 were pushed at `bca59b0` before expansion to 60.
The reference has 60 species (27 birds, 18 mammals, 15 amphibians); the first
30 GBIF keys/order are unchanged. `source_names` preserves verified seed synonyms.
Audio/noise remain 215 wildlife recordings and 1,120 ESC-50 clips.

PR 12 photo correction (20 Dec 2026): `photo_candidate` accepts absent
`dynamicProperties.evidenceOfPresence`, but a present string/list must include
`organism`. The original evidence value stays in the photo manifest. Existing
photos are rechecked against their exact cached GBIF query responses, with no
network inference. `--curate-existing` and `--assemble` both enforce the rule and
`configs/reference/nilgiris_exclusions.csv`. Rejected files move outside the ingest
glob into `quarantine/`; `curation_rejections.json` retains provenance and reason.
Neither is committed.

```sh
.venv-core/bin/python -m scripts.data.nilgiris --size 60 --curate-existing
.venv-core/bin/python -m scripts.data.nilgiris_review
.venv-core/bin/python -m scripts.data.nilgiris --size 60 --photos
.venv-core/bin/python -m scripts.data.nilgiris_review --name refill1 --ids data/raw/nilgiris/visual_review/refill_ids.json
.venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble
.venv-core/bin/python -m scripts.data.nilgiris --size 60 --review-sample
```

The review helper only renders photographs and deterministic samples; it makes no
classification or removal decisions. `visual_review` config controls full classes,
named species, sample seed/count and sheet dimensions. All 1,153 remaining photos
of the 18 mammals plus Asian Koel, Indian Peafowl and Greater Coucal were inspected;
380 photos sampled from the other 39 species were inspected (10 each, or all when
fewer exist). A sampled Oriolus illustration triggered inspection of its remaining
50 photos. Every one of the 61 new downloads was also inspected: 1,644 unique
photos across these review passes. Small/uncertain thumbnails were enlarged.
Dark, blurred, distant and dead animals were retained. No detector, classifier,
embedding or other project model output informed exclusions. This is a visible
animal check, not expert species identification.

The metadata rule removed 51 original photos; visual review removed another 24
original photos and five new refill photos. Of 61 new downloads, 55 remain after the separately approved split-conflict removal.
The final set contains 3,208 photos. Per-species removal/refill/final counts are in
[`nilgiris_curation_summary.csv`](../../configs/reference/nilgiris_curation_summary.csv).
Its `removed_by_eye` includes rejected refills, so the row identity is
`before - removed_by_rule - removed_by_eye - removed_by_split_conflict + new_downloads_reviewed = final`.
Licence, observer, query-page, retry and byte caps were unchanged.

The original population-260 approval is archived locally under
`visual_review/prior_approved_sample/`. The seed-44 sample drawn from 3,209 photos
is retained unchanged at `data/raw/nilgiris/review_sheet.jpg` and
`review_sample.json`. **Aadarsh approved all 20 on 20 Dec 2026 for a visible animal,
not species identification.** Local `human_review.json` records the 20 record IDs,
file hashes, date, reviewer and scope. The removed split-conflict photo was not
in this sheet. Its SHA-1 remains `492061c31ce1018a210ba78b14f50534577a1722`.
`--audit` now has no errors; accepted quota shortfalls still cause exit 1.

Photo SHA-1 duplicates are excluded and listed in `duplicates.json`; reviewed
sample copies are retained when choosing between duplicate source records.
`audio_manifest.json` preserves attribution and SHA-1s for the actual recordings
from the verified release. The unavailable source date stays null in the
normalized timestamp; raw source date/time remain available as extra columns.

Source IDs are retained, and session IDs are namespaced by source so an ESC-50
source recording cannot accidentally share a split group with the same numeric
Xeno-canto recording ID. A valid date without a recording time remains date-only.

The 13 previously accepted shortages remain listed below; refilling did not relax
licence or observer rules. The two additional shortages are a result of curation.

| Species | Before | Current photos |
|---|---:|---:|
| Ghatixalus variabilis | 4 | 4 |
| Herpestes vitticollis | 48 | 51 |
| Melursus ursinus | 28 | 23 |
| Micrixalus saxicola | 6 | 6 |
| Muntiacus muntjak | 47 | 46 |
| Pedostibes tuberculosus | 38 | 38 |
| Raorchestes akroparallagi | 55 | 55 |
| Raorchestes anili | 18 | 18 |
| Raorchestes ochlandrae | 16 | 16 |
| Raorchestes ponmudi | 26 | 26 |
| Raorchestes signatus | 34 | 34 |
| Semnopithecus hypoleucos | 59 | 59 |
| Uperodon triangularis | 29 | 31 |

Additional shortages: Panthera tigris 51/60; Panthera pardus 50/60.

The manager approved dropping Uperodon photo `6320062741` because its observer/day
group spans both fixed holdout sets. This is recorded in
`configs/reference/nilgiris_split_conflicts.csv`, separately from visual exclusions.
A new candidate is rejected before download if its observer/day already contains
an opposite-set species, including candidates reserved in the current batch.
These metadata-only rejections persist in the separate list. No replacement was
available within the existing query/observer/licence/evidence/size limits; the
shortage is accepted. No new media were retained in this final pass.

Final ingest/profile/split rebuilt 4,543 rows in **disjoint** mode with unchanged
holdout lists and zero split warnings. Ingest retains two exact duplicate warnings.
Contract check passes. The generated split CSV is committed.

| Split | Photos | Wildlife audio | Noise audio |
|---|---:|---:|---:|
| train | 1181 | 66 | 669 |
| val | 396 | 26 | 217 |
| test | 381 | 30 | 234 |
| holdout_val | 600 | 40 | 0 |
| holdout_test | 536 | 40 | 0 |
| excluded | 114 | 13 | 0 |

## Audio-v2 import, separate branch

Aryan published [data-nilgiris-audio-v2](https://github.com/MassGethu/Echo/releases/tag/data-nilgiris-audio-v2)
on 20 Dec 2026. The bounded, resumable archive download was 1,189,779,786 bytes.
Its published SHA-256 is
`70dd3ce98887904c6c84e4e36424bb962cc4480039d34ce4e56c82610d3f2cc9`, verified
before import. SHA-1 `ce3bbefdcdf546319c5ea2d225ebc8ba27abd3b1` was computed locally
from those verified bytes and also pinned; it was not supplied as a publisher claim.
The existing 2 GiB extraction cap and path/link/CRC checks were retained.

```sh
.venv-core/bin/python -m scripts.data.import_audio_handoff
.venv-core/bin/python -m scripts.data.nilgiris --size 60 --assemble
.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile --force
.venv-core/bin/python -m canopy.common nilgiris_v1
.venv-core/bin/python -m pytest -q --ignore tests/vision
```

All 695 FLACs across 27 species fully decoded; all release rows joined the existing
60-species reference, preserving raw date/time, recordist, licence and source URL.
`audio_media_directory` supports the archive's table-relative `audio/species/file`
paths while retaining v1's default `audio` subdirectory. The source CSV is unchanged.
No original-WAV/FLAC sample equivalence comparison or model inference was run.
Existing photos/noise and the approved sheet were reused locally in an isolated
worktree; PR 12 and PR 14's audio-v1 inventories were not replaced.

The initial full import had 5,023 rows and six recordist/day groups spanning both
fixed holdout sets (40 recordings in total). The pre-exclusion diagnostic remains
in `configs/reference/nilgiris_audio_v2_group_conflicts.csv` for provenance.

Aadarsh approved a metadata-only rule on 20 Dec 2026: in each conflicting group,
count recordings on each heldout side, drop the smaller side, and drop holdout_val
on a tie. `derive_audio_exclusions(rows, settings)` implements that rule using the
unchanged `audio_session_id` grouping. Known-species rows do not count towards a
heldout side and are not dropped by this rule. It derived exactly these eight,
all holdout_val, before any exclusion was applied:

- Eudynamys scolopaceus: 163890, 208590, 208905, 241381, 393239.
- Pavo cristatus: 208672, 747070, 208916.

`configs/reference/nilgiris_audio_exclusions.csv` stores record_id, species and
reason (side counts and group). It is separate from every photo list. Assembly
applies `audio_exclusions`; previous normalized copies move under the configured
`audio_quarantine` outside ingest globs. All 695 downloaded source files remain;
the eight moved copies retain their original hashes. Fresh assembly skips these
eight before copying, so rebuilds remain at 687 wildlife recordings. Reference
recording_count now reports 35 Asian Koel and 22 Indian Peafowl recordings.

Final validation: assemble yields 3,208 photos + 687 wildlife recordings + 1,120
noise clips = 5,015 rows. Ingest/profile/split completed with zero warnings and
**disjoint** holdouts. No actual split group_id or source observer/recordist-day
group spans both heldout sets. Lists and grouping are unchanged; no split code
was edited and no models were run. Contract check passes; core tests:
221 passed, two synthetic corrupt-audio warnings. The approved photo sheet is
unchanged. Model inference/calibration and original-WAV/FLAC PCM equivalence
remain untested.

| Split | Photos | Wildlife audio | Noise audio |
|---|---:|---:|---:|
| train | 1179 | 204 | 669 |
| val | 397 | 68 | 217 |
| test | 382 | 69 | 234 |
| holdout_val | 600 | 101 | 0 |
| holdout_test | 536 | 122 | 0 |
| excluded | 114 | 123 | 0 |

The unchanged splitter excludes 237 mixed-group companions (123 audio, 114 images);
these are present in the inventory and split CSV, distinct from the eight audio
exclusions above. Train known coverage: 18 audio species and 40 image species.
