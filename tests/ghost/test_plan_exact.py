"""Validate exact site selection and enforce field constraints."""
from itertools import combinations

import numpy as np
import pandas as pd
import pytest

from canopy.ghost.plan import select


def _frames(costs, priorities, regions):
    sites = pd.DataFrame({"site_id": [f"S{i}" for i in range(len(costs))], "audit_cost": costs,
                          "region": regions, "site_set": "BLIND"})
    return sites.assign(priority=priorities), sites


def test_matches_brute_force():
    rng = np.random.default_rng(12)
    for _ in range(15):
        costs = rng.integers(1, 5, 8)
        priorities = rng.integers(0, 20, 8)
        regions = ["A"] * 4 + ["B"] * 4
        priority, sites = _frames(costs, priorities, regions)
        feasible = [
            sum(priorities[i] for i in ids)
            for size in range(2, 9) for ids in combinations(range(8), size)
            if sum(costs[i] for i in ids) <= 8 and {regions[i] for i in ids} == {"A", "B"}
        ]
        result = select(priority, sites, 8, 1, "BLIND")
        assert result["objective"] == max(feasible)
        selected = result["selected"]
        assert len({site["site_id"] for site in selected}) == len(selected)
        assert {site["region"] for site in selected} == {"A", "B"}
        assert sum(site["audit_cost"] for site in selected) == result["total_cost"] <= 8


def test_greedy_loses_and_infeasible_is_explicit():
    priority, sites = _frames([2, 3, 3, 1], [5, 7, 7, 0], ["A", "A", "A", "B"])
    payload = select(priority, sites, 7, 1, "BLIND")
    assert payload["objective"] == 14
    assert payload["baselines"]["greedy_ratio"]["objective"] == 12
    with pytest.raises(ValueError, match="regional minimum"):
        select(priority, sites, 7, 1, ["S0"])
