# Vision

The Caltech Camera Traps sampler writes individual JPEGs and an ingest CSV under the configured root. The benchmark runs the configured MegaDetector, BioCLIP and DINOv2 models on one real image and reports median seconds per image after warm-up.

## Detection stage

```sh
.venv-vision/bin/python -m canopy.ingest.stage --config configs/proxy_image.yaml
.venv-vision/bin/python -m canopy.vision.stage --config configs/proxy_image.yaml --offline
.venv-vision/bin/python -m canopy.common proxy_image_v1
```

The stage batches Apache RT-DETR over image rows in `observations.parquet` and applies EXIF orientation before inference and cropping. It writes `image_dets.parquet`, padded JPEGs in `crops/`, and failures and counts in `logs/vision.json`. Boxes are normalized to the oriented image. A decoded image with no detection gets an `_i-1` unit; a decode or inference failure is logged. The stage uses `root`, `device`, `seed`, `vision.detector`, `vision.det_threshold` and `vision.crop_padding`. It records Laplacian variance, grayscale brightness and contrast, box area, and an uncalibrated quality score. Classifier and embedding fields are populated by VIS-03.

Use `--batch-size` to control memory and `--force` to rebuild outputs. Use pipeline `--limit` for trials in a separate artifact directory.

## Environment and model cache

Run from the repository root.

```sh
uv venv --python 3.11 .venv-vision
UV_HTTP_TIMEOUT=900 UV_CONCURRENT_DOWNLOADS=2 uv pip install --python .venv-vision/bin/python -r requirements-vision.txt
export TORCH_HOME="$PWD/models_cache/torch" HF_HOME="$PWD/models_cache/huggingface"
export HF_HUB_DOWNLOAD_TIMEOUT=900
mkdir -p "$TORCH_HOME/hub/checkpoints"
checkpoint="$TORCH_HOME/hub/checkpoints/MDV6-apa-rtdetr-c.pth"
curl -fL -C - 'https://zenodo.org/records/15398270/files/MDV6-apa-rtdetr-c.pth?download=1' -o "$checkpoint.partial" &&
  mv "$checkpoint.partial" "$checkpoint"
backbone="$TORCH_HOME/hub/checkpoints/ResNet18_vd_pretrained_from_paddle.pth"
curl -fL -C - https://github.com/lyuwenyu/storage/releases/download/v0.1/ResNet18_vd_pretrained_from_paddle.pth -o "$backbone.partial" &&
  mv "$backbone.partial" "$backbone"
.venv-vision/bin/hf download facebook/dinov2-small config.json preprocessor_config.json model.safetensors
.venv-vision/bin/hf download imageomics/bioclip-2 open_clip_config.json open_clip_model.safetensors
```

For offline handoff, copy the finished detector and backbone checkpoints and the two Hugging Face model cache directories, including their blobs, snapshots and refs. Set the same cache environment variables before testing.

```sh
sample_image="$(find data/raw/proxy_image/images -name '*.jpg' -print -quit)"
.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image "$sample_image" --threads 4 --device cpu
.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image "$sample_image" --threads 4 --device mps
.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image "$sample_image" --threads 4 --device cpu --offline
.venv-vision/bin/python -m pytest tests/test_contract.py tests/vision
```

Use `--device mps` on an Apple system with MPS available. GPU timings synchronize after each image. The benchmark reads `vision.detector`, `vision.det_threshold`, `vision.classifier` and `vision.ssl_model`. It measures image preprocessing and inference, with BioCLIP and DINOv2 run as image encoders.

## Proxy images

```sh
mkdir -p data/raw
curl -fL https://storage.googleapis.com/public-datasets-lila/caltechcameratraps/labels/caltech_camera_traps.json.zip -o data/raw/caltech-camera-traps-metadata.zip
.venv-vision/bin/python -m scripts.sample_lila --config configs/proxy_image.yaml \
  --metadata data/raw/caltech-camera-traps-metadata.zip \
  --image-url https://lilawildlife.blob.core.windows.net/lila-wildlife/caltech-unzipped/cct_images \
  --image-dir images --count 1200 --classes 12 --empty-count 240 --workers 12 \
  --smoke-zip data/raw/proxy_image-smoke.zip
```

The run reuses validated JPEGs from the same selection. `root`, `seed`, `files.image_glob`, `tables` and `labels` control sampling and CSV metadata. Caltech `seq_id` maps to `session_id` and `location` to `site_id`. Capture times lack offsets. The config uses `America/Los_Angeles` and preserves the original strings. The smoke ZIP includes two empty frames, a duplicate, an unreadable image and a missing timestamp.

Caltech Camera Traps uses CDLA-Permissive. Credit Sara Beery, Grant Van Horn and Pietro Perona, *Recognition in Terra Incognita* (ECCV 2018). [LILA dataset](https://lila.science/datasets/caltech-camera-traps)

MDV6-apa-rtdetr-c and DINOv2-small use Apache-2.0. BioCLIP 2, BioCLIP v1 and MDV6-mit-yolov9-c use MIT. [MegaDetector](https://microsoft.github.io/MegaDetector/model_zoo/) · [BioCLIP 2](https://huggingface.co/imageomics/bioclip-2) · [BioCLIP v1](https://huggingface.co/imageomics/bioclip) · [DINOv2-small](https://huggingface.co/facebook/dinov2-small)
