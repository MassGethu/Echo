"""Evaluate fixed few-shot additions on groups disjoint from support."""

from collections import defaultdict

import numpy as np

from canopy.brain.fewshot import match_prototypes, support_prototype
from canopy.brain.spaces import discover
from canopy.common import Config

from .metrics import interval

_N_DRAWS = 10
_RATES = ("query_accuracy", "known_accuracy", "other_unknown_rejection")


def episode_indices(rows: list[dict], species: str, k: int, rng: np.random.Generator):
    """Choose labelled supports and exclude their groups across the entire query set."""
    target = np.array([row["split"] == "holdout_test" and row["label"] == species for row in rows])
    groups = np.array([row["group_id"] for row in rows])
    available = np.unique(groups[target])
    if len(available) <= k:
        return None
    support_groups = rng.permutation(available)[:k]
    in_support = np.isin(groups, support_groups)
    return np.flatnonzero(target & in_support), np.flatnonzero(~in_support)


def _rate(flags, subset):
    return float(flags[subset].mean()) if subset.any() else None


def _summarise(records: list[dict], after: bool) -> dict:
    affix = "after" if after else "before"
    known = np.array([row["type"] == "known" for row in records])
    other = np.array([row["type"] == "other_holdout" for row in records])
    correct = np.array([row[f"correct_{affix}"] for row in records])
    rejected = np.array([row[f"rejected_{affix}"] for row in records])
    recall = {}
    for target in sorted({row["target"] for row in records}):
        subset = np.array([row["target"] == target and row["type"] == "target" for row in records])
        recall[target] = {"recall": _rate(correct, subset), "n": int(subset.sum())}
    return {"query_accuracy": float(correct.mean()), "per_class_recall": recall,
            "known_accuracy": _rate(correct, known), "n_known": int(known.sum()),
            "other_unknown_rejection": _rate(rejected, other), "n_other_unknown": int(other.sum())}


def _draw(examples, vectors, species, k, cutoff, seed, draw):
    records = []
    for name in species:
        # Restart per class and k so larger support sets nest within a draw.
        chosen = episode_indices(examples, name, k, np.random.default_rng(np.random.SeedSequence([seed, draw])))
        if chosen is None:
            continue
        support, query = chosen
        prototype = support_prototype(vectors[support], [examples[i]["group_id"] for i in support])
        match, _ = match_prototypes(vectors[query], prototype[None, :], cutoff)
        for index_id, neighbour in zip(query, match):
            row = examples[index_id]
            known = row["split"] == "test"
            target = not known and row["label"] == name
            category = row["category"]
            promoted = category == "UNFAMILIAR" and neighbour >= 0
            before = ((category == "KNOWN" and row["label"] in row["species"]) if known or target
                      else category == "UNFAMILIAR")
            records.append({
                "draw": draw, "target": name, "type": "known" if known else "target" if target else "other_holdout",
                "group_id": row["group_id"], "correct_before": before,
                "correct_after": target if promoted else before,
                "rejected_before": category != "KNOWN", "rejected_after": category != "KNOWN" and not promoted,
            })
    return records


def _average_draws(draws: list[list[dict]], records: list[dict], after: bool) -> tuple[dict, dict]:
    summaries = [_summarise(draw, after) for draw in draws if draw]
    averaged = _summarise(records, after)
    ranges = {}

    def aggregate(values):
        valid = [value for value in values if value is not None]
        if not valid:
            return None, None
        return float(np.mean(valid)), [min(valid), max(valid)]

    for name in _RATES:
        averaged[name], ranges[name] = aggregate(row[name] for row in summaries)
    ranges["per_class_recall"] = {}
    for name, result in averaged["per_class_recall"].items():
        result["recall"], ranges["per_class_recall"][name] = aggregate(
            row["per_class_recall"].get(name, {}).get("recall") for row in summaries
        )
    return averaged, ranges


def evaluate_fewshot(config: Config, rows: list[dict], thresholds: dict) -> dict:
    """Report k=1,3,5 support episodes by embedding space with a frozen baseline."""
    by_space = defaultdict(list)
    for row in rows:
        if row["role"] in {"known", "heldout"} and row["label"] is not None:
            by_space[row["unit_type"], row["space"]].append(row)
    reports = {}
    seed = config["seed"]
    for space in discover(config) if by_space else []:
        cutoff = thresholds.get(space.name, {}).get("d_known")
        examples = by_space.get((space.unit_type, space.name), [])
        if cutoff is None or not examples:
            continue
        ids = sorted({row["obs_id"] for row in examples})
        index = space.units(ids).set_index("unit_id").row
        examples = sorted((row for row in examples if row["unit_id"] in index.index), key=lambda row: row["unit_id"])
        if not examples:
            continue
        vectors = space.vectors(index.loc[[row["unit_id"] for row in examples]].to_numpy())
        species = sorted({row["label"] for row in examples if row["split"] == "holdout_test"})
        sizes = {}
        for k in (1, 3, 5):
            draws = [_draw(examples, vectors, species, k, cutoff, seed, draw) for draw in range(_N_DRAWS)]
            records = [row for draw in draws for row in draw]
            if not records:
                sizes[str(k)] = {"status": "unavailable", "reason": "No species has k support groups plus a query group.",
                                 "n": 0, "n_groups": 0, "metrics": {}, "baseline": {"name": "no_new_class", "metrics": {}},
                                 "interval": None}
                continue
            groups = [row["group_id"] for row in records]
            before, before_ranges = _average_draws(draws, records, False)
            after, after_ranges = _average_draws(draws, records, True)
            after["known_accuracy_change"] = (after["known_accuracy"] - before["known_accuracy"]
                                               if before["known_accuracy"] is not None else None)
            before_flags = np.array([row["correct_before"] for row in records])
            after_flags = np.array([row["correct_after"] for row in records])
            draw_ids = np.array([row["draw"] for row in records])

            def sampled_accuracy(indices, flags):
                draw = draw_ids[indices]
                counts = np.bincount(draw)
                sums = np.bincount(draw, weights=flags[indices])
                return float(np.mean(sums[counts > 0] / counts[counts > 0]))

            sizes[str(k)] = {
                "status": "available", "n": len(records), "n_groups": len(set(groups)), "metrics": after,
                "n_draws": sum(bool(draw) for draw in draws), "draw_range": after_ranges,
                "baseline": {"name": "no_new_class", "metrics": before, "draw_range": before_ranges,
                             "interval": {"metric": "query_accuracy", **interval(groups, lambda ix: sampled_accuracy(ix, before_flags), seed)}},
                "interval": {"metric": "query_accuracy", **interval(groups, lambda ix: sampled_accuracy(ix, after_flags), seed)},
            }
        reports[f"{space.unit_type}/{space.name}"] = {"space": space.name, "unit_type": space.unit_type, "by_k": sizes}
    available = [(key, k, row) for key, space in reports.items() for k, row in space["by_k"].items()
                 if row["status"] == "available"]
    if not available:
        return {"status": "unavailable", "reason": "No fitted space has eligible held-out support and query groups.",
                "n": 0, "n_groups": 0, "baseline": {"name": "no_new_class", "metrics": {}},
                "metrics": {}, "interval": None, "by_space": reports}
    key, k, headline = min(available, key=lambda item: (int(item[1]), -item[2]["n"], item[0]))
    return {**headline, "space": reports[key]["space"], "unit_type": reports[key]["unit_type"], "k": int(k),
            "by_space": reports,
            "notes": "Counts are episode-query units. Each episode excludes every support group across all query labels."}
