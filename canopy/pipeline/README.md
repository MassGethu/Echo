# canopy.pipeline

Runs every stage in order, each in its own environment (`.venv-core`, `.venv-audio`, `.venv-vision`). Start it from `.venv-core` at the repo root.

```bash
python -m canopy.pipeline.run --config configs/<name>.yaml              # everything
python -m canopy.pipeline.run --config configs/<name>.yaml --available  # skip stages that are not built or installed yet
python -m canopy.pipeline.run --config configs/<name>.yaml --stages ingest,profile,split
python -m canopy.pipeline.run --config configs/<name>.yaml --limit 20   # quick trial
```

- **Adding your stage:** create the module named in `stages.py` (also CONTRACT §3). Nothing else to register.
- **Skipping:** each stage decides whether it is up to date. `--force` reruns the selected stages.
- **Trials:** `--limit N` writes to `artifacts/<dataset_id>_limitN/`, so it never replaces full results.
- **Failures:** the run stops at the first stage that fails, leaves out a required file or breaks the contract. The message names the stage and its log in `artifacts/<dataset_id>/logs/output/`.
- **Files not needed:** audio stages are skipped for datasets without readable audio, vision stages likewise.
- `logs/pipeline.json` records the status and time of every step in the last run.

## Limits
Do not run two pipelines on one dataset at the same time. Code changes do not trigger a rerun: use `--force`.
