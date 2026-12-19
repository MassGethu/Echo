# DAT-02 preparation

Run from the repository root in `.venv-core`:

```sh
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -m scripts.data.nilgiris --size 30
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -m scripts.data.nilgiris --size 30 --photos
.venv-core/bin/python -m scripts.data.nilgiris --size 30 --assemble
.venv-core/bin/python -m scripts.data.nilgiris --size 60 --audit
.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile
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
most records. Regional evidence uses the configured Nilgiris-area bounding box;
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
The reference now has 60 species (27 birds, 18 mammals, 15 amphibians); the first
30 GBIF keys/order are unchanged. `source_names` preserves verified seed synonyms
for joining the future audio inventory. Photo collection has finished with 3,228 licensed photographs across all 60
species. Thirteen species remain below 60; recent-photo coverage also varies.
`coverage.csv` records actual counts, and `--audit` reports shortfalls. The observer
cap remains three. Ingest/profile passed with 4,563 rows (including audio/noise),
with two exact duplicate files flagged by ingestion. The user approved the saved 20-photo sample; the audit validates its hashes.
DAT-02 remains partial because of photo shortfalls and the split-search blocker. Do not treat automatic decoding as human approval.

`--review-sample` creates a seeded 20-photo contact sheet and sample manifest. The
current sample is from the first 260 downloaded records, before the full dataset
was available. Human review checks basic photograph/animal/data quality, not
expert identification; GBIF species labels remain externally supplied evidence.
A valid `human_review.json` must name the reviewer and list the 20 checked sample
filenames, SHA-1s and explicit `checked: true`. The assistant never marks this
without actual user confirmation. The full-size local gallery is `review.html`.

Photo SHA-1 duplicates are excluded and listed in `duplicates.json`; reviewed
sample copies are retained when choosing between duplicate source records.
`audio_manifest.json` preserves attribution and SHA-1s for the actual recordings
from the verified release. The unavailable source date stays null in the
normalized timestamp; raw source date/time remain available as extra columns.

Source IDs are retained, and session IDs are namespaced by source so an ESC-50
source recording cannot accidentally share a split group with the same numeric
Xeno-canto recording ID. A valid date without a recording time remains date-only.

The user confirmed “I checked the 20 pics. It is fine” in this chat. Approval
is recorded locally in human_review.json against the original 20 filenames and
SHA-1s (sample population 260). This is basic photo-quality review, not expert
species verification. Audit now has no provenance/review errors; photo deficits
still cause exit 1. The review receipt and media remain uncommitted.
