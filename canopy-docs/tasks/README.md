# Task briefs, pre-Fog (Sat 18:15 to Sun 01:15 IST)

One file per role. People are mapped to roles in `STATUS.md`. Every role can start now, without waiting for another role.

| Time (IST) | Integrator (manager) | Data | Audio | Vision | Brain |
|---|---|---|---|---|---|
| by 19:15 | INT-01 common + contract test | DAT-01 smoke set (until 19:30) | AUD-01 env, model, data | VIS-01 env, models, data | BRN-01 split (until 19:45) |
| by 21:00 | INT-02 ingest + profile | DAT-02 Fog intake assistant | AUD-02 windows + embeddings | VIS-02 detections + crops | BRN-02 probes + predict (until 21:30) |
| by 22:30 | INT-03 orchestrator + smoke | DAT-03 messy drill set | AUD-03 noise classifier | VIS-03 BioCLIP + DINOv2 | BRN-03 thresholds + decide |
| **22:30** | **Checkpoint: proxy data embedded, probes trained, smoke passes on `main`** | | | | |
| by 00:15 | INT-04 dashboard + upload | DAT-04 Western Ghats species + ecology | AUD-04 SSL head | VIS-04 proxy run + robustness | BRN-04 clusters + cases, BRN-05 evaluate |
| **00:30** | **Checkpoint: full pipeline end to end, new-dataset drill** | | | | |
| **01:15** | **Tag `v1-prefog`, weights cached offline** | | | | |
| **01:30** | **Fog: follow `FOG_RUNBOOK.md`** | | | | |

## Rules for everyone
- Branch per task: `<role>/<short-task-name>`. Document the task as `AGENTS.md` §7 requires (worklog entry and module README), push it, and tell the manager it is ready. Start your next task without waiting for the review.
- Commit under your own git identity. No AI co-author trailers or "generated with" lines in commits, PRs or code.
- Until a real artifact exists, generate a schema-valid fixture in code under `tests/fixtures/`. `.npy` files are gitignored, so do not rely on committing them.
- `data/` is gitignored. Share data by download script, or by sending a zip directly.
- Stuck for 30 minutes: report `blocked` and take the named fallback.
