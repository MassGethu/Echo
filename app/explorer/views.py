"""Pages, media and the few actions a person can take."""
from __future__ import annotations

from collections import Counter

from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from canopy.common.schemas import CATEGORIES

from . import media, store, uploads
from .models import CaseAction

SPACE_NAMES = {"perch": "Sound", "birdnet": "Sound", "audio_ssl": "Sound, adapted",
               "bioclip": "Photos", "dinov2": "Photos, by look"}
CATEGORY_NAMES = {"KNOWN": "Known", "UNFAMILIAR": "Unfamiliar", "NOISE": "Noise", "AMBIGUOUS": "Ambiguous"}
QUEUE_SIZE = 60


def _dataset(dataset_id: str) -> store.Dataset:
    data = store.open_dataset(dataset_id)
    if data is None:
        raise Http404("No config has this dataset id")
    return data


def _page(request, template: str, data: store.Dataset, page: str, **context) -> HttpResponse:
    return render(request, f"explorer/{template}.html",
                  {"data": data, "page": page, "datasets": list(store.configs()), **context})


def home(request):
    """Open the dataset with the most finished results."""
    datasets = [store.Dataset(cfg) for cfg in store.configs().values()]
    if not datasets:
        raise Http404("No valid config in configs/")
    ready = min(datasets, key=lambda d: (len(d.missing(*store.WRITTEN_BY)), d.is_sample))
    return redirect("overview", ready.id)


# --- pages ---

def overview(request, dataset_id: str):
    data = _dataset(dataset_id)
    if data.reference:  # one uploaded file has no patterns or totals to summarise; show its verdict or its error
        return redirect("upload_result", data.home.id, data.cfg.dataset_id)
    observations, units = data.file("observations.parquet"), data.units()
    context = {"missing": data.missing("observations.parquet", "decisions.parquet", "cases.json")}
    if observations is not None:
        by_type = Counter(observations["modality"])
        context["files"] = {"audio": by_type["audio"], "image": by_type["image"],
                            "unreadable": int((~observations["readable"]).sum()),
                            "duplicates": int(observations["duplicate_of"].notna().sum()),
                            "sites": int(observations["site_id"].nunique())}
    decided = units[units["category"].notna()]
    if len(decided):
        counts = Counter(decided["category"])
        context["total"] = len(decided)
        context["counts"] = [{"key": c, "name": CATEGORY_NAMES[c], "n": counts[c],
                              "share": 100 * counts[c] / len(decided)} for c in CATEGORIES]
        context["unfamiliar"], context["known"], context["noise"] = (
            counts["UNFAMILIAR"], counts["KNOWN"], counts["NOISE"])
        species = Counter(s for names in decided.loc[decided["category"] == "KNOWN", "species"] for s in names)
        top = max(species.values(), default=1)
        context["species"] = [{"name": s, "n": n, "share": 100 * n / top} for s, n in species.most_common(12)]
        context["richness"] = len(species)
    cases = _cases(data)
    context["cases"], context["n_cases"] = cases[:5], len(cases)
    return _page(request, "overview", data, "overview", **context)


def _cases(data: store.Dataset) -> list[dict]:
    """Cases by priority, each with the decision a person made, if any."""
    decisions = CaseAction.current(data.id)
    cases = [{**case, "action": decisions.get(case["case_id"]),
              "space_name": SPACE_NAMES.get(case["space"], case["space"])}
             for case in data.file("cases.json") or []]
    return sorted(cases, key=lambda c: -c["priority"])


def inspector(request, dataset_id: str, unit_id: str | None = None):
    data = _dataset(dataset_id)
    units = data.units()
    wanted = request.GET.get("show", "")
    queue = units[units["category"] == wanted] if wanted in CATEGORIES else units
    if unit_id is None:
        if wanted not in CATEGORIES and (units["category"] == "UNFAMILIAR").any():
            return redirect(f"{reverse('inspector', args=[data.id])}?show=UNFAMILIAR")
        unit_id = queue.iloc[0]["unit_id"] if len(queue) else None
    unit = data.unit(unit_id) if unit_id else None
    if unit_id and unit is None:
        raise Http404("No such sound or photo in this dataset")

    ids = list(queue["unit_id"])
    at = ids.index(unit_id) if unit_id in ids else 0
    first = max(0, min(at - QUEUE_SIZE // 2, len(ids) - QUEUE_SIZE))
    context = {
        "unit": unit, "wanted": wanted, "position": at + 1, "n_queue": len(ids),
        "previous": ids[at - 1] if ids and at > 0 else None,
        "next": ids[at + 1] if at + 1 < len(ids) else None,
        "queue": store.records(queue.iloc[first:first + QUEUE_SIZE]),
        "filters": [("", "All")] + [(c, CATEGORY_NAMES[c]) for c in CATEGORIES],
        "missing": data.missing("decisions.parquet") if len(units)
        else data.missing("audio_windows.parquet", "image_dets.parquet"),
    }
    if unit:
        context.update(_evidence(data, units, unit))
    return _page(request, "inspector", data, "inspector", **context)


def _evidence(data: store.Dataset, units, unit: dict) -> dict:
    """Everything the evidence card shows for one unit."""
    obs = data.observation(unit["obs_id"]) or {}
    context = {"undecided": uploads.progress(data.cfg).get("undecided") if data.reference else None,
               "obs": obs, "has_file": bool(obs and data.media_path(obs)),
               "category_name": CATEGORY_NAMES.get(unit.get("category"))}
    if unit["unit_type"] == "audio" and obs.get("duration_s"):
        first, last = media.span(obs["duration_s"], unit["start_s"], unit["end_s"])
        windows = units[(units["obs_id"] == unit["obs_id"]) & (units["end_s"] > first) & (units["start_s"] < last)]
        # Windows overlap, so each tab covers only the time until the next one starts.
        starts = sorted(windows["start_s"])
        marks = []
        for w in store.records(windows.sort_values("start_s")):
            later = [s for s in starts if s > w["start_s"]]
            tab_end = min(w["end_s"], later[0] if later else last, last)
            left = max(w["start_s"], first)
            marks.append({**w, "left": 100 * (left - first) / (last - first),
                          "width": 100 * (tab_end - left) / (last - first)})
        start, end = max(unit["start_s"], first), min(unit["end_s"], last)
        context.update(marks=marks, span_start=first, span_end=last,
                       window={"left": 100 * (start - first) / (last - first), "width": 100 * (end - start) / (last - first)})
    elif unit.get("bbox_x") is not None:
        context["box"] = {k: 100 * unit[f"bbox_{k}"] for k in "xywh"}
    if unit.get("score_breakdown"):
        scores = {k: float(v) for k, v in unit["score_breakdown"].items() if v is not None}
        top = max((abs(v) for v in scores.values()), default=1) or 1
        context["scores"] = [{"name": k, "value": v, "size": 100 * abs(v) / top} for k, v in scores.items()]
    pool = data.reference.units() if data.reference else units  # an upload is compared with its dataset
    closest = pool[pool["unit_id"].isin(data.nearest(unit["unit_id"], unit.get("space")))]
    context["nearest"] = [{**u, "label": (data.home.observation(u["obs_id"]) or {}).get("label")}
                          for u in store.records(closest)]
    return context


def discovery_map(request, dataset_id: str):
    data = _dataset(dataset_id)
    missing = data.missing("clusters.parquet", "cases.json", "decisions.parquet")
    if missing:
        return _page(request, "map", data, "map", missing=missing)
    clusters, units = data.file("clusters.parquet"), data.units()
    spaces = [s for s in SPACE_NAMES if s in set(clusters["space"])]
    space = request.GET.get("space")
    if space not in spaces:
        space = spaces[0] if spaces else None
    cases = [c for c in _cases(data) if c["space"] == space]
    chosen = next((c for c in cases if c["case_id"] == request.GET.get("case")), cases[0] if cases else None)

    columns = units[["unit_id", "category", "species"]]
    points = clusters[clusters["space"] == space].merge(columns, on="unit_id", how="left")
    by_cluster = {c["cluster_id"]: c["case_id"] for c in cases}
    picture = {
        "points": [{"id": p["unit_id"], "x": p["umap_x"], "y": p["umap_y"], "category": p["category"],
                    "species": list(p["species"])[0] if p["species"] is not None and len(p["species"]) else None,
                    "case": by_cluster.get(p["cluster_id"])} for p in store.records(points)],
        "cases": [{"id": c["case_id"], "confirmed": bool(c["action"] and c["action"].kind == CaseAction.CONFIRM),
                   "rejected": bool(c["action"] and c["action"].kind == CaseAction.REJECT),
                   "name": c["action"].name if c["action"] else ""} for c in cases],
        "chosen": chosen["case_id"] if chosen else None,
        "justConfirmed": request.GET.get("new") == "1",
        "unitUrl": reverse("unit", args=[data.id, "UNIT"]),
    }
    return _page(request, "map", data, "map", cases=cases, chosen=chosen, picture=picture, space=space,
                 spaces=[(s, SPACE_NAMES[s]) for s in spaces], error=request.GET.get("error"))


@require_POST
def decide_case(request, dataset_id: str, case_id: str, kind: str):
    """Confirm or reject a case, or undo the last decision on it."""
    data = _dataset(dataset_id)
    case = next((c for c in data.file("cases.json") or [] if c["case_id"] == case_id), None)
    if case is None or kind not in (CaseAction.CONFIRM, CaseAction.REJECT, "undo"):
        raise Http404("No such case or action")
    back = f"{reverse('map', args=[data.id])}?space={case['space']}&case={case_id}"
    if kind == "undo":
        action = CaseAction.current(data.id).get(case_id)
        if action:
            action.undone_at = timezone.now()
            action.save(update_fields=["undone_at"])
        return redirect(back)
    name, reason = (request.POST.get(k, "").strip() for k in ("name", "reason"))
    if not reason or (kind == CaseAction.CONFIRM and not name) or len(name) > 120 or len(reason) > 500:
        return redirect(back + "&error=1")
    points = data.file("clusters.parquet")
    members = [] if points is None else list(
        points.loc[(points["space"] == case["space"]) & (points["cluster_id"] == case["cluster_id"]), "unit_id"])
    CaseAction.objects.create(dataset=data.id, case_id=case_id, kind=kind, reason=reason, unit_ids=members,
                              name=name if kind == CaseAction.CONFIRM else "")
    return redirect(back + ("&new=1" if kind == CaseAction.CONFIRM else ""))


MEASURE_NAMES = {
    "accuracy": "Right species", "macro_f1": "Macro F1", "auroc": "AUROC", "f1": "F1", "ari": "ARI", "nmi": "NMI",
    "fpr_at_95_tpr": "FPR at 95% TPR (lower is better)",
    "false_acceptance_rate": "Unfamiliar wrongly called known (lower is better)",
    "known_coverage": "Known animals accepted as known",
    "known_accuracy_after_rejection": "Right species when accepted",
    "max_softmax_probability": "Confidence only", "msp_only": "Confidence only",
    "closed_set_probe": "Always names a species", "oracle_kmeans": "K-means, told the species count",
    "safe_outcome_rate": "Right species, or says it is unsure",
    "wrong_species_rate": "Wrong species (lower is better)",
    "no_noise_gate": "Without the noise check", "single_label_argmax": "One species per recording",
    "recall_both_species": "Both species found", "recall_at_least_one": "At least one species found",
    "false_acceptance_rate_worst_fold": "Unfamiliar wrongly called known, worst fold",
    "ari_worst_fold": "ARI, worst fold", "purity": "Cluster purity",
    "mean_rank": "Mean rank (lower is better)", "coverage": "Share placed in a cluster",
}


def _measured(value) -> str:
    if value is None:
        return "not measured"
    return f"{value:.3f}" if isinstance(value, float) else str(value)


def _measure_name(name: str) -> str:
    return MEASURE_NAMES.get(name, name.replace("_", " ").capitalize())


def _result_table(result: dict, title: str) -> dict:
    """One measured result: Canopy beside its baselines, exactly as the evaluation file has it."""
    metrics = result.get("metrics") or {}
    baselines = [b for b in [result.get("baseline"), *(result.get("additional_baselines") or [])] if b and b.get("name")]
    labels, matrix = metrics.get("confusion_labels") or [], metrics.get("confusion_matrix") or []
    if not set(labels) <= set(CATEGORIES):  # a species-by-species matrix is too wide to read
        labels, matrix = [], []
    by_species = metrics.get("per_class") or metrics.get("per_class_recall") or {}
    columns = list(dict.fromkeys(key for row in by_species.values() for key in row))
    return {
        "title": title, "n": result.get("n"), "reason": result.get("reason"),
        "baselines": [_measure_name(b["name"]) for b in baselines],
        "rows": [{"name": _measure_name(name), "value": _measured(value),
                  "baselines": [_measured((b.get("metrics") or {}).get(name)) for b in baselines]}
                 for name, value in metrics.items() if not isinstance(value, (dict, list))],
        "matrix_labels": [CATEGORY_NAMES.get(c, c) for c in labels],
        "matrix": [{"name": CATEGORY_NAMES.get(c, c), "counts": row}
                   for c, row in zip(labels, matrix) if any(row)],
        "species_columns": [_measure_name(c) for c in columns],
        "species": [{"name": name, "values": [_measured(row.get(c)) for c in columns]}
                    for name, row in sorted(by_species.items())],
    }


def _result_tables(experiment: dict) -> list[dict]:
    """A table per space, per number of examples (few-shot) or per noise level. Older files only have the headline."""
    if levels := experiment.get("by_snr"):
        return [_result_table(r, f"Animal against noise: {float(level):+g} dB")
                for level, r in sorted(levels.items(), key=lambda item: -float(item[0]))]
    tables = []
    for key, result in (experiment.get("by_space") or {}).items():
        space = result.get("space") or key.rpartition("/")[2]
        title = SPACE_NAMES.get(space, space)
        if "by_k" in result:
            tables += [_result_table(r, f"{title}, {k} example{'' if str(k) == '1' else 's'}")
                       for k, r in sorted(result["by_k"].items(), key=lambda item: int(item[0]))]
        else:
            tables.append(_result_table(result, title))
    return tables or [_result_table(experiment, SPACE_NAMES.get(experiment.get("space"), experiment.get("space") or ""))]


def _evaluation_summary(experiments: dict) -> list[dict]:
    """Read the main split and rotation comparisons from the existing report."""
    groups = []
    names = ("false_acceptance_rate", "known_accuracy_after_rejection")
    for code, title in (("E2_unknown_detection", "Main held-out split"),
                        ("E13_holdout_rotation", "Held-out species rotation (E13)")):
        experiment = experiments.get(code) or {}
        results = experiment.get("by_space") or {"": experiment}
        rows = []
        for key, result in results.items():
            modality, _, space = key.partition("/")
            space = result.get("space") or space
            label = {"image": "Photos", "audio": "Sound"}.get(modality)
            if label is None:
                label = {"bioclip": "Photos", "dinov2": "Photos", "perch": "Sound"}.get(space)
            if label is None:
                continue
            metrics = result.get("metrics") or {}
            baseline = result.get("baseline") or {}
            reference = baseline.get("metrics") or {}
            if not any(metrics.get(name) is not None or reference.get(name) is not None for name in names):
                continue
            rows.append({
                "label": label, "space": space,
                "pairs": [f"{_measured(metrics.get(name))} / {_measured(reference.get(name))}" for name in names],
                "baseline_name": _measure_name(baseline["name"]) if baseline.get("name") else None,
            })
        if rows:
            groups.append({"title": title, "folds": experiment.get("n_folds"), "rows": rows})
    return groups


def evaluation(request, dataset_id: str):
    data = _dataset(dataset_id)
    report = data.file("eval.json")
    context = {"missing": data.missing("eval.json"), "report": report}
    if report:
        experiments = report.get("experiments") or {}
        context["summary"] = _evaluation_summary(experiments)
        context["experiments"] = [
            {"code": key.partition("_")[0], "title": key.partition("_")[2].replace("_", " ") or key,
             "notes": e.get("notes"), "tables": _result_tables(e)}
            for key, e in experiments.items()]
    return _page(request, "evaluation", data, "evaluation", **context)


# --- one uploaded file ---

def upload(request, dataset_id: str):
    """Choose a file, or send it."""
    data = _dataset(dataset_id).home
    error = None
    if request.method == "POST":
        try:
            return redirect("upload_result", data.id, uploads.receive(data.cfg, request.FILES.get("file")))
        except uploads.InferError as problem:
            error = str(problem)
    else:
        uploads.warm_up(data.cfg)
    page = _page(request, "upload", data, "upload", error=error, recent=uploads.recent(data.cfg),
                 accept=",".join(uploads.SUFFIXES), max_mb=uploads.MAX_MB)
    page.status_code = 400 if error else 200
    return page


def upload_result(request, dataset_id: str, upload_id: str):
    """Progress until the file is judged, then its most telling sound or photo."""
    data = _dataset(f"{dataset_id}~{upload_id}")
    status = uploads.progress(data.cfg)
    if "json" in request.GET:
        return JsonResponse({"state": status["state"], "step": status.get("step")})
    if status["state"] == "done":
        return redirect("unit", data.id, uploads.headline(data))
    return _page(request, "upload_wait", data, "upload", status=status, steps=uploads.STEPS)


# --- media: always looked up by unit id, never by a path from the browser ---

def _media(dataset_id: str, unit_id: str, unit_type: str | None = None):
    data = _dataset(dataset_id)
    unit = data.unit(unit_id)
    obs = data.observation(unit["obs_id"]) if unit else None
    path = data.media_path(obs) if obs else None
    if path is None or not obs["readable"] or (unit_type and unit["unit_type"] != unit_type):
        raise Http404("No such file")
    return unit, obs, path


def _cached(body: bytes, content_type: str) -> HttpResponse:
    return HttpResponse(body, content_type=content_type, headers={"Cache-Control": "private, max-age=600"})


def strip(request, dataset_id: str, unit_id: str):
    unit, obs, path = _media(dataset_id, unit_id, "audio")
    first, last = media.span(obs["duration_s"], unit["start_s"], unit["end_s"])
    return _cached(media.spectrogram(path, path.stat().st_mtime_ns, first, last, 1600, 420), "image/png")


def clip(request, dataset_id: str, unit_id: str):
    unit, obs, path = _media(dataset_id, unit_id, "audio")
    first, last = media.span(obs["duration_s"], unit["start_s"], unit["end_s"])
    return _cached(media.wav_clip(path, first, last), "audio/wav")


def photo(request, dataset_id: str, unit_id: str):
    _, _, path = _media(dataset_id, unit_id, "image")
    return _cached(media.photo(path, path.stat().st_mtime_ns, None, 1800), "image/jpeg")


def thumb(request, dataset_id: str, unit_id: str):
    """The unit itself, small: its stretch of sound or its crop."""
    unit, _, path = _media(dataset_id, unit_id)
    mtime = path.stat().st_mtime_ns
    if unit["unit_type"] == "audio":
        return _cached(media.spectrogram(path, mtime, unit["start_s"], unit["end_s"], 240, 120), "image/png")
    box = tuple(unit[f"bbox_{k}"] for k in "xywh") if unit.get("bbox_x") is not None else None
    return _cached(media.photo(path, mtime, box, 320), "image/jpeg")
