# Vision

VIS-01 prepares the Caltech Camera Traps proxy and times the three configured vision models on one real image. The sampler writes individual JPEGs and an ingest CSV under the configured root. The CPU benchmark prints model load time and median seconds per image after a warm-up.

## Run from the repository root

```sh
uv venv --python 3.11 .venv-vision
uv pip install --python .venv-vision/bin/python -r requirements-vision.txt
mkdir -p data/raw
curl -fL https://storage.googleapis.com/public-datasets-lila/caltechcameratraps/labels/caltech_camera_traps.json.zip \
  -o data/raw/caltech-camera-traps-metadata.zip
.venv-vision/bin/python scripts/sample_lila.py --config configs/proxy_image.yaml \
  --metadata data/raw/caltech-camera-traps-metadata.zip \
  --image-url https://storage.googleapis.com/public-datasets-lila/caltech-unzipped/cct_images \
  --image-dir images --count 500 --classes 12 --empty-count 104 --workers 24 \
  --smoke-zip data/raw/proxy_image-smoke.zip
sample_image="$(find data/raw/proxy_image/images -name '*.jpg' -print -quit)"
.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml \
  --image "$sample_image" --threads 4
.venv-vision/bin/python -m pytest tests/test_contract.py
.venv-vision/bin/python -m pytest tests/vision
```

For the full proxy target use `--count 1200 --empty-count 240` with a fresh dataset root in the config. Re-running the same sample reuses validated JPEGs and retries missing files. The ZIP is for the Integrator and contains a separate image CSV, three wildlife classes, two empty frames, an intentional duplicate, an unreadable fixture and a missing timestamp. The smoke split roles are assigned downstream.

`root`, `seed`, `files.image_glob`, `tables`, and `labels` control the sample and CSV mapping. Caltech's `seq_id` maps to `session_id` and `location` to `site_id`. The dataset has local capture timestamps without offsets. The proxy config uses `America/Los_Angeles` and preserves the original strings. The benchmark uses `vision.detector`, `vision.det_threshold`, `vision.classifier` and `vision.ssl_model`. Set `TORCH_HOME` and `HF_HOME` to relocate the weight caches.

The source annotations include labels at sequence level. The sample retains one frame per class and sequence and excludes frames with multiple distinct class labels. The benchmark measures single-image preprocessing and inference on CPU. BioCLIP 2 and DINOv2-small are timed as image encoders. Use actual stage benchmarks for batch throughput.

Caltech Camera Traps is distributed under CDLA-Permissive. Credit Sara Beery, Grant Van Horn and Pietro Perona, *Recognition in Terra Incognita* (ECCV 2018). [LILA dataset and attribution](https://lila.science/datasets/caltech-camera-traps)

Model licences are Apache-2.0 for MDV6-apa-rtdetr-c and DINOv2-small, and MIT for BioCLIP 2 and the optional MDV6-mit-yolov9-c detector. [MegaDetector model zoo](https://microsoft.github.io/MegaDetector/model_zoo/) · [BioCLIP 2](https://huggingface.co/imageomics/bioclip-2) · [DINOv2-small](https://huggingface.co/facebook/dinov2-small)
