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
The occupied model has indicators for missing numeric covariates.

The detector's score adds evidence beyond its yes/no answer. `ScoreModel` fits
normal score distributions for occupied and unoccupied sites by firmware, modality
and answer, and limits the effect of any one visit.

**The waves are linked** (`dynamics.py`). On the CAL sites a species keeps the
same state between neighbouring waves about 85% of the time. `Dynamics` is a hidden
Markov model over the 16 possible four-wave histories. Three ridge logistic
regressions give the chance of being present in W0, of being lost and of arriving,
from species, region, wave and habitat (canopy, fragmentation, disturbance, water
and their changes). EM fits them on the surveys of all sites, with presence fixed
to the truth for the requested calibration sites only. Predictions never use a
site's own truth directly.
Each site's surveys then give a probability for every history, and from that the presence
probability in each wave.
The model resamples calibration sites to propagate observation model
uncertainty. Occupancy intervals use the resulting probabilities. Trend
intervals and direction probabilities use sampled presence states, including
intervals of the regional mean. Pass predictions directly to the summary
functions to retain the joint draws of whole histories; from Parquet, the functions
can sample only from the saved marginal probabilities, which loses the link between
waves. The model assumes sites are independent given the predictors.

| `occupancy` key | Default | Meaning |
|---|---:|---|
| `interval` | 0.90 | Central interval coverage, widened if needed to contain the point estimate |
| `bootstrap` | 24 | Site-level resamples; zero uses the full fit alone |
| `draws` | 768 | Joint presence draws, distributed across resamples |
| `use_scores` | true | Use detector scores as extra evidence |
| `evidence_weight` | 0.8 | Discount on a site's combined evidence, since its visits are not fully independent |
| `regularization` | 0.1 | Inverse ridge strength of the three history regressions |
| `em_iterations` | 25 | EM updates for the full fit |
| `refit_iterations` | 5 | EM updates for each resample, starting from the full fit |
| `direction_probability` | 0.60 | Minimum probability for a genuine change |
| `min_change` | 0 | Minimum corrected probability change for a genuine change |
| `max_interval_width` | 1.25 | Wider change intervals trigger uncertainty |
| `min_naive_change` | 0.25 | Minimum raw detection-rate change for an apparent trend |

Apply labels in order. **Genuine loss** and **genuine gain** require the
direction probability and corrected change thresholds. Otherwise use
**uncertain** when the interval is too wide, then **apparent loss** or
**apparent gain** if raw detections meet the change threshold, and **stable**
for the remaining cases. The direction and corrected-change defaults were selected
using five site-grouped folds on organiser CAL data.
The stage uses the configured early and late waves
and the top-level random seed. Estimates from these synthetic surveys are
corrected for survey effort and detector changes.

Results on held-out CAL sites (mean of four random five-fold splits, seeds 101 to 104,
not used to choose settings; the 60 sites are the same, so this is not an independent test):

| | Waves separate (before) | Waves linked (now) |
|---|---:|---:|
| Brier error, lower is better | 0.101 | **0.068** |
| AUROC | 0.935 | **0.969** |
| Loss precision / recall | 0.70 / 0.53 | **0.80 / 0.57** |
| Error in regional change: North, Central, South | 0.038, 0.020, **0.009** | **0.028, 0.006**, 0.013 |

The model still understates late-wave North presence (by 0.05 to 0.06) and overstates
its decline. The fixture draws every wave independently, the worst case for this model;
there its error on blind sites is about the same as before (0.143 against 0.139).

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
