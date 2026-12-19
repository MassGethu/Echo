# CONTEXT.md — Project Context (read this first)

> Working title: **Canopy** (Python package: `canopy`). Rename freely; keep the package name stable.
> This file is the single source of truth for *what* we are building and *why*.
> `CONTRACT.md` defines *interfaces*. `EVALUATION.md` defines *how we prove it*. `AGENTS.md` defines *how agents work*. `CLAUDE.md` defines *how the manager works*.

---

## 1. Event

- **Event:** Ooty Hacks 2026 — The Summit Expedition (organiser: HackHere), offline track, Ooty.
- **Duration:** started **Sat 19 Dec 13:30 IST**, extended to **Tue 22 Dec, morning** (exact time to be confirmed).
- **Mid-mission challenge ("The Fog Descends") and organiser dataset:** parked (D-020). We build on public data and do not wait for either. If they arrive, follow `FOG_RUNBOOK.md`.
- **Team:** 4 people. Tools: 4× Codex (one per person), 1× Claude Code (manager).
- **Evaluation is software only.** Hardware earns nothing.
- **Judging (general):** problem understanding, innovation, technical implementation, functionality, practicality, impact, presentation/demo, mid-mission challenge performance.

### Clock (IST, provisional)

| Time | Gate |
|---|---|
| Sun 20 Dec 13:00 | A. Foundation: smoke runs from ingest to predict |
| Sun 20 Dec 23:00 | B. Loop closed: every stage end to end, first `eval.json` |
| Mon 21 Dec 16:00 | C. Proof: all experiments and demo steps work |
| Mon 21 Dec 22:00 | D. Feature freeze |
| Tue 22 Dec, morning | Submission |

Details: `tasks/README.md`.

---

## 2. Official problem — Mission 02 "Beyond the Canopy"

**Multimodal AI for Biodiversity Discovery & Unknown Species Recognition.**

Build a biodiversity discovery platform that analyses **wildlife audio**, **camera-trap images** and **heterogeneous ecological tables** to:
- identify **known species**,
- detect **unfamiliar biological patterns**,
- **prioritise** unusual observations for scientific investigation,
- recognise **uncertainty**, separate **environmental noise** from biological signal, and **correlate evidence** across sources.

Must integrate: multimodal AI, acoustic signal processing, self-supervised learning, open-set recognition, unsupervised clustering, explainable AI.

### Dataset environment (as announced)
Wildlife audio, environmental noise audio, camera-trap images, species reference/taxonomy, acoustic features, ecological/environmental metadata. Expect: incomplete records, inconsistent formats, unlabelled observations, class imbalance, misleading environmental signals. **Structure, size and cross-modal linkage are unknown until the organisers release it.**

### Mandatory requirements (abbreviated; all must be visibly covered)
- **A. Data:** audio + image + tabular ingestion; missing values; duplicates; inconsistent annotations; feature extraction; integrate ecological info across sources.
- **B. Recognition:** known species from audio and images; overlapping signals; multiple animals per observation; noise vs signal; low-quality/blurred/obstructed inputs.
- **C. Multimodal:** combine audio/visual/ecological evidence; resolve conflicts; work with missing modalities; ecological plausibility.
- **D. SSL & discovery:** representations from unlabelled data; recurring patterns; cluster unfamiliar audio and visual observations; separate biological similarity from environmental artefacts.
- **E. Open-set:** four outcomes — **Known / Potentially unfamiliar / Noise or false detection / Ambiguous**. Never force unfamiliar inputs into known classes.
- **F. Ecology & XAI:** biodiversity distribution; unusual patterns; habitat-aware evaluation; confidence scores; evidence-based explanations; investigation priority.
- **G. Dashboard:** species results, audio + spectrograms, camera-trap views, unknown clusters, trends, ecological correlations, confidence, investigation priorities.

### Mission-specific judging
1. Known-species accuracy 2. Unknown detection 3. Multimodal integration 4. Noise resilience & uncertainty 5. Clustering quality 6. Explainability & scientific reasoning 7. Functionality & innovation.

---

## 3. Our thesis (the one idea everything serves)

> **A single low-confidence prediction is not a discovery. A pattern that recurs, holds together and survives noise is.**

Most teams will flag individual low-confidence points as "unknown". We:
1. Decide per unit (audio window / image detection) with **sequential, explainable gates** into the four categories.
2. Promote "candidate unfamiliar" units to an **Unfamiliar Pattern** only at the **cluster level**, after recurrence, coherence and artefact checks.
3. **Prove the whole loop with numbers** using held-out species: rejected → clustered → ranked above noise → learned from a few examples.

The demo *is* the evaluation.

---

## 4. Scope

### P0 — must work (mandatory coverage)
- Config-driven ingestion of any dataset layout + data profiler + quality report.
- Grouped train/val/test split with held-out species (see `EVALUATION.md`).
- Audio pipeline (Perch 2.0 embeddings, per-window multi-label scores, noise-vs-bio classifier, quality).
- Vision pipeline (MegaDetector V6 detections → crops → BioCLIP 2 zero-shot + embeddings, DINOv2 embeddings, quality).
- App-level calibrated species probe + kNN/prototype distances, per modality.
- Four-category gate engine with per-decision trace.
- HDBSCAN clustering of unfamiliar units per modality + UMAP for display.
- Fusion: linked-evidence fusion **if** real linkage exists; otherwise ecological-context fusion (bounded prior).
- Evidence cards (explanations), Django dashboard, single-file upload → verdict.
- `run_pipeline` one command, reproducible `eval.json`.

### P1 — differentiators (in priority order)
1. **Discovery Priority Score** with cluster-level promotion, evaluated vs a lowest-confidence baseline.
2. **Noise-invariant self-supervised projection head** trained on our unlabelled data with real noise mixing; evaluated vs frozen embeddings.
3. **Per-cluster artefact check** (source/session concentration).
4. **Few-shot class addition** (1/3/5 examples) with held-out evaluation.
5. **Taxonomic fallback** (genus/family when species is unresolved).

### P2 — only if everything above is done
LLM-written case summaries from structured evidence (never as inference), extra visualisations.

### Explicit non-goals (do not build)
Knowledge graph, natural-language search engine, source separation, Grad-CAM, Mahalanobis/energy OOD zoo, learned audio↔image shared embedding, React frontend, cloud deployment, foundation-model training.

---

## 5. System architecture

```
raw files + tables
   │  config.yaml (column/label mapping)
   ▼
[ingest] ──► observations.parquet ──► [profile] ──► profile.json / profile.md
   │
   ▼
[split] ──► splits.parquet  (grouped; held-out species; unlabelled)
   │
   ├─► [audio] ─► audio_windows.parquet + embeddings/*.npy
   ├─► [vision] ─► image_dets.parquet + crops/ + embeddings/*.npy
   ▼
[fit]  (train split only) ─► models/: noise_clf, probes, temperature, prototypes, ssl_head, thresholds(val)
   ▼
[predict] ─► predictions.parquet (calibrated probs, distances, margins)
   ▼
[decide] ─► decisions.parquet (4 categories + gate trace + score breakdown)
   ▼
[fuse]   ─► fused.parquet (linked groups or ecology-context adjustments)
   ▼
[cluster]─► clusters.parquet + cases.json (priority, artefact flag, representatives)
   ▼
[evaluate]─► eval.json  (test split touched only here)
   ▼
[app] Django — reads artifacts only; inference runs only for single-file upload, in the model environments
```

Modules communicate **only through files defined in `CONTRACT.md`**. This is deliberate: four people + four agents work in parallel, environments can differ (TensorFlow vs PyTorch), and any module can be swapped during the Fog.

---

## 6. Models (chosen; fallbacks in brackets)

| Role | Model | Notes |
|---|---|---|
| Audio embeddings + species scores | **Perch 2.0** [BirdNET] | Multi-taxa. Supervised (with self-distillation + source-prediction auxiliary loss) — **do not call it "self-supervised learning"**. Sample rate/window are model-defined; read from model metadata, never hard-code. |
| Animal detection | **MegaDetector V6** via `PytorchWildlife` | Compact variants are CPU-friendly (~2–5 img/s). Detects animal/person/vehicle only, not species. |
| Image species + taxonomy | **BioCLIP 2** [BioCLIP v1, ViT-B — faster on CPU] | Zero-shot over *our* species list via text prompts; also gives genus/family scores for fallback. Supervised-contrastive, not SSL. |
| Image SSL representation | **DINOv2-small** | Genuinely self-supervised. Used for clustering crops and as an SSL comparison. |
| Audio SSL | **Our projection head** on frozen Perch embeddings, trained with InfoNCE on our unlabelled data (positives = same clip mixed with two different real noise recordings) | This is our honest "self-supervised learning on the provided data". [optional comparison: AVES/BirdAVES] |
| Optional | SpeciesNet | Only if BioCLIP underperforms on camera-trap crops. |

---

## 7. Decision engine (per unit)

Gates run in order; each writes `{value, threshold, passed}` into `gate_trace`.

1. **Quality gate** — audio: estimated SNR, RMS, clipping; image: Laplacian blur variance, brightness, contrast, bbox area. `quality < q_min` → **AMBIGUOUS** (reason: degraded evidence).
2. **Biological vs noise** — logistic regression on embeddings, trained on noise vs wildlife labels (train split).
   `noise_prob ≥ n_hi` → **NOISE**. `n_lo < noise_prob < n_hi` → **AMBIGUOUS** (reason: uncertain biological content). Images: MegaDetector empty/no-animal → **NOISE** (false trigger).
3. **Known-species match** — app-level linear probe trained **only on known (non-held-out) species**, temperature-scaled on val; plus cosine kNN distance to train embeddings and distance to class prototypes.
   `p_top ≥ p_min AND margin ≥ m_min AND knn_dist ≤ d_known` → **KNOWN(species)**.
4. Otherwise, if biological evidence is strong and `knn_dist ≥ d_unknown` → **UNFAMILIAR (candidate)**; else → **AMBIGUOUS**.

Rules:
- All thresholds are fitted on **val** (`EVALUATION.md`), stored in `models/thresholds.json`, never typed by hand into code.
- **Perch's / BioCLIP's own label scores are never the open-set decision variable** (pretrained models may already know our held-out species). They appear only as supporting evidence and for taxonomic fallback.
- Multi-label audio: a window may yield multiple KNOWN species (scores above threshold for >1 class) → overlapping calls.
- Multiple animals: each MegaDetector detection is its own unit.

### Cluster-level promotion
UNFAMILIAR units are clustered (HDBSCAN on normalised embeddings, optionally PCA-reduced). A cluster becomes an **Unfamiliar Pattern** case only if: size ≥ `min_cluster_size`, coherence ≥ threshold, and it is not flagged as a likely artefact. Isolated unfamiliar points remain "candidate" and rank low.

### Artefact check
For each cluster compute the distribution of members over `session_id` / `site_id` / device / camera. Low source entropy (members come from one source) **and** middling biological score → `likely_artefact`. Shown with reason.

### Discovery Priority Score (per cluster)
Weighted, config-defined combination (each term in [0,1], decomposition stored):
`bio_reliability`, `dissimilarity_to_known`, `recurrence` (size, log-scaled), `coherence`, `source_diversity` (inverse artefact risk), `mean_quality`, `ecological_unexpectedness` (bounded), minus `noise_likelihood`.
**It is a ranking score, not a probability of a new species.** Must beat a lowest-confidence baseline (`EVALUATION.md`).

---

## 8. Fusion

Decided at the Fog after the linkage check (see `DATA.md`).

- **Linked branch** (shared obs/event IDs, or same site within a time window, verified): log-linear pooling of calibrated per-modality probabilities with weights from quality and val performance. If two modalities are each confident and disagree at species/genus level → do **not** average; output "two different animals likely" with both decisions.
- **Unlinked branch:** fuse each unit with an **ecological context prior** `P(species | habitat, hour, season, elevation…)` estimated from labelled metadata with smoothing. Effect is capped (`eco_lambda`, default ≤ 0.3 in log space). Ecology **flags** contradictions (`eco_flag = unexpected`), it never vetoes. Present this honestly as *ecological evidence correlation*, not same-individual fusion.
- Missing modality = absent evidence, never contradictory evidence.
- Both modalities unreliable → AMBIGUOUS / review.

---

## 9. Explainability (evidence card per decision)

Grounded only in pipeline outputs:
- category, species/fallback, calibrated confidence;
- **waterfall of score contributions** (probe, distance, quality, noise, ecology, other modality);
- gate trace with thresholds;
- 3 nearest labelled reference examples (play audio / show crops);
- spectrogram with the window highlighted / image with bbox;
- ecological consistency and contradictions;
- plain-language reason built from templates (an LLM may rephrase structured fields later; it must not add facts).

---

## 10. Dashboard (Django with HTML, CSS and JS, 4 views)

1. **Overview** — counts per category, species richness (observed), detections over time, habitat correlations, unknown-pattern counts.
2. **Observation Inspector** — audio player + spectrogram / image + boxes, per-unit decisions, evidence card, upload a single file → verdict.
3. **Discovery Map** — UMAP per modality coloured by cluster/category, investigation cases ranked by priority, representatives, artefact warnings, nearest known class, "add as new class" (few-shot).
4. **Evaluation Lab** — every metric from `eval.json` vs baselines, confusion matrices, few-shot curve, noise/degradation curves, runtimes.

Dashboard reads artifacts; it must load in < 5 s on cached data, with the network off (fonts and scripts are served locally). Pipeline results stay in artifact files. SQLite stores only what a person does in the app: confirm, reject, learn, undo, with time and reason.

---

## 11. Claims policy (judges will probe these)

Allowed: "unfamiliar to our reference set", "candidate pattern requiring investigation", "priority score", "detections" (not individuals or population).
Never: "new species discovered", "probability of new species", "self-supervised" for Perch/BioCLIP, "we invented few-shot/active learning", any metric not produced by `evaluate`.
Always disclose: held-out species may exist in the pretrained models' training data; proxy-data numbers vs organiser-data numbers; fusion branch used (linked vs ecological).
Existing tools we build on (credit them): Perch, BirdNET, MegaDetector, SpeciesNet, BioCLIP, DINOv2. Comparable platforms: Wildlife Insights, Arbimon. Other prior art to acknowledge (`REFERENCES.md` §4): Perch agile modeling, BirdNET custom classifiers, UMAP + HDBSCAN clustering. Our contribution is the cluster-level discovery logic, noise-invariant SSL adaptation, artefact check, and the measured end-to-end loop.

---

## 12. Glossary

- **Unit** — the atom of decision: one audio window or one image detection.
- **Observation** — one source file (or table row) identified by `obs_id`.
- **Known species** — species in the app's reference set (train split classes).
- **Held-out species** — labelled species deliberately excluded from training to simulate unfamiliar species.
- **Proxy data** — public datasets used before the Fog.
- **Linkage** — verified relationship between audio, image and metadata records (same event/site/time).
- **Case** — an investigation record built from one cluster.
