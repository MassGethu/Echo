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

Manager's run on `nilgiris_v1` (20 Dec 04:05, 3,228 photos, 595 s, no failures). The duplicate removal is done (PR 17); the threshold is still open:
- 21,781 boxes at `det_threshold` 0.2, 15,832 of them `animal`; one photo has 211. 4,466 animal boxes overlap a stronger one by more than 0.7 IoU. Remove such duplicates within a photo, across categories, keeping the strongest.
- No photo came out `empty`, not even those of bare ground. Animal boxes by threshold: 7,059 at 0.3, 4,586 at 0.4, 3,545 at 0.5. Photos that keep an animal box: 3,103 / 2,947 / 2,712 / 2,476. Choose the threshold on `val` by looking at the boxes, and report both missed animals and false boxes. The manager then sets it.
- 125 photos have only `person` or `vehicle` boxes, yet many clearly show a frog or bird. Gate 2 would call these NOISE. Report how many of the `val` ones really contain an animal.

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
