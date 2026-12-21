# Vision worklog

Append one entry per task, newest last, in the `AGENTS.md` §7 format. Start each with `## <TASK ID>, <date and time IST>`.

## VIS-01, 19 Dec 2026 22:54 IST

**TASK** VIS-01 / Environment, models and data

**BRANCH** `vision/setup`

**STATUS** partial

**WHAT CHANGED**

- `requirements-vision.txt` pins the direct Python 3.11 requirements.
- `scripts/sample_lila.py` selects a seeded subset by sequence and downloads individual JPEGs. It validates each image, writes the ingest CSV and packages the smoke fixtures first.
- `configs/proxy_image.yaml` declares table mappings, the empty label and the requested vision models.
- `canopy/vision/benchmark.py` times the configured CPU models after a warm-up, using the same supplied image.
- `tests/vision/test_sample_lila.py` covers the metadata mapping, smoke fixtures and cached rerun.

**HOW TO RUN**

```sh
uv venv --python 3.11 .venv-vision
uv pip install --python .venv-vision/bin/python -r requirements-vision.txt
curl -fLsS --max-time 300 -C - https://storage.googleapis.com/public-datasets-lila/caltechcameratraps/labels/caltech_camera_traps.json.zip -o /private/tmp/canopy-caltech.zip
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-vision/bin/python scripts/sample_lila.py --config configs/proxy_image.yaml --metadata /private/tmp/canopy-caltech.zip --image-url https://lilawildlife.blob.core.windows.net/lila-wildlife/caltech-unzipped/cct_images --image-dir images --count 500 --classes 12 --empty-count 104 --workers 12 --smoke-zip data/raw/proxy_image-smoke.zip
TORCH_HOME="$PWD/models_cache/torch" HF_HOME="$PWD/models_cache/huggingface" .venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image data/raw/proxy_image/benchmark.jpg --threads 4
```

The benchmark path in this run is the separate Caltech pilot JPEG for COCO image `59673655-23d2-11e8-a6a3-ec086b02610b`. On another checkout use any decoded proxy JPEG as `--image`.

**OUTPUTS**

- `.venv-vision` created with Python 3.11.7. Pillow, PyYAML and tqdm were installed for sampling. Full model and pytest installation was interrupted by package downloads.
- `data/raw/proxy_image/metadata.csv` and matching JPEGs contain 245 of 500 requested rows. The verification decoded every image and matched the files to the manifest.
- `data/raw/proxy_image-smoke.zip` contains 13 image entries and a 13-row CSV. It has 3 wildlife classes with 3 distinct sequences each, 2 labeled empty frames, 1 extra copy of an identical image, 1 unreadable file and 1 labeled frame with a missing timestamp. Verified ZIP CRC and coverage. The Integrator can use the local ZIP from the handoff or reproduce it with the command above.
- The ignored MegaDetector cache contains 78,409,080 bytes of an incomplete official checkpoint transfer. Model timing output is pending.

**CHOICES**

- Opened the Caltech Camera Traps COCO metadata before selecting it. The ENA24 public metadata preview lacked the required grouping fields and an empty category. Caltech supplies `seq_id`, `location`, `date_captured` and an explicit `empty` category. [LILA dataset, license and citation](https://lila.science/datasets/caltech-camera-traps)
- Chose the documented 500-file bandwidth fallback after slow metadata and image transfers. Each selected class uses distinct source sequences. Frames with multiple distinct category labels are excluded because ingest accepts a single label. Capture times are offset-free in the source. The config uses Pacific time and keeps the original date string.
- Pillow 10.4.0 satisfies the upstream Gradio requirement. The original Pillow 11.3.0 pin failed dependency resolution. The revised set resolved 146 packages on Python 3.11.
- Configured MDV6-apa-rtdetr-c (Apache-2.0), BioCLIP 2 (MIT) and DINOv2-small (Apache-2.0). If measured RT-DETR throughput is too low, the proposed fallback is MDV6-mit-yolov9-c (MIT). No model completed loading, so a speed-based switch has no supporting measurement. [MegaDetector model zoo](https://microsoft.github.io/MegaDetector/model_zoo/) · [BioCLIP 2 model card](https://huggingface.co/imageomics/bioclip-2) · [DINOv2-small model card](https://huggingface.co/facebook/dinov2-small)

**RESULTS**

- Caltech source metadata, before any Canopy split, has 243,100 image records. All have a sequence ID, location and capture timestamp. The metadata inspection counted 181,008 sequences, 140 locations and 125,745 frames with only the explicit empty label.
- The final individual-image download reported `245/500 rows` before split, with 245 sequences and 62 locations. Counts were coyote 33, deer 33, rabbit 33, opossum 31, raccoon 31, cow 27, bobcat 22, dog 21, squirrel 12 and empty 2.
- The CPU acceptance command on one decoded pilot image stopped with `ModuleNotFoundError: No module named 'torch'` before inference. The Zenodo checkpoint transfer timed out twice. Requests for the DINOv2 and BioCLIP weight endpoints failed after redirects with a timeout and a connection reset, respectively.

**TESTS**

- `.venv-vision/bin/python -m unittest discover -s tests/vision -v` ran 1 test and returned `OK`.
- `.venv-vision/bin/python -m pytest tests/vision` and `.venv-vision/bin/python -m pytest tests/test_contract.py` both returned `No module named pytest`. The separate pytest wheel download also failed DNS resolution. The Integrator-owned `tests/test_contract.py` is absent from this checkout.
- `.venv-vision/bin/python -m compileall -q canopy/vision scripts tests/vision` and `git diff --check` passed.

**NOT TESTED** Pretrained model inference, CPU seconds per image, the full proxy sample and end-to-end smoke ingest/split.

**REVIEW FIRST** `scripts/sample_lila.py`, especially class selection and grouping, and `configs/proxy_image.yaml`.

**DOCS UPDATED** `canopy/vision/README.md`, sampler and benchmark entry-point docstrings, and this worklog.

**CONTRACT** Config and CSV mapping follow §4. No artifact schema changes. Formal contract tests remain pending.

**DEPENDENCIES ADDED** torch==2.7.1, torchvision==0.22.1, torchaudio==2.7.1, PytorchWildlife==1.3.1, open_clip_torch==3.2.0, transformers==4.53.3, opencv-python==4.11.0.86, Pillow==10.4.0, PyYAML==6.0.2, tqdm==4.67.1 and pytest==8.4.1.

**KNOWN ISSUES / RISKS** Initial Python image requests failed certificate validation. Using the system CA bundle restored verified HTTPS. GCS and Azure downloads still encountered read or DNS errors. The PyPI retry resolved dependencies and then failed fetching a matplotlib wheel. Re-running the same image selection can reuse verified JPEGs after connectivity recovers.

**TIME SPENT** Approximately 94 minutes elapsed from the first workspace check, including transfer waits. The 19:15 IST deadline had passed before that check.

## VIS-01b, 20 Dec 2026 00:42 IST

**TASK** VIS-01b / Get the models running

**BRANCH** `vision/models-running`

**STATUS** blocked by incomplete weights. The Vision environment, shared config check, and test suites are available.

**WHAT CHANGED**

- `requirements-vision.txt` pins the shared config dependencies and the packages required by the installed Vision model libraries.
- `canopy/vision/benchmark.py` uses the shared config, supports CPU and synchronized Apple MPS timing, and identifies missing files in cache-only mode.
- `scripts/sample_lila.py` and its test use the shared config loader. The sampler's selection and existing-file checks were sufficient to reuse all 245 JPEGs from VIS-01.
- `canopy/vision/README.md` documents installs, weight cache handoff, benchmark invocations and the expanded Caltech sample.

**HOW TO RUN AND ACCEPTANCE OUTPUT**

```sh
export UV_HTTP_TIMEOUT=900 UV_CONCURRENT_DOWNLOADS=2
uv pip install --python .venv-vision/bin/python -r requirements-vision.txt
export TORCH_HOME="$PWD/models_cache/torch" HF_HOME="$PWD/models_cache/huggingface"
.venv-vision/bin/python -c 'from canopy.common import load_config; c=load_config("configs/proxy_image.yaml"); print(c.dataset_id, c.root, c["vision"])'
.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image data/raw/proxy_image/benchmark.jpg --threads 4 --device cpu
.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image data/raw/proxy_image/benchmark.jpg --threads 4 --device mps
.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image data/raw/proxy_image/benchmark.jpg --threads 4 --device cpu --offline
.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image data/raw/proxy_image/benchmark.jpg --threads 4 --device mps --offline
SSL_CERT_FILE=/etc/ssl/cert.pem .venv-vision/bin/python -m scripts.sample_lila --config configs/proxy_image.yaml --metadata /private/tmp/canopy-caltech.zip --image-url https://lilawildlife.blob.core.windows.net/lila-wildlife/caltech-unzipped/cct_images --image-dir images --count 1200 --classes 12 --empty-count 240 --workers 8 --smoke-zip data/raw/proxy_image-smoke.zip
```

The config and test commands printed:

```text
proxy_image_v1 data/raw/proxy_image {'detector': 'MDV6-apa-rtdetr-c', 'det_threshold': 0.2, 'classifier': 'bioclip2', 'ssl_model': 'dinov2_small', 'crop_padding': 0.1, 'top_k': 5}
```

The first CPU and MPS invocations preceded completion of the model dependency installs and printed `ModuleNotFoundError: No module named 'torch'`. With PyTorch installed, the CPU run hit `MDV6-apa-rtdetr-c FAILED: ModuleNotFoundError: No module named 'soundfile'` and Hugging Face DNS failures. The sandboxed MPS command printed `benchmark.py: error: MPS is unavailable in this PyTorch environment`. Outside the sandbox MPS was available and reached all three offline cache checks. These were the final checks on one real Caltech image before any split:

```text
dataset=proxy_image_v1 device=cpu offline=True n_images=1 threads=4 repeats=3 image=data/raw/proxy_image/benchmark.jpg
Loading MDV6-apa-rtdetr-c (license=Apache-2.0)
MDV6-apa-rtdetr-c FAILED: FileNotFoundError: Missing detector files: /Users/prachi2k/Echo/models_cache/torch/hub/checkpoints/MDV6-apa-rtdetr-c.pth, /Users/prachi2k/Echo/models_cache/torch/hub/checkpoints/ResNet18_vd_pretrained_from_paddle.pth
Loading bioclip2 (license=MIT)
bioclip2 FAILED: FileNotFoundError: Missing cached files for imageomics/bioclip-2: open_clip_model.safetensors
Loading dinov2_small (license=Apache-2.0)
dinov2_small FAILED: FileNotFoundError: Missing cached files for facebook/dinov2-small: model.safetensors
```

The MPS offline command printed the same three errors with `device=mps`. Both commands exited 1. No CPU or MPS timings were produced.

**OUTPUTS AND RESULTS**

- `data/raw/proxy_image/metadata.csv` and the JPEG directory contain 705 verified images from 705 sequences and 87 camera locations, before splits. All 240 requested labeled empty frames arrived. The sampler exited 1 because 495 requested files did not download. Its final line was:

  ```text
  data/raw/proxy_image/metadata.csv: 705/1200 rows; {'coyote': 80, 'deer': 80, 'rabbit': 80, 'empty': 240, 'opossum': 80, 'raccoon': 49, 'bobcat': 22, 'cow': 27, 'dog': 21, 'squirrel': 12, 'fox': 14}
  ```

- The smoke ZIP was regenerated for the selected prefix. No stage artifacts were produced.
- For Aadarsh's AirDrop or USB handoff, the four missing weight files are `MDV6-apa-rtdetr-c.pth`, `ResNet18_vd_pretrained_from_paddle.pth`, `imageomics/bioclip-2/open_clip_model.safetensors` and `facebook/dinov2-small/model.safetensors`. The two model configs and DINOv2 preprocessor config are already cached. See the README for cache layout.
- The official Zenodo resume preserved 98,522,432 of 322,443,686 detector bytes. The alternate Zenodo API range failed to connect, and the resumed file transfer then timed out. The direct Hugging Face DINOv2 transfer preserved 9,738,059 of 88,249,960 bytes in `/private/tmp/canopy-vis01b-dinov2.safetensors.partial`. Its first Xet transfer had no completed blob. BioCLIP 2's alternate HTTP transfer reached 20 MiB in a partial blob before retries left the cache without a usable checkpoint. One tool approval review for the alternate BioCLIP request timed out and the authorized retry started. The remaining BioCLIP process was terminated when control returned after the cutoff.

**CHOICES**

- Kept the configured Apache-2.0 MegaDetector and BioCLIP 2 because the missing weights prevented a measured fallback comparison.
- Matched the shared environment pins except pandas. PyTorch-Wildlife requires Gradio 4, whose package metadata requires pandas below 3. PyTorch-Wildlife eagerly imports its bioacoustics and YOLOv5 modules through the detection entry point. Added librosa and soundfile for the former. A subsequent import failed with `ModuleNotFoundError: No module named 'pkg_resources'`. Pinning setuptools to 80.9.0 restored that YOLOv5 import.

**TESTS**

```text
$ .venv-vision/bin/python -m pytest -q -rs tests/test_contract.py tests/vision
s.............................                                           [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/test_contract.py:20: got empty parameter set for (folder)
29 passed, 1 skipped in 1.75s

$ .venv-vision/bin/python -m canopy.common proxy_image_v1
no artifacts at artifacts/proxy_image_v1

$ .venv-vision/bin/python -c 'from PytorchWildlife.models.detection import MegaDetectorV6Apache; print(MegaDetectorV6Apache.__name__)'
MegaDetectorV6Apache

$ uv pip check --python .venv-vision/bin/python
Checked 160 packages in 6ms
All installed packages are compatible
```

**NOT TESTED** Successful model loading or inference, actual CPU/MPS speed, and a real artifact directory check. The 705-image manifest is a download inventory, before any split.

**REVIEW FIRST** `canopy/vision/benchmark.py` device and cache checks, and the PyTorch-Wildlife import pins.

**DOCS UPDATED** Vision README and this worklog.

**CONTRACT** Shared config loaded in `.venv-vision`. No changes to artifact schemas.

**DEPENDENCIES ADDED OR CHANGED** huggingface_hub==0.36.0, librosa==0.11.0, soundfile==0.14.0, setuptools==80.9.0, numpy==2.4.6, pandas==2.3.3, pyarrow==26.0.1, PyYAML==6.0.5 and pytest==9.2.0.

**KNOWN ISSUES / RISKS** The download window elapsed without complete weights. PyTorch-Wildlife's RT-DETR constructor also fetches its pretrained backbone when it is absent from the Torch cache. The real artifact validator has no inputs until ingest and stage outputs exist.

**TIME SPENT** Approximately 72 minutes elapsed through the worklog snapshot, including transfers and network waits. The model downloads remained incomplete at the 45-minute cutoff.

## VIS-02, 20 Dec 2026 01:07 IST

**TASK** VIS-02 / Detections, crops and quality

**BRANCH** `vision/detections` from `origin/main` at `c399483`

**STATUS** partial. Stage and fixture checks pass. The model handoff is pending.

**WHAT CHANGED**

- `canopy/vision/stage.py` reads image observations, corrects EXIF orientation, batches RT-DETR inference and writes detection rows, JPEG crops and quality measures.
- `canopy/vision/detector.py` shares checkpoint handling with `benchmark.py`.
- `tests/vision/test_stage.py` checks the batch adapter, rotated images, two-animal and empty rows, failure handling, caching and the contract.

**HOW TO RUN**

```sh
export TORCH_HOME="$PWD/models_cache/torch" HF_HOME="$PWD/models_cache/huggingface"
.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image data/raw/proxy_image/benchmark.jpg --threads 4 --device cpu --offline
.venv-vision/bin/python -m canopy.ingest.stage --config configs/proxy_image.yaml
.venv-vision/bin/python -m canopy.vision.stage --config configs/proxy_image.yaml --offline
.venv-vision/bin/python -m canopy.common proxy_image_v1
```

**OUTPUTS AND RESULTS**

- The fixture run wrote `image_dets.parquet` with two animal rows for a test-split image and one all-null detection row ending in `_i-1` for a validation empty. It wrote two crops, logged the corrupt file, and reused the output on the second run. It rebuilt after removing a crop.
- The existing 705 labeled Caltech images were snapshotted in `/private/tmp/canopy-vis02-review-lw0i2bx3`. The existing ingest and split CLIs produced real observations and split artifacts there, outside the checkout. No real inference ran.
- Restarted the official Caltech download at the 1,200-image target, with all 240 requested empties already in the prior manifest. The background process was still running at the time of this entry.

```text
[ingest] proxy_image_vis02_review
  metadata.csv: 705 of 705 rows matched 705 files
[ingest] in=705 out=705 warnings=0 1.615s
[split] proxy_image_vis02_review
[split] in=705 out=705 warnings=0 0.062s
artifacts/proxy_image_vis02_review/splits.parquet
artifacts/proxy_image_vis02_review: contract OK
```

**CHOICES** Used the configured Apache RT-DETR wrapper's transform and model to batch decoded, oriented RGB frames. The upstream folder method runs a per-image loop. Coordinates refer to the oriented image and clipping precedes padded cropping. A decode or inference failure receives a warning and no row. Quality combines bounded image measurements and is not calibrated at this stage.

**TESTS**

```text
$ .venv-vision/bin/python -m pytest -q -rs tests/test_contract.py tests/vision
s.................................                                       [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/test_contract.py:20: got empty parameter set for (folder)
33 passed, 1 skipped in 3.00s
```

The first combined run failed because the validator treated the freshness metadata under `logs/` as a stage log. Moving it out of that folder resolved the failure. `git diff --check` passed.

**NOT TESTED** Offline benchmark with the handed-off weights, real VIS-02 inference, inspection of 20 real images, and validation false detections/missed animal totals.

**REVIEW FIRST** `canopy/vision/stage.py` batch adapter, normalized boxes and cache behavior.

**DOCS UPDATED** Vision README and this worklog.

**CONTRACT** The fixture outputs pass the contract validator. A real detection output remains pending.

**DEPENDENCIES ADDED** None.

**KNOWN ISSUES / RISKS** The Apache detector checkpoint and its ResNet backbone, BioCLIP 2 and DINOv2-small weights were not present locally. The real review is gated on Aadarsh's handoff and the offline benchmark, in that order.

**TIME SPENT** Approximately 8 elapsed minutes through the first worklog snapshot.

### VIS-02 data update, 20 Dec 2026 01:23 IST

The Google mirror finished at 1,193 JPEGs. Seven squirrel JPEGs failed transport or decode checks. The Azure retry reused verified files and completed the proxy target:

```text
data/raw/proxy_image/metadata.csv: 1200/1200 rows; {'coyote': 80, 'deer': 80, 'rabbit': 80, 'empty': 240, 'opossum': 80, 'raccoon': 80, 'bobcat': 80, 'cow': 80, 'dog': 80, 'squirrel': 80, 'cat': 80, 'skunk': 80, 'fox': 80}
```

All 1,200 manifest files decoded. Refreshed the same scratch snapshot and reran `canopy.ingest.stage --config config.yaml --force`, `canopy.split.stage --config config.yaml --force` and `canopy.common proxy_image_vis02_review` inside it. The commands reported:

```text
[ingest] proxy_image_vis02_review
  metadata.csv: 1200 of 1200 rows matched 1200 files
  decoded 1000/1200
[ingest] in=1200 out=1200 warnings=0 2.671s
[split] proxy_image_vis02_review
[split] in=1200 out=1200 warnings=0 0.072s
artifacts/proxy_image_vis02_review/splits.parquet
artifacts/proxy_image_vis02_review: contract OK
```

The model handoff, offline benchmark, VIS-02 real-image inference, 20-image visual review, and validation detection counts are pending.

## VIS-03 Part A, 20 Dec 2026 04:10 IST

**TASK** VIS-03 / BioCLIP 2 and DINOv2

**BRANCH** `vision/embeddings` from `origin/main` at `ba8ad04`

**STATUS** Part A verified with fixtures. Part B awaits explicit Release confirmation.

**WHAT CHANGED**

- `canopy/vision/embeddings.py` square-pads full crops, batches local image and text inference, and writes raw BioCLIP and DINOv2 embeddings, sidecars and score fields.
- `canopy/vision/stage.py` invokes embeddings after detection when splits exist and supports `--detections-only` for the handoff's separate detector check.
- `configs/proxy_image.yaml` and `scripts/caltech_taxonomy.py` configure and generate Caltech's local species-level mapping.
- `tests/vision/test_embeddings.py` checks the contract, raw vectors and sidecars, crop padding, score isolation, corrupt crops, and cache reuse and refresh.

**HOW TO RUN**

```sh
curl -fL https://lila.science/public/lila-taxonomy-mapping_release.csv -o /private/tmp/canopy-lila-taxonomy.csv
.venv-vision/bin/python -m scripts.caltech_taxonomy --source /private/tmp/canopy-lila-taxonomy.csv --output data/raw/proxy_image/taxonomy.csv
.venv-vision/bin/python -m canopy.vision.embeddings --config configs/proxy_image.yaml
.venv-vision/bin/python -m canopy.common proxy_image_v1
```

Run ingest and split against the prepared taxonomy before the real stage.

**OUTPUTS AND RESULTS** The fixtures produced two raw float32 matrices with 5 referenced rows each. Recovering one corrupt fixture crop added a sixth row while reusing the five prior vectors. No real-image embeddings were produced. The local Caltech mapping has 11 source species entries. Of the 12 nonempty labels in the local Caltech manifest, eight mapped at species level, covering 640 images before split. Deer, rabbit, skunk and squirrel had broader mappings and did not become species prompts.

**CHOICES** Text is restricted to explicitly mapped image species from the known training roster. Genus, family and order candidates come from those same species. Unmapped observations remain unmapped. Non-animal crops can have embeddings and carry no species scores. Stored vectors are raw. Cosine normalization is applied in memory for zero-shot scoring. Cache-only loading uses the local snapshot revisions for model provenance. [LILA taxonomy mapping](https://lila.science/taxonomy-mapping-for-camera-trap-data-sets/)

**TESTS**

```text
$ .venv-vision/bin/python -m pytest -q -rs --basetemp /private/tmp/canopy-vis03-tests.RlnP5b tests/test_contract.py tests/vision
s..................................                                      [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/test_contract.py:20: got empty parameter set for (folder)
34 passed, 1 skipped in 2.31s

$ .venv-vision/bin/python -m canopy.common vis03_fixture --artifacts-root /private/tmp/canopy-vis03-tests.RlnP5b/test_embeddings_and_known_taxo0/artifacts
/private/tmp/canopy-vis03-tests.RlnP5b/test_embeddings_and_known_taxo0/artifacts/vis03_fixture: contract OK
```

The first validator invocation used a misspelled temporary directory and reported no artifacts. The corrected command above validated the fixture. `git diff --check` passed.

**NOT TESTED** Release download and checksum, real CPU/MPS benchmark, real-image detection and review, and real embeddings and scores.

**REVIEW FIRST** `canopy/vision/embeddings.py`, especially reference construction, batch row alignment and cache reuse.

**DOCS UPDATED** Vision README and this worklog.

**CONTRACT** Fixture artifacts pass the shared validator. No schema changes.

**DEPENDENCIES ADDED** None.

**KNOWN ISSUES / RISKS** Real model availability and timing are pending. Caltech's ambiguous labels lack species-level mappings.

**TIME SPENT** Approximately 6 minutes through fixture verification.

### Part B release handoff, 20 Dec 2026 04:16 IST

**STATUS** blocked at the GitHub Release download. This Mac had 278 GiB available.

```text
$ gh release download vision-weights-v1 --repo MassGethu/Echo --dir models_cache/handoff
To get started with GitHub CLI, please run:  gh auth login
Alternatively, populate the GH_TOKEN environment variable with a GitHub API authentication token.
```

The command exited 4. Stopped at the download failure as requested. Neither checksum ran, and no weights were unpacked. The CPU and MPS benchmark, real detections, 20-image visual review, validation counts, and real embeddings remain pending. The requested PR also requires an authenticated GitHub session.

### VIS-03 upload and crop review fixes, 20 Dec 2026 17:59 IST

Merged `origin/main` at `148990a`. The optional reference supplies known training species to uploads, while a config with no split artifact or reference still produces embeddings and empty scores. The persistent Vision worker warms and reuses the encoders. Added class-independent suppression above 0.7 IoU and resized the whole padded square for DINOv2. These changes invalidate the previous detection and embedding cache revisions. Updated the module README. No dependencies were added.

```text
$ .venv-vision/bin/python -m pytest -q -rs tests/test_contract.py tests/vision
s.....................................                                   [100%]
=========================== short test summary info ============================
SKIPPED [1] tests/test_contract.py:20: got empty parameter set for (folder)
37 passed, 1 skipped in 5.33s
```

The public Release transfer was running while these code fixes were verified. Real Caltech benchmarks and validation measurements follow separately.

## VIS-03b, 20 Dec 2026

**TASK** Preserve animal boxes and review detection thresholds.

**BRANCH** `vision/animal-boxes`, based on `origin/main` at `cd9dea9`. [PR #22](https://github.com/MassGethu/Echo/pull/22)

**WHAT CHANGED** `canopy/vision/stage.py` gives animals priority at IoU greater than 0.7 and retains stronger boxes within a category. It raises the detection revision to 3. `tests/vision/test_stage.py` covers both input orders for person and vehicle conflicts, same-category strength, a separate person, and the exact IoU boundary.

**CHOICES** The manager's Nilgiris review showed that ordering by confidence alone could suppress the only animal prediction. Process animal boxes first, then restore descending confidence order for output rows. Person and vehicle overlaps keep the prior confidence priority.

**VALIDATION METHOD** Nilgiris images were unavailable locally. Used all 176 readable Caltech validation photos, including 128 wildlife-labeled and 48 empty-labeled frames. Ran the CPU detector once at 0.2 with the cached Apache weights. For each threshold, filtered that same set of raw detections and then applied each suppression policy independently. A sweep of already suppressed results would miss cases where removing a weak animal box lets a stronger non-animal box survive. Validation script and raw log are `/private/tmp/canopy-vis03b/review.py` and `/private/tmp/canopy-vis03b/review.log`. This comparison did not use test or holdout_test.

| Threshold | Photos with animal boxes, prior → new / 176 | Wildlife photos with animal boxes, prior → new / 128 | Empty photos with animal boxes, prior → new / 48 | New boxes | New boxes/photo | New max boxes/photo |
|---:|---:|---:|---:|---:|---:|---:|
| 0.2 | 174 → 175 | 128 → 128 | 46 → 47 | 605 | 3.438 | 25 |
| 0.3 | 172 → 172 | 127 → 127 | 45 → 45 | 290 | 1.648 | 14 |
| 0.4 | 162 → 162 | 124 → 124 | 38 → 38 | 199 | 1.131 | 12 |
| 0.5 | 147 → 147 | 120 → 120 | 27 → 27 | 160 | 0.909 | 7 |

Total box counts were identical for the two suppression policies at each threshold. The one additional Caltech animal-box photo at 0.2 was labeled empty, so this comparison does not reproduce the manager's Nilgiris wildlife recovery case. The manager's 200-of-3,153 result is not a local measurement.

**VISUAL REVIEW** I inspected the seeded random sample of 40 boxes at each level, including all detector categories in the sampling pool. A box was supported when the predicted object type and its location were visually clear. Partial or ambiguous targets were marked uncertain, and obvious background or wrong locations were marked unsupported. The audit measured box quality. Contact sheets, sample IDs, and judgments are in `artifacts/proxy_image_v1/vision_review_vis03b/`.

| Threshold | Reviewed | Supported | Uncertain | Unsupported |
|---:|---:|---:|---:|---:|
| 0.2 | 40 | 7 | 9 | 24 |
| 0.3 | 40 | 11 | 8 | 21 |
| 0.4 | 40 | 21 | 9 | 10 |
| 0.5 | 40 | 23 | 6 | 11 |

**RECOMMENDATION** Try 0.4 and a cap of five boxes per photo after suppression, with animals first and confidence descending within the two priority groups. Relative to 0.3, 0.4 removed 91 of 290 boxes and 7 of 45 empty-frame animal triggers, while losing animal-box coverage on three additional wildlife-labeled frames. On this validation set, the cap removed 7 of 199 remaining boxes and preserved all 124 wildlife frames that already had an animal box. Impact on individual animals in crowded photos is untested. The configuration threshold remains unchanged.

**TESTS** `.venv-vision/bin/python -m pytest -q tests/vision tests/test_contract.py` returned `42 passed in 4.51s` before the real rerun. `git diff --check` passed.

**SINGLE-IMAGE OFFLINE BENCHMARK** Apple M4, one local Caltech pilot image, four CPU threads, a warm-up and three timed repetitions per device. Commands were `.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image data/raw/proxy_image/benchmark.jpg --threads 4 --device cpu --offline` and the same command with `--device mps`.

| Model | CPU median s/image | MPS median s/image |
|---|---:|---:|
| MDV6-apa-rtdetr-c | 0.1618 | 0.0635 |
| BioCLIP 2 | 0.2088 | 0.0998 |
| DINOv2-small | 0.0574 | 0.0429 |

```text
MDV6-apa-rtdetr-c median=0.1618 s/image samples=[0.1618, 0.1627, 0.1608] load=14.81s license=Apache-2.0 detections=1
bioclip2 median=0.2088 s/image samples=[0.2217, 0.207, 0.2088] load=3.71s license=MIT embedding_shape=(1, 768)
dinov2_small median=0.0574 s/image samples=[0.0556, 0.0574, 0.0584] load=0.07s license=Apache-2.0 embedding_shape=(1, 384)
MDV6-apa-rtdetr-c median=0.0635 s/image samples=[0.0738, 0.0594, 0.0635] load=3.30s license=Apache-2.0 detections=1
bioclip2 median=0.0998 s/image samples=[0.1013, 0.0992, 0.0998] load=2.56s license=MIT embedding_shape=(1, 768)
dinov2_small median=0.0429 s/image samples=[0.0438, 0.0424, 0.0429] load=0.13s license=Apache-2.0 embedding_shape=(1, 384)
```

**HOW TO RUN** From the repository root, use the offline Release caches. `/private/tmp/canopy-vis03b/proxy-mps.yaml` copies `configs/proxy_image.yaml` with only `device` set to `mps`.

```sh
export TORCH_HOME="$PWD/models_cache/torch" HF_HOME="$PWD/models_cache/huggingface" HF_HUB_OFFLINE=1
.venv-vision/bin/python -m canopy.vision.stage --config /private/tmp/canopy-vis03b/proxy-mps.yaml --offline --force --batch-size 8
.venv-vision/bin/python -m canopy.common proxy_image_v1
PYTHONPATH="$PWD" .venv-vision/bin/python /private/tmp/canopy-vis03b/review.py
PYTHONPATH="$PWD" .venv-vision/bin/python /private/tmp/canopy-vis03b/verify-output.py
PYTHONPATH="$PWD" .venv-vision/bin/python -u /private/tmp/canopy-vis03b/crop_benchmark.py
.venv-vision/bin/python -m pytest -q tests/vision tests/test_contract.py
```

**OUTPUTS AND CONTRACT** The full offline MPS run rebuilt detections and embeddings for all 1,200 Caltech photos at the configured threshold of 0.2. The real artifacts pass the shared validator. The detection and encoder timings below are stage wall times, including model loading and output writes.

```text
[vision] in=1200 out=3545 warnings=0 73.64s
  warning: Known training labels without species mapping: deer, rabbit, skunk, squirrel
[vision_embeddings] in=3545 out=3545 warnings=1 333.063s
artifacts/proxy_image_v1: contract OK
dataset=proxy_image_v1 photos=1200 rows=3545 crops=3545 no_detection_rows=0
bioclip: shape=(3545, 768) missing_crop_references=0
dinov2: shape=(3545, 384) missing_crop_references=0
```

`artifacts/proxy_image_v1/image_dets.parquet` contains all 3,545 crop references and score fields. Both arrays and their JSON sidecars are in `artifacts/proxy_image_v1/embeddings/`. The review images and JSON stay in the ignored artifacts directory.

**CROP BENCHMARK** Both image encoders ran sequentially on the same 40 randomly sampled Caltech validation crops on Apple M4. Each device warmed up once, then ran three timed passes with batch size 8 and four CPU threads. Times include loading and square-padding the crops and both image forwards. Text encoding and score writes are outside this timing.

```text
device=cpu dataset=proxy_image_v1 split=val n=40 batch=8 seconds_per_crop=0.1725 samples=[0.1725, 0.1725, 0.1718]
device=mps dataset=proxy_image_v1 split=val n=40 batch=8 seconds_per_crop=0.0829 samples=[0.0834, 0.0829, 0.0829]
```

**FINAL TESTS** `.venv-vision/bin/python -m pytest -q tests/vision tests/test_contract.py` returned `42 passed in 4.08s` after regenerating the real artifacts. The acceptance checks passed on their first attempts.

**NOT TESTED** Nilgiris suppression recovery and species accuracy remain for the manager's rerun. Caltech has image-level labels, so the cap analysis did not measure how many individual animals were preserved in crowded frames.

**REVIEW FIRST** `_keep_boxes` in `canopy/vision/stage.py` and the visual judgment records under `artifacts/proxy_image_v1/vision_review_vis03b/`.

**DOCS UPDATED** Vision README and this worklog.

**DEPENDENCIES ADDED** None.

**KNOWN ISSUES / RISKS** Four Caltech training names were skipped for species scoring because they lack explicit species mappings. The offline tools also emitted dependency deprecation warnings for PytorchWildlife and `pkg_resources`.

**STATUS** Done on the Vision branch. The suppression fix was pushed first as `b02c9ed`. The PR is open for manager review.

**TIME SPENT** Approximately 10 minutes.

## GHO-04 Ghost Population pages, 21 Dec 2026

**TASK** Tell the survey-change, corrected trends and field-plan story in the read-only Canopy app.

**BRANCH** vision/ghost-app from origin/main at b418ac8.

**STATUS** All five pages work on the sample. Real ghost_v1 verification awaits the upstream pipeline.

**WHAT CHANGED**

- app/ghost/views.py and charts.py read stage artifacts and render survey differences, interval bands, species and site evidence, the field plan, and cleaning and evaluation results.
- app/ghost/urls.py, templates, and static styles add the five Ghost routes and use the explorer's bundled Survey sheet type and colors.
- app/explorer/templates/explorer/base.html adds one Ghost Population link.
- tests/app/test_ghost_pages.py covers full and partial datasets, site lookup, sorting, file-backed values, and read-only requests.

**HOW TO RUN**

~~~sh
.venv-vision/bin/python -m tests.fixtures.ghost.make_artifacts
.venv-vision/bin/python app/manage.py runserver 127.0.0.1:8792 --noreload
.venv-vision/bin/python -m pytest -q --ignore=tests/vision --ignore=tests/audio
~~~

**OUTPUTS** The six organizer CSVs were extracted from the supplied ZIP in Downloads into ignored data/raw/ghost/. The sample generator wrote a contract-valid ghost_sample. The app produced no data artifacts. Sample screenshots saved outside the repository under /private/tmp/canopy-gho04/screenshots/:

- overview.png shows all three regional charts, the W2 survey-change strip, and the trend counts.
- species.png shows species and conservation weights with selectable regional trend cells.
- site.png shows SITE-001 with survey coverage, raw and corrected estimates, and change intervals.
- plan.png shows the budget, allocations and sortable priorities. The sample has no baseline entries.
- quality.png shows the cleaning report, the sample's empty comparisons, and disclosure.

**CHOICES** Used ALL site-set aggregates and an SVG interval band with a table of exact values. F2 share uses surveys with known firmware. Active minutes use available values. A configured dataset with any recognized stage output takes precedence over the sample, so missing real stages never show sample values.

**TESTS** The first full test run was 1 failed, 252 passed. The legacy no-results test required the existing “No results yet” wording. Restored that wording in the missing-stage template and reran the full suite: 253 passed, 2 warnings in 24.45s. All five pages loaded in Brave from runserver and fit a 390 px viewport. The fixture generator printed artifacts/ghost_sample: contract OK. PR 25 was already ready for review; its separate check returned 47 passed and its published branch was current.

**RESULTS** Layout and file-backed counts verified with fixtures. Fixture occupancy, plan, and evaluation values are illustrative.

**NOT TESTED** Real ghost_v1, until occupancy, plan and evaluation are available in main. The sample lacks numerical evaluation comparisons and plan baselines. Tests inject a paired evaluation result to cover rendering.

**REVIEW FIRST** Artifact fallback, overview denominators, regional intervals, and plan and quality handling of optional results.

**DOCS UPDATED** app/ghost/README.md and this worklog.

**CONTRACT** Uses §10.3–§10.7 artifacts. The request handlers never access the truth table, fit models or write files.

**CONTRACT REQUESTS** No interface change needed for the sample milestone.

**OPEN QUESTIONS** A held-out firmware-specific comparison is not in the current evaluation fixture, so the overview describes the increased false detections qualitatively. The W2 strip shows the observed effort and firmware shares.

**DEPENDENCIES ADDED** None to the repo. Installed the existing Django and openpyxl pins into the local ignored Vision environment for app and core tests.

**KNOWN ISSUES / RISKS** The core suite emitted the existing joblib physical-core discovery and pandas downcasting warnings.

**TIME SPENT** Approximately 10 minutes through sample verification.

### Draft milestone and real cleaning preview

Draft PR #28 is open. The polish adds explicit counts of site surveys without detector rows, clearer cleaning labels, and tests for chart values and the baseline table.

- The final sample-suite run returned 255 passed, 4 warnings in 26.09s. The focused Ghost suite returned 15 passed in 3.60s. Dependencies emitted joblib, ingest fallback and pandas warnings.
- In the live local browser, Tab reached the skip link, the species grid opened a site list, its site link opened the evidence page, and cost sorting updated the table's accessible sort state. The overview loaded fonts and styles locally. The five external sample PNGs were refreshed.
- Ran the Data owner's cleaning commit 6afb5e5 against the six organizer CSVs in an isolated temporary checkout. The runner reported `[clean] in=67523 out=66370 warnings=0 3.759s` and `done in 3.8s, contract OK`. All five pages returned HTTP 200 against those partial real artifacts. The pages displayed real survey conditions and cleaning fixes alongside explicit missing-stage notes. The preview stayed outside the canonical artifact folder.
- Full ghost_v1 occupancy, plan and evaluation are still pending upstream. This real cleaning preview does not validate the unmerged stages.

### W2 effort comparison

The overview now shows the relative change in mean active minutes from W1 to W2 beside the per-wave effort and firmware shares. It leaves the percentage blank when the baseline is zero or either wave lacks a mean. This uses the same cleaned survey rows as the strip. The isolated real cleaning preview rendered North −47%, Central −51%, and South +6%, verified directly against the wave means. These are survey-effort changes, independent of occupancy estimates.

Refreshed the five sample screenshots and verified their 390 px layout. The core command above returned 255 passed, 2 warnings in 26.18s. A full ghost_v1 run is still pending the stages on main.

## Ghost results follow-up, 21 Dec 2026

**TASK** Show the survey replay and next-survey design, distinguish selected priority from candidate priority, and replace the legacy interval statistic.

**BRANCH** vision/ghost-app-2 from origin/main at fbfc532.

**STATUS** Implemented and checked with both teammate artifact shapes and with those files absent.

**WHAT CHANGED** `app/ghost/charts.py`, the overview and its stylesheet render the unchanged-survey trace, accessible chart values, and the observed-minus-replay W3 gap. `views.py` and the quality template show the survey-design recommendation, power table, simulation checks, and regional coverage. The field-plan cards label both priority totals. `tests/app/test_ghost_pages.py` supplies both new fixtures and verifies the waiting states and displayed values.

**HOW TO RUN**

~~~sh
.venv-vision/bin/python -m pytest -q --ignore=tests/vision --ignore=tests/audio
.venv-vision/bin/python app/manage.py runserver
~~~

Set CANOPY_GHOST_DATASET to the folder with the reports. The existing sample generator can still produce the waiting-state dataset.

**OUTPUTS** The app writes no files. Captured all five pages from Django in the two fixture states, with the sample banner visible, in `/private/tmp/canopy-ghost-app-2/screenshots/{present,waiting}/`.

- overview.png shows the three replay traces and W3 gaps, or the replay waiting notice and existing regional chart.
- quality.png shows the recommendation, power table, ghost check and regional coverage, or the survey design waiting notice.
- plan.png shows separate selected and candidate priorities when the updated fields are available.
- species.png and site.png verify the unaffected routes still render in both states.

**CHOICES** The replay provides its own paired observed and corrected rates wherever supplied. Existing regional results remain available when replay is missing. For older plans without a candidate total, derive selected priority from the actual selected rows rather than displaying the old pool total under the new label. The coverage sentence uses regional coverage, case count and the artifact's nominal target. Old interval fields are hidden.

**RESULTS / TESTS** Core test run returned 277 passed, 1 skipped, 2 warnings in 31.42s. The upstream availability test skips when every stage is built. The focused run initially had one whitespace-sensitive ghost-check assertion fail, which was corrected. Both browser previews loaded all five pages and fit a 390 px viewport. The screenshots contain fixture values, not teammate results.

Also ran the organizer data with main's cleaning and occupancy stages and the Audio producer's `feb49ac` plan and evaluation in a temporary directory. The first archive run reached planning and failed because the producer reads Git provenance. With an isolated Git reference to the producer commit, planning and evaluation passed the contract. All five pages returned HTTP 200 against that output. The quality page rendered 579 of 600 cases at a 90% target, both priority labels appeared in every regional card, and the two absent reports showed waiting. The logs are under `/private/tmp/canopy-ghost-app-2/`.

**NOT TESTED** Teammate-produced replay and survey-design files were unavailable in the local artifacts during this check.

**REVIEW FIRST** The W3 observed-minus-replay calculation, the legacy priority fallback, and the coverage sentence.

**DOCS UPDATED** Ghost README and Vision worklog.

**CONTRACT** Artifacts remain read-only. New inputs follow the shapes in the handoff brief.

**DEPENDENCIES ADDED** None.

**KNOWN ISSUES / RISKS** The core run emitted the existing joblib physical-core discovery and pandas downcasting warnings.

**TIME SPENT** Approximately 6 minutes through browser verification.

## Three-box cap and VIS-05, 20 Dec 2026

**TASK** Cap post-suppression detections and prepare image degradation data for E5.

**BRANCH** `vision/robustness` from `origin/main` at `a59afb9`, after the manager merged PR 22.

**WHAT CHANGED**

- `canopy/vision/stage.py` caps detections at three per photo, animal first and then descending confidence, after IoU suppression. Detection cache revision is 4. The configured threshold is 0.2.
- `canopy/vision/degrade.py` writes a separate evaluation folder from the strongest animal crop of each known image in the selected split. It re-embeds degraded crops with the original dataset as the known-species reference. Evaluate can read the output without PyTorch.
- `tests/vision/` covers the post-suppression cap, split and crop selection, the seven levels, nested occlusion, caching and reproducibility.

**CHOICES** The cap follows the manager's Nilgiris validation review. The local Caltech check replayed the cap on saved post-suppression detections at 0.2. It used all 176 validation frames, including the 48 labeled empty. VIS-05 reads existing animal crops and carries forward detector confidence and geometry from the source photo. It recomputes quality on the generated JPEG while preserving the source area term. Occlusion masks a vertical strip, with the position seeded per source so that the 50% mask extends the 25% mask. No settings were chosen using test data.

```text
caltech val n=176 threshold=0.2 cap=3
uncapped: boxes=605 animal_photos=175 max=25
capped: boxes=316 animal_photos=175 max=3
```

**HOW TO RUN** From the repository root, with the offline weights available in the Release caches.

```sh
export TORCH_HOME="$PWD/models_cache/torch" HF_HOME="$PWD/models_cache/huggingface" HF_HUB_OFFLINE=1
.venv-vision/bin/python -m canopy.vision.degrade --config configs/proxy_image.yaml --split val --force
.venv-vision/bin/python -m canopy.common proxy_image_v1degval
.venv-vision/bin/python -m pytest -q tests/vision tests/test_contract.py
```

Run the same command twice with `--force` for independent builds or omit it to reuse unchanged files and embeddings. The CLI supports `--split test` for fixed evaluation. Real local verification used Caltech validation only because this checkout lacks the Nilgiris media.

**OUTPUTS** `artifacts/proxy_image_v1degval/` holds 896 derived observations, 896 detections and crops, 896 rows each of BioCLIP and DINOv2 embeddings, and 896 degradation metadata rows. There is no `splits.parquet`. All 128 known validation photos contributed all seven variants.

```text
[vision_degrade] in=128 out=896 warnings=0 5.891s
  warning: Known training labels without species mapping: deer, rabbit, skunk, squirrel
[vision_embeddings] in=896 out=896 warnings=1 179.665s
artifacts/proxy_image_v1degval: contract OK
```

**RESULTS** Caltech validation, 128 crops per level. Clean quality uses the same source crops and original bbox area term.

| Transformation | Level | Mean quality |
|---|---:|---:|
| Clean | — | 0.251104 |
| Blur, Gaussian σ | 1 | 0.247645 |
| Blur, Gaussian σ | 3 | 0.244120 |
| Blur, Gaussian σ | 6 | 0.240998 |
| Brightness multiplier | 0.6 | 0.174531 |
| Brightness multiplier | 0.3 | 0.101552 |
| Occluded area fraction | 0.25 | 0.261506 |
| Occluded area fraction | 0.50 | 0.222160 |

Quality fell as severity increased within all three degradation kinds. The 25% occlusion level scored above clean. Its mean contrast rose from 0.122931 to 0.193150, and mean Laplacian variance rose from 150.923057 to 271.148820. The black strip adds an edge and can raise the existing quality score at mild occlusion.

**TESTS AND CONTRACT** Both forced runs used the checked-in CPU config and passed the shared artifact check. The two fingerprint manifests matched for all 1,799 output files. This covers both copies of the variant images, the three Parquet tables, the two raw embedding arrays and the embedding sidecars with creation timestamps excluded. A separate join check verified the exact known validation source IDs, source labels, all seven variants per photo, full embedding references and the absence of a splits file.

```text
[vision_degrade] in=128 out=896 warnings=0 6.387s
[vision_embeddings] in=896 out=896 warnings=1 173.665s
artifacts/proxy_image_v1degval: contract OK
1799 files fingerprinted
Fingerprint manifests identical.
observations=896 detections=896 degradation_rows=896 source_photos=128 variants_per_source=7
degradations fields: obs_id=string, kind=string, level=double, source_obs_id=string, source_label=string, split=string, seed=int64
bioclip: shape=(896, 768) dtype=float32
dinov2: shape=(896, 384) dtype=float32
47 passed in 4.07s
```

Local evidence is under `/private/tmp/canopy-vis05/` including the two run logs, fingerprint manifests and verification script. The shared validator checks the ordinary artifacts. Vision's fixture and real join checks cover the new metadata while its contract entry is pending.

**NOT TESTED** Real Nilgiris and real test-split execution. The test split selector was exercised only with fixtures. Evaluate integration and E5 recognition metrics are outside this Vision change.

**REVIEW FIRST** The cap in `_keep_boxes`, and the source selection and artifact generation in `canopy/vision/degrade.py`.

**DOCS UPDATED** Vision README and this worklog.

**DEPENDENCIES ADDED** None.

**KNOWN ISSUES / RISKS** Four Caltech training labels lack explicit species mappings. The 25% occlusion result shows that a higher quality score can coincide with lost visual evidence.

**STATUS** Done. The Vision branch is ready for manager review.

**TIME SPENT** Approximately 11 minutes.
