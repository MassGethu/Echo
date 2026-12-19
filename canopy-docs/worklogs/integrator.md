# Integrator worklog

Append one entry per task, newest last, in the `AGENTS.md` §7 format. Start each with `## <TASK ID>, <date and time IST>`.

## INT-01, 19 Dec 18:48 IST
```
TASK: INT-01 Common package and contract test
BRANCH: integrator/common
STATUS: done
WHAT CHANGED:
  canopy/common/config.py    defaults, strict keys, config hash
  canopy/common/schemas.py   one definition of every contract table
  canopy/common/validate.py  table, cross-table, embedding and JSON checks
  canopy/common/io.py        typed, validated, atomic writes; embedding io
  canopy/common/ids.py, stage.py  ids; stage arguments, freshness, run log
  tests/test_contract.py, tests/common/test_config.py, tests/fixtures/make_artifacts.py
HOW TO RUN: see canopy/common/README.md
OUTPUTS: artifacts/fixture/ (synthetic)
CHOICES:
  Extra columns are errors, not warnings: silent additions would become hidden interfaces.
  write_table casts types: pandas turns integer columns with gaps into floats, which would break the contract.
  The validator also checks leakage rules (groups crossing splits, held-out species outside holdout).
RESULTS: none
TESTS: python -m pytest: pass (Python 3.11.18, macOS arm64)
NOT TESTED: Windows or Linux; CUDA or MPS are not used here; datasets larger than the fixture
REVIEW FIRST: validate.py _check_rules, config.py _merge
DOCS UPDATED: canopy/common/README.md, docstrings
CONTRACT: compliant with 1.2
DEPENDENCIES ADDED: numpy==2.4.6, pandas==3.1.2, pyarrow==26.0.1, pyyaml==6.0.5, pytest==9.2.0
KNOWN ISSUES / RISKS: the remaining .venv-core packages (streamlit, scikit-learn, umap-learn, librosa) are not
  installed or pinned yet; downloads timed out on the venue network (about 220 KB/s measured once at 18:38).
TIME SPENT: about 25 minutes, including 10 waiting for downloads
```

## REVIEW-1 and replan, 19 Dec 2026 23:30 IST

TASK: review of AUD-01, AUD-02, VIS-01 and BRN-01; new plan
BRANCH: main
STATUS: done
WHAT CHANGED: merged `audio/perch-embed` and `vision/setup`; contract 1.3; `holdout_species_per_set` default in `canopy/common/config.py`; EVALUATION §2, §3, §5, §7; DATA §2.6; all task briefs; CONTEXT clock; D-020 to D-025.
HOW TO RUN: `.venv-core/bin/python -m pytest -q --ignore tests/vision`
RESULTS: split check with `configs/proxy_audio.yaml` on synthetic rows shaped like ESC-50 (2,000 rows): 360 ignored-label rows became known. Synthetic mixed-species sessions raised `ValueError`. Two-species shared mode put all 60 rows in `holdout_val`.
TESTS: 49 passed with audio and vision merged; 53 passed and 1 skipped with the split branch also merged in a trial; vision sampler test passed in a temporary environment. Both proxy configs load.
NOT TESTED: Perch, MegaDetector, BioCLIP and DINOv2 were not run by the manager. Dataset sizes and licences were read from the GBIF, Zenodo and Hugging Face pages and APIs; no media was downloaded.
REVIEW FIRST: `tasks/README.md`, `tasks/brain.md` BRN-01b.
CONTRACT: 1.3
KNOWN ISSUES / RISKS: Tuesday deadline unconfirmed; D-025 open; venue network is slow for model weights.

## Correction, 19 Dec 23:24 IST

D-025 is decided: Django. CONTEXT §4, §5 and §10, CONTRACT §1 to §3 and §8, README, FOG_RUNBOOK and `tasks/integrator.md` updated. Documentation only; no app code exists yet and Django is not installed or pinned yet.
