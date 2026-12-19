# DAT-02 preparation

Run from the repository root in `.venv-core`:

```sh
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -m scripts.data.nilgiris --size 30
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -m scripts.data.nilgiris --size 30 --photos
.venv-core/bin/python -m scripts.data.nilgiris --size 30 --assemble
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
are not committed on the remote Audio branches. Provide attributed `recordings.csv`
paths in `audio_tables` once Aryan's handoff is available. No absent recordings
are manufactured. `recording_count` stays null until that inventory is supplied;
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
Group IDs encode the source observer and date; recording IDs group audio.
Specimens, declared tracks/droppings/drawings and spectrogram URLs are excluded.
Source labels are not independently verified identifications. Failed media are
logged and skipped, valid cache entries reused; the download cache is capped at
5 GiB with a 15 MiB per-file cap. Media are also copied into the dataset folder.
`manifest.json` contains successful photo URLs/licences/authors/SHA-1s; missing
media authors remain null. `coverage.csv` separates recent, older and undated
files per species/modality, marking absent wildlife audio as a missing handoff.

`configs/nilgiris.yaml` uses the shared loader, keeps modalities unlinked, and
sets the required September 2025 cutoff. Three attributed ESC-50 rain clips are
currently available from the smoke cache; wildlife and noise sources differ, so
the noise gate may partly learn the source. The script preserves the `source`
column. Expanded ESC-50 noise and wildlife audio await the actual source handoff.
Twenty random downloaded photos must be inspected by a person before DAT-02 is
reported done. Preparation and decoding checks cannot substitute for that review.

Sources: [GBIF API](https://techdocs.gbif.org/en/openapi/), source record and media
URLs in the local manifest; individual media licence/creator attribution is kept.
