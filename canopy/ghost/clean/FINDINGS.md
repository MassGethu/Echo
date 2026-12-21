# Ghost cleaning findings

Dataset: `ghost_v1`. Synthetic organiser data. Generated from clean tables; no BLIND truth read.

CENTRAL: late/early active-minute ratio 0.473, raw detection change -0.0298, CAL occupancy change -0.0850. NORTH: late/early active-minute ratio 0.545, raw detection change -0.0547, CAL occupancy change -0.0350. SOUTH: late/early active-minute ratio 1.044, raw detection change +0.0479, CAL occupancy change -0.0225. CAL detection when present is 0.2425 for F1 and 0.2941 for F2; the false-detection ratio F2/F1 is 2.283. At W2, lower effort in NORTH and CENTRAL suppresses detections while the F2 rollout in SOUTH and night visits elsewhere increases sensitivity and false detections. Their opposing effects can hide real losses and create apparent gains; raw rates cannot measure occupancy trends. Firmware comparisons are observational and confounded by region, time, effort and modality; truth statements describe CAL sites only.

## Early versus late

| region | early_minutes | early_raw | early_truth_CAL | late_minutes | late_raw | late_truth_CAL | minutes_ratio | raw_delta | truth_delta_CAL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CENTRAL | 107.9189 | 0.1641 | 0.5125 | 51.0908 | 0.1343 | 0.4275 | 0.4734 | -0.0298 | -0.0850 |
| NORTH | 108.3543 | 0.1537 | 0.5025 | 59.0474 | 0.0990 | 0.4675 | 0.5449 | -0.0547 | -0.0350 |
| SOUTH | 108.4584 | 0.1656 | 0.5475 | 113.2317 | 0.2134 | 0.5250 | 1.0440 | 0.0479 | -0.0225 |

## Effort and firmware by region and wave

| region | wave | n_surveys | active_n | mean_active | zero_share | f2_share |
| --- | --- | --- | --- | --- | --- | --- |
| CENTRAL | W0 | 480 | 475 | 108.3116 | 0.0316 | 0.0000 |
| CENTRAL | W1 | 480 | 475 | 107.5263 | 0.0316 | 0.0000 |
| CENTRAL | W2 | 480 | 474 | 52.8650 | 0.0970 | 0.3333 |
| CENTRAL | W3 | 480 | 473 | 49.3129 | 0.1353 | 0.3333 |
| NORTH | W0 | 480 | 469 | 105.7974 | 0.0490 | 0.0000 |
| NORTH | W1 | 480 | 471 | 110.9002 | 0.0297 | 0.0000 |
| NORTH | W2 | 480 | 475 | 58.6316 | 0.1642 | 0.3333 |
| NORTH | W3 | 480 | 474 | 59.4641 | 0.1709 | 0.3333 |
| SOUTH | W0 | 480 | 467 | 109.4475 | 0.0364 | 0.0000 |
| SOUTH | W1 | 480 | 471 | 107.4777 | 0.0658 | 0.0000 |
| SOUTH | W2 | 480 | 472 | 113.6674 | 0.0678 | 1.0000 |
| SOUTH | W3 | 480 | 473 | 112.7970 | 0.0571 | 1.0000 |

Zero share uses surveys with known active minutes. F2 share uses all surveys.

## Firmware by time of day

| region | wave | time_of_day | n | f2_share |
| --- | --- | --- | --- | --- |
| CENTRAL | W0 | dawn | 160 | 0.0000 |
| CENTRAL | W0 | day | 160 | 0.0000 |
| CENTRAL | W0 | night | 160 | 0.0000 |
| CENTRAL | W1 | dawn | 160 | 0.0000 |
| CENTRAL | W1 | day | 160 | 0.0000 |
| CENTRAL | W1 | night | 160 | 0.0000 |
| CENTRAL | W2 | dawn | 160 | 0.0000 |
| CENTRAL | W2 | day | 160 | 0.0000 |
| CENTRAL | W2 | night | 160 | 1.0000 |
| CENTRAL | W3 | dawn | 160 | 0.0000 |
| CENTRAL | W3 | day | 160 | 0.0000 |
| CENTRAL | W3 | night | 160 | 1.0000 |
| NORTH | W0 | dawn | 160 | 0.0000 |
| NORTH | W0 | day | 160 | 0.0000 |
| NORTH | W0 | night | 160 | 0.0000 |
| NORTH | W1 | dawn | 160 | 0.0000 |
| NORTH | W1 | day | 160 | 0.0000 |
| NORTH | W1 | night | 160 | 0.0000 |
| NORTH | W2 | dawn | 160 | 0.0000 |
| NORTH | W2 | day | 160 | 0.0000 |
| NORTH | W2 | night | 160 | 1.0000 |
| NORTH | W3 | dawn | 160 | 0.0000 |
| NORTH | W3 | day | 160 | 0.0000 |
| NORTH | W3 | night | 160 | 1.0000 |
| SOUTH | W0 | dawn | 160 | 0.0000 |
| SOUTH | W0 | day | 160 | 0.0000 |
| SOUTH | W0 | night | 160 | 0.0000 |
| SOUTH | W1 | dawn | 160 | 0.0000 |
| SOUTH | W1 | day | 160 | 0.0000 |
| SOUTH | W1 | night | 160 | 0.0000 |
| SOUTH | W2 | dawn | 160 | 1.0000 |
| SOUTH | W2 | day | 160 | 1.0000 |
| SOUTH | W2 | night | 160 | 1.0000 |
| SOUTH | W3 | dawn | 160 | 1.0000 |
| SOUTH | W3 | day | 160 | 1.0000 |
| SOUTH | W3 | night | 160 | 1.0000 |

## Raw detector rates

| region | wave | n_rows | observed_n | raw_detection_rate |
| --- | --- | --- | --- | --- |
| CENTRAL | W0 | 4800 | 4622 | 0.1737 |
| CENTRAL | W1 | 4800 | 4627 | 0.1545 |
| CENTRAL | W2 | 4800 | 4314 | 0.1467 |
| CENTRAL | W3 | 4800 | 4138 | 0.1213 |
| NORTH | W0 | 4800 | 4542 | 0.1638 |
| NORTH | W1 | 4800 | 4636 | 0.1439 |
| NORTH | W2 | 4800 | 4011 | 0.1047 |
| NORTH | W3 | 4800 | 3976 | 0.0933 |
| SOUTH | W0 | 4800 | 4604 | 0.1744 |
| SOUTH | W1 | 4800 | 4461 | 0.1565 |
| SOUTH | W2 | 4800 | 4451 | 0.2294 |
| SOUTH | W3 | 4800 | 4516 | 0.1977 |

Rates exclude null detector outputs; n_rows includes them. Missing detector rows are not fabricated.

## Surveys with no detector rows

| region | wave | surveys_without_detector_rows |
| --- | --- | --- |


## CAL occupancy

| region | wave | n_truth | true_occupancy |
| --- | --- | --- | --- |
| CENTRAL | W0 | 200 | 0.5100 |
| CENTRAL | W1 | 200 | 0.5150 |
| CENTRAL | W2 | 200 | 0.4400 |
| CENTRAL | W3 | 200 | 0.4150 |
| NORTH | W0 | 200 | 0.5000 |
| NORTH | W1 | 200 | 0.5050 |
| NORTH | W2 | 200 | 0.4800 |
| NORTH | W3 | 200 | 0.4550 |
| SOUTH | W0 | 200 | 0.5400 |
| SOUTH | W1 | 200 | 0.5550 |
| SOUTH | W2 | 200 | 0.5250 |
| SOUTH | W3 | 200 | 0.5250 |

Occupancy is counted once per site, species and wave, independently of survey effort.

## CAL detector performance by firmware and modality

| region | wave | firmware | modality | truth_n | true_occupancy | present_n | detection_when_present | absent_n | false_detection_when_absent |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CENTRAL | W0 | F1 | audio | 200 | 0.5100 | 586 | 0.3567 | 568 | 0.0440 |
| CENTRAL | W0 | F1 | camera | 200 | 0.5100 | 602 | 0.1960 | 581 | 0.0482 |
| CENTRAL | W1 | F1 | audio | 200 | 0.5150 | 592 | 0.3277 | 561 | 0.0303 |
| CENTRAL | W1 | F1 | camera | 200 | 0.5150 | 595 | 0.2118 | 551 | 0.0363 |
| CENTRAL | W2 | F1 | audio | 200 | 0.4400 | 335 | 0.3463 | 431 | 0.0696 |
| CENTRAL | W2 | F1 | camera | 200 | 0.4400 | 321 | 0.0748 | 404 | 0.0371 |
| CENTRAL | W2 | F2 | audio | 200 | 0.4400 | 157 | 0.5032 | 202 | 0.0693 |
| CENTRAL | W2 | F2 | camera | 200 | 0.4400 | 136 | 0.1103 | 171 | 0.0643 |
| CENTRAL | W3 | F1 | audio | 200 | 0.4150 | 310 | 0.3065 | 436 | 0.0390 |
| CENTRAL | W3 | F1 | camera | 200 | 0.4150 | 256 | 0.0703 | 350 | 0.0257 |
| CENTRAL | W3 | F2 | audio | 200 | 0.4150 | 157 | 0.3567 | 220 | 0.1000 |
| CENTRAL | W3 | F2 | camera | 200 | 0.4150 | 143 | 0.1049 | 207 | 0.0773 |
| NORTH | W0 | F1 | audio | 200 | 0.5000 | 551 | 0.3721 | 563 | 0.0231 |
| NORTH | W0 | F1 | camera | 200 | 0.5000 | 580 | 0.2086 | 575 | 0.0365 |
| NORTH | W1 | F1 | audio | 200 | 0.5050 | 573 | 0.2810 | 571 | 0.0280 |
| NORTH | W1 | F1 | camera | 200 | 0.5050 | 583 | 0.1990 | 580 | 0.0448 |
| NORTH | W2 | F1 | audio | 200 | 0.4800 | 305 | 0.1541 | 333 | 0.0210 |
| NORTH | W2 | F1 | camera | 200 | 0.4800 | 329 | 0.1489 | 360 | 0.0306 |
| NORTH | W2 | F2 | audio | 200 | 0.4800 | 172 | 0.1919 | 186 | 0.0914 |
| NORTH | W2 | F2 | camera | 200 | 0.4800 | 172 | 0.2035 | 198 | 0.0404 |
| NORTH | W3 | F1 | audio | 200 | 0.4550 | 298 | 0.0906 | 350 | 0.0457 |
| NORTH | W3 | F1 | camera | 200 | 0.4550 | 317 | 0.1293 | 382 | 0.0393 |
| NORTH | W3 | F2 | audio | 200 | 0.4550 | 138 | 0.1957 | 190 | 0.0737 |
| NORTH | W3 | F2 | camera | 200 | 0.4550 | 171 | 0.2105 | 199 | 0.1106 |
| SOUTH | W0 | F1 | audio | 200 | 0.5400 | 620 | 0.3790 | 521 | 0.0269 |
| SOUTH | W0 | F1 | camera | 200 | 0.5400 | 620 | 0.2177 | 532 | 0.0357 |
| SOUTH | W1 | F1 | audio | 200 | 0.5550 | 602 | 0.2741 | 472 | 0.0508 |
| SOUTH | W1 | F1 | camera | 200 | 0.5550 | 617 | 0.2010 | 493 | 0.0588 |
| SOUTH | W2 | F2 | audio | 200 | 0.5250 | 570 | 0.3895 | 524 | 0.0859 |
| SOUTH | W2 | F2 | camera | 200 | 0.5250 | 598 | 0.3278 | 533 | 0.1013 |
| SOUTH | W3 | F2 | audio | 200 | 0.5250 | 596 | 0.3154 | 532 | 0.0996 |
| SOUTH | W3 | F2 | camera | 200 | 0.5250 | 594 | 0.2660 | 551 | 0.0944 |

Occupancy uses distinct CAL site/species/wave keys surveyed by that firmware and modality (truth_n), including surveys with no detector rows. Detector-rate denominators are non-null outputs with present/absent CAL truth; missing outputs are excluded.

## Pooled CAL firmware comparison

| firmware | present_n | detection_when_present | absent_n | false_detection_when_absent |
| --- | --- | --- | --- | --- |
| F1 | 9592 | 0.2425 | 9614 | 0.0387 |
| F2 | 3604 | 0.2941 | 3713 | 0.0883 |

## Missingness

| table | region | wave | column | n | missing_n | missing_share |
| --- | --- | --- | --- | --- | --- | --- |
| ghost_sites | CENTRAL | ALL | site_id | 40 | 0 | 0.0000 |
| ghost_sites | CENTRAL | ALL | site_set | 40 | 0 | 0.0000 |
| ghost_sites | CENTRAL | ALL | elevation_m | 40 | 0 | 0.0000 |
| ghost_sites | CENTRAL | ALL | initial_canopy | 40 | 0 | 0.0000 |
| ghost_sites | CENTRAL | ALL | initial_isolation | 40 | 0 | 0.0000 |
| ghost_sites | CENTRAL | ALL | audit_cost | 40 | 0 | 0.0000 |
| ghost_sites | NORTH | ALL | site_id | 40 | 0 | 0.0000 |
| ghost_sites | NORTH | ALL | site_set | 40 | 0 | 0.0000 |
| ghost_sites | NORTH | ALL | elevation_m | 40 | 0 | 0.0000 |
| ghost_sites | NORTH | ALL | initial_canopy | 40 | 0 | 0.0000 |
| ghost_sites | NORTH | ALL | initial_isolation | 40 | 0 | 0.0000 |
| ghost_sites | NORTH | ALL | audit_cost | 40 | 0 | 0.0000 |
| ghost_sites | SOUTH | ALL | site_id | 40 | 0 | 0.0000 |
| ghost_sites | SOUTH | ALL | site_set | 40 | 0 | 0.0000 |
| ghost_sites | SOUTH | ALL | elevation_m | 40 | 0 | 0.0000 |
| ghost_sites | SOUTH | ALL | initial_canopy | 40 | 0 | 0.0000 |
| ghost_sites | SOUTH | ALL | initial_isolation | 40 | 0 | 0.0000 |
| ghost_sites | SOUTH | ALL | audit_cost | 40 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W0 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W0 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W0 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W0 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W0 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W0 | active_minutes | 480 | 5 | 0.0104 |
| ghost_surveys | CENTRAL | W0 | effort_fraction | 480 | 5 | 0.0104 |
| ghost_surveys | CENTRAL | W0 | noise_index | 480 | 17 | 0.0354 |
| ghost_surveys | CENTRAL | W0 | obstruction_index | 480 | 13 | 0.0271 |
| ghost_surveys | CENTRAL | W0 | rain_index | 480 | 16 | 0.0333 |
| ghost_surveys | CENTRAL | W0 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W0 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W1 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W1 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W1 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W1 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W1 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W1 | active_minutes | 480 | 5 | 0.0104 |
| ghost_surveys | CENTRAL | W1 | effort_fraction | 480 | 5 | 0.0104 |
| ghost_surveys | CENTRAL | W1 | noise_index | 480 | 17 | 0.0354 |
| ghost_surveys | CENTRAL | W1 | obstruction_index | 480 | 22 | 0.0458 |
| ghost_surveys | CENTRAL | W1 | rain_index | 480 | 21 | 0.0437 |
| ghost_surveys | CENTRAL | W1 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W1 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W2 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W2 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W2 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W2 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W2 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W2 | active_minutes | 480 | 6 | 0.0125 |
| ghost_surveys | CENTRAL | W2 | effort_fraction | 480 | 6 | 0.0125 |
| ghost_surveys | CENTRAL | W2 | noise_index | 480 | 9 | 0.0187 |
| ghost_surveys | CENTRAL | W2 | obstruction_index | 480 | 16 | 0.0333 |
| ghost_surveys | CENTRAL | W2 | rain_index | 480 | 9 | 0.0187 |
| ghost_surveys | CENTRAL | W2 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W2 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W3 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W3 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W3 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W3 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W3 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W3 | active_minutes | 480 | 7 | 0.0146 |
| ghost_surveys | CENTRAL | W3 | effort_fraction | 480 | 7 | 0.0146 |
| ghost_surveys | CENTRAL | W3 | noise_index | 480 | 10 | 0.0208 |
| ghost_surveys | CENTRAL | W3 | obstruction_index | 480 | 18 | 0.0375 |
| ghost_surveys | CENTRAL | W3 | rain_index | 480 | 15 | 0.0312 |
| ghost_surveys | CENTRAL | W3 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | CENTRAL | W3 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W0 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W0 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W0 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W0 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W0 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W0 | active_minutes | 480 | 11 | 0.0229 |
| ghost_surveys | NORTH | W0 | effort_fraction | 480 | 11 | 0.0229 |
| ghost_surveys | NORTH | W0 | noise_index | 480 | 13 | 0.0271 |
| ghost_surveys | NORTH | W0 | obstruction_index | 480 | 22 | 0.0458 |
| ghost_surveys | NORTH | W0 | rain_index | 480 | 13 | 0.0271 |
| ghost_surveys | NORTH | W0 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W0 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W1 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W1 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W1 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W1 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W1 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W1 | active_minutes | 480 | 9 | 0.0187 |
| ghost_surveys | NORTH | W1 | effort_fraction | 480 | 9 | 0.0187 |
| ghost_surveys | NORTH | W1 | noise_index | 480 | 10 | 0.0208 |
| ghost_surveys | NORTH | W1 | obstruction_index | 480 | 12 | 0.0250 |
| ghost_surveys | NORTH | W1 | rain_index | 480 | 11 | 0.0229 |
| ghost_surveys | NORTH | W1 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W1 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W2 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W2 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W2 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W2 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W2 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W2 | active_minutes | 480 | 5 | 0.0104 |
| ghost_surveys | NORTH | W2 | effort_fraction | 480 | 5 | 0.0104 |
| ghost_surveys | NORTH | W2 | noise_index | 480 | 12 | 0.0250 |
| ghost_surveys | NORTH | W2 | obstruction_index | 480 | 13 | 0.0271 |
| ghost_surveys | NORTH | W2 | rain_index | 480 | 11 | 0.0229 |
| ghost_surveys | NORTH | W2 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W2 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W3 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W3 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W3 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W3 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W3 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W3 | active_minutes | 480 | 6 | 0.0125 |
| ghost_surveys | NORTH | W3 | effort_fraction | 480 | 6 | 0.0125 |
| ghost_surveys | NORTH | W3 | noise_index | 480 | 21 | 0.0437 |
| ghost_surveys | NORTH | W3 | obstruction_index | 480 | 18 | 0.0375 |
| ghost_surveys | NORTH | W3 | rain_index | 480 | 14 | 0.0292 |
| ghost_surveys | NORTH | W3 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | NORTH | W3 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W0 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W0 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W0 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W0 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W0 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W0 | active_minutes | 480 | 13 | 0.0271 |
| ghost_surveys | SOUTH | W0 | effort_fraction | 480 | 13 | 0.0271 |
| ghost_surveys | SOUTH | W0 | noise_index | 480 | 16 | 0.0333 |
| ghost_surveys | SOUTH | W0 | obstruction_index | 480 | 11 | 0.0229 |
| ghost_surveys | SOUTH | W0 | rain_index | 480 | 11 | 0.0229 |
| ghost_surveys | SOUTH | W0 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W0 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W1 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W1 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W1 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W1 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W1 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W1 | active_minutes | 480 | 9 | 0.0187 |
| ghost_surveys | SOUTH | W1 | effort_fraction | 480 | 9 | 0.0187 |
| ghost_surveys | SOUTH | W1 | noise_index | 480 | 16 | 0.0333 |
| ghost_surveys | SOUTH | W1 | obstruction_index | 480 | 17 | 0.0354 |
| ghost_surveys | SOUTH | W1 | rain_index | 480 | 20 | 0.0417 |
| ghost_surveys | SOUTH | W1 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W1 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W2 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W2 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W2 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W2 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W2 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W2 | active_minutes | 480 | 8 | 0.0167 |
| ghost_surveys | SOUTH | W2 | effort_fraction | 480 | 8 | 0.0167 |
| ghost_surveys | SOUTH | W2 | noise_index | 480 | 12 | 0.0250 |
| ghost_surveys | SOUTH | W2 | obstruction_index | 480 | 14 | 0.0292 |
| ghost_surveys | SOUTH | W2 | rain_index | 480 | 9 | 0.0187 |
| ghost_surveys | SOUTH | W2 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W2 | time_of_day | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W3 | survey_id | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W3 | site_id | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W3 | replicate | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W3 | modality | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W3 | scheduled_minutes | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W3 | active_minutes | 480 | 7 | 0.0146 |
| ghost_surveys | SOUTH | W3 | effort_fraction | 480 | 7 | 0.0146 |
| ghost_surveys | SOUTH | W3 | noise_index | 480 | 13 | 0.0271 |
| ghost_surveys | SOUTH | W3 | obstruction_index | 480 | 16 | 0.0333 |
| ghost_surveys | SOUTH | W3 | rain_index | 480 | 23 | 0.0479 |
| ghost_surveys | SOUTH | W3 | firmware | 480 | 0 | 0.0000 |
| ghost_surveys | SOUTH | W3 | time_of_day | 480 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W0 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W0 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W0 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W0 | detected | 4800 | 178 | 0.0371 |
| ghost_detections | CENTRAL | W0 | model_score | 4800 | 219 | 0.0456 |
| ghost_detections | CENTRAL | W0 | event_count | 4800 | 179 | 0.0373 |
| ghost_detections | CENTRAL | W1 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W1 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W1 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W1 | detected | 4800 | 173 | 0.0360 |
| ghost_detections | CENTRAL | W1 | model_score | 4800 | 226 | 0.0471 |
| ghost_detections | CENTRAL | W1 | event_count | 4800 | 192 | 0.0400 |
| ghost_detections | CENTRAL | W2 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W2 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W2 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W2 | detected | 4800 | 486 | 0.1013 |
| ghost_detections | CENTRAL | W2 | model_score | 4800 | 527 | 0.1098 |
| ghost_detections | CENTRAL | W2 | event_count | 4800 | 495 | 0.1031 |
| ghost_detections | CENTRAL | W3 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W3 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W3 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | CENTRAL | W3 | detected | 4800 | 662 | 0.1379 |
| ghost_detections | CENTRAL | W3 | model_score | 4800 | 710 | 0.1479 |
| ghost_detections | CENTRAL | W3 | event_count | 4800 | 681 | 0.1419 |
| ghost_detections | NORTH | W0 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W0 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W0 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W0 | detected | 4800 | 258 | 0.0537 |
| ghost_detections | NORTH | W0 | model_score | 4800 | 287 | 0.0598 |
| ghost_detections | NORTH | W0 | event_count | 4800 | 266 | 0.0554 |
| ghost_detections | NORTH | W1 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W1 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W1 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W1 | detected | 4800 | 164 | 0.0342 |
| ghost_detections | NORTH | W1 | model_score | 4800 | 217 | 0.0452 |
| ghost_detections | NORTH | W1 | event_count | 4800 | 174 | 0.0362 |
| ghost_detections | NORTH | W2 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W2 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W2 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W2 | detected | 4800 | 789 | 0.1644 |
| ghost_detections | NORTH | W2 | model_score | 4800 | 839 | 0.1748 |
| ghost_detections | NORTH | W2 | event_count | 4800 | 807 | 0.1681 |
| ghost_detections | NORTH | W3 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W3 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W3 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | NORTH | W3 | detected | 4800 | 824 | 0.1717 |
| ghost_detections | NORTH | W3 | model_score | 4800 | 878 | 0.1829 |
| ghost_detections | NORTH | W3 | event_count | 4800 | 832 | 0.1733 |
| ghost_detections | SOUTH | W0 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W0 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W0 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W0 | detected | 4800 | 196 | 0.0408 |
| ghost_detections | SOUTH | W0 | model_score | 4800 | 254 | 0.0529 |
| ghost_detections | SOUTH | W0 | event_count | 4800 | 201 | 0.0419 |
| ghost_detections | SOUTH | W1 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W1 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W1 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W1 | detected | 4800 | 339 | 0.0706 |
| ghost_detections | SOUTH | W1 | model_score | 4800 | 395 | 0.0823 |
| ghost_detections | SOUTH | W1 | event_count | 4800 | 338 | 0.0704 |
| ghost_detections | SOUTH | W2 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W2 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W2 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W2 | detected | 4800 | 349 | 0.0727 |
| ghost_detections | SOUTH | W2 | model_score | 4800 | 379 | 0.0790 |
| ghost_detections | SOUTH | W2 | event_count | 4800 | 352 | 0.0733 |
| ghost_detections | SOUTH | W3 | survey_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W3 | site_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W3 | species_id | 4800 | 0 | 0.0000 |
| ghost_detections | SOUTH | W3 | detected | 4800 | 284 | 0.0592 |
| ghost_detections | SOUTH | W3 | model_score | 4800 | 342 | 0.0712 |
| ghost_detections | SOUTH | W3 | event_count | 4800 | 313 | 0.0652 |
| ghost_habitat | CENTRAL | W0 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | CENTRAL | W0 | canopy_fraction | 40 | 0 | 0.0000 |
| ghost_habitat | CENTRAL | W0 | fragmentation | 40 | 0 | 0.0000 |
| ghost_habitat | CENTRAL | W0 | disturbance_index | 40 | 1 | 0.0250 |
| ghost_habitat | CENTRAL | W0 | water_availability | 40 | 4 | 0.1000 |
| ghost_habitat | CENTRAL | W1 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | CENTRAL | W1 | canopy_fraction | 40 | 1 | 0.0250 |
| ghost_habitat | CENTRAL | W1 | fragmentation | 40 | 1 | 0.0250 |
| ghost_habitat | CENTRAL | W1 | disturbance_index | 40 | 1 | 0.0250 |
| ghost_habitat | CENTRAL | W1 | water_availability | 40 | 1 | 0.0250 |
| ghost_habitat | CENTRAL | W2 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | CENTRAL | W2 | canopy_fraction | 40 | 1 | 0.0250 |
| ghost_habitat | CENTRAL | W2 | fragmentation | 40 | 1 | 0.0250 |
| ghost_habitat | CENTRAL | W2 | disturbance_index | 40 | 1 | 0.0250 |
| ghost_habitat | CENTRAL | W2 | water_availability | 40 | 3 | 0.0750 |
| ghost_habitat | CENTRAL | W3 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | CENTRAL | W3 | canopy_fraction | 40 | 2 | 0.0500 |
| ghost_habitat | CENTRAL | W3 | fragmentation | 40 | 3 | 0.0750 |
| ghost_habitat | CENTRAL | W3 | disturbance_index | 40 | 0 | 0.0000 |
| ghost_habitat | CENTRAL | W3 | water_availability | 40 | 1 | 0.0250 |
| ghost_habitat | NORTH | W0 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | NORTH | W0 | canopy_fraction | 40 | 1 | 0.0250 |
| ghost_habitat | NORTH | W0 | fragmentation | 40 | 1 | 0.0250 |
| ghost_habitat | NORTH | W0 | disturbance_index | 40 | 1 | 0.0250 |
| ghost_habitat | NORTH | W0 | water_availability | 40 | 2 | 0.0500 |
| ghost_habitat | NORTH | W1 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | NORTH | W1 | canopy_fraction | 40 | 0 | 0.0000 |
| ghost_habitat | NORTH | W1 | fragmentation | 40 | 1 | 0.0250 |
| ghost_habitat | NORTH | W1 | disturbance_index | 40 | 3 | 0.0750 |
| ghost_habitat | NORTH | W1 | water_availability | 40 | 2 | 0.0500 |
| ghost_habitat | NORTH | W2 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | NORTH | W2 | canopy_fraction | 40 | 2 | 0.0500 |
| ghost_habitat | NORTH | W2 | fragmentation | 40 | 3 | 0.0750 |
| ghost_habitat | NORTH | W2 | disturbance_index | 40 | 1 | 0.0250 |
| ghost_habitat | NORTH | W2 | water_availability | 40 | 3 | 0.0750 |
| ghost_habitat | NORTH | W3 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | NORTH | W3 | canopy_fraction | 40 | 1 | 0.0250 |
| ghost_habitat | NORTH | W3 | fragmentation | 40 | 2 | 0.0500 |
| ghost_habitat | NORTH | W3 | disturbance_index | 40 | 3 | 0.0750 |
| ghost_habitat | NORTH | W3 | water_availability | 40 | 0 | 0.0000 |
| ghost_habitat | SOUTH | W0 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | SOUTH | W0 | canopy_fraction | 40 | 1 | 0.0250 |
| ghost_habitat | SOUTH | W0 | fragmentation | 40 | 1 | 0.0250 |
| ghost_habitat | SOUTH | W0 | disturbance_index | 40 | 1 | 0.0250 |
| ghost_habitat | SOUTH | W0 | water_availability | 40 | 2 | 0.0500 |
| ghost_habitat | SOUTH | W1 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | SOUTH | W1 | canopy_fraction | 40 | 0 | 0.0000 |
| ghost_habitat | SOUTH | W1 | fragmentation | 40 | 0 | 0.0000 |
| ghost_habitat | SOUTH | W1 | disturbance_index | 40 | 1 | 0.0250 |
| ghost_habitat | SOUTH | W1 | water_availability | 40 | 1 | 0.0250 |
| ghost_habitat | SOUTH | W2 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | SOUTH | W2 | canopy_fraction | 40 | 1 | 0.0250 |
| ghost_habitat | SOUTH | W2 | fragmentation | 40 | 0 | 0.0000 |
| ghost_habitat | SOUTH | W2 | disturbance_index | 40 | 1 | 0.0250 |
| ghost_habitat | SOUTH | W2 | water_availability | 40 | 1 | 0.0250 |
| ghost_habitat | SOUTH | W3 | site_id | 40 | 0 | 0.0000 |
| ghost_habitat | SOUTH | W3 | canopy_fraction | 40 | 0 | 0.0000 |
| ghost_habitat | SOUTH | W3 | fragmentation | 40 | 1 | 0.0250 |
| ghost_habitat | SOUTH | W3 | disturbance_index | 40 | 1 | 0.0250 |
| ghost_habitat | SOUTH | W3 | water_availability | 40 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W0 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W0 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W0 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W1 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W1 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W1 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W2 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W2 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W2 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W3 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W3 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | CENTRAL | W3 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W0 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W0 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W0 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W1 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W1 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W1 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W2 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W2 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W2 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W3 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W3 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | NORTH | W3 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W0 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W0 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W0 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W1 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W1 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W1 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W2 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W2 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W2 | occupied | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W3 | site_id | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W3 | species_id | 200 | 0 | 0.0000 |
| ghost_truth | SOUTH | W3 | occupied | 200 | 0 | 0.0000 |

Missingness lists every column by available region and wave; all-zero missing counts are retained. Species has no region or wave.
