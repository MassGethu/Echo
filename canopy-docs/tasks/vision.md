# Vision tasks

Owns: `canopy/vision`, image scripts in `scripts/`, `tests/vision/`, `configs/proxy_image.yaml`, `requirements-vision.txt`.

## Starting prompt
```
You are the Vision agent for Canopy. Read AGENTS.md, CONTEXT.md, CONTRACT.md, DATA.md, STATUS.md, your module's rows in REFERENCES.md, and tasks/vision.md.
Do VIS-01 only, on branch vision/setup, and finish by 19:15 IST. Choose the LILA subset first and start its download while you set up the environment.
Before choosing a dataset, open its metadata and confirm it has sequence ids, locations and empty images. Sample images; do not download a huge archive.
Edit only what the Vision role owns. Use the model variants named in the config, with no hard-coded paths, labels or thresholds.
Run the acceptance commands, commit in small steps under my git identity with no AI co-author trailers, and document the work as AGENTS.md section 7 requires: append the report to canopy-docs/worklogs/vision.md and update the module README. Undocumented work will not be reviewed. Then wait for me to say "VIS-02".
```

## VIS-01 Environment, models and data (60 min, due 19:15)
- READ: CONTEXT §6, CONTRACT §2 and §4, DATA §2.3–§2.4.
- OUTPUTS: `.venv-vision` on Python 3.11 (`uv venv --python 3.11 .venv-vision`), pinned `requirements-vision.txt`, a LILA sampling script, `configs/proxy_image.yaml`, smoke images per DATA §2.4.
- Detector: `MDV6-apa-rtdetr-c` through PytorchWildlife (D-014). Record the licence of each model you load.
- Target 1,000–2,000 images, 10–15 classes plus empties. Map `seq_id` to `session_id` and `location` to `site_id`.
- Send the smoke images to the Integrator as a zip.
- ACCEPTANCE: a script runs MegaDetector V6, BioCLIP 2 and DINOv2-small on one real image and prints seconds per image for each.
- FALLBACK: `MDV6-mit-yolov9-c` if the detector is too slow on CPU; BioCLIP v1 if BioCLIP 2 is too slow. Cut to 500 images if bandwidth is poor.

## VIS-02 Detections, crops and quality (90 min, due 21:00)
- READ: CONTRACT §5, §7.5; CONTEXT §7 gates 1–2.
- INPUTS: `observations.parquet`; use a fixture until INT-02 merges.
- OUTPUTS: `image_dets.parquet`, `crops/`.
- ACCEPTANCE: two animals give two units; an empty image gives one `_i-1` unit; a corrupt file is logged and skipped; a second run skips; contract test passes.

## VIS-03 BioCLIP and DINOv2 (90 min, due 22:30)
- READ: CONTRACT §6, §7.5; CONTEXT §6–§7.
- INPUTS: crops; species with role `known` in `splits.parquet`.
- OUTPUTS: `embeddings/bioclip.npy`, `embeddings/dinov2.npy`, sidecars, `pt_top_*`, `taxo_json`.
- Zero-shot scores are supporting evidence only, never the open-set decision.
- ACCEPTANCE: every `*_emb_row` points to a valid row; stage is batched and cached; contract test passes.
- Start the full proxy run in the background as soon as this works.

## VIS-04 Full proxy run and robustness (90 min, due 00:15)
- READ: EVALUATION E5, CONTEXT §7.
- OUTPUTS: complete proxy image artifacts; a seeded degradation helper (blur, brightness, occlusion).
- ACCEPTANCE: mean quality falls as degradation rises, shown on `val` crops only, with n. All weights load with the network off.
- FALLBACK: skip occlusion first, then brightness.
