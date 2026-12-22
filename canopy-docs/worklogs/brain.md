# Brain worklog

Append one entry per task, newest last, in the `AGENTS.md` §7 format. Start each with `## <TASK ID>, <date and time IST>`.

## BRN-01, 19 Dec 2026 22:32 IST

TASK: BRN-01 / grouped split with held-out species
BRANCH: brain/split
STATUS: done
WHAT CHANGED: `canopy/split/splitter.py` implements deterministic group-first splitting, duplicate grouping, held-out selection and leakage assertions; `canopy/split/stage.py` writes Contract §7.3 artifacts and a stage log; `tests/fixtures/brain/observations.parquet` is a seeded full Contract §7.1 fixture; `tests/split/test_splitter.py` covers the required leakage cases; `configs/splits/brain_fixture_v1_splits.csv` is the generated committed fixture assignment.
HOW TO RUN: `.venv-core/bin/python -m canopy.split.stage --config tests/fixtures/brain/split_config.yaml --force`
OUTPUTS: `artifacts/brain_fixture_v1/splits.parquet` (18 rows), `artifacts/brain_fixture_v1/splits_summary.json`, `artifacts/brain_fixture_v1/logs/split.json`, `configs/splits/brain_fixture_v1_splits.csv` (18 rows).
CHOICES: Entire groups containing held-out species are quarantined from train, including any companion row, because preventing group leakage takes precedence over retaining every known item. Held-out labels are selected from eligible mid-frequency species; rejected random file-level assignment because it leaks recorder/camera sessions.
RESULTS: Seeded fixture run: n=18 observations, 17 groups, 0 groups crossing splits; disjoint holdout validation species `Panthera tigris`, `Elephas maximus`; disjoint holdout test species `Buceros bicornis`, `Aquila fasciata`.
TESTS: `.venv-core/bin/python -m pytest tests/split -q` — PASS (5 passed). `.venv-core/bin/python -m pytest tests/test_contract.py -q` — NOT RUN: the Integrator-owned file does not exist on main yet.
NOT TESTED: integration with the future ingest/profile artifacts and the Integrator contract test.
REVIEW FIRST: `canopy/split/splitter.py:build_splits` and its held-out group quarantine.
DOCS UPDATED: `canopy/split/README.md`; public split APIs and stage entry point have docstrings.
CONTRACT: compliant with §7.3 output schema; fixture contains every §7.1 column.
DEPENDENCIES ADDED: none tracked; local gitignored `.venv-core` contains pandas, pyarrow, numpy, scikit-learn, pyyaml and pytest for BRN-01.
KNOWN ISSUES / RISKS: shared holdout fallback is explicitly labelled `shared_species_weaker`; it should not be presented as equivalent to disjoint holdout evaluation. The live config does not yet exist because Integrator ingestion is pending.
TIME SPENT: 34 minutes

## BRN-01b, 19 Dec 2026 23:51 IST

TASK: BRN-01b / split fixes
BRANCH: brain/split
STATUS: done
WHAT CHANGED: `canopy/split/splitter.py` now consumes validated v1.3 shared config, honors `labels.ignore_labels`, avoids conflicting auto holdouts, stratifies known labels by group, fills both shared-holdout sets, and warns/keeps rare species in train; `canopy/split/stage.py` now uses shared config, I/O, validation and stage logging; `tests/split/test_brn01b_regressions.py` adds one regression test per returned issue; fixture IDs and SHA-1 values are Contract-valid; split README documents v1.3 settings.
HOW TO RUN: `.venv-core/bin/python -m canopy.split.stage --config configs/proxy_audio.yaml --force`
OUTPUTS: Fixture stage: `artifacts/brain_fixture_v1/splits.parquet` (18 rows), `splits_summary.json`, `logs/split.json`, and `configs/splits/brain_fixture_v1_splits.csv` (18 rows).
CHOICES: For automatic holdouts, search deterministic candidate sets and reject any pair sharing a group; rejected raising on mixed sessions because recorder/camera groups commonly contain multiple species. In shared mode, divide complete groups between holdout validation and test; rejected putting all groups in validation because it leaves final evaluation empty.
RESULTS: Fixture stage: n=18 observations, n=18 split rows, n=17 groups, 0 stage warnings. Final split suite: 11 passed. Final contract suite: 29 passed.
TESTS: Pre-fix `.venv-core/bin/python -m pytest tests/split/test_brn01b_regressions.py -q` — FAIL (6 failed, `Config` lacked legacy `val_fraction`). After fix `.venv-core/bin/python -m pytest tests/split -q` — PASS (11 passed in 0.65s). `.venv-core/bin/python -m pytest tests/test_contract.py -q` — PASS (29 passed in 2.09s). Shared config load for `configs/proxy_audio.yaml` — PASS (`proxy_audio_v1`, 10 ignored labels, holdout set size 2). `python -m canopy.common proxy_audio_v1` — `no artifacts at artifacts/proxy_audio_v1`; split stage — FAIL as expected: `FileNotFoundError: artifacts/proxy_audio_v1/observations.parquet` because ingestion has not produced its required input.
NOT TESTED: Real proxy-audio split; blocked only on Integrator ingest artifact availability.
REVIEW FIRST: `canopy/split/splitter.py:build_splits` and `_auto_holdouts`.
DOCS UPDATED: `canopy/split/README.md`; split stage and config adapter docstrings.
CONTRACT: compliant with v1.3 §4 and §7.3; contract suite passes.
DEPENDENCIES ADDED: none.
KNOWN ISSUES / RISKS: An explicit holdout configuration whose species share a group falls back to automatic non-conflicting selection and warns; a future config validator could reject that ambiguity earlier.
TIME SPENT: 47 minutes

## BRN-01c, 20 Dec 2026 IST

TASK: BRN-01c / last split fixes
BRANCH: brain/split
STATUS: done
WHAT CHANGED: `canopy/split/splitter.py` excludes holdout companions, counts the newly excluded rows, and assigns whole groups using quotas per known species and noise modality. `canopy/split/stage.py` accepts `--limit` and uses the complete ingest artifact. `tests/split/test_brn01c.py` covers each review item, including writing and validating mixed-group artifacts.
HOW TO RUN: `.venv-core/bin/python -m scripts.data.make_smoke` followed by `.venv-core/bin/python -m canopy.pipeline.run --config configs/smoke.yaml --stages ingest,profile,split`.
OUTPUTS: Smoke `splits.parquet` and `configs/splits/smoke_splits.csv` (32 rows each), `splits_summary.json`, and `logs/split.json`.
CHOICES: Round quotas by largest remainder and aim for coverage of nonzero fractions where groups permit. Reserve rare known-label groups first and preserve existing assignments when another label or modality shares the group.
RESULTS: The smoke builder reported `metadata_rows: 32`, with 16 audio and 16 image files, and `PASS: real media, provenance, sessions, noise, empty, unreadable, duplicate, missing metadata`. The split summary reported 31 groups and 0 newly excluded holdout companions. Each modality contributed 1 noise row to each of train, val, and test.
TESTS: Before the fix, `.venv-core/bin/python -m pytest tests/split/test_brn01c.py -q --tb=short` produced `4 failed, 2 warnings in 0.99s`. Pytest reported:

```text
canopy.common.validate.ContractError: splits: holdout splits contain rows that are not held-out species
E     {'val': 1} != {'val': 4}
E     {'train': 18} != {'train': 12}
E     {'test': 1} != {'test': 4}
E   AssertionError: assert {'train', 'val'} == {'test', 'train', 'val'}
E   SystemExit: split does not accept --limit because it can invalidate group boundaries
```

After the fix, `.venv-core/bin/python -m pytest -p no:cacheprovider tests/split tests/test_contract.py -q` reported `45 passed in 2.78s`. The first two smoke build attempts stopped at `ModuleNotFoundError: No module named 'PIL'` and `ModuleNotFoundError: No module named 'soundfile'`. Installing the existing pinned `requirements-core.txt` resolved both imports.

The smoke pipeline reported:

```text
[ingest] in=32 out=32 warnings=2 0.107s
[profile] in=32 out=2 warnings=0 0.038s
[split] in=32 out=32 warnings=0 0.06s
All requested stages finished; artifacts match the contract.
```

Ingest warned about one exact duplicate and one unreadable file, both declared by the smoke builder. A validator call with the wrong dataset ID returned `no artifacts at artifacts/smoke_v1`. The corrected `.venv-core/bin/python -m canopy.common smoke` reported `artifacts/smoke: contract OK`. The same pytest command then reported `46 passed in 2.26s` with smoke included.

NOT TESTED: Model training and model quality.
REVIEW FIRST: Holdout masks and shared-group quota assignment in `canopy/split/splitter.py`.
DOCS UPDATED: `canopy/split/README.md`.
CONTRACT: Split tests and contract suite pass.
DEPENDENCIES ADDED: None. Installed existing core requirements locally.
KNOWN ISSUES / RISKS: Shared groups can constrain coverage and prevent exact per-stratum fractions.
TIME SPENT: Not tracked.

## BRN-02 calibration review follow-up

- Branch `brain/calibration`. The bounded validation NLL search now includes its lower endpoint, temperature `0.5`. This fixed guardrail limits sharpening to twice the original logit scale. The bound was chosen without test or held-out test data.
- The fit log warns on the floor and `temperature_<space>.json` records `temperature_min` and `temperature_min_reached`. The fit refreshes legacy reports.
- Added a perfectly separable validation test. Before the fix, `.venv-core/bin/python -m pytest -p no:cacheprovider tests/brain/test_probes.py -k perfectly -q` reported `1 failed, 2 deselected` with `KeyError: 'temperature_min'`.
- `.venv-core/bin/python -m pytest -p no:cacheprovider --ignore tests/vision -q` reported `133 passed in 20.41s`.
- In a temporary workspace, ran `python -m tests.fixtures.make_artifacts`, `python -m canopy.brain.fit --config artifacts/fixture/fixture.yaml`, `python -m canopy.brain.predict --config artifacts/fixture/fixture.yaml`, and `python -m canopy.common fixture`. Fit reported `in=144 out=3 warnings=3`. All three floor flags were true. Predict reported `in=464 out=464 warnings=0`. The validator reported `artifacts/fixture: contract OK`.
- Updated the Brain README. The fixture verifies the guardrail and artifact handling. Calibration on real embeddings remains untested.

### PR 10 review revision

- Merged `origin/main` into `brain/calibration` and applied the review's `0.1` minimum. The reviewer reported that the previous `0.5` minimum constrained the optimum on real Nilgiris photos. This run used fixture data only.
- Updated the bound comment, README, and separable-validation assertion. Floor warnings, saved fields, and legacy cache refresh retain their existing behavior.
- Core command `.venv-core/bin/python -m pytest -p no:cacheprovider --ignore tests/vision --ignore tests/brain/test_gates.py -q` reported `140 passed in 21.04s`. The additional ignore isolates the untracked BRN-03 work from PR 10.
- The fixture generation, Brain fit, Brain predict, and fixture validator commands above succeeded again. Fit reported `in=144 out=3 warnings=3` and predict reported `in=464 out=464 warnings=0`. The validator printed `artifacts/fixture: contract OK`. Verified three persisted floor flags and three log warnings at `0.1`.

## BRN-03 / gates, upload and fusion

TASK: BRN-03
BRANCH: `brain/decide`
STATUS: Implementation pushed for review. The full-suite acceptance check is blocked by one app assertion outside Brain's edit scope.
WHAT CHANGED: `decide.py` fits validation gates and emits one traced verdict per unit and available scoring space. `infer.py` uses the shared probe scorer and decision builder against read-only reference artifacts. `fuse.py` emits a single-source row per observation and applies existing ecological priors when available.
HOW TO RUN: Run `.venv-core/bin/python -m canopy.brain.decide --config <config>` after predict, followed by `.venv-core/bin/python -m canopy.brain.fuse --config <config>`. Upload callers use `canopy.brain.infer.decide_upload(reference, upload)`.
OUTPUTS: `models/thresholds.json`, `decisions.parquet`, and `fused.parquet`. Uploads also get `predictions.parquet`.
CHOICES: Fitting selects val and holdout_val in the split read, then reads only those observations' prediction and unit evidence. Batch inference consumes existing predictions without test labels or test split assignments. Missing validation or required evidence yields ambiguity. Empty detections yield noise. Ecology adjusts confidence by a bounded log prior without changing the gate category.

Fixture thresholds below are rounded to six decimals. They verify fitting mechanics using the shared synthetic artifact fixture and synthetic audio noise probabilities. They are not real-data performance claims.

| Space | val / holdout_val units | Quality minimum | Noise low / high | Top probability minimum | Margin minimum | Known / unfamiliar kNN cutoff |
|---|---:|---:|---:|---:|---:|---:|
| BioCLIP | 16 / 20 | 0.405671 | unused | 0.634051 | 0.959576 | 0.707988 / 0.707988 |
| DINOv2 | 16 / 20 | 0.405671 | unused | 0.653044 | 0.961582 | 0.686036 / 0.686036 |
| Perch | 32 / 40 | 0.405089 | 0.1 / 0.9 | 0.984623 | 0.999971 | 0.525256 / 0.525256 |

The image counts are 12 known, 4 noise, and 20 unfamiliar units per space. Audio counts are 24 known, 8 noise, and 40 unfamiliar windows. The fixture fit generated 464 predictions and 484 decisions. The copied-vector upload fixture checked a known val and a held-out val example, reference neighbour IDs, single-source fusion, and unchanged file hashes and mtimes under reference.

TESTS:

- `.venv-core/bin/python -m pytest -q -p no:cacheprovider tests/brain/test_decide.py tests/brain/test_gates.py` → `12 passed in 3.23s` at step 1.
- First combined upload check hit an import-name collision with `tests/app/test_upload.py`. Renamed the Brain test to `test_brain_upload.py`. The subsequent combined check produced `1 failed, 34 passed`, with only the app's old placeholder assertion failing.
- `.venv-core/bin/python -m pytest -q --ignore tests/vision` → `1 failed, 173 passed, 2 warnings in 26.35s`. The only failing test, `tests/app/test_upload.py::test_photo_from_upload_to_evidence`, expects “has not been built yet.” With the Brain module present and the app fixture untrained, `canopy.pipeline.infer` says “has not been trained on this dataset yet.” Both cache warnings reflect the local sandbox.
- `.venv-core/bin/python -m canopy.pipeline.run --config configs/smoke.yaml --available` → `Available stages finished; artifacts match the contract.` Ingest and split handled 32 rows. The audio and vision environments were absent, so the Brain smoke stages produced empty tables and no fitted thresholds.

NOT TESTED: Real embedding quality, live upload workers using downloaded weights, or dedicated degraded-validation fixtures.
REVIEW FIRST: Validation-only reads in `decide.py` and reference path protection in `infer.py`.
DOCS UPDATED: Brain module README and this entry.
CONTRACT: Fixture and smoke artifact checks passed. The uploaded inference reads no upload split table.
DEPENDENCIES ADDED: None.
KNOWN ISSUES / RISKS: Integrator needs to update the obsolete app assertion. The requested “Cases the docs left open” subsection was absent from the merged brief.
TIME SPENT: Not tracked.

## BRN-02, 20 Dec 2026 02:55 IST

TASK: BRN-02 / probes, calibration, and predict
BRANCH: brain/probes
STATUS: done
WHAT CHANGED: `canopy/brain/fit.py` fits recording-weighted probes on train-known units and temperatures on val-known units. `canopy/brain/predict.py` scores all splits in fitted spaces and excludes the training query's group from both reference distances. `canopy/brain/spaces.py` maps named spaces to unit rows. `tests/brain/test_probes.py` covers split isolation, a custom space, observation weights, contract validation, and reference exclusion.
HOW TO RUN: In the core environment, run `python -m tests.fixtures.make_artifacts`, `python -m canopy.brain.fit --config artifacts/fixture/fixture.yaml`, `python -m canopy.brain.predict --config artifacts/fixture/fixture.yaml`, and `python -m canopy.common fixture`.
OUTPUTS: The fixture produced model artifacts for Perch, BioCLIP and DINOv2, plus 464 rows in `predictions.parquet`.
CHOICES: Temperature minimises weighted validation NLL. Reports include pre/post NLL and 10-bin ECE. Prototypes and fitting use observation weights. Distances use train references and remove the query group for training queries.
RESULTS: Fixture CLI output included `[fit] in=144 out=3 warnings=0 0.221s`, `[predict] in=464 out=464 warnings=0 0.184s`, and `artifacts/fixture: contract OK`. The fixture exercises calibration reporting with 24 Perch validation units and 12 per image space. These are synthetic acceptance inputs.
TESTS: The first full run reported `2 failed, 126 passed in 31.32s`. The DINOv2 alias caused `ValueError: dinov2: invalid embedding array or row indices`, and the weights assertion compared `2.0000000000000004` with `2.0`. Fixed the alias and compared weights with a tolerance. Final `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv-core/bin/python -m pytest -p no:cacheprovider --ignore tests/vision -q` reported `128 passed in 20.32s`.
NOT TESTED: Real ESC-50 artifacts, model quality, or the vision-specific test suite.
REVIEW FIRST: Filtered Parquet reads in the fit stage and group exclusion in the predict stage.
DOCS UPDATED: `canopy/brain/README.md`.
CONTRACT: Shared validator passed on the generated fixture.
DEPENDENCIES ADDED: None. Uses SciPy from the existing scikit-learn environment.
KNOWN ISSUES / RISKS: Vectorless detections remain in the detection table. A space needs two train classes to fit. A space without usable known validation rows uses temperature one and records why.
TIME SPENT: Not tracked.

### PR 11 primary-space and missing-evidence review

Branch `brain/decide`. Merged `origin/main` and applied the new BRN-03 edge-case guidance. Both fitted image verdicts remain in the decisions table. Batch and upload fusion first pick each modality's best validation macro-F1 space, with name as the tie-breaker, then rank different units of an observation. Unmeasured noise records two null gate outcomes and proceeds to the species gates. Missing vectors are counted and skipped. Non-animal detections emit a single BioCLIP noise row. Unfamiliar confidence measures normalised distance beyond the unfamiliar cutoff. Per-space JSON now records the false-acceptance cap, outcome, and absent degraded validation data.

- `.venv-core/bin/python -m pytest -q --ignore tests/vision` reported `1 failed, 181 passed, 2 warnings in 26.14s`. The only failure was the unchanged `tests/app/test_upload.py::test_photo_from_upload_to_evidence` placeholder assertion. The other two warnings were sandbox pytest-cache warnings.
- In a fresh temporary workspace, ran `python -m tests.fixtures.make_artifacts`, then `python -m canopy.brain.<stage> --config artifacts/fixture/fixture.yaml` for fit, predict, decide, and fuse. The fixture fitted three spaces and emitted 464 predictions, 484 decisions, and 252 fused observations. It selected `audio=perch` and `image=dinov2`. Synthetic fixture counts and false acceptance: BioCLIP used 16 val and 20 holdout_val rows and had false acceptance 0.15; DINOv2 used 16 and 20 with 0.10; Perch used 32 and 40 with 0.125. All met the 0.20 cap.
- `python -m canopy.common fixture` returned `thresholds.json[primary_spaces]: missing keys ['d_known', 'd_unknown', 'margin_min', 'noise_hi', 'noise_lo', 'p_min', 'quality_min']`. The shared validator's top-level metadata allowlist predates `primary_spaces`. Brain table checks and both upload fixture contract checks passed. Updating `canopy/common/validate.py` is outside this PR's edit scope.
- Updated the Brain README. Did not expand the optional search grid or rerun real-photo evaluation. The new regression tests cover disagreeing photo spaces in both batch and upload, null audio noise in scalar and vectorised gates, and positive distance-based unfamiliar support.

## BRN-04 / clusters and investigation priority

TASK: BRN-04
BRANCH: `brain/cluster`
STATUS: done
WHAT CHANGED: Shared primary-space selection with fusion. Added label-free HDBSCAN, recording-level recurrence, source checks, and decomposed case ranking.
HOW TO RUN: `.venv-core/bin/python -m canopy.brain.cluster --config <config>`.
OUTPUTS: `clusters.parquet` and `cases.json`. Smoke produced zero rows and zero cases because model environments were absent. The synthetic cluster test exercised both pattern and likely artefact outputs.
CHOICES: Separate HDBSCAN fits per space. Count independent observations for recurrence and coherence. Derive the coherence cutoff from the fitted known-distance gate. Use PCA for display coordinates in the legacy UMAP columns. Keep unavailable evidence and stability null.
RESULTS: The fixture confirms that primary KNOWN suppresses secondary UNFAMILIAR and missing primary rows use the alphabetical fallback. Repeated audio windows each count once per observation.
TESTS: `.venv-core/bin/python -m pytest -q -p no:cacheprovider tests/brain/test_cluster_stage.py tests/brain/test_cluster_support.py tests/test_contract.py` reported 37 passed. The core run with `--ignore tests/vision` reported `188 passed, 2 warnings in 31.92s`. Smoke `--available` ended with `artifacts match the contract`; `.venv-core/bin/python -m canopy.common smoke` reported `artifacts/smoke: contract OK`.
NOT TESTED: Real Nilgiris embeddings and case quality.
REVIEW FIRST: `canopy/brain/cluster.py` input projections and case promotion.
DOCS UPDATED: Brain README.
CONTRACT: Synthetic and smoke artifact validation passed.
DEPENDENCIES ADDED: None.
KNOWN ISSUES / RISKS: The projection is PCA. Source attribution is limited to session and site metadata.
TIME SPENT: Not tracked.

## BRN-05 / held-out evaluation

TASK: BRN-05
BRANCH: `brain/evaluate`, based on BRN-04 since it consumes its cluster and case artifacts.
STATUS: done for the available inputs.
WHAT CHANGED: Added `canopy/evaluation/stage.py`, metric helpers, grouped confidence intervals, and deterministic missing-input reports. Evaluation projects labels only for eligible test and holdout_test observations.
HOW TO RUN: `.venv-core/bin/python -m canopy.evaluation.stage --config <config>` after cluster.
OUTPUTS: `eval.json` with all five requested experiment entries and `logs/evaluate.json`.
CHOICES: Headline 95% intervals and baseline intervals use 1,000 whole-group bootstrap draws. E2 and E3 use saved validation MSP cutoffs. E7 keeps spaces separate and compares assigned clusters with oracle-K k-means, reporting coverage separately. E9 uses labelled test-side case membership and fixed seeded random order. The metadata timestamp follows the input snapshot so a repeat run gives identical bytes.
RESULTS: Synthetic fixture only. End-to-end stages produced 161 cluster rows and 108 eligible evaluation units. Available headline sample/group counts were E1 36/12, E2 96/32, E7 40/10, and E9 67/22. E3 stored non-degraded subset metrics for 108 units in 36 groups. Its complete experiment is unavailable because degraded-test artifacts are absent.
TESTS: `.venv-core/bin/python -m pytest -q -p no:cacheprovider tests/evaluation` reported `3 passed`, including byte-identical repeat output. macOS joblib fell back to logical core counting in that sandbox run. The fresh fixture sequence ran `python -m tests.fixtures.make_artifacts`, then `python -m canopy.brain.{fit,predict,decide,fuse,cluster}` as individual commands with `--config artifacts/fixture/fixture.yaml`, then `python -m canopy.evaluation.stage --config artifacts/fixture/fixture.yaml`. The validator reported `artifacts/fixture: contract OK`.
SMOKE AND CORE: `.venv-core/bin/python -m canopy.pipeline.run --config configs/smoke.yaml --available` ended with `artifacts match the contract`; `.venv-core/bin/python -m canopy.common smoke` reported `artifacts/smoke: contract OK`. Evaluation emitted five unavailable entries because model environments were absent. The full core command with `-q -p no:cacheprovider --ignore tests/vision` reported `191 passed in 31.37s`.
NOT TESTED: Real Nilgiris data, degraded-test safety, and any second image space without cluster memberships. The fixture is synthetic and provides no real-data performance evidence.
REVIEW FIRST: Filtered test-only label reads and E7/E9 baseline definitions.
DOCS UPDATED: Evaluation README.
CONTRACT: Smoke and fixture validators passed.
DEPENDENCIES ADDED: None.
KNOWN ISSUES / RISKS: E3 awaits degraded-test input. Intervals condition on the fixed model and memberships.
TIME SPENT: Not tracked.

## PR 18 review / thresholds and stratified evaluation

Branch `brain/evaluate`, merged `origin/main`. The first push covers review items 1–3. Fitting still accepts only `val` and `holdout_val` and enforces the 0.20 held-out validation cap. Seven quantiles and a noise-gap midpoint improve search resolution. The vectorised objective aggregates confusion counts by distance band rather than reclassifying every unit for each threshold combination.

On the synthetic separated-noise regression (30 known val, 80 unfamiliar holdout_val, 20 noise val), the old → new thresholds were `quality_min 0.9 → 0.9`, `noise_hi 0.108625 → 0.524875`, `noise_lo 0.108625 → 0.524875`, `p_min 0.9 → 0.9`, `margin_min 0.8 → 0.8`, and `d_known/d_unknown 0.1/0.1 → 0.1/0.1`. Macro-F1 changed from 0.519821 to 0.75. Holdout_val windows classified as NOISE changed from 45 to 0. False acceptance was 0 in both runs. These are fixture checks, separate from the manager's Nilgiris report.

E1, E2, E3 and E9 now report baselines and bootstrap intervals independently by modality and space, with each headline marked with its space. E3 is available for its measured inputs and records `degraded_inputs_included: false`. `.venv-core/bin/python -m pytest -q -p no:cacheprovider tests/brain/test_gates.py tests/evaluation` reported 16 passed in 7.50s. The first run found a stale fixture variable, which was corrected. The passing run retained the local joblib physical-core discovery warning. Real Nilgiris artifacts are unavailable in this checkout.

### PR 18 second push / audio clustering granularity

Compared window and observation-mean clustering using only the unfamiliar audio candidates whose observations belong to `holdout_val`. Both methods fit on those vectors for selection. Window memberships are reduced to one vote per observation, and rejected observations count as separate singletons in ARI. The default remains windows. Means replace them for an improvement of at least 0.05 in nonnegative ARI times coverage, or a reduction in fragmentation without loss of score or coverage. `models/cluster_selection.json` records both comparisons, raw cluster counts, single-observation clusters, and the selected strategy. The final label-free clustering applies the selection without consulting test labels.

The full synthetic fixture contained 40 eligible windows from 20 observations over one holdout_val species, so it kept windows. A separate seeded HDBSCAN comparison with 32 windows, 16 observations, and two synthetic holdout_val species reduced density clusters from 4 to 2 with observation means. Observation ARI and coverage both stayed at 1.0 on that fixture, so means were selected. These are synthetic checks. The manager still needs to rerun the strategy choice and thresholds on Nilgiris.

- Final `.venv-core/bin/python -m pytest -q --ignore tests/vision` returned `195 passed, 2 warnings in 31.49s`. The warnings were from the existing audio-decoding fixture. The initial clustering-scope test created split leakage in its own fixture and failed the split validator. Assigning whole fixture groups corrected it.
- `.venv-core/bin/python -m canopy.pipeline.run --config configs/smoke.yaml --available` ended with `Available stages finished; artifacts match the contract.` The smoke validator also passed. Audio and vision model environments were absent, so smoke exercised the empty artifact path.
- The shared synthetic fixture ran through fit, predict, decide, fuse and cluster. Ran `python -m canopy.evaluation.stage --config artifacts/fixture/fixture.yaml` twice, copied each report, and ran `cmp first.json second.json`. The files matched byte for byte. The fixture contract check reported `artifacts/fixture: contract OK`.
- PR 16 was closed after verifying its head is an ancestor of PR 18. Main was not merged into from the task branch.

### PR 18 final review / independent MSP and clustering context

Branch `brain/evaluate`. E2 and E3 now use `msp_cutoff` fitted separately per space on known val and unfamiliar holdout_val. The least restrictive cutoff under the 0.20 cap keeps the most known validation rows. Inclusive ties above the budget are rejected together. On the synthetic low-gate regression, the gate uses 0.26 while the MSP cutoff is just above 0.90 and retains two of three known units within the cap.

Both audio methods cluster all unfamiliar vectors without labels with single-cluster fits disabled. Only holdout_val recordings enter strategy scoring. Tested a case where fitting the validation subset alone collapses, yet adding the unlabeled neighbourhood allows observation means to win. Coherence and HDBSCAN settings otherwise stayed unchanged.

- `.venv-core/bin/python -m pytest -q -p no:cacheprovider tests/brain tests/evaluation` → 38 passed.
- `.venv-core/bin/python -m pytest -q --ignore tests/vision` → `197 passed, 2 warnings in 33.23s`. The warnings came from the existing ingest audio-decoding fixture.
- `.venv-core/bin/python -m canopy.pipeline.run --config configs/smoke.yaml --available` ended with `artifacts match the contract`. `.venv-core/bin/python -m canopy.common smoke` reported `artifacts/smoke: contract OK`.
- A fresh shared fixture passed fit → predict → decide → fuse → cluster → evaluate and the fixture contract check. Its `p_min / msp_cutoff` was 0.634051 / 0.976390 for BioCLIP, 0.653044 / 0.979103 for DINOv2, and 0.984623 / 0.999972 for Perch. The shared fixture had one eligible audio holdout validation species, so it retained windows. The separate regression exercises observation-mean selection.
- Real Nilgiris data are unavailable locally. The manager's reported audio cutoff and expected clustering choice remain to be verified on that dataset. No test or holdout-test labels were used to select either setting.

## BRN-06 / few-shot only

TASK: BRN-06 few-shot and E8
BRANCH: `brain/fewshot`, stacked on `brain/evaluate`
STATUS: fixture-tested draft, pending upload-to-verdict on main.
WHAT CHANGED: Added learned-class registration and deactivation. Upload inference uses a matching learned prototype only for an unfamiliar verdict within the existing validation-fitted known-distance cutoff. Added E8 at k = 1, 3 and 5, with all support groups removed from every query label.
HOW TO RUN: Use `canopy.brain.fewshot.learn_class()` and `unlearn_class()`; run `python -m canopy.evaluation.stage --config <config>` for E8.
OUTPUTS: Learned registry and prototype arrays, plus E8 metrics in `eval.json`.
CHOICES: User-confirmed prototypes weight source observations equally. E8 prototypes weight split groups equally, remain in memory, and never update the registry. Queries use frozen base verdicts for the baseline. Previously known, noise and ambiguous verdicts are preserved.
RESULTS: Synthetic E8 query counts for k = 1, 3 and 5 were 60/52/44 audio units and 30/26/22 image units over 15/13/11 groups per modality. The upload test verifies an unfamiliar verdict becomes known after learning and returns to unfamiliar after deactivation, with reference files unchanged during upload.
TESTS: Focused few-shot, upload and evaluation tests reported `9 passed`. `.venv-core/bin/python -m pytest -q --ignore tests/vision` reported `201 passed in 32.60s`. Smoke `--available` ended with `artifacts match the contract`. Both smoke and the fresh fit → predict → decide → fuse → cluster → evaluate fixture passed their contract checks.
NOT TESTED: Real Nilgiris performance, approved deployment on main, or linked fusion. The fixture only has one holdout-test species, so its other-unknown rejection is unavailable.
REVIEW FIRST: Group exclusion in `episode_indices` and the learned-class upload gate.
DOCS UPDATED: Brain and evaluation READMEs.
CONTRACT: Fixture and smoke artifacts passed validation.
DEPENDENCIES ADDED: None.
TIME SPENT: Not tracked.

## GHO-02 / Detection-corrected occupancy

```text
TASK: GHO-02
BRANCH: brain/ghost-occupancy
STATUS: partial, contract-valid on shared fixture inputs
WHAT CHANGED: Occupancy package fits true and false detection, an EM occupancy prior, and site and regional summaries. Tests cover truth isolation, trend recovery, missing outputs and repeatability.
HOW TO RUN: python -m tests.fixtures.ghost.make_artifacts --dataset-id ghost_fixture
            python -m canopy.ghost.run --config configs/ghost/ghost_fixture.yaml --stages occupancy
OUTPUTS: ghost_occupancy.parquet, ghost_trends.parquet, ghost_region_trends.parquet
CHOICES: Species-pooled shrinkage stabilises the regional wave priors. Resampling whole sites retains the shared uncertainty in the observation model across waves. No score effect is assumed by default.
RESULTS: The regional trend regression passed on the synthetic fixture. Organiser CAL estimates are pending.
TESTS: python -m pytest -q tests/ghost/test_occupancy_model.py — 5 passed; Ghost runner reported contract OK.
NOT TESTED: Organiser clean-to-occupancy run and genuine-loss performance on organiser CAL.
REVIEW FIRST: occupancy/model.py (truth access, prior estimation) and occupancy/summary.py (draw aggregation and label order).
DOCS UPDATED: Occupancy README and public API docstrings.
CONTRACT: Fixture outputs compliant.
DEPENDENCIES ADDED: None.
KNOWN ISSUES / RISKS: The clean stage is absent from origin/main and no data/ghost-clean ref was advertised.
TIME SPENT: See task history.
```

### Open questions

- Organiser CAL calibration and final thresholds depend on the published clean stage.

### Contract requests

- Occupancy thresholds are overridable in the existing config section and default in the occupancy package because this branch does not own the shared YAML files.
- If callers need to reproduce the joint intervals from Parquet, add a draw artifact to the contract. The current summaries preserve joint draws while the predictions are in memory.

### GHO-02 verification update

- `python -m canopy.ghost.run --config configs/ghost/ghost_fixture.yaml --stages occupancy` reported `contract OK` twice on fixture clean tables from `python -m tests.fixtures.ghost.make_artifacts --dataset-id ghost_fixture`. The stage wrote 576 occupancy rows, 144 site trends and 252 regional summaries. All three files passed a second-run `shasum -a 256 -c artifacts/ghost_fixture_occupancy.sha256`.
- `python -m pytest -q --ignore=tests/vision --ignore=tests/audio` reported `247 passed, 1 warning in 54.69s`. The warning came from joblib's physical-core detection. The final suite also tests a regional interval whose joint draws cancel the variation at individual sites.
- `python -m canopy.ghost.occupancy.validate_cal --config configs/ghost/ghost_fixture.yaml --folds 4 --compare-score-bins 5` exercised region-stratified CAL folds, calibration bins, Brier scores, regional changes and genuine-loss precision and recall. The fixture tests favored the corrected model over the raw baseline for Brier and regional change. Adding score bins did not improve fixture CAL Brier. The provisional direction probability of 0.70 and minimum change of 0.25 maximize the genuine-loss F1 grid on the grouped fixture predictions. Selection and scoring use the same folds, so the threshold comparison is preliminary. The configuration keeps score bins disabled pending organiser CAL validation.
- The initial fixture CLI run failed because pandas dropped the level names during factorization. The grouping now accesses the species level by its position. The runner then passed.
- `python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml --stages occupancy` stopped because the five clean input tables were absent. GitHub had no clean-stage ref at the final fetch. The organiser CSVs are present under the ignored `data/raw/ghost/` folder. Organiser CAL metrics and a `ghost_v1` contract pass remain pending.
- Draft PR 2 is open. Approximate implementation and verification time for both branches was 12 minutes.

### GHO-02 / Organiser clean-stage verification

```text
TASK: GHO-02 final verification
BRANCH: brain/ghost-occupancy
STATUS: done
WHAT CHANGED: Adopted the organiser CAL direction threshold and updated the README. The earlier clean-stage blocker is resolved.
HOW TO RUN: With the six CSVs under data/raw/ghost/ and the clean stage from MassGethu/Echo:data/ghost-clean at 6afb5e5, run python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml --stages clean, then run the same command with --stages occupancy on this branch. Repeat for configs/ghost/ghost_fixture.yaml after python -m tests.fixtures.ghost.make_raw.
OUTPUTS: ghost_v1 produced 4,800 occupancy rows, 1,200 site trends and 396 regional rows. ghost_fixture produced 576 occupancy rows, 144 site trends and 252 regional rows.
CHOICES: Organiser CAL folds selected a 0.75 direction probability and 0.25 absolute change by genuine-loss F1 for the model without score bins. Five score bins moved Brier from 0.10177 to 0.10143 while calibration error rose from 0.02125 to 0.02165 and regional change MAE rose from 0.03508 to 0.03542. Kept the simpler model for similar performance across criteria.
RESULTS: Preliminary organiser CAL, five region-stratified site-grouped folds, 60 sites, 2,400 occupancy rows, 600 site–species trends. Corrected/raw Brier 0.10177/0.25708, calibration error 0.02125/0.25708, regional change MAE 0.03508/0.08083. Genuine-loss precision 0.67708/0.39375 and recall 0.56522/0.54783, from 96/160 loss calls against 115 true declines. Threshold selection and scoring reuse these folds. BLIND truth was unavailable and was never accessed.
TESTS: Both clean and occupancy stages reported contract OK on ghost_v1 and ghost_fixture. Two occupancy runs had byte-identical Parquet files on both. python -m pytest -q --ignore=tests/vision --ignore=tests/audio gave 248 passed, 3 warnings in 55.04s.
NOT TESTED: Independent organiser holdout beyond the grouped CAL folds.
REVIEW FIRST: Fit truth access, site resampling, and the regional trend comparison.
DOCS UPDATED: Occupancy README and this entry.
CONTRACT: compliant. Clean code ran from a separate checkout and is absent from this branch.
DEPENDENCIES ADDED: None.
KNOWN ISSUES / RISKS: Corrected NORTH change overstates the decrease on held-out CAL.
TIME SPENT: Approximately 18 minutes across the file-verdict and occupancy work.
```

Preliminary organiser CAL changes, late minus early, in probability points:

| Region | Truth | Corrected | Raw |
|---|---:|---:|---:|
| CENTRAL | −8.50 | −10.03 | −3.00 |
| NORTH | −3.50 | −11.84 | −7.75 |
| SOUTH | −2.25 | −2.90 | +12.25 |

- Commands for the independent CAL comparison and chosen defaults were `python -m canopy.ghost.occupancy.validate_cal --config configs/ghost/ghost_v1.yaml --compare-score-bins 5` and the same command without `--compare-score-bins`. Aryan's evaluator was already visible on its branch by the time these organiser checks ran. The preliminary checks use an independent grouping and report.
- The team repository is `MassGethu/Echo`. Drafts [PR 29](https://github.com/MassGethu/Echo/pull/29) and [PR 30](https://github.com/MassGethu/Echo/pull/30) supersede the initial drafts on the personal remote. [PR 24](https://github.com/MassGethu/Echo/pull/24) remains open at `e629b9a`. No local robustness commits were pending. Rotation execution, refitting and E13–E16 reports remain unfinished on that branch.

- A separate checkout of Aryan's branch at `53ddf0a` ran `python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml --stages evaluate` with this occupancy package and reported `contract OK`. That run was an API integration check after threshold selection.

## Whole-file media verdicts

TASK: Audio clip consensus and strongest photo box
BRANCH: brain/file-verdict
STATUS: partial, local verification complete except real validation
WHAT CHANGED: Shared file fusion in `fusion_rows.py`, called by batch and upload. `decide.py` supplies an ambiguous verdict for an animal box without species evidence. Added audio, photo and batch/upload regressions.
HOW TO RUN: `python -m canopy.brain.fuse --config <config>` after decisions. Upload calls the same aggregation through `decide_upload`.
OUTPUTS: `fused.parquet`, one row per file with unit verdicts.
CHOICES: An unresolved KNOWN plurality is ambiguous. With no directly ambiguous clip, agreement on ambiguity has no unit confidence score and uses zero. Equal detector scores break by unit ID. Batch's existing optional ecological adjustment still applies to the selected unit's support.
RESULTS: Fixture tests cover 22 unfamiliar versus one known, ties, all noise, strongest animal box and batch/upload equality.
TESTS: `.venv-core/bin/python -m pytest -q tests/test_contract.py tests/brain`.
NOT TESTED: Nilgiris validation acceptance and known accuracy because the media artifacts are absent.
REVIEW FIRST: `canopy/brain/fusion_rows.py`.
DOCS UPDATED: Brain README and fusion docstrings.
CONTRACT: Fused and decision schemas preserved.
DEPENDENCIES ADDED: None.
KNOWN ISSUES / RISKS: PR 24 returned HTTP 404 and GitHub advertised no `brain/robustness` branch or PR 24 head. This checkout has no pending work on it.
TIME SPENT: See task history.

### Open questions

- Nilgiris validation artifacts and PR 24 may be in another checkout or remote.

### Whole-file verification update

- `python -m pytest -q tests/test_contract.py tests/brain` reported `76 passed, 1 skipped in 11.37s`. The first run with the unscored-box fallback failed an assertion that expected the box to be omitted. The updated regression confirms the strongest box can contribute an ambiguous verdict with zero confidence when it lacks species evidence.
- Draft PR 1 is open. GitHub returned HTTP 404 for PR 24 with the authenticated request. No pending robustness commits were available to push.

### Whole-file team handoff

[Team draft PR 29](https://github.com/MassGethu/Echo/pull/29) supersedes the initial draft on the personal remote. [PR 24](https://github.com/MassGethu/Echo/pull/24) is open on the team repository at `e629b9a`, with no local robustness commits pending. Rotation execution, refitting and E13–E16 reports are unfinished on that branch.

#### Open questions

- The team releases contain raw audio and vision weights. The manager's frozen Nilgiris validation decisions and photo detections were unavailable, so the reported trial rates were not independently reproduced. The file rule and its regressions did not use test splits.

## Ghost North bias and replay

Part A uses the five held-out site groups in `ghost_eval.json` (seed 42, 60 CAL sites, 2,400 matched site–species–wave rows). The cleaning findings show the same F2 rollout on all night visits in both North and Central at W2–W3, but North had 16–17% zero active-minute visits, against 10–14% in Central. The cleaned CAL detection rows with known active time show late audio effort around 30–31% of schedule in North and 84–87% in Central. Late camera effort was about 49–51% in North and 26–27% in Central. A single duration effect plus a modality intercept missed the difference in how effort translated into detections and false detections.

I screened firmware-by-time interactions, more false-detection covariates, and alternate effort terms in the same site folds. The firmware-by-time candidate alone changed the North trend only from −0.117 to −0.116. A modality-specific log active fraction in both observation models gave the best aggregate regional change error among the follow-up effort variants. It improves the North change without a region term in the observation models. The same folds were used for comparison and selection, so the results are preliminary.

| Held-out measure | Before | After | Reference or raw |
|---|---:|---:|---:|
| North W2 occupancy | 0.381 | 0.414 | reference 0.480 |
| North W3 occupancy | 0.350 | 0.392 | reference 0.455 |
| North late minus early | −0.117 | −0.073 | reference −0.035, raw −0.078 |
| Central late minus early | −0.100 | −0.105 | reference −0.085 |
| South late minus early | −0.030 | −0.033 | reference −0.023 |
| Regional change MAE | 0.0350 | 0.0226 | raw 0.0808 |
| CAL Brier | 0.1018 | 0.1004 | raw 0.2571 |

Ran `python -m canopy.ghost.occupancy.validate_cal --config configs/ghost/ghost_v1.yaml --folds-from artifacts/ghost_eval.before_north.json`. For the baseline, ran the same validator over main at `fbfc532` with the same clean tables and archived fold artifact. Reports are in the ignored `artifacts/ghost_v1_north_before.json` and `artifacts/ghost_v1_north_after.json`. The occupancy model tests passed (6 tests). North W2 and W3 are still underestimated by 0.066 and 0.063, respectively. The residual is disclosed in the README.

### Ghost replay handoff

```text
TASK: Ghost North bias and replay
BRANCH: brain/ghost-north
STATUS: done
WHAT CHANGED: detection.py models effort by modality in both observation states. validate_cal.py reads archived evaluator folds and reports wave means. replay.py applies the early survey design, and the occupancy stage writes the report.
HOW TO RUN: python -m canopy.ghost.run --config configs/ghost/ghost_v1.yaml
OUTPUTS: ghost_replay.json with 12 region–wave rows, alongside the three occupancy Parquet tables.
CHOICES: Restore mean early effort separately for each site and modality with F1 firmware. Keep the visit roster and recorded covariates. Combine the chance of any detection across visits within each occupancy state before mixing by posterior occupancy.
RESULTS: Held-out North results above. Organiser replay values below use all 120 sites and 10 species. The final evaluator used the same five held-out groups as the baseline.
TESTS: Full Ghost runner reported contract OK for clean, occupancy, plan and evaluate on both ghost_v1 and ghost_fixture. All 12 organiser replay rows matched the regional Parquet raw rates and adjusted values. A second run reproduced ghost_replay.json byte for byte.
NOT TESTED: Independent regional validation beyond the organiser CAL folds.
REVIEW FIRST: Effort terms and replay latent-state aggregation.
DOCS UPDATED: Occupancy README and this entry.
CONTRACT: compliant. The replay is an additional JSON artifact and the shared schemas are unchanged.
DEPENDENCIES ADDED: None.
KNOWN ISSUES / RISKS: North's corrected late occupancy remains below reference. The observed-minus-replay gap can include sampling and model error.
TIME SPENT: Approximately 8 minutes before final test and push.
```

| Region | Wave | Observed raw | Replay raw | Corrected | Corrected interval |
|---|---|---:|---:|---:|---|
| Central | W0 | 0.7075 | 0.7108 | 0.5502 | 0.5275–0.5750 |
| Central | W1 | 0.6875 | 0.6983 | 0.5490 | 0.5250–0.5816 |
| Central | W2 | 0.7000 | 0.6409 | 0.4391 | 0.4050–0.4750 |
| Central | W3 | 0.6375 | 0.6157 | 0.4120 | 0.3800–0.4475 |
| North | W0 | 0.6675 | 0.6780 | 0.4946 | 0.4725–0.5200 |
| North | W1 | 0.6725 | 0.6686 | 0.4930 | 0.4675–0.5250 |
| North | W2 | 0.5825 | 0.6307 | 0.4280 | 0.3950–0.4650 |
| North | W3 | 0.5525 | 0.5980 | 0.3835 | 0.3500–0.4225 |
| South | W0 | 0.6650 | 0.6991 | 0.5324 | 0.5125–0.5550 |
| South | W1 | 0.6825 | 0.6878 | 0.5304 | 0.5025–0.5625 |
| South | W2 | 0.8600 | 0.6885 | 0.5162 | 0.4875–0.5500 |
| South | W3 | 0.7950 | 0.6554 | 0.4831 | 0.4500–0.5150 |

The fixture check uses the raw generator and the clean stage. The initial test used the prebuilt artifact fixture, whose fully observed responses gave a small negative late gap in Central. On the cleaned raw fixture, the mean replay rate over W2–W3 exceeds the mean observed rate in both effort-halved regions. The early-period rates are close in all three regions. The regression uses paired waves because even the known fixture generator gives a North W2 reference expectation below that wave's sampled observed rate.

Final core verification with `.venv-core/bin/python -m pytest -q --ignore=tests/vision --ignore=tests/audio` returned `273 passed, 1 skipped, 3 warnings in 65.13s`. The warnings came from joblib core-count detection and the existing ingest audio-decoder fallback. The North model commit was pushed before the replay commit.

## Species-aware gate fitting

```text
TASK: Improve known and unfamiliar gate fitting
BRANCH: brain/gate-fit
STATUS: done
WHAT CHANGED: gates.py recognises low probability as unfamiliar evidence. thresholds.py counts species-correct known matches and scores finer probability and distance grids from cumulative counts. decide.py reads the known validation labels and publishes probability and distance trace entries and unfamiliar support.
HOW TO RUN: .venv-core/bin/python -m canopy.brain.decide --config configs/nilgiris.yaml --force
OUTPUTS: models/thresholds.json and decisions.parquet in the configured artifact directory.
CHOICES: Retained the separate per-space 0.20 held-out acceptance cap and the original quality and noise gate order. A known target with a wrong top species contributes to the known denominator and supplies no true positive. Inclusive distance ties preserve the known gate's priority.
RESULTS: See synthetic val and holdout_val comparison below. Nilgiris validation artifacts were unavailable in this checkout. The manager can rerun the comparison with the frozen Nilgiris predictions and validation split artifacts.
TESTS: .venv-core/bin/python -m pytest -q tests/brain tests/test_contract.py returned 83 passed. Eight small exhaustive scalar searches with ties and missing signals agreed with the cumulative-count optimiser.
NOT TESTED: Nilgiris validation gains or real-data fit runtime. No test or holdout_test results were opened for selection or comparison.
REVIEW FIRST: thresholds.py cumulative counts and gates.py unfamiliar rule.
DOCS UPDATED: Brain README and gate and fitting docstrings.
CONTRACT: The manager approved the gate meaning change. The table schemas are unchanged. An unfamiliar probability entry is added to the gate trace.
DEPENDENCIES ADDED: None.
KNOWN ISSUES / RISKS: Validation threshold search and scoring use the same validation inputs. The synthetic fixture is too small to predict how well the new rule will generalise.
TIME SPENT: Approximately 9 minutes including verification.
```

### Validation comparison

A shared synthetic fixture provided the same frozen predictions for main
(`aa915b6`) and this branch. The compare script called
`validation_thresholds`, applied each branch's `classify` to filtered
`val` and `holdout_val` rows, and computed the fraction of all known
validation units that were retained with the correct species. For each
fitted gate it selected the least restrictive MSP cutoff that met the
same observed held-out acceptance rate. Both methods used the same unit
counts. These measurements describe the synthetic fixture.

| Space | Known / held-out units | Held-out acceptance before / after | Correct species kept before / after | Matched MSP before / after |
|---|---:|---:|---:|---:|
| BioCLIP | 12 / 20 | 0% / 0% | 91.7% / 100% | 100% / 100% |
| DINOv2 | 12 / 20 | 0% / 5% | 91.7% / 100% | 100% / 100% |
| Perch | 24 / 40 | 0% / 0% | 100% / 100% | 100% / 100% |

The DINOv2 fixture gained one correct acceptance and admitted one additional
held-out unit. Both fits stayed within the cap. Fitted `p_min` moved from
0.6341 to 0.9794 for BioCLIP and from 0.9846 to 1.0000 when rounded to four
decimals for Perch. DINOv2 selected 0.6530 on both runs.

A timing run with NumPy seed 42 and 20,000 synthetic rows per space took
2.186 seconds with measured audio noise scores and 0.081 seconds for
photos. Held-out acceptance was 0.19525 and 0.19975, respectively.

Final core verification with `.venv-core/bin/python -m pytest -q --ignore=tests/vision --ignore=tests/audio` returned `282 passed, 1 skipped, 1 warning in 73.08s`. The warning came from joblib's physical core-count lookup.
## Audio robustness / E4, E11, degraded E3 and E8

Branch `brain/robustness` from `origin/main` at `a59afb9`, after verifying the merged few-shot commit. The evaluator reads §7.13 mix-test data in memory with frozen probes and thresholds. It keeps only rows with test-side provenance and leaves all mix files untouched. No test results influenced model or threshold choices.

E4 reports clip accuracy, safe outcomes and wrong-species outcomes for each target SNR. The baseline bypasses just the noise gate, and bootstrap draws resample original source recording groups. E11 compares the species accepted across windows with a single clip-level probe argmax. Its bootstrap groups are connected components of pairs sharing an original clip group. E3 lists degraded audio separately and records which kinds were present. Missing inputs produce unavailable entries with reasons.

E8 averages ten reproducible support draws equally, records the range for each rate and per-class recall, and continues excluding every support group from the query. BRN-07 is started with a five-rotation plan that fixes separate output locations and points at shared encoder vectors. Rotation execution, refitting and E13–E16 reports remain pending.

The synthetic mix fixture covered two target SNRs with two source groups each, and two overlap pairs linked into one component. It verified that both-source recall can exceed single-label argmax, that one dependent component receives no interval, that the evaluator leaves every mix file unchanged, and that consecutive runs write identical `eval.json` bytes. The fixture's frozen no-noise-gate baseline was also checked against the ordinary gate at the noisier level. Real Nilgiris and its coverage figures were not re-evaluated here.

- `.venv-core/bin/python -m pytest -q -p no:cacheprovider tests/evaluation tests/brain/test_brain_upload.py` → `10 passed` before adding the rotation and draw-averaging tests.
- `.venv-core/bin/python -m pytest -q --ignore tests/vision` → `239 passed in 34.69s`.
- `.venv-core/bin/python -m canopy.pipeline.run --config configs/smoke.yaml --available` → `Available stages finished; artifacts match the contract.` `.venv-core/bin/python -m canopy.common smoke` → `artifacts/smoke: contract OK`. The local smoke dataset lacks model environments and mix artifacts, so it exercised the unavailable-report path.
- Updated the evaluation README. No dependencies added. Review the split provenance checks, connected-pair bootstrap, and per-draw averaging first.

## Ooty Hacks judges’ slides

- **Branch/status:** `brain/slides` from `main` at `7e9f687`. Deck done.
- **Outputs:** `docs/slides/canopy.pptx` and `docs/slides/canopy.pdf`, nine slides, 935,236 bytes combined. Open the PowerPoint in Presenter View for the speaking cues and source notes.
- **Choices:** Used the Explorer palette and Arial for portability. Used the updated Ghost loss precision (79% on the README’s scale) from INT-08. The 74% at 4:20 in `demo.md` matches the earlier model. Kept the confidence baseline’s known-acceptance advantage explicit on slide 7.
- **Checks:** Reopened the editable deck, validated the native chart workbook and notes, and inspected all nine LibreOffice/Poppler renders. Cross-checked figures with `README.md`, `demo.md` and INT-07/08. `python -m pytest -q -p no:cacheprovider tests/test_contract.py` returned 38 passed, 1 skipped.
- **Review first:** Slides 7–8 and their sources. Models and metrics were not rerun. PowerPoint Presenter View and the live app handoff were not rehearsed. No code or schema changes. No dependencies added. About six minutes.
