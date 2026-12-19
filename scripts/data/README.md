# Data preparation

DAT-01 is blocked before implementation; see `canopy-docs/worklogs/data.md` for evidence.

Intended output: a local, gitignored `data/smoke/` with at most 20 audio files,
20 images, metadata CSV and per-file source URL, licence, author and SHA-1 manifest.
Inputs must be real ESC-50 and LILA proxy media and source metadata, or teammate
smoke bundles. Missing metadata stays null; unrelated modalities stay unlinked.

`scripts/sample_esc50_smoke.py` and `scripts/sample_lila.py` are existing upstream
samplers. The image smoke helper selects only three animal classes; independent
validation and test holdouts plus two known classes need a revised selection.
Proposed smoke config: one species per held-out set, at least four animal classes
with three source sessions each, and a low `split.holdout_min_units`.

There is currently no `scripts/data/make_smoke.py`, smoke config, or runnable smoke
build command. No dataset has been built or validated. Source selection and the
holdout proposal require resolution before implementation resumes.
