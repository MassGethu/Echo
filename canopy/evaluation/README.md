# Canopy evaluation

Run `python -m canopy.evaluation.stage --config <config>` after predictions,
decisions and clustering. The evaluator reads labels for `test` and
`holdout_test`, scores the primary-space verdicts and writes `eval.json`.
It records the Git revision, config and split hashes, and input snapshot time.
Identical inputs and revision produce identical report bytes.

E1 compares gated recognition with the closed-set probe. E2 compares
cosine distance and gate decisions with max-softmax probability using saved
validation cutoffs. E3 reports the available four-category slice and marks the
full experiment unavailable until degraded test evidence is available. E7
scores each available space separately against oracle-k K-means. E9 compares
discovery priority with least-confident and seeded random ordering among cases
with labelled test-side members. The report includes sample and group counts
and 95% percentile intervals for the headline metric and baselines. A bootstrap
draw resamples complete groups. It keeps models and clustering assignments fixed.

Missing inputs produce unavailable entries with reasons. An undefined ratio
or interval is null. Clustering ARI, NMI and purity describe assigned units.
Coverage shows how many units were assigned. Pretrained models may have seen
held-out species or older source files. Report real datasets separately.
