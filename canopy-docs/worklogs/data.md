# Data worklog

Append one entry per task, newest last, in the `AGENTS.md` §7 format. Start each with `## <TASK ID>, <date and time IST>`.

## DAT-01, 19 Dec 2026 (IST)

TASK: DAT-01 / smoke set
BRANCH: data/smoke
STATUS: blocked
WHAT CHANGED: scripts/data/README.md documents the blocked smoke build; this worklog records inspection and checks.
HOW TO RUN: Acceptance commands and exact output below.
OUTPUTS: none; no dataset or artifacts produced.
CHOICES: Stopped before implementation under AGENTS.md §1, which requires reporting brief/code conflicts. The supplied image smoke sampler selects three animal classes, while the shared default reserves two species per held-out set. This cannot retain two known image classes. Even reducing holdout_species_per_set to one requires four image classes to retain two known classes. Proposed resolution: select at least four image classes with three real sessions each, use one species per held-out set and a low holdout_min_units in the smoke config. This is a proposal, not an implemented change. No labels, dates or places invented.
RESULTS: none; no smoke data available.
TESTS: Contract suite passed; smoke acceptance probes and artifact validation failed as recorded below. tests/data does not exist.
NOT TESTED: Actual rebuild from scratch, media decoding, session coverage, manifest provenance, downstream pipeline runtime; no builder or dataset is available.
REVIEW FIRST: scripts/sample_lila.py::_smoke_rows and canopy/common/config.py::DEFAULTS.
DOCS UPDATED: scripts/data/README.md.
CONTRACT: needs clarification: smoke class selection versus independent automatic held-out sets; no interface changed.
DEPENDENCIES ADDED: none.
KNOWN ISSUES / RISKS: data/ and configs/smoke.yaml absent in this checkout. Teammate smoke bundles are not present; Aryan/Prachi need to provide them or source metadata and media must be obtained for a revised rebuild. No messages were sent to teammates. Existing sampler lacks per-file URL/licence/author/SHA-1 manifest required by the Data task rules.
TIME SPENT: not measured.

Initial git fetch origin failed (exit 255):
```text
error: cannot open '.git/FETCH_HEAD': Operation not permitted
```
Retried with sandbox escalation: exit 0, no output.
git switch -c data/smoke origin/main: exit 0:
```text
Switched to a new branch 'data/smoke'
branch 'data/smoke' set up to track 'origin/main'.
```
Inspection of scripts/sample_esc50_smoke.py, scripts/sample_lila.py and configs/smoke.yaml ended with exit 1:
```text
cat: configs/smoke.yaml: No such file or directory
```
Data-file discovery also reported:
```text
rg: data: No such file or directory (os error 2)
```

Command: `.venv-core/bin/python scripts/data/make_smoke.py --help`
Exit: 2
```text
.venv-core/bin/python: can't open file '/Users/massgethu/sarvamayam/scripts/data/make_smoke.py': [Errno 2] No such file or directory
```

Command: `.venv-core/bin/python -c 'from canopy.common import load_config; load_config("configs/smoke.yaml")'`
Exit: 1
```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
  File "/Users/massgethu/sarvamayam/canopy/common/config.py", line 159, in load_config
    raise ConfigError(f"config not found: {path}")
canopy.common.config.ConfigError: config not found: configs/smoke.yaml
```

Command: `.venv-core/bin/python -c 'from pathlib import Path; p=Path("data/smoke"); print("smoke directory exists:", p.is_dir()); assert p.is_dir(), "DATA section 2.4 contents unavailable"'`
Exit: 1
```text
Traceback (most recent call last):
  File "<string>", line 1, in <module>
AssertionError: DATA section 2.4 contents unavailable
smoke directory exists: False
```

Command: `.venv-core/bin/python -m pytest tests/test_contract.py tests/data`
Exit: 4
```text
ERROR: file or directory not found: tests/data

============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 0 items

============================ no tests ran in 0.00s =============================
```

Command: `.venv-core/bin/python -m pytest tests/test_contract.py`
Exit: 0
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /Users/massgethu/sarvamayam
configfile: pytest.ini
plugins: platformdirs-4.16.0
collected 29 items

tests/test_contract.py .............................                     [100%]

============================== 29 passed in 1.16s ==============================
```

Command: `.venv-core/bin/python -m canopy.common smoke`
Exit: 1
```text
no artifacts at artifacts/smoke
```

Documentation commit follow-up: `git diff --check` initially reported
`canopy-docs/worklogs/data.md:103: new blank line at EOF.` Removed the trailing
blank line. `git add canopy-docs/worklogs/data.md scripts/data/README.md` exited 1
because `scripts/data` matches the repository ignore rule. The worklog was staged
and committed; the README is explicitly force-added as source documentation only.
No data files are staged. Initial report push succeeded.
