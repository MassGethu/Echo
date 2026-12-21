# Detection-corrected occupancy

After the Ghost clean stage, run:

```sh
python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml --stages occupancy
```

Use `configs/ghost/ghost_fixture.yaml` for the fixture. The stage reads the
clean survey, detector, species, site and CAL truth tables. It writes
`ghost_occupancy.parquet`, `ghost_trends.parquet`,
`ghost_region_trends.parquet` and `ghost_replay.json`. Python callers can use
`fit(data, cfg, truth_sites)`, `model.predict(data, sites)`,
`trends(occupancy, cfg)` and `region_trends(occupancy, data, cfg)`. To run
preliminary grouped CAL checks after clean:

```sh
python -m canopy.ghost.occupancy.validate_cal --config configs/ghost/ghost_v1.yaml --folds-from artifacts/ghost_v1/ghost_eval.json
```

The model learns detection rates from the requested calibration sites. A
logistic regression for occupied sites uses species, modality and its
suitability, firmware by modality, log active minutes, noise, rain,
obstruction and time of day. Both occupied and false-detection models
allow effort, measured as the log fraction of scheduled minutes active,
to have different effects for audio and camera surveys. The false-detection
model also uses firmware by modality. Null detector outputs contribute no evidence.
The occupied model has indicators for missing numeric covariates. When enabled, the
model adds a likelihood for the score of a positive detection.

An EM fit estimates presence rates for each species, region and wave using
detections at all sites, with shrinkage towards the pooled species rate.
Each site's observed surveys update those rates to presence probabilities.
The model resamples calibration sites to propagate observation model
uncertainty. Occupancy intervals use the resulting probabilities. Trend
intervals and direction probabilities use sampled presence states, including
intervals of the regional mean. Pass predictions directly to the summary
functions to retain the joint draws; from Parquet, the functions can sample
from the saved marginal probabilities alone. The model assumes independent
presence states conditional on each replicate and survey responses
independent given site occupancy and observed predictors.

| `occupancy` key | Default | Meaning |
|---|---:|---|
| `interval` | 0.90 | Central interval coverage, widened if needed to contain the point estimate |
| `bootstrap` | 24 | Site-level resamples; zero uses the full fit alone |
| `draws` | 768 | Joint presence draws, distributed across resamples |
| `prior_strength` | 4 | Prior pseudo-observations for shrinkage |
| `em_iterations` | 200 | Maximum updates per EM fit |
| `score_bins` | 0 | Equal-width score bins for positive detections; zero disables scores |
| `direction_probability` | 0.75 | Minimum probability for a genuine change |
| `min_change` | 0.25 | Minimum corrected probability change for a genuine change |
| `max_interval_width` | 1.25 | Wider change intervals trigger uncertainty |
| `min_naive_change` | 0.25 | Minimum raw detection-rate change for an apparent trend |

Apply labels in order. **Genuine loss** and **genuine gain** require the
direction probability and corrected change thresholds. Otherwise use
**uncertain** when the interval is too wide, then **apparent loss** or
**apparent gain** if raw detections meet the change threshold, and **stable**
for the remaining cases. The direction and corrected-change defaults were selected
using five site-grouped folds on organiser CAL data. Score bins are optional.
The stage uses the configured early and late waves
and the top-level random seed. Estimates from these synthetic surveys are
corrected for survey effort and detector changes.

On the five organiser CAL folds from `ghost_eval.json` (seed 42), the
North estimate moved from 0.381 to 0.414 at W2 and from 0.350 to 0.392 at W3.
The reference values were 0.480 and 0.455. North's estimated change is
−0.073 (previously −0.117, raw −0.078, reference −0.035). The model
still understates late-wave North occupancy and overstates its decline.

## Ghost replay

The replay keeps each site's scheduled visits, modalities, and other recorded
conditions. It uses F1 firmware and the site's mean early-wave active minutes
for that modality, capped at the scheduled duration. Where that baseline is
missing, the visit keeps its recorded effort. The model computes the chance
of at least one detection for each site, species and wave under both presence
states, mixes those chances with the fitted occupancy probability, and averages
over the region. The observed rate and corrected interval are copied from the
`ALL` species and `ALL` site-set regional row. Observed raw minus replay raw
estimates the survey-design contribution, subject to model and sampling error.
The replay timestamp comes from the clean report so reruns are reproducible.
