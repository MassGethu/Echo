"""E8 support exclusion includes query rows belonging to other labels."""

import numpy as np
import pytest

from canopy.evaluation.fewshot import episode_indices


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
