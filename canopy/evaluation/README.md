# Canopy evaluation

Run `python -m canopy.evaluation.stage --config <config>` after predictions,
decisions and clustering. The evaluator reads labels for `test` and
`holdout_test`, scores the primary-space verdicts and writes `eval.json`.
It records the Git revision, config and split hashes, and input snapshot time.
Identical inputs and revision produce identical report bytes.

E1 compares gated recognition with the closed-set probe. E2 compares
cosine distance and gate decisions with max-softmax probability using separate
saved MSP cutoffs fitted on validation under the same false-acceptance cap.
E1, E2, E3 and E9 report separate modality/space strata.
The headline uses the largest available stratum by sample count, with ties
broken by name. E3 reports the measured four-category slice and explicitly
marks degraded inputs as absent. E7
scores each available space separately against oracle-k K-means. E9 compares
discovery priority with least-confident and seeded random ordering among cases
with labelled test-side members. The report includes sample and group counts
and 95% percentile intervals for the headline metric and baselines. A bootstrap
draw resamples complete groups. It keeps models and clustering assignments fixed.

Missing inputs produce unavailable entries with reasons. An undefined ratio
or interval is null. Clustering ARI, NMI and purity describe assigned units.
Coverage shows how many units were assigned. E8 tests 1, 3 and 5 support
groups per held-out class, excludes entire support groups from the query,
and reports query accuracy, class recall, known accuracy and rejection
of other held-out classes against the frozen base decisions. It averages ten
seeded support draws equally and records their min/max ranges. Its prototypes
are built in memory. Pretrained models may have seen
held-out species or older source files. Report real datasets separately.

E4 and E11 read the contracted `<dataset_id>_mix_test` dataset when present.
They score with frozen reference probes and gates entirely in memory.
E4 reports a clip verdict at each target SNR against the same decision model
with just the noise gate bypassed. Its intervals resample original recording
groups. E11 collects accepted species across windows and compares with one
clip-level softmax argmax. Its intervals resample connected components of
pairs sharing an original recording group. A single connected component
cannot provide an interval. E3 shows the noisy audio slice separately.

E13 hides every species once, over five folds (D-045). Run
`python -m canopy.evaluation.rotate --config <yaml> --index 0` to `4`, then
`--summarise`, then this stage again. Folds are written to
`artifacts/rotations/<dataset_id>/`; the main results are only read. The summary
is left out of `eval.json` if the config has changed since. E14 to E16 are not built.
