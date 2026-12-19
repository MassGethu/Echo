# canopy.common

Shared by every role: config loading, ids, contract schemas, artifact io, stage logging, validation. Needs only numpy, pandas, pyarrow and pyyaml, so it works in all three venvs.

## Use in a stage
```python
from canopy.common import is_fresh, load_config, read_table, stage_parser, stage_run, table_path, write_table

args = stage_parser("Split observations").parse_args()
cfg = load_config(args.config)
output = table_path(cfg, "splits")
if not args.force and is_fresh([output], [cfg.path, table_path(cfg, "observations")]):
    raise SystemExit(0)
with stage_run(cfg, "split") as run:          # writes logs/split.json, also on failure
    observations = read_table(cfg, "observations")
    run.n_in = len(observations)
    rows = ...                                 # DataFrame or list of dicts
    write_table(cfg, "splits", rows)           # casts types, validates, writes atomically
    run.n_out = len(rows)
```
- `write_table` raises `ContractError` on any schema violation and leaves the old file in place.
- `write_embeddings` stores raw float32 vectors plus the sidecar. `read_embeddings` L2-normalises unless told not to.
- Ids: `file_obs_id`, `table_obs_id`, `audio_unit_id`, `image_unit_id`.

## Commands (from the repo root)
```bash
python -m pytest tests/test_contract.py        # also checks every dataset under artifacts/
python -m canopy.common <dataset_id>           # validate one dataset
python -m tests.fixtures.make_artifacts        # synthetic artifacts/fixture/ to build against
```

## Limits
- Config paths are relative to the folder you run from (the repo root).
- Extra columns are rejected. Propose a contract change instead of adding one.
- `models/` is checked only for `thresholds.json`; joblib and torch files are not opened.
- Fixture values are synthetic: never report numbers from them.
