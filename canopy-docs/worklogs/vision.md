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
