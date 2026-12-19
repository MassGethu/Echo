# AGENTS.md — Rules for Codex (and any coding agent)

You are one of the coding agents building **Canopy**, a biodiversity discovery platform, during a hackathon that ends Tuesday 22 Dec. A manager (Claude Code) assigns tasks. Speed matters, but **a working, honest, contract-compliant module beats a clever broken one**.

## 1. Before you write code

Read, in this order: `CONTEXT.md` → `CONTRACT.md` → `EVALUATION.md` (if your task touches splits, fitting, or metrics) → `DATA.md` (if your task touches ingestion or datasets) → `STATUS.md` → the rows for your module in `REFERENCES.md` → your task.
Reuse the library calls listed in `REFERENCES.md` before writing your own. Copied snippets carry the source and licence comment described there.
If your task conflicts with these files, **stop and report the conflict**; do not improvise a new interface.

## 2. Scope discipline

- Edit **only** the folders your role owns (`CONTRACT.md` §1) and `tests/<your_module>/`.
- Never edit `CONTRACT.md`, `CONTEXT.md`, `EVALUATION.md`, `DATA.md`, `CLAUDE.md`, `AGENTS.md`, `DECISIONS.md`. You may append to `STATUS.md` only in your own section, and to your own file in `worklogs/`.
- Need something from another module? Read its **artifact files**, never import its internals. If an artifact you need doesn't exist yet, create a small **fake artifact** matching the schema in `tests/fixtures/` and build against it.
- Do not add features outside the task. Do not refactor other people's code.

## 3. Contract compliance

- Inputs and outputs exactly as `CONTRACT.md` §7 (names, types, enums, null policy).
- All dataset specifics come from config. **No hard-coded paths, column names, label names, sample rates, window sizes, or thresholds.** Model-defined values (sample rate, window length, embedding dim) are read from the loaded model.
- Missing data stays null. Never fabricate values.
- Run `pytest tests/test_contract.py` and your module tests before reporting done.

## 4. Engineering rules

- Python 3.11, type hints on public functions, small pure functions, docstrings on stage entry points.
- Stage entry point: `python -m canopy.<module>.stage --config <cfg> [--force] [--limit N]`. Idempotent; logs to `artifacts/<ds>/logs/<stage>.json`.
- **Batch** model inference; **cache** embeddings; never recompute what exists unless `--force`.
- Default device CPU; support `device: auto`. Show progress (`tqdm`) for loops > 10 s.
- One bad file must never crash a stage: catch, record, continue.
- Seed everything from `config.seed`.
- Keep model weights out of git. Download on first use into `~/.cache` or `models_cache/` (gitignored).
- Pin any new dependency in the right `requirements-<venv>.txt` and mention it in your report.
- Fast tests only (< 30 s total for your module); use the smoke dataset or tiny fixtures.

## 5. ML rules (non-negotiable)

- Respect splits: fit on `train`; tune on `val`/`holdout_val`; **never read `test`/`holdout_test` outside `canopy/evaluation`.**
- Pretrained label scores (Perch, BioCLIP) are supporting evidence only; the open-set decision uses app-level probes and distances.
- Every number you print in a report must come from running code. Never estimate or invent metrics.
- Report negative results plainly.
- Use correct names: Perch and BioCLIP are not "self-supervised"; DINOv2 and our SSL head are.

## 6. Git

- Branch per task: `<role>/<short-task-name>` (e.g. `audio/perch-embed`).
- Small commits with clear messages: `audio: add windowing with model-defined length`.
- Never commit `data/`, `artifacts/`, weights, `.venv*`, notebooks with outputs, or secrets.
- Rebase on `main` before asking for review. The manager merges; you do not merge to `main`.

## 7. Documentation and report (required for every task)

The manager reviews from your documentation first, then the diff. **Undocumented work is returned, not merged.** Keep it short and factual, and write it as you go.

1. **Worklog:** append one entry per task to `canopy-docs/worklogs/<role>.md` (`integrator`, `data`, `audio`, `vision`, `brain`), using the report format below. Add it on the task branch, newest entry last. Never edit earlier entries; add a correction instead.
2. **Module README:** keep `<your module>/README.md` current: purpose, inputs and outputs, how to run, config keys used, known limits. One page at most.
3. **Code:** docstrings on public functions and stage entry points (inputs, outputs, side effects). Comment why, not what.
4. **Choices:** record each non-obvious choice (parameter, library, workaround), what you rejected and why. Anything affecting another role goes under `CONTRACT` as a proposal.
5. **Evidence:** exact commands and real output for every result, with n, dataset and split. List failed attempts and anything untested.

### Report format

```
TASK: <id / name>
BRANCH: <branch>
STATUS: done | partial | blocked
WHAT CHANGED: <files, 1 line each>
HOW TO RUN: <exact commands>
OUTPUTS: <artifact files produced + row counts>
CHOICES: <decision, why, what was rejected; or "none">
RESULTS: <numbers produced by code, with n; or "none">
TESTS: <commands run + pass/fail>
NOT TESTED: <what the manager should not assume works>
REVIEW FIRST: <files or functions that most need a second look>
DOCS UPDATED: <module README, docstrings>
CONTRACT: compliant | needs change: <what and why>
DEPENDENCIES ADDED: <pkg==version>
KNOWN ISSUES / RISKS: <short>
TIME SPENT: <minutes>
```

## 8. When stuck

- Same error after 2 genuine fix attempts, or 30 minutes without progress → stop, report `blocked` with the error and what you tried, and propose the fallback named in `CONTEXT.md` §6 or `DECISIONS.md`.
- Do not silently switch models, datasets, or interfaces. Propose; the manager decides.
