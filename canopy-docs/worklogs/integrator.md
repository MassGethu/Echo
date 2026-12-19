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
