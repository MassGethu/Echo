# Integrator tasks (Claude Code, also the manager)

Owns: `canopy/common`, `canopy/ingest`, `canopy/pipeline`, `app`, `tests/test_contract.py`. Reviews and blocked teammates come first.

## INT-02 Ingest and profile (Phase A, next)
- READ: DATA §3–§4, CONTRACT §7.1–§7.2.
- CSV, TSV, XLSX, JSON and Parquet tables; `id`, `site_time` and `none` linkage.
- ACCEPTANCE: an unreadable file, a duplicate, a row with missing metadata, a wrong extension and a label conflict are each recorded without a crash; nulls stay null; runs on both proxies through config only.
- Aryan's `tests/audio/make_observations.py` was a stopgap: compare its 2,000 rows with ours, then retire it.

## INT-03 Pipeline and smoke (Phase A)
- ACCEPTANCE: stages run as subprocesses in their own venvs; missing modules are named; a second run skips; a failed stage stops the run with its log path; smoke runs to `predict`.

## INT-04 Inference API and design board (Phase B)
- READ: CONTRACT §8.
- `infer_file` for one audio file or image, models kept loaded, target under 5 s on CPU after warm-up (to be measured).
- Inference runs in warm worker processes, one per model environment (CONTRACT §8).
- App look: three directions on one board for Aadarsh to choose from, before real UI code.

## INT-05 App (Phase B into C)
- READ: CONTEXT §9–§10.
- Order: Observation Inspector with upload, Discovery Map with cases, Evaluation Lab, Overview.
- Scientist actions: confirm, reject, learn this species, undo. Saved with time and reason.
- ACCEPTANCE: each of the 7 demo steps works on cached data with the network off; opens in under 5 s.
- Technology: Django, plain HTML, CSS and JS (D-025). No React, no build step.
- Order of work: plain working pages first, looks last. Upload → verdict works, unstyled, by Sun 23:00; styling starts once all demo steps work.
- FALLBACK: if upload → verdict is not working in Django at Sun 23:00, switch to Streamlit. It reads the same artifacts, so only page code is lost.

## INT-06 Release, demo and slides (Phase D)
- Clean checkout test on a second laptop, tag `v1`, demo script with a person for each step, recorded backup video, slides whose numbers come from `eval.json`.

## Standing duties
- Review each push: worklog, diff, tests, then one number rerun.
- Gate check at the end of each phase, posted in `STATUS.md` with what is red and what was cut.
- Decide with Data how timed soundscape labels enter the contract, before DAT-03 converts them.
