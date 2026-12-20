"""E8 support exclusion includes query rows belonging to other labels."""

import numpy as np
import pytest

from canopy.evaluation.fewshot import _average_draws, episode_indices


@pytest.mark.parametrize("k", [1, 3, 5])
def test_complete_support_groups_are_excluded_from_all_queries(k):
    rows = [{"split": "holdout_test", "label": label, "group_id": f"g{index}"}
            for index in range(7) for label in ("target", "other")]
    rows += [{"split": "test", "label": "known", "group_id": "new-known"}]
    support, query = episode_indices(rows, "target", k, np.random.default_rng(42))
    support_groups = {rows[index]["group_id"] for index in support}
    assert len(support_groups) == k
    assert all(rows[index]["label"] == "target" for index in support)
    assert support_groups.isdisjoint({rows[index]["group_id"] for index in query})
    assert len(query) == 2 * (7 - k) + 1


def test_draw_averages_weight_draws_equally_and_report_the_range():
    flag = {"type": "target", "target": "bird", "correct_after": True, "rejected_after": False}
    first = [flag] * 3
    second = [{**flag, "correct_after": False}]
    averaged, ranges = _average_draws([first, second], [*first, *second], True)
    assert averaged["query_accuracy"] == 0.5
    assert ranges["query_accuracy"] == [0.0, 1.0]
    assert ranges["per_class_recall"]["bird"] == [0.0, 1.0]
