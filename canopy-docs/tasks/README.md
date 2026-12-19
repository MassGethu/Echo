# Plan to Tuesday morning

Replaces the pre-Fog timetable. The Fog is parked (D-020): if it arrives, `FOG_RUNBOOK.md` still applies. One brief file per role; people are mapped to roles in `STATUS.md`.

## What we must be able to show
One unbroken story, live, with numbers behind each step:
1. A known Nilgiris species is recognised from sound and from a photo.
2. Rain, engines and empty frames are called noise. Blurred or faint input is called ambiguous, not guessed.
3. A species the system never trained on is refused, not mislabelled.
4. Repeated refusals form a pattern, survive the artefact check and rise to the top of the investigation list.
5. A scientist confirms it from 1–5 examples and the system recognises it from then on.
6. Linked audio and camera evidence from one site and time is combined, and conflicts are shown.
7. The Evaluation Lab proves 1–6 against baselines, with intervals and failures included.

## Four phases

Times are IST and provisional until the Tuesday deadline is confirmed. Each gate is checked by the manager on `main`, not on branches.

| Phase | Gate | Integrator (Claude) | Data (Aadarsh's Codex) | Audio (Aryan) | Vision (Prachi) | Brain (Vani) |
|---|---|---|---|---|---|---|
| **A. Foundation** | **Sun 13:00** Smoke runs ingest → predict on `main`; all embeddings for both proxies exist | INT-02 ingest, INT-03 pipeline | DAT-01 smoke set, DAT-02 Nilgiris set | AUD-03 alignment + noise gate | VIS-01b models running, VIS-02 detections | BRN-01b split fixes, BRN-02 probes |
| **B. Loop closed** | **Sun 23:00** Every stage runs end to end; first `eval.json`; upload gives a verdict | INT-04 inference API + design board, INT-05 app | DAT-03 linked set, DAT-04 ecology | AUD-04 regional + field audio, AUD-05 SSL head | VIS-03 embeddings, VIS-04 full runs | BRN-03 gates, BRN-04 clusters, BRN-05 evaluation |
| **C. Proof** | **Mon 16:00** All planned experiments in `eval.json`; every demo step works in the app | INT-05 app finished | DAT-05 drill + config assistant, DAT-06 audit | AUD-06 noise + overlap tests | VIS-05 robustness + SSL comparison | BRN-06 fusion + few-shot, BRN-07 rotations + ablations |
| **D. Polish** | **Mon 22:00 feature freeze** | INT-06 release, demo, slides | fixes, dataset credits | fixes, audio demo picks | fixes, image demo picks | fixes, results write-up |
| **Tuesday** | Submission | Rehearsal and bug fixes only | | | | |

Sleep is part of the plan. Start long embedding and download jobs before you sleep; nobody needs to watch them.

## Who waits for whom
- **Nobody waits to start.** Build against `python -m tests.fixtures.make_artifacts` until the real file lands.
- INT-02 unblocks real runs for everyone, so it is the manager's first job.
- BRN-01b must merge before anyone fits a model. VIS-01b is the biggest risk: if weights will not download at the venue, get them from a teammate by AirDrop or USB.
- DAT-02 feeds AUD-04 and VIS-04. DAT-03 feeds BRN-06.

## Rules for everyone
- `git fetch && git merge origin/main` (or rebase if your branch is unshared) before starting a task. Branch per task: `<role>/<short-name>`.
- A task is finished when it is pushed with its worklog entry and README (`AGENTS.md` §7). Then start the next one; do not wait for review. Review fixes come before new work.
- Use `load_config`, `read_embeddings` and the validator from `canopy.common` rather than your own versions. Run `python -m canopy.common <dataset_id>` before reporting.
- Commit under your own git identity, with no AI co-author trailers or "generated with" lines.
- Never commit data, weights, artifacts or keys.
- Stuck for 30 minutes: report `blocked` and take the named fallback.

## If we fall behind, cut in this order
Image occlusion test → SSL head (keep frozen embeddings and say so) → E15 domain shift → E14 ablations → soundscape set → linked fusion (keep ecological). Never cut: correct splits, four categories, clusters and cases, `eval.json`, upload → verdict.

## Starting prompt (all roles)
Replace the capitals, then paste into your Codex. Use it again for each next task by changing only the task id.
```
Run `git fetch` and merge origin/main into your working branch first. You are the ROLE agent for Canopy.
The plan changed: read canopy-docs/AGENTS.md, canopy-docs/STATUS.md, canopy-docs/tasks/README.md and canopy-docs/tasks/FILE.md fully, then the sections your brief lists under READ. Contract is now version 1.3; read what changed in canopy-docs/DECISIONS.md from D-020.
Do TASK-ID only. Before coding, tell me your plan in five lines and anything in the brief that conflicts with the code.
Edit only what your role owns. Build against fixtures if an input is missing. Never invent data, labels or numbers.
Run every acceptance check yourself and paste real output into the worklog, including failures.
Commit in small steps under my git identity with no AI co-author trailers. Append the report to canopy-docs/worklogs/FILE.md, update your module README, push the branch, and tell me the branch, commit id and status.
```
