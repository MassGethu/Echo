"""Score sites and optimize a budgeted field-verification plan."""
from __future__ import annotations

import json
import subprocess
from itertools import groupby

import numpy as np
import pandas as pd

from canopy.common import Config, read_table, write_json, write_table


def revision() -> tuple[str, str]:
    """Return HEAD and its committer date for reproducible artifact metadata."""
    return tuple(subprocess.check_output(
        ["git", "show", "-s", "--format=%H%n%cI", "HEAD"], text=True
    ).splitlines())


def score(sites: pd.DataFrame, species: pd.DataFrame, trends: pd.DataFrame,
          regional: pd.DataFrame, waves: list[str]) -> pd.DataFrame:
    """Combine weighted local decline uncertainty with regional interval width."""
    local = trends.merge(species[["species_id", "conservation_weight"]], on="species_id")
    local["width"] = local.delta_high - local.delta_low
    local["value"] = local.conservation_weight * local.p_decline * local.width / 2
    by_site = local.groupby("site_id")
    aggregate = regional.loc[regional.species_id.eq("ALL") & regional.wave.isin(waves)].copy()
    aggregate["width"] = aggregate.psi_high - aggregate.psi_low
    widths = aggregate.groupby(["region", "site_set"]).width.mean().dropna().to_dict()
    sizes = sites.groupby(["region", "site_set"]).size().to_dict()
    rows = []
    for site in sites[["site_id", "region", "site_set", "audit_cost"]].itertuples(index=False):
        key = (site.region, site.site_set)
        group = by_site.get_group(site.site_id) if site.site_id in by_site.groups else local.iloc[:0]
        terms = {r.species_id: float(r.value) for r in group.sort_values("species_id").itertuples()
                 if pd.notna(r.value)}
        bonus = widths.get(key, 0.0) / sizes[key]
        breakdown = {
            "weighted_decline_uncertainty": terms, "regional_share": bonus,
            "genuine_losses": int(group.label.eq("genuine_loss").sum()),
            "apparent_losses": int(group.label.eq("apparent_loss").sum()),
            "interval_width_sum": float(group.width.sum()),
            "interval_count": int(group.width.count()),
        }
        rows.append({**site._asdict(), "priority": sum(terms.values()) + bonus,
                     "breakdown_json": json.dumps(breakdown)})
    result = pd.DataFrame(rows).sort_values(["priority", "site_id"], ascending=[False, True])
    return result.assign(rank=range(1, len(result) + 1))


def _keep(states, key, proposal):
    old = states.get(key)
    if old is None or proposal[0] > old[0] or (proposal[0] == old[0] and proposal[1] < old[1]):
        states[key] = proposal


def _optimize(pool, budget, minimum):
    # Solve each region separately, then combine its feasible cost frontier.
    combined = {0: (0.0, ())}
    for _, group in groupby(pool, key=lambda row: row.region):
        states = {(0, 0): (0.0, ())}
        for site in group:
            for (cost, count), (value, ids) in list(states.items()):
                new_cost = cost + site.audit_cost
                if new_cost <= budget:
                    _keep(states, (new_cost, min(minimum, count + 1)),
                          (value + site.priority, ids + (site.site_id,)))
        next_combined = {}
        for (cost, count), (value, ids) in states.items():
            if count != minimum:
                continue
            for previous_cost, (previous_value, previous_ids) in combined.items():
                if previous_cost + cost <= budget:
                    _keep(next_combined, previous_cost + cost,
                          (previous_value + value, previous_ids + ids))
        combined = next_combined
    cost = min(combined, key=lambda c: (-combined[c][0], c))
    return combined[cost][1]


def _baseline(order, budget, minimum, groups):
    # Reserve the cheapest remaining completion before accepting each site.
    remaining = set(site.site_id for site in order)
    need = dict.fromkeys(groups, minimum)
    selected = []
    for site in order:
        remaining.remove(site.site_id)
        need[site.region] -= 1
        reserve = 0
        for region, sites in groups.items():
            required = max(need[region], 0)
            if required:
                costs = [s.audit_cost for s in sites if s.site_id in remaining][:required]
                if len(costs) < required:
                    reserve = float("inf")
                    break
                reserve += sum(costs)
        if site.audit_cost + reserve <= budget:
            budget -= site.audit_cost
            selected.append(site.site_id)
        else:
            need[site.region] += 1
    return selected


def select(priority: pd.DataFrame, sites: pd.DataFrame, budget: int, min_per_region: int,
           candidates: str | list[str], *, seed: int = 42, loss_weights: dict | None = None) -> dict:
    """Return the exact feasible plan and four feasible comparison summaries.

    Raises ValueError when the candidate set cannot meet the regional minimum.
    Optional loss weights score each random draw for held-out evaluation.
    """
    chosen = sites if isinstance(candidates, str) and candidates == "ALL" else sites.loc[
        sites.site_set.eq(candidates) if isinstance(candidates, str) else sites.site_id.isin(candidates)
    ]
    fields = ["site_id", "region", "audit_cost"]
    pool = list(chosen[fields].merge(priority[["site_id", "priority"]], on="site_id",
                                    validate="one_to_one").sort_values(["region", "site_id"])
                .itertuples(index=False))
    groups = {region: [] for region in sorted(sites.region.unique())}
    for site in sorted(pool, key=lambda row: (row.audit_cost, row.site_id)):
        groups[site.region].append(site)
    if (any(len(group) < min_per_region for group in groups.values()) or
            sum(s.audit_cost for g in groups.values() for s in g[:min_per_region]) > budget):
        raise ValueError("Candidates and budget cannot meet the regional minimum")

    ids = _optimize(pool, budget, min_per_region)
    lookup = {s.site_id: s for s in pool}

    def summary(ids):
        result = {"objective": float(sum(lookup[i].priority for i in ids)),
                  "total_cost": sum(int(lookup[i].audit_cost) for i in ids), "sites": list(ids)}
        if loss_weights is not None:
            result["weighted_true_losses"] = int(sum(loss_weights.get(i, 0) for i in ids))
        return result

    baselines = {}
    for name, key in {
        "greedy_ratio": lambda s: (-s.priority / s.audit_cost, s.site_id),
        "highest_priority": lambda s: (-s.priority, s.site_id),
        "cheapest_first": lambda s: (s.audit_cost, s.site_id),
    }.items():
        baselines[name] = summary(_baseline(sorted(pool, key=key), budget, min_per_region, groups))
    rng = np.random.default_rng(seed)
    draws = [summary(_baseline([pool[i] for i in rng.permutation(len(pool))], budget,
                               min_per_region, groups)) for _ in range(1000)]
    baselines["random"] = {key: float(np.mean([d[key] for d in draws]))
                           for key in draws[0] if key != "sites"}
    baselines["random"]["sites"] = float(np.mean([len(d["sites"]) for d in draws]))
    baselines["random"]["draws"] = len(draws)

    regions = {}
    details = priority.set_index("site_id").get("breakdown_json")
    parts = {i: json.loads(details[i]) if details is not None else {} for i in ids}
    for region, group in groups.items():
        selected = [lookup[i] for i in ids if lookup[i].region == region]
        breakdowns = [parts[site.site_id] for site in selected]
        count = sum(p.get("interval_count", 0) for p in breakdowns)
        regions[region] = {
            "priority_total": float(sum(s.priority for s in selected)),
            "candidate_priority_total": float(sum(s.priority for s in group)),
            "genuine_losses": sum(p.get("genuine_losses", 0) for p in breakdowns),
            "apparent_losses": sum(p.get("apparent_losses", 0) for p in breakdowns),
            "mean_interval_width": sum(p.get("interval_width_sum", 0) for p in breakdowns) / count if count else None,
            "sites": len(selected),
        }
    optimum = summary(ids)
    return {
        "created_at": revision()[1], "budget": budget, "min_per_region": min_per_region,
        "candidates": candidates, "method": "exact_dynamic_program",
        "total_cost": optimum["total_cost"], "objective": optimum["objective"],
        "selected": [{**lookup[i]._asdict(), "audit_cost": int(lookup[i].audit_cost), "reason": _reason(lookup[i].audit_cost, parts[i])}
                     for i in ids],
        "regions": regions, "baselines": baselines,
    }


def _reason(cost, breakdown):
    terms = breakdown.get("weighted_decline_uncertainty", {})
    top = sorted((name for name, value in terms.items() if value > 0),
                 key=lambda name: (-terms[name], name))[:2]
    detail = f", with {' and '.join(top)} the most uncertain trends" if top else ""
    if "genuine_losses" not in breakdown or "apparent_losses" not in breakdown:
        return f"Audit cost is {cost}."
    return (f"This site costs {cost} to audit and has {breakdown['genuine_losses']} genuine "
            f"and {breakdown['apparent_losses']} apparent losses{detail}.")



def run(cfg: Config) -> None:
    """Write site priorities and the exact field plan from occupancy artifacts."""
    sites = read_table(cfg, "ghost_sites")
    priorities = score(sites, read_table(cfg, "ghost_species"), read_table(cfg, "ghost_trends"),
                       read_table(cfg, "ghost_region_trends"), cfg["late_waves"])
    options = cfg["plan"]
    payload = select(priorities, sites, options.get("budget", 30), options.get("min_per_region", 2),
                     options.get("candidates", "BLIND"), seed=cfg["seed"])
    write_table(cfg, "ghost_priority", priorities)
    write_json(cfg.artifacts / "field_plan.json", payload)
