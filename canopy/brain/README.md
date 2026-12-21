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

For reference datasets, run `python -m canopy.brain.decide --config <config>`
after predict and then `python -m canopy.brain.fuse --config <config>`.
Decide fits gates from `val` and `holdout_val` and records thresholds, the
validation objective and case counts in `models/thresholds.json`. Every
threshold grid uses seven quantiles, and the noise grid also includes the
midpoint of the largest observed gap. The search still enforces the 0.20
holdout validation false-acceptance cap. Every
space also gets a separate MSP-only cutoff chosen to retain as many known
validation units as possible under the same cap. It may sit just above one
when inclusive acceptance would otherwise admit too many tied examples.
Every
scored unit gets a reason and a gate trace. A null audio noise score leaves
both noise gates unevaluated and the species gates still run. Animal and
audio units without a vector are counted in a warning and skipped. Empty,
person, and vehicle detections are noise rows in the BioCLIP space.
Each fitted space records the false-acceptance cap and whether it was met,
plus the absence of degraded validation data.

An unfamiliar verdict's confidence field carries a support score in
`[0, 1]`. It is the fraction of the cosine-distance range above the fitted
unfamiliar cutoff, reaching one at cosine distance two when the cutoff is
below two. This score measures distance beyond the gate.

Upload scoring reuses the reference probes, train neighbours, and thresholds
and writes only upload artifacts. Batch fusion uses a single-source row per
observation. The primary space for each modality is selected by validation
macro-F1 with ties broken by space name, then recorded in `primary_spaces`.
Fusion uses one verdict per unit. For sound, it ignores noise clips unless
all clips are noise. A unique known species needs agreement from at least
half of the remaining clips. Otherwise the most frequent category wins,
with ties and unresolved known-species votes marked ambiguous. For photos,
fusion uses the highest-confidence animal box from `image_dets`, or the
highest-confidence box of any kind if there is no animal box. An animal
box without a species prediction has an ambiguous verdict. When the
primary row is missing, it uses the available row, breaking ties among
alternatives by name. Both scored spaces remain in the decision table.
Batch fusion can adjust the selected known verdict's confidence
by a bounded ecological prior. Without a matching ecological row, the
decision records `no_data` and fusion remains `single`.

Run `python -m canopy.brain.cluster --config <config>` after decisions.
It clusters primary unfamiliar verdicts per embedding space with HDBSCAN
and publishes `clusters.parquet` and ranked `cases.json`. For audio, both
window and recording-mean clustering use all unfamiliar vectors without labels,
with single-cluster fits disabled. Only labelled `holdout_val` recordings
enter the strategy score. The comparison counts each observation
once. It uses nonnegative ARI times coverage, disallowing a one-cluster
solution as evidence of improvement. A gain of at least 0.05 selects means.
Means can also win by reducing fragmentation without reducing the score or
coverage. Otherwise the existing window path stays. The comparison counts
single-recording fragments for both paths. Metrics and rationale are stored
in `models/cluster_selection.json`. Case recurrence and source
entropy count each observation once. Promotion uses `cluster.min_cluster_size`
independent observations and a coherence cutoff of `1 - d_known / 2` from
the fitted gate. Cases with one attributed source are flagged. Weights come
from `priority_weights`. The JSON records raw terms and signed contributions,
including nulls for missing evidence. Priority ranks cases for review.
The legacy `umap_x` and `umap_y` display fields currently contain deterministic
PCA coordinates. HDBSCAN membership is separate from bootstrap stability,
which remains null.

The fixture-first few-shot API lives in `canopy.brain.fewshot`.
`learn_class(config, name, source_cluster_id, support_unit_ids, space)`
registers a user-confirmed prototype in `models/learned_classes.json` and
`learned_prototypes_<space>.npy`. It weights recordings equally and keeps
the fitted probes intact. `unlearn_class(config, name, space)` deactivates the
class. Upload inference can promote an unfamiliar unit when the nearest
learned prototype meets the saved known-distance cutoff. Its confidence
expresses distance-based support. Uploads read the registry without changing it.
