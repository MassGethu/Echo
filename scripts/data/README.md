# Smoke data preparation (DAT-01)

Build a small regression dataset from real ESC-50 audio and Caltech Camera Traps
images. Run from the repository root with the core environment:

```sh
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-core/bin/python -m scripts.data.make_smoke
.venv-core/bin/python -m scripts.data.make_smoke --verify-only
.venv-core/bin/python -m canopy.pipeline.run --config configs/smoke.yaml --stages ingest,profile
.venv-core/bin/python -m canopy.common smoke
.venv-core/bin/python -m pytest tests/data tests/test_contract.py
```

Inputs: public metadata, attribution and individual media URLs in
`scripts/data/smoke_sources.yaml`. This source config controls selection labels,
column mappings, group counts, URLs, timeout, generic user agent, cache and a
100 MiB total cache/media cap. The shared `load_config` validates
`configs/smoke.yaml`; its root, seed, table mappings, globs, noise labels and split
settings are used by the builder/ingest. Change sources only with provenance.

Outputs (gitignored): `data/smoke/audio/`, `images/`, `metadata.csv` and
`manifest.json`. Four animal categories per modality have three distinct source
sessions each; three rain clips and three empty frames provide noise. One extra
audio copy, an intentionally unreadable JPEG and one explicitly removed empty
frame timestamp exercise ingestion. The manifest records URLs, licences, source
metadata/attribution hashes, per-file SHA-1/bytes, authors and fault provenance.
ESC-50 authors/original licences come from its LICENSE; unavailable per-image
authors stay null. Dates and locations remain source values or null.

Dog is the explicit validation holdout and cow the explicit test holdout in both
modalities. This retains cat/sheep in audio and coyote/deer in images as known
categories. `holdout_species_per_set: 1` and `holdout_min_units: 3` are smoke-only
settings; these category labels are not a scientific taxonomy. Modalities remain
unlinked. No model accuracy claim is made from this tiny set.

Downloads retry and reuse completed cached files after failure; partial files are
never published as complete cache entries. Re-running reconstructs outputs from
the cache. `--output /private/tmp/canopy-smoke-rebuild` builds into a fresh folder
for comparison; `--sources <yaml>` can select an empty cache for a cold download.
Use a dedicated output folder: unexpected files are rejected, never deleted.

Credits/licences: [ESC-50](https://github.com/karolpiczak/ESC-50), Karol J. Piczak,
CC BY-NC 3.0 dataset plus original clip licences; [Caltech Camera Traps](https://lila.science/datasets/caltech-camera-traps),
Sara Beery, Grant Van Horn and Pietro Perona, CDLA Permissive. No media may be
committed. The ingest/profile pipeline is verified. Full model-pipeline runtime and actual
grouped split assignment remain untested; the Brain split stage is not present
in this checkout.

## Nilgiris reference (DAT-02)

`python -m scripts.data.nilgiris --size 30` builds the first sourced taxonomy
handoff; `--photos` resumes licensed photos and `--assemble` joins available
recordings/noise and writes `configs/nilgiris.yaml`. Read
[NILGIRIS.md](NILGIRIS.md) for provenance, controls and current handoff limits.
Wildlife and ESC-50 noise come from different sources; the noise gate may partly
learn the source. No same-event linkage is asserted.

Aryan’s released handoff is available: run `python -m scripts.data.import_audio_handoff`
after the release download, then assemble with `--size 60 --assemble`. The importer
verifies fingerprints, safely resumes extraction and decodes all 215 WAV recordings.
Audio globs follow actual suffixes. The completed audio-v1 set has 3,208 photos, 215 wildlife
recordings and 1,120 ESC-50 noise clips. The PR 12 correction rejects declared
non-organism evidence, preserves it in the manifest, rechecks cached GBIF responses,
and applies the reviewed ID exclusions. Every remaining mammal/three requested
bird photo, other-species random samples (with expansion on failure), and every
new download received visual inspection without project model outputs.

`--curate-existing` quarantines rejected photos; `--photos` refills under unchanged
licence/observer/size rules; `nilgiris_review` renders review sheets. See NILGIRIS.md
for commands, per-species counts and accepted shortages. The fresh full-set
20-photo sheet is `data/raw/nilgiris/review_sheet.jpg`; Aadarsh approved it on
20 Dec 2026 for a visible animal only, not species identification. The original
seed-44 population-3,209 sheet is unchanged.

Xeno-canto sessions group by recordist and source date, with recording-ID fallback
for unavailable dates. Split priority starts with session_id. The complete
60-species rebuild preserves the manager-approved explicit holdout lists from
nilgiris_sources.yaml. Run:

```sh
.venv-core/bin/python -m canopy.pipeline.run --config configs/nilgiris.yaml --stages ingest,profile,split --force
.venv-core/bin/python -m canopy.common nilgiris_v1
.venv-core/bin/python -m pytest -q --ignore tests/vision
```

The split-conflict list is separate from visible-animal exclusions. New candidates
cannot put opposite holdout sets in the same observer/day group. Dropping the
approved conflicting refill left 3,208 photos; no replacement was available under
the unchanged rules. Ingest/profile/split rebuilt 4,543 rows, disjoint holdouts,
zero split warnings; contract passes. Audit has no errors, with accepted shortages.

Audio-v2 is ready on `data/nilgiris-audio-v2`: 695 downloaded FLAC recordings
across 27 species, with 687 retained after eight manager-approved audio-only
exclusions. `derive_audio_exclusions` counts recordings on each heldout side of
each recordist/day group, drops the smaller side, and drops holdout_val on ties.
It derived exactly five Asian Koel and three Indian Peafowl clips.
`audio_exclusions` points to configs/reference/nilgiris_audio_exclusions.csv;
`audio_quarantine` keeps old normalized copies outside ingest globs. All downloaded
source files remain intact. These lists are separate from photo exclusions.

`audio_media_directory` selects the source directory relative to recordings.csv
(`audio` by default for v1, empty for v2's table-relative paths). Rebuild with the
assemble/pipeline/common commands above. Current v2 ingest/profile/split writes
5,015 rows in disjoint mode with zero warnings. Both heldout lists and grouping
are unchanged; no group spans both sets. Contract passes; full core suite:
221 passed. The new split CSV is committed. See NILGIRIS.md for split counts and
exact IDs; no models were run.
