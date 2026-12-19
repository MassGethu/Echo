# Canopy Brain probes

Fit reads known assignments from `train` and `val`, joins observations and units,
and reads only the referenced embedding rows. Each observation has equal total
weight in its space. Logistic regression fits on train. Scalar temperature
scaling minimises known-validation negative log likelihood and reports weighted
top-label calibration error before and after using ten equal-width bins.
The search uses a temperature floor of 0.1, which caps sharpening at ten times
the original logit scale. The floor is a fixed guardrail against the
degenerate optimum on perfectly separable validation data. A fit that
reaches it logs a warning and records `temperature_min` and
`temperature_min_reached` in its report. Re-running fit refreshes reports
written before the floor was introduced.

```bash
python -m tests.fixtures.make_artifacts
python -m canopy.brain.fit --config artifacts/fixture/fixture.yaml
python -m canopy.brain.predict --config artifacts/fixture/fixture.yaml
python -m canopy.common fixture
```

Use the dataset config for real artifacts. The fit reads the config seed.
Both stages accept `--force`. Embedding space names come from artifact filenames,
with contract row columns or an audio sidecar model matching the unit table.

Fit writes `models/probe_<space>.joblib`, `temperature_<space>.json`,
`prototypes_<space>.npy` with its class-order JSON, and `knn_index_<space>.npy`
with the training embedding row indices. Predict emits `predictions.parquet`
for all embedding-backed units in current fitted spaces, across every split.
It uses mean cosine distance to up to three training neighbours and minimum
cosine distance to the class prototypes. For training queries, both distances
exclude references from the query's group. With no independent reference, the
distance is the maximum cosine distance and the neighbour list is empty.

Spaces with fewer than two embedded train classes cannot fit a probe. If no
validation units belong to fitted classes, the fit records the missing
calibration evidence and uses temperature one. Detections without a vector,
such as empty image detections, are represented in `image_dets.parquet`.
Thresholds and verdicts belong to the later decision stage.
