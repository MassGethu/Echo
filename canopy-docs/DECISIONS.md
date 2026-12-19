# DECISIONS.md — Decision Log

Append-only. Format: `D-### | time IST | decision | why | alternatives rejected | owner`.
Manager edits; others propose in their reports.

| ID | Time | Decision | Why | Rejected alternatives |
|---|---|---|---|---|
| D-001 | 19 Dec ~18:00 | Modules communicate only through artifact files defined in `CONTRACT.md` | Parallel work by 4 agents; separate TF/PyTorch envs; swap modules during the Fog | Shared in-memory API, monorepo imports |
| D-002 | 19 Dec ~18:00 | Audio: Perch 2.0 primary, BirdNET fallback | Multi-taxa, strong embeddings, per-window species scores | BirdNET primary (bird-centric), training own audio model |
| D-003 | 19 Dec ~18:00 | Vision: MegaDetector V6 → crops → BioCLIP 2 (fallback BioCLIP v1) for species + taxonomy; DINOv2-small for SSL embeddings | Detector handles empties/multiple animals; BioCLIP zero-shot adapts to any species list and gives genus/family; DINOv2 is genuine SSL | SpeciesNet as primary (fixed label set), DINOv2 alone (no species) |
| D-004 | 19 Dec ~18:00 | Open-set decisions use app-level probes + distances only; pretrained label scores are supporting evidence | Pretrained models may know held-out species → leakage | Using Perch/BioCLIP max score as unknown score |
| D-005 | 19 Dec ~18:00 | Novelty is promoted at cluster level (recurrence + coherence + artefact check), not per point | Core thesis; separates discovery from classifier failure | Low-confidence-equals-unknown |
| D-006 | 19 Dec ~18:00 | Grouped splits with disjoint held-out species sets for val and test | Prevents leakage; honest open-set evaluation | Random file-level split |
| D-007 | 19 Dec ~18:00 | Pre-Fog development on public proxy data (ESC-50, Xeno-canto subset, one LILA camera-trap subset); everything re-fits by config | Organiser data arrives at the Fog | Waiting for data; hard-coding a layout |
| D-008 | 19 Dec ~18:00 | Ecological prior is bounded (`eco_lambda` ≤ 0.3) and flags, never vetoes | Out-of-range sightings can be discoveries | Hard habitat filtering |
| D-009 | 19 Dec ~18:00 | Dashboard in Streamlit, 4 views | Time; team skill; reads cached artifacts | React + FastAPI |
| D-010 | 19 Dec ~18:00 | Not building: knowledge graph, NL search, source separation, Grad-CAM, OOD-method zoo, cross-modal learned embedding | Low judging value per hour; risk to P0 | — |
| D-011 | 19 Dec ~18:00 | Audio SSL = our InfoNCE projection head on frozen Perch embeddings with real-noise-mix positives, evaluated vs frozen | Honest SSL on provided data; targets noise vs biology requirement | Claiming Perch as SSL; training an SSL encoder from scratch |
| D-012 | 19 Dec 18:12 | Roles: Aadarsh Integrator and lead, Aryan Audio, Prachi Vision, Vani Brain | One owner per folder set; briefs are per role, so people can swap by editing `STATUS.md` | — |
| D-013 | 19 Dec 18:12 | `fit` runs `canopy.audio.fit` (noise classifier, SSL head), then `canopy.brain.fit` (probes, calibration, prototypes, thresholds) | `CONTRACT.md` §7.6 shares `models/` between Audio and Brain without saying who runs what | One combined fit module owned by Brain |
| D-014 | 19 Dec 18:18 | Default detector is `MDV6-apa-rtdetr-c` (Apache-2.0); `MDV6-mit-yolov9-c` (MIT) if it is too slow on CPU | `MDV6-yolov9-c` is AGPL-3.0; the official model zoo also lists higher animal recall for the new default (81.1% vs 78.4%). CPU speed on our laptops is not measured yet | AGPL variants |
| D-015 | 19 Dec 18:18 | Load Perch 2.0 and BirdNET through `bioacoustics-model-zoo`, ONNX Runtime first on CPU | One interface for both models; ONNX avoids a TensorFlow install and is documented as about 4x faster on CPU | Loading Perch directly from Kaggle |
| D-016 | 19 Dec 18:18 | Every task needs a worklog entry and a current module README before review | The manager reviews from documentation first; next owner can pick up work quickly | Reports pasted in chat only |
| D-017 | 19 Dec 18:18 | From OpenOOD, use only the formulas for our MSP baseline and kNN distance | Keeps D-010; `REFERENCES.md` also lists energy and Mahalanobis | Implementing the full set |
| D-018 | 19 Dec 18:28 | Claude Code takes the Integrator role as well as managing; Aadarsh's Codex becomes a new Data role | Two agents on integration was duplicated effort; more and harder data helps every module and the Fog | Codex as Integrator |
| D-019 | 19 Dec 18:28 | Ecology prior reaches `decide` and `fuse` through `eco_scores.parquet` | Closes the interface gap; keeps modules file-only (D-001) | Importing ecology code from Brain |
