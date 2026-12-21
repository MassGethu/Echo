# Ghost evaluation

Run `python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml --stages evaluate`
with clean artifacts and the occupancy Python API. The report
`ghost_eval.json` compares predictions corrected for survey effort and
detector changes with raw detections on synthetic CAL sites. All waves
for a site go into the same fold. A seeded shuffle distributes CAL sites
round-robin within each region. Fit receives training truth only and
predict receives no truth. The occupancy model can use unlabeled surveys
from all sites when estimating priors. Trend settings stay fixed across
folds. Upstream defaults tuned on these CAL sites limit how independently
the label and plan metrics can validate those choices. BLIND sites have
no reference truth.

- **Occupancy.** Brier is mean squared probability error. Log loss penalizes
  confident wrong predictions more strongly. AUROC measures how often an
  occupied record scores above an unoccupied one, giving ties half credit.
  Raw occupancy predicts one if any visit detected the species. Interval
  coverage checks whether each fold's regional interval contains the true
  share of occupied held-out sites in that wave. Report coverage and interval
  counts for individual species and for the combined all-species shares,
  alongside the nominal level.
  Raw detections have no interval. Both models use the same scored rows.
- **Trends.** Truth compares average presence in the late and early waves.
  The corrected model predicts loss with the genuine-loss label, and the
  raw rule predicts loss if detections fell. Precision is the fraction of
  predicted losses that were real. Recall is the fraction of real losses
  flagged. F1 combines both. Confusion counts show truth on the outside and
  predicted labels inside. Misleading raw losses count false loss flags.
- **Regions.** Average predictions and reference presence over matched sites
  and species for each region and wave. Report the absolute difference from
  truth for each wave and for the change between early and late averages.
- **Plan.** Choose among held-out sites in each fold. Count true declining
  site/species pairs at selected sites and sum their conservation weights.
  Compare with the same optimization on raw weighted loss flags and with
  the three ordered baselines and seeded random plans. Infeasible folds
  report why. Random scores average the weighted losses over 1,000 plans.

Config uses `evaluate.folds`, `seed`, `early_waves`, `late_waves`,
`occupancy.interval`, `plan.budget` and `plan.min_per_region`.
Undefined metrics are null. No bootstrap intervals are computed. Git HEAD
provides the revision and stable timestamp. The config hash identifies
the resolved config. If the occupancy module is absent, the report records
that no metrics were computed. Fixture tests exercise both stages with a
stand-in. Their values are for integration checks only.
