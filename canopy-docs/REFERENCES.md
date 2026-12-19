# REFERENCES.md — Repos, Models, Datasets, Papers, Skills

Read the relevant row before building a module. Prefer **reusing a library call** over re-implementing it. When copying a small function from a repo, keep its licence and add a comment: `# adapted from <repo>/<path> (<licence>)`. Never vendor whole repos.

## 1. Build on these (code)

| Repo | Licence | Role / module | Use it for | Don't |
|---|---|---|---|---|
| [kitzeslab/opensoundscape](https://github.com/kitzeslab/opensoundscape) + `bioacoustics-model-zoo` (pip) | MIT | Audio | One interface to load **Perch** and **BirdNET**, get per-window scores **and embeddings**; audio loading/windowing utilities. Swapping Perch ↔ BirdNET becomes a config change. | Use its CNN training — we train only light heads |
| [google-research/perch-hoplite](https://github.com/google-research/perch-hoplite) | Apache-2.0 | Audio, Brain | Read `agile/2_agile_modeling_v2` notebook: linear classifiers over embeddings, vector search, active learning — reference for few-shot class addition and nearest-reference retrieval | Adopt its DB as our storage (our contract is parquet + npy) |
| [google-research/perch](https://github.com/google-research/perch) | Apache-2.0 | Audio | Model background, Perch 2.0 components, taxonomy handling | Train anything from it |
| [birdnet-team/BirdNET-Analyzer](https://github.com/birdnet-team/BirdNET-Analyzer) | see repo | Audio (fallback) | Fallback model if Perch install fails | — |
| [microsoft/Pytorch-Wildlife](https://github.com/microsoft/Pytorch-Wildlife) / [microsoft/MegaDetector](https://github.com/microsoft/MegaDetector) | MIT (framework; weights vary by variant) | Vision | `pip install PytorchWildlife`, MegaDetector V6 detection, batch inference, optional SpeciesNet | Use AGPL variants if licence matters; check the model zoo table |
| [google/cameratrapai](https://github.com/google/cameratrapai) (SpeciesNet) | Apache-2.0 | Vision (optional) | Second opinion on camera-trap species if BioCLIP underperforms | Make it a dependency of the P0 path |
| [Imageomics/bioclip-2](https://github.com/Imageomics/bioclip-2) · HF `imageomics/bioclip-2` | see repo | Vision | open_clip loading, zero-shot over our species list, prompts per taxonomic rank for genus/family fallback | Use ViT-L on CPU for thousands of crops without timing it first (fallback: BioCLIP v1) |
| [facebookresearch/dinov2](https://github.com/facebookresearch/dinov2) | Apache-2.0 | Vision | DINOv2-small embeddings via torch.hub/HF for SSL clustering | — |
| [Jingkang50/OpenOOD](https://github.com/Jingkang50/OpenOOD) | MIT | Brain | Reference implementations of post-hoc OOD scores (MSP, energy, kNN, Mahalanobis) for gates and baselines | Install the framework; copy the few post-processor formulas we need |
| scikit-learn (`HDBSCAN`, `StratifiedGroupKFold`, `LogisticRegression`), `umap-learn` | BSD | Brain | Clustering, grouped splits, probes, calibration | — |

## 2. Datasets

| Dataset | Use | Notes |
|---|---|---|
| [ESC-50](https://github.com/karolpiczak/ESC-50) | Audio proxy: animal vs environmental noise, noise mixing | 2,000 × 5 s clips, 50 classes, 5 folds; group by `src_file` |
| [Xeno-canto](https://xeno-canto.org) | Audio proxy: Western Ghats species, real date/time/location | Check current API terms/key |
| [LILA BC](https://lila.science) (one camera-trap dataset, COCO Camera Traps JSON) | Image proxy: detection, empties, multi-animal, species | Group by `seq_id` / `location` |
| SmartWilds (Imageomics; [arXiv 2509.18894](https://arxiv.org/abs/2509.18894)) | **Optional**: the only public *linked* audio + camera-trap set we found (joined by location/time) — honest test of linked fusion before the Fog | Large; only a small subset, only if venue bandwidth allows |

## 3. Papers to cite / read for design justification

| Paper | Why it matters to us |
|---|---|
| Perch 2.0 — [arXiv 2508.04665](https://arxiv.org/abs/2508.04665) | Model card facts: supervised, multi-taxa, strong embeddings. Basis for "not SSL" wording. |
| The Search for Squawk: Agile Modeling in Bioacoustics — [arXiv 2505.03071](https://arxiv.org/abs/2505.03071) | Prior art for few-shot/active learning over embeddings — we cite, not claim. |
| BioCLIP 2 — [arXiv 2505.23883](https://arxiv.org/abs/2505.23883) | Zero-shot by species names, hierarchical taxonomy, embedding properties. |
| Open-Insect: Open-Set Recognition of Novel Species — [arXiv 2503.01691](https://arxiv.org/abs/2503.01691) | Biodiversity open-set benchmark; finds simple softmax post-hoc scoring is a strong baseline → justifies our MSP baseline. |
| OpenOOD v1.5 — [arXiv 2306.09301](https://arxiv.org/abs/2306.09301) | Taxonomy of OOD methods; source for formulas. |
| AVES — [arXiv 2210.14493](https://arxiv.org/abs/2210.14493) | Self-supervised animal-sound encoder (optional SSL comparison). |
| Deep audio embeddings for vocalisation clustering — PLoS ONE 2023, doi:10.1371/journal.pone.0283396 | Prior art: embeddings + dimensionality reduction + clustering for repertoires. |
| Sainburg et al. 2020, PLoS Comp Bio — latent spaces of animal vocalisations (UMAP + HDBSCAN) | Prior art for our clustering choice; confirms UMAP/HDBSCAN are standard, not our novelty. |

## 4. Prior art the pitch must acknowledge

Wildlife Insights (camera-trap platform), Arbimon (ecoacoustic clustering and pattern matching), Perch agile modeling, BirdNET custom classifiers, MegaDetector + SpeciesNet pipelines, UMAP + HDBSCAN repertoire clustering. **Our contribution:** cluster-level novelty promotion with artefact checks, noise-invariant SSL adaptation on the provided data, the Discovery Priority Score vs baselines, and the measured end-to-end discovery loop.

## 5. Agent skills (open Agent Skills standard; work in Claude Code and Codex)

Install into the repo so everyone gets them on `git pull`: `.agents/skills/<name>/` (Codex) with `.claude/skills` → symlink to `.agents/skills`.

| Source | Install only | For |
|---|---|---|
| [K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills) | `scikit-learn`, `exploratory-data-analysis`, `statistical-analysis`, `scientific-critical-thinking`, one plotting skill | Brain + manager review |
| [anthropics/skills](https://github.com/anthropics/skills) | `webapp-testing`, `pptx`, `skill-creator` | App testing, final slides, writing our own skills |
| Our own (to write) | `perch-embed`, `megadetector-bioclip`, `canopy-eval` | Exact load/run code and gotchas per model, so four agents don't each rediscover them |

Rules: skim every third-party `SKILL.md` and its scripts before committing. Do not install whole bundles — too many skills degrades agent selection.
