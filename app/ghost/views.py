"""Read-only survey, occupancy and field-planning pages."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pandas as pd
from django.conf import settings
from django.http import Http404
from django.shortcuts import render

from .charts import region_chart

STAGES = {
    **dict.fromkeys(("ghost_sites", "ghost_species", "ghost_surveys", "ghost_detections",
                     "cleaning_report"), "Cleaning"),
    **dict.fromkeys(("ghost_trends", "ghost_region_trends"), "Occupancy"),
    **dict.fromkeys(("ghost_priority", "field_plan"), "Field planning"),
    "ghost_eval": "Evaluation",
}
JSON_FILES = {"cleaning_report", "field_plan", "ghost_eval"}
LABELS = {
    "genuine_loss": "Genuine loss", "apparent_loss": "Apparent loss",
    "apparent_gain": "Apparent gain", "uncertain": "Uncertain",
    "genuine_gain": "Genuine gain", "stable": "Stable",
}
HEADLINES = ("genuine_loss", "apparent_loss", "apparent_gain", "uncertain")
REGIONS = ("NORTH", "CENTRAL", "SOUTH")
WAVES = ("W0", "W1", "W2", "W3")


def _filename(name: str) -> str:
    return f"{name}.{'json' if name in JSON_FILES else 'parquet'}"


def artifacts_dir() -> Path | None:
    """Resolve the configured dataset, then fall back to the generated sample."""
    root = Path(settings.CANOPY_ARTIFACTS)
    for dataset in (settings.GHOST_DATASET, "ghost_sample"):
        folder = root / dataset
        if any((folder / _filename(name)).is_file() for name in STAGES):
            return folder
    return None


class Artifacts:
    """Read artifacts on demand and record unavailable inputs for the page."""

    def __init__(self):
        self.folder = artifacts_dir()
        self.missing = []

    def read(self, name: str):
        """Return JSON or a table, or record its stage if it cannot be read."""
        filename = _filename(name)
        path = self.folder / filename if self.folder else None
        if path and path.is_file():
            try:
                if name not in JSON_FILES:
                    return pd.read_parquet(path)
                value = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(value, dict):
                    return value
            except (OSError, ValueError):
                pass
        self.missing.append({"file": filename, "stage": STAGES[name],
                             "unreadable": bool(path and path.is_file())})
        return None

    def page(self, request, name: str, **context):
        """Render a page with the dataset and stage availability disclosure."""
        return render(request, f"ghost/{name}.html", {
            "page": name, "folder": self.folder, "missing": self.missing,
            "is_sample": self.folder is not None and self.folder.name == "ghost_sample", **context,
        })


def records(frame: pd.DataFrame) -> list[dict]:
    """Expose nullable artifact values as None for presentation."""
    return frame.astype(object).where(frame.notna(), None).to_dict("records")


def index(request):
    """Compare regional detections with estimated presence and survey changes."""
    data = Artifacts()
    trends = data.read("ghost_region_trends")
    labels = data.read("ghost_trends")
    sites = data.read("ghost_sites")
    surveys = data.read("ghost_surveys")
    counts = Counter(labels["label"]) if labels is not None else None
    charts = []
    if trends is not None:
        all_sites = trends.loc[trends["site_set"].eq("ALL") & trends["species_id"].eq("ALL")]
        for region in REGIONS:
            rows = all_sites.loc[all_sites["region"].eq(region)].set_index("wave")
            if not rows.empty:
                charts.append(region_chart(region, rows.reindex(WAVES), WAVES))

    effort = {}
    if surveys is not None and sites is not None:
        grouped = surveys.merge(sites[["site_id", "region"]], on="site_id").groupby(["region", "wave"])
        for (region, wave), group in grouped:
            firmware = group["firmware"].dropna()
            mean = group["active_minutes"].mean()
            effort[region, wave] = {"wave": wave, "minutes": None if pd.isna(mean) else mean,
                                    "f2": None if firmware.empty else 100 * firmware.eq("F2").mean()}
    strips = []
    if effort:
        for region in REGIONS:
            before = effort.get((region, "W1"), {}).get("minutes")
            after = effort.get((region, "W2"), {}).get("minutes")
            change = 100 * (after / before - 1) if before and after is not None else None
            strips.append({"region": region, "waves": [effort.get((region, wave), {}) for wave in WAVES],
                           "effort_change": change})
    return data.page(request, "index", charts=charts, waves=WAVES, effort=strips,
                     headlines=[{"label": LABELS[key], "key": key, "count": counts[key]}
                                for key in HEADLINES] if counts is not None else [])


def species(request):
    """Count trend labels by species and region, with a drill-down to sites."""
    data = Artifacts()
    roster = data.read("ghost_species")
    sites = data.read("ghost_sites")
    trends = data.read("ghost_trends")
    region = request.GET.get("region")
    species_id = request.GET.get("species")
    grid, matches = [], []
    if roster is not None and sites is not None and trends is not None:
        joined = trends.merge(sites[["site_id", "region"]], on="site_id")
        groups = {(key, area): Counter(frame["label"])
                  for (key, area), frame in joined.groupby(["species_id", "region"])}
        for row in records(roster.sort_values("species_id")):
            row["cells"] = [
                {"region": area,
                 "counts": [{"label": name, "key": key, "count": groups.get((row["species_id"], area), {})[key]}
                            for key, name in LABELS.items()
                            if groups.get((row["species_id"], area), {}).get(key, 0)]}
                for area in REGIONS
            ]
            grid.append(row)
        if region in REGIONS and species_id in set(roster["species_id"]):
            selected = joined.loc[joined["region"].eq(region) & joined["species_id"].eq(species_id)]
            matches = _trend_rows(selected.sort_values("site_id"))
    return data.page(request, "species", grid=grid, regions=REGIONS, matches=matches,
                     selected={"region": region, "species": species_id} if region and species_id else None)


def _trend_rows(frame: pd.DataFrame) -> list[dict]:
    rows = records(frame)
    for row in rows:
        row["label_name"] = LABELS.get(row["label"], row["label"])
        for column in ("naive_early", "naive_late", "psi_early", "psi_late",
                       "delta", "delta_low", "delta_high"):
            if row[column] is not None:
                row[column] *= 100
    return rows


def site(request, site_id: str):
    """Show survey conditions and species trends for one registered site."""
    data = Artifacts()
    sites = data.read("ghost_sites")
    site_row = None
    if sites is not None:
        rows = sites.loc[sites["site_id"].eq(site_id)]
        if rows.empty:
            raise Http404("Unknown survey site.")
        site_row = records(rows)[0]
    trends = data.read("ghost_trends")
    surveys = data.read("ghost_surveys")
    detections = data.read("ghost_detections")
    summary = None
    if surveys is not None:
        local = surveys.loc[surveys["site_id"].eq(site_id)]
        active, scheduled = local["active_minutes"], local["scheduled_minutes"]
        summary = {"n": len(local), "active": None if active.dropna().empty else active.mean(),
                   "scheduled": None if scheduled.dropna().empty else scheduled.mean(),
                   "missing_active": active.isna().sum(), "missing_firmware": local["firmware"].isna().sum(),
                   "flagged": local["quality_flags"].fillna("").ne("").sum(),
                   "f1": local["firmware"].eq("F1").sum(), "f2": local["firmware"].eq("F2").sum()}
        if detections is not None:
            local_dets = detections.loc[detections["site_id"].eq(site_id)]
            summary["missing_outputs"] = local_dets["detected"].isna().sum()
            summary["surveys_without_outputs"] = (~local["survey_id"].isin(local_dets["survey_id"])).sum()
    result = _trend_rows(trends.loc[trends["site_id"].eq(site_id)].sort_values("species_id")) \
        if trends is not None else []
    return data.page(request, "site", site_id=site_id, site=site_row, summary=summary, trends=result)


SORTS = {"rank": ("rank", True), "site": ("site_id", True), "region": ("region", True),
         "cost": ("audit_cost", True), "priority": ("priority", False)}


def plan(request):
    """Show selected field visits and a sortable site-priority table."""
    data = Artifacts()
    field = data.read("field_plan")
    priority = data.read("ghost_priority")
    sort = request.GET.get("sort", "rank")
    sort = sort if sort in SORTS else "rank"
    column, ascending = SORTS[sort]
    ranked = (records(priority.sort_values([column, "site_id"] if column != "site_id" else [column],
                                          ascending=ascending)) if priority is not None else [])
    regions, baselines = [], []
    if field is not None:
        selected = Counter(row["region"] for row in field.get("selected", []))
        summary = field.get("regions", {})
        regions = [{"name": region, "selected": selected[region], "details": _metrics(summary.get(region, {}))}
                   for region in REGIONS]
        for name, baseline in field.get("baselines", {}).items():
            sites = baseline.get("sites")
            baselines.append({"name": _label(name), "objective": baseline.get("objective"),
                              "cost": baseline.get("total_cost"),
                              "sites": len(sites) if isinstance(sites, list) else sites})
    return data.page(request, "plan", field=field, ranked=ranked, sort=sort,
                     regions=regions, baselines=baselines)


def _label(key: str) -> str:
    names = {"auroc": "AUROC", "f1": "F1", "tp": "True positives", "fp": "False positives",
             "fn": "False negatives", "n": "Records evaluated", "n_feasible": "Feasible folds",
             "log_loss": "Log loss", "brier": "Brier score", "cv": "Cross-validation"}
    return names.get(key, key.replace("_", " ").capitalize())


def _scalar(value) -> bool:
    return value is None or isinstance(value, (bool, str, int, float))


def _metrics(details: dict) -> list[dict]:
    return [{"name": _label(key), "value": value} for key, value in details.items() if _scalar(value)]


def _paired(title: str, payload: dict) -> dict:
    corrected, raw = payload.get("corrected", {}), payload.get("raw", {})
    return {
        "title": title, "rows": [{"name": _label(key), "corrected": corrected.get(key), "raw": raw.get(key)}
                                 for key in dict.fromkeys((*corrected, *raw))
                                 if _scalar(corrected.get(key)) and _scalar(raw.get(key))],
        "details": _metrics({key: value for key, value in payload.items() if key not in {"corrected", "raw"}}),
    }


def quality(request):
    """Explain cleaning actions and compare held-out CAL metrics with raw detections."""
    data = Artifacts()
    cleaning = data.read("cleaning_report")
    evaluation = data.read("ghost_eval")
    fixes = [dict(fix, label=_label(fix["issue"])) for fix in cleaning.get("fixes", [])] if cleaning else []
    comparisons = []
    if evaluation is not None:
        for key, title in (("occupancy", "Presence estimates"), ("trends", "Loss and gain labels")):
            if evaluation.get(key):
                comparisons.append(_paired(title, evaluation[key]))
        for region, detail in evaluation.get("regions", {}).items():
            for wave, payload in detail.get("waves", {}).items():
                comparisons.append(_paired(f"{region.title()} · {wave}", payload))
            if detail.get("change"):
                comparisons.append(_paired(f"{region.title()} · Early to late change", detail["change"]))
        evaluated_plan = evaluation.get("plan", {})
        for index, fold in enumerate(evaluated_plan.get("folds", []), start=1):
            comparisons.append(_paired(f"Field plan · CAL fold {index}", fold))
    return data.page(request, "quality", cleaning=cleaning, fixes=fixes,
                     evaluation=evaluation, comparisons=comparisons,
                     cv=_metrics(evaluation.get("cv", {})) if evaluation else [],
                     plan_checks=_metrics(evaluation.get("plan", {})) if evaluation else [])
