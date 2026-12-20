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

Populate the local caches from the public GitHub Release. Allow about 5 GB for the archives and extracted files.

```sh
(
  mkdir -p models_cache/handoff && cd models_cache/handoff &&
  for f in canopy_weights_1_detector_dinov2.tar canopy_weights_2_bioclip2.tar SHA1SUMS.txt; do
    curl -fL -C - -O "https://github.com/MassGethu/Echo/releases/download/vision-weights-v1/$f" || exit
  done &&
  shasum -c SHA1SUMS.txt
) && for f in models_cache/handoff/*.tar; do tar xf "$f" || break; done
```

The Caltech taxonomy CSV keeps source mappings explicitly marked as species. A coarse label such as `rabbit` has no species mapping and is excluded from prompts. [LILA taxonomy mapping](https://lila.science/taxonomy-mapping-for-camera-trap-data-sets/)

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

Use `--device mps` for the benchmark on supported Apple hardware. The normal Vision stage runs detection and embeddings together. It keeps the strongest box when overlap exceeds 0.7 IoU, across categories. The DINOv2 processor resizes the entire padded square. Use `--batch-size` to control memory and `--force` to rebuild. Pipeline `--limit` keeps trials separate. The embedding cache reuses unchanged crop vectors and refreshes scores when reference labels change.

The persistent upload worker passes its reference dataset and shares the loaded encoders across uploads. A dataset without splits can still embed crops and leaves species and taxonomy scores empty unless a split-bearing reference is supplied. The Caltech validation review used the detector result at 0.2 and filtered its boxes for higher confidence thresholds. See the Vision worklog for the measured counts.

Vision uses `root`, `device`, `seed`, `taxonomy`, and the `vision` model, threshold, padding and `top_k` settings. It scores known training species and their mapped genus, family and order only. Scores are supporting evidence. Embeddings are computed across splits.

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
