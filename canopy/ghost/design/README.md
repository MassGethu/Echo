# Prospective survey design

Run in `.venv-core`, after the public clean and occupancy stages:

```sh
python -m canopy.ghost.design --config configs/ghost/ghost_v1.yaml
python -m canopy.ghost.design --config configs/ghost/ghost_fixture.yaml
pytest -q tests/ghost/test_design.py tests/test_contract.py
```

Loads with `canopy.ghost.load_ghost_config`. Uses `dataset_id`, `seed` and the
shared artifacts root; no new config keys. Reads only `ghost_surveys.parquet`,
`ghost_detections.parquet`, `ghost_occupancy.parquet`. Writes
`survey_design.json` and `logs/design.json`; leaves inputs unchanged. No imports
from occupancy internals. NumPy, pandas, SciPy (already installed with
scikit-learn) and tqdm only; no new dependencies.

Rates: regress `-log(1-p_detect)` on summed active minutes by modality × firmware,
using nonnegative least squares weighted by posterior psi. Exposures are visits
with non-null detector outputs and positive known minutes, per site/species/wave.
Then `p_visit = 1-exp(-hazard*minutes)`, guaranteeing nondecreasing sensitivity
with effort. Species and other covariates are pooled; this is an approximate
planning calibration of the public aggregate artifact, not causal firmware
inference. The residual is reported. Missing/zero minutes contribute no exposure;
missing outputs never become non-detections. Insufficient independent exposure
contrasts fail explicitly. A zero fitted hazard cannot support a power design.

**Band fallback:** the current FINDINGS.md has no explicit effort bands. Split
positive minutes at each modality's median and use the median within each half.
Firmware shares the same minute grid. Bands, splits, calibration sample size and
residual are disclosed in JSON. This choice is recorded under Open questions in
the worklog rather than silently attributing nonexistent bands to FINDINGS.

Power: psi starts at 0.5 and declines by 0.05/0.10/0.20; visits per wave 6/12;
N=10,20,30,40,50,60. The coarser allowed site grid keeps the study small;
`sites_needed_80` is the smallest **tested** N, not an interpolated minimum.
There are 300 replicates per cell with the config seed and shared random numbers
across designs. Each wave fits constant psi and p jointly by maximum likelihood.
Positive history counts give a scalar truncated-binomial score root, solved by
SciPy `brentq`, followed by the constrained psi solution. Zero histories retain
the full occupancy mixture likelihood. Expected Fisher information includes p
estimation uncertainty. Independent-wave variances produce a central 90% Wald
interval for late minus early; its upper endpoint must be below zero. Undefined
or boundary psi fits have infinite variance and count as no detected decline,
not omitted replicates. p=1 recovers naive occupancy and binomial variance.

JSON includes every power curve, Monte Carlo SE, boundary count, and all required
scenario fields. No smoothing or extrapolation: null required sites means the
80% target was not reached at N≤60. Recommendations use empirical simulated
powers; apparent winners within Monte Carlo noise are not a validated ranking.
Ghost checks use the same simulated states and uniforms for unchanged versus
half-minute/F2 late visits, N=40, and equal weighting of F1 starting designs.
Naive change is the difference in fractions of sites with any detection; each
component exposes expected and simulated change and a matched unchanged control.

Limits: synthetic planning assumptions; no detection-calibration uncertainty,
false detections, ecological heterogeneity or inter-wave state persistence in
the power model. F2 field adoption requires separate false-detection calibration.
Small-N Wald intervals can be poorly calibrated. No claim of confirmed BLIND
change or held-out model accuracy. Seeded results repeat except timestamps/logs.
Likelihood: [single-season occupancy exercise](https://www.uvm.edu/~tdonovan/Occupancy%20Exercises/Exercise3/Exercise%203.%20%20Single-Species%2C%20Single-Season%20Occupancy%20Models.pdf).
Solver: [SciPy brentq](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.brentq.html).
