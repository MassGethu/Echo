# FOG_RUNBOOK.md — 01:30 IST Procedure

> **Superseded on 21 Dec 19:30 (D-038).** The Fog brought tabular survey data, not media files. Follow CONTRACT.md §10 and STATUS.md instead. Kept for the record.

Two things arrive at the Fog: **the mid-mission challenge** and (expected) **the organiser dataset**. Handle them in parallel. Target: organiser data through the full pipeline within ~90 minutes, without code changes if possible.

## T+0 to T+15 — Read and copy

- **Lead + Claude:** read the challenge text twice. Write it verbatim into `STATUS.md` under "Fog challenge". List: new requirements, changed assumptions, evaluation implications.
- **Everyone else:** copy organiser data to `data/raw/organiser/` (keep originals untouched). Record file count, total size and a SHA-1 list in `data/raw/organiser_manifest.txt`.

## T+15 to T+45 — Understand the data

- Write `configs/organiser.yaml` (start from `configs/proxy_*.yaml`): globs, tables, column mapping, taxonomy, noise labels, synonyms.
- Run: `python -m canopy.pipeline.run --config configs/organiser.yaml --stages ingest,profile`
- Read `profile.md` together. Answer and log in `DECISIONS.md`:
  1. Modalities and counts? Readable fraction?
  2. Label coverage, label vocabulary, conflicts, synonyms needed?
  3. Noise recordings present and labelled?
  4. Taxonomy table usable?
  5. **Linkage:** do audio, images and metadata share ids or site+time? Inspect 5 linked groups by hand. → choose fusion branch (linked / ecological).
  6. Group key for splitting (session / site+date / sequence)?
  7. Held-out species candidates (enough units and groups)?
- Fix config, re-run `ingest,profile` until the profile is clean. Code changes only if config cannot express it (Integrator owns the fix).

## T+45 to T+90 — Full run

- `python -m canopy.pipeline.run --config configs/organiser.yaml --stages split,audio,vision` (audio and vision can run on different laptops in parallel, then copy artifacts).
- Then `--stages fit,predict,decide,fuse,cluster,evaluate`.
- Check: smoke-level sanity (counts, no empty tables), `eval.json` present, dashboard loads at `/organiser/`.
- Tag `v2-organiser-baseline`.

## In parallel — Respond to the challenge

- Lead + Claude map the challenge onto modules: which artifact/stage changes, which new experiment proves it, which demo step shows it.
- Write task briefs (CLAUDE.md §3) with ≤ 2 h time boxes. Prefer config changes and new stages over rewriting existing ones.
- Add an experiment entry to `EVALUATION.md` for the challenge if it is measurable.

## Rules during the Fog

- Do not break `main`: challenge work happens on branches; smoke must pass before merge.
- Do not tune on organiser test split. Re-split first, then fit.
- Proxy results stay in the app as a separate, labelled dataset; headline numbers switch to organiser data.
- If the organiser dataset does not arrive or is unusable, log it, continue on proxy data, and say so plainly in the demo.
