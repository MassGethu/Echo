# Canopy — Biodiversity Discovery Engine (Ooty Hacks 2026, Mission 02)

Recognise known species, reject and group unfamiliar biological patterns, separate noise and ambiguity, and rank what scientists should look at next — from wildlife audio, camera-trap images and ecological tables.

For the overview, results and setup, see the [main README](../README.md).

## Docs (read in this order)
1. `CONTEXT.md` — what and why
2. `CONTRACT.md` — interfaces, schemas, layout
3. `EVALUATION.md` — splits and metrics
4. `DATA.md` — datasets and ingestion
5. `AGENTS.md` — rules for coding agents
6. `CLAUDE.md` — manager instructions
7. `FOG_RUNBOOK.md`, `STATUS.md`, `DECISIONS.md`
8. `REFERENCES.md` — libraries, models, datasets, papers and prior art
9. `tasks/<your role>.md` — your task briefs and starting prompt
10. `worklogs/<your role>.md` — what was done, for review

## Run
```bash
python -m canopy.pipeline.run --config configs/smoke.yaml
python app/manage.py migrate
python app/manage.py runserver     # then open http://127.0.0.1:8000/smoke/
```
