# Vision

Vision reads image observations, corrects EXIF orientation, and writes `image_dets.parquet`, JPEG crops and quality measurements. With split assignments available, it square-pads the crops, batches BioCLIP and DINOv2 inference, and writes raw float32 matrices and sidecars under `embeddings/`. Detection rows reference those matrices by row number. Empty frames carry null embedding indices, empty score lists, and an empty taxonomy object.

## Prepare the local environment and inputs

```sh
uv venv --python 3.11 .venv-vision
UV_HTTP_TIMEOUT=900 UV_CONCURRENT_DOWNLOADS=2 uv pip install --python .venv-vision/bin/python -r requirements-vision.txt
export TORCH_HOME="$PWD/models_cache/torch" HF_HOME="$PWD/models_cache/huggingface"
mkdir -p data/raw
curl -fL https://lila.science/public/lila-taxonomy-mapping_release.csv -o data/raw/lila-taxonomy.csv
.venv-vision/bin/python -m scripts.caltech_taxonomy --source data/raw/lila-taxonomy.csv --output data/raw/proxy_image/taxonomy.csv
```

Use the verified team release handoff to populate both caches. The benchmark and embeddings can load local weights. The Caltech taxonomy CSV keeps source mappings explicitly marked as species. A coarse label such as `rabbit` has no species mapping and is excluded from prompts. [LILA taxonomy mapping](https://lila.science/taxonomy-mapping-for-camera-trap-data-sets/)

## Run from the repository root

```sh
.venv-vision/bin/python -m canopy.vision.benchmark --config configs/proxy_image.yaml --image data/raw/proxy_image/benchmark.jpg --threads 4 --device cpu --offline
.venv-vision/bin/python -m canopy.ingest.stage --config configs/proxy_image.yaml
.venv-vision/bin/python -m canopy.split.stage --config configs/proxy_image.yaml
.venv-vision/bin/python -m canopy.vision.stage --config configs/proxy_image.yaml --offline --detections-only
.venv-vision/bin/python -m canopy.vision.embeddings --config configs/proxy_image.yaml
.venv-vision/bin/python -m canopy.common proxy_image_v1
.venv-vision/bin/python -m pytest tests/test_contract.py tests/vision
```

Use `--device mps` for the benchmark on supported Apple hardware. The normal Vision stage runs detection and embeddings together. When boxes overlap by more than 0.7 IoU, animal boxes take precedence over person and vehicle boxes. Within a category, the stronger box survives. After suppression, at most three boxes remain per photo, ranked by animal priority and then confidence. The DINOv2 processor resizes the entire padded square. Use `--batch-size` to control memory and `--force` to rebuild. Pipeline `--limit` keeps trials separate. The embedding cache reuses unchanged crop vectors and refreshes scores when reference labels change.

The persistent upload worker passes its reference dataset and shares the loaded encoders across uploads. A dataset without splits can still embed crops and leaves species and taxonomy scores empty unless a split-bearing reference is supplied.

Vision uses `root`, `device`, `seed`, `taxonomy`, and the `vision` model, threshold, padding and `top_k` settings. It scores known training species and their mapped genus, family and order only. Scores are supporting evidence. Embeddings are computed across splits.

The VIS-03b worklog records the Caltech validation-only threshold and cap comparison. The configuration still supplies the confidence threshold.

## Build E5 degradation data

```sh
.venv-vision/bin/python -m canopy.vision.degrade --config configs/proxy_image.yaml --split val
.venv-vision/bin/python -m canopy.common proxy_image_v1degval
```

After detection, VIS-05 uses each known photo's strongest animal crop in the selected split. It re-embeds the blurred, darkened and partially occluded crops using the source dataset as the species reference. Detector confidence and geometry come from the source photo. The command prints mean quality and sample count per level. It writes ordinary observations, detections, embeddings and `degradations.parquet` in `artifacts/<dataset_id>deg<split>/`. Evaluate can read these files without importing PyTorch. The output has no splits file. Use validation for threshold work and reserve `--split test` for the fixed evaluation.

## Caltech sample

```sh
curl -fL https://storage.googleapis.com/public-datasets-lila/caltechcameratraps/labels/caltech_camera_traps.json.zip -o data/raw/caltech-camera-traps-metadata.zip
.venv-vision/bin/python -m scripts.sample_lila --config configs/proxy_image.yaml \
  --metadata data/raw/caltech-camera-traps-metadata.zip \
  --image-url https://lilawildlife.blob.core.windows.net/lila-wildlife/caltech-unzipped/cct_images \
  --image-dir images --count 1200 --classes 12 --empty-count 240 --workers 12
```

Caltech uses CDLA-Permissive. Credit Sara Beery, Grant Van Horn and Pietro Perona, *Recognition in Terra Incognita* (ECCV 2018). [LILA dataset](https://lila.science/datasets/caltech-camera-traps)

MDV6-apa-rtdetr-c and DINOv2-small use Apache-2.0. BioCLIP 2 uses MIT. [MegaDetector](https://microsoft.github.io/MegaDetector/model_zoo/) · [BioCLIP 2](https://huggingface.co/imageomics/bioclip-2) · [DINOv2-small](https://huggingface.co/facebook/dinov2-small)
