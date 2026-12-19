# Vision tasks (Prachi)

Owns: `canopy/vision`, image scripts in `scripts/`, `tests/vision/`, `configs/proxy_image.yaml`, `requirements-vision.txt`.

Review of VIS-01: **merged as partial.** The sampler, dataset choice and honest reporting are good. No model has run yet, and only 245 of 500 images and 2 empty frames arrived, so that comes first.

## VIS-01b Get the models running (Phase A, urgent)
- Finish `.venv-vision` and the three weights. Set `UV_HTTP_TIMEOUT=900` and `UV_CONCURRENT_DOWNLOADS=2`, and resume partial downloads. After 45 minutes of failures, tell Aadarsh: someone on a better connection downloads once and shares by AirDrop or USB.
- Add pandas and pyarrow to `requirements-vision.txt`; `canopy.common` needs them.
- Run the benchmark and record seconds per image for each model, on CPU and on `mps` if you have an Apple laptop.
- Then grow the Caltech sample to 1,200 images with 240 empties, in the background.
- ACCEPTANCE: the benchmark prints three timings; models load with the network off; `load_config` works inside `.venv-vision`.
- FALLBACK: `MDV6-mit-yolov9-c` for the detector, BioCLIP v1 for BioCLIP 2. Decide from your measured timings.

## VIS-02 Detections, crops and quality (Phase A)
- READ: CONTRACT §3, §5, §7.5; CONTEXT §7 gates 1–2.
- OUTPUTS: `canopy/vision/stage.py`, `image_dets.parquet`, `crops/`.
- Apply EXIF rotation before detecting and cropping. Process all splits, including test.
- ACCEPTANCE: two animals give two units; an empty image gives one `_i-1` unit; a corrupt file is logged and skipped; a second run skips; on 20 images you look at yourself, boxes match the animals. On `val`, report how many empties get a detection and how many animal images get none.

## VIS-03 BioCLIP 2 and DINOv2 (Phase B)
- READ: CONTRACT §6, §7.5; CONTEXT §6–§7.
- OUTPUTS: `embeddings/bioclip.npy`, `embeddings/dinov2.npy`, sidecars, `pt_top_*`, `taxo_json`.
- Pad crops to a square so long animals are not cut off. Zero-shot text uses the species with role `known` only.
- Caltech labels are common names. Map them through a taxonomy table so genus and family scores work; leave unmapped labels null.
- ACCEPTANCE: every `*_emb_row` is valid; batched and cached; contract check passes.

## VIS-04 Full runs (Phase B)
- Run the complete stage on `proxy_image_v1`, then `nilgiris_v1` (DAT-02) and the SmartWilds sample (DAT-03). Overnight is fine.
- ACCEPTANCE: counts per dataset, split and category; failures listed; artifacts shared with Brain and the manager as a zip.

## VIS-05 Robustness and SSL comparison (Phase C)
- READ: EVALUATION E5, E7.
- OUTPUTS: seeded blur, brightness and occlusion helpers that Brain calls from `evaluate`; DINOv2 vs BioCLIP clustering on `holdout_val`.
- Check that clusters follow species, not camera location: report how well clusters match `site_id` beside how well they match species. If location wins, try masking the background or location-aware artefact checks, and report it.
- ACCEPTANCE: mean quality falls as degradation rises, with n.
