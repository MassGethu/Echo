"""BRN-04 recurrence counts reflect independent observations."""

from canopy.brain.cluster_support import Recurrence, measure_recurrence


def test_overlapping_windows_do_not_repeat_an_observation():
    assert measure_recurrence(["clip-1"] * 12 + ["clip-2"], {
        "clip-1": "recorder-a", "clip-2": "recorder-b",
    }) == Recurrence(2, 2, 0, 1.0)


def test_single_source_concentration_and_missing_source_are_distinct():
    assert measure_recurrence(["clip-1", "clip-2", "clip-3"], {
        "clip-1": "recorder-a", "clip-2": "recorder-a",
    }) == Recurrence(3, 1, 1, 0.0)
    assert measure_recurrence(["clip-1"], {}) == Recurrence(1, 0, 1, None)


def test_empty_membership_has_zero_recurrences():
    assert measure_recurrence([], {}) == Recurrence(0, 0, 0, None)
