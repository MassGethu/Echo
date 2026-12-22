"""BRN-03 category and trace checks using explicit fixture thresholds."""

from dataclasses import replace

import pytest

from canopy.brain.gates import Evidence, Thresholds, classify
from canopy.brain.thresholds import ValidationCase, fit_msp_cutoff, fit_thresholds


@pytest.mark.parametrize(("evidence", "category"), [
    (Evidence(0.9, 0.1, 0.9, 0.7, 0.1), "KNOWN"),
    (Evidence(0.9, 0.1, 0.9, 0.7, 0.7), "UNFAMILIAR"),
    (Evidence(0.9, 0.9, 0.9, 0.7, 0.1), "NOISE"),
    (Evidence(0.1, 0.9, 0.9, 0.7, 0.1), "AMBIGUOUS"),
    (Evidence(None, detection="empty"), "NOISE"),
    (Evidence(0.9, 0.4, 0.9, 0.7, 0.7), "AMBIGUOUS"),
])
def test_category_and_trace(evidence, category):
    thresholds = Thresholds(0.5, 0.8, 0.2, 0.7, 0.3, 0.2, 0.6)
    verdict = classify(evidence, thresholds)
    assert verdict.category == category
    assert verdict.reason and verdict.trace
    assert all(set(gate) == {"gate", "value", "threshold", "passed"} for gate in verdict.trace)


def _validation_cases():
    return [
        ValidationCase(Evidence(0.9, 0.1, 0.9, 0.7, 0.1), "val", "KNOWN", species_correct=True),
        ValidationCase(Evidence(0.9, 0.1, 0.9, 0.7, 0.8), "holdout_val", "UNFAMILIAR"),
        ValidationCase(Evidence(0.9, 0.9), "val", "NOISE"),
        ValidationCase(Evidence(0.1, 0.1), "val", "AMBIGUOUS"),
        ValidationCase(Evidence(0.9, 0.4), "val", "AMBIGUOUS"),
    ]


def test_validation_fit_uses_distance_even_when_known_and_unfamiliar_scores_match():
    cases = _validation_cases()
    result = fit_thresholds(cases, max_false_acceptance=0)
    assert result.holdout_false_acceptance == 0
    assert result.macro_f1 == 1
    assert [classify(row.evidence, result.thresholds).category for row in cases] == [
        row.category for row in cases
    ]
    unfamiliar = classify(cases[1].evidence, result.thresholds)
    assert any(gate["gate"] == "known_distance" and not gate["passed"] for gate in unfamiliar.trace)


@pytest.mark.parametrize("all_null", [False, True])
def test_vectorised_fit_matches_classifier_with_unmeasured_noise(all_null):
    cases = _validation_cases()
    if all_null:
        cases = [replace(case, evidence=replace(case.evidence, noise_prob=None)) for case in cases[:2]]
    else:
        cases[0] = replace(cases[0], evidence=replace(cases[0].evidence, noise_prob=None))
    result = fit_thresholds(cases, max_false_acceptance=0)
    verdicts = [classify(case.evidence, result.thresholds) for case in cases]
    assert [verdict.category for verdict in verdicts] == [case.category for case in cases]
    assert result.macro_f1 == (0.5 if all_null else 1.0)
    trace = {row["gate"]: row for row in verdicts[0].trace}
    assert trace["noise_high"]["passed"] is None
    assert trace["biological_evidence"]["passed"] is None


@pytest.mark.parametrize("split", ["train", "test", "holdout_test"])
def test_gate_fit_rejects_non_validation_cases(split):
    cases = _validation_cases()
    with pytest.raises(ValueError, match="only val and holdout_val"):
        fit_thresholds([*cases, ValidationCase(cases[0].evidence, split, "KNOWN")])


def test_noise_search_can_separate_unknowns_below_the_noise_band():
    cases = [ValidationCase(Evidence(.9, .03 + i * .0001, .9, .8, .1), "val", "KNOWN", species_correct=True) for i in range(30)]
    cases += [ValidationCase(Evidence(.9, .10 + i * .00025, .9, .8, .8), "holdout_val", "UNFAMILIAR")
              for i in range(80)]
    cases += [ValidationCase(Evidence(.9, .93 + i * .003, .9, .8, .8), "val", "NOISE") for i in range(20)]
    fitted = fit_thresholds(cases)
    assert .12 < fitted.thresholds.noise_hi <= .93
    assert fitted.holdout_false_acceptance == 0
    assert fitted.macro_f1 == .75  # no ambiguous examples in this fixture
    assert all(classify(case.evidence, fitted.thresholds).category == case.category for case in cases)


def test_msp_baseline_fits_its_own_cutoff_when_the_gate_probability_is_low():
    known = [.26, .91, .95]
    unfamiliar = [.71, .76, .80, .90, .90]
    cases = [ValidationCase(Evidence(.9, .05, p, .24, .1), "val", "KNOWN", species_correct=True) for p in known]
    cases += [ValidationCase(Evidence(.9, .05, p, .24, .8), "holdout_val", "UNFAMILIAR") for p in unfamiliar]
    gate = fit_thresholds(cases).thresholds
    cutoff = fit_msp_cutoff(cases)
    assert gate.p_min == .26
    assert cutoff > .90
    assert sum(score >= cutoff for score in unfamiliar) / len(unfamiliar) <= .20
    assert sum(score >= cutoff for score in known) == 2


def test_low_classifier_probability_is_novelty_evidence_for_a_near_unit():
    thresholds = Thresholds(.5, .8, .2, .7, .3, .2, .6)
    verdict = classify(Evidence(.9, top_prob=.4, margin=.35, knn_dist=.1), thresholds)
    trace = {row["gate"]: row["passed"] for row in verdict.trace}
    assert verdict.category == "UNFAMILIAR"
    assert "probability" in verdict.reason
    assert trace["known_distance"] and trace["unfamiliar_probability"]
    assert not trace["unfamiliar_distance"]

    conflicted = classify(Evidence(.9, top_prob=.8, margin=.1, knn_dist=.15), thresholds)
    assert conflicted.category == "AMBIGUOUS"
    assert classify(Evidence(.9, knn_dist=.15), thresholds).category == "AMBIGUOUS"


def test_fit_does_not_reward_known_with_the_wrong_species():
    correct = ValidationCase(Evidence(.9, top_prob=.9, margin=.5, knn_dist=.1),
                             "val", "KNOWN", species_correct=True)
    wrong = ValidationCase(Evidence(.9, top_prob=.9, margin=.5, knn_dist=.4),
                           "val", "KNOWN", species_correct=False)
    withheld = ValidationCase(Evidence(.9, top_prob=.3, margin=.2, knn_dist=.8),
                              "holdout_val", "UNFAMILIAR")

    only_correct = fit_thresholds([correct, replace(wrong, species_correct=True), withheld])
    fitted = fit_thresholds([correct, wrong, withheld])
    assert only_correct.macro_f1 == .5
    assert fitted.macro_f1 == pytest.approx((2 / 3 + 1) / 4)
    assert classify(correct.evidence, fitted.thresholds).category == "KNOWN"
    assert classify(wrong.evidence, fitted.thresholds).category == "AMBIGUOUS"


def test_fitted_grid_score_matches_scalar_rules_with_ties_and_missing_evidence():
    cases = [
        *_validation_cases(),
        ValidationCase(Evidence(.9, top_prob=.6, knn_dist=.1), "val", "KNOWN"),
        ValidationCase(Evidence(.9, top_prob=.4), "holdout_val", "UNFAMILIAR"),
        ValidationCase(Evidence(.9, knn_dist=.8), "holdout_val", "UNFAMILIAR"),
        ValidationCase(Evidence(.9, top_prob=.9, margin=.7, knn_dist=.1), "holdout_val", "UNFAMILIAR"),
        ValidationCase(Evidence(.9, top_prob=.9, margin=.7, knn_dist=.1), "holdout_val", "UNFAMILIAR"),
    ]
    fitted = fit_thresholds(cases)
    guesses = [classify(case.evidence, fitted.thresholds).category for case in cases]
    f1 = []
    for category in ("KNOWN", "UNFAMILIAR", "AMBIGUOUS", "NOISE"):
        correct = sum(
            case.category == guess == category and (category != "KNOWN" or case.species_correct)
            for case, guess in zip(cases, guesses)
        )
        denominator = sum(case.category == category for case in cases) + guesses.count(category)
        f1.append(2 * correct / denominator)
    held = [guess for case, guess in zip(cases, guesses) if case.split == "holdout_val"]
    assert fitted.macro_f1 == pytest.approx(sum(f1) / 4)
    assert held.count("KNOWN") / len(held) == fitted.holdout_false_acceptance <= .2
