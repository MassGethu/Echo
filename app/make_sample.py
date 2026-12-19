"""Made-up decisions on real files, so the app can be built before the models are ready.

    python app/make_sample.py        # writes artifacts/sample/, needs data/smoke/

FIXTURE.json marks the folder, and the app shows a notice on every page.
Never report a number from it. There is no eval.json here on purpose.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from canopy.common import (  # noqa: E402
    Config, StageRun, audio_unit_id, image_unit_id, load_config, write_embeddings, write_json, write_table,
)
from canopy.ingest.files import discover, walk  # noqa: E402
from canopy.ingest.stage import ingest  # noqa: E402

NEW = {"audio": "dog", "image": "cow"}  # played as species the system has never seen
CENTRES = [(-4.5, 2.5), (-3.5, -3.0), (4.5, -2.5), (0.0, -0.5)]  # known species
NEW_CENTRE, NOISE_CENTRE = (3.2, 2.8), (0.6, -4.6)
REASONS = {
    "KNOWN": "Close to the labelled examples of {label}, and clear of noise.",
    "UNFAMILIAR": "Clear enough to judge, but too far from every species in the reference set.",
    "NOISE": "No animal sound or shape stands out from the background.",
    "AMBIGUOUS": "Too faint or blurred to judge either way.",
}


def make_sample(cfg: Config) -> Config:
    """Ingest the real files, then invent everything after that."""
    rng = np.random.default_rng(cfg["seed"])
    run = StageRun()
    rel_paths, _ = walk(cfg.root)
    observations = ingest(cfg, run, discover(cfg.root, rel_paths, cfg["files"]["audio_glob"], cfg["files"]["image_glob"]))
    write_table(cfg, "observations", observations)

    windows, dets, decisions, predictions, points = [], [], [], [], []
    order: dict[str, list[str]] = {"audio": [], "image": []}

    def decide(unit_id: str, obs: dict, kind: str, quality: float) -> None:
        label, space = obs["label"], "perch" if kind == "audio" else "bioclip"
        if quality < 0.45:
            category = "AMBIGUOUS"
        elif obs["is_noise_label"] or label is None:
            category = "NOISE"
        else:
            category = "UNFAMILIAR" if label == NEW[kind] else "KNOWN"
        if label not in order[kind] and label and not obs["is_noise_label"] and label != NEW[kind]:
            order[kind].append(label)
        if obs["is_noise_label"] or label is None:
            centre = NOISE_CENTRE
        else:
            centre = NEW_CENTRE if label == NEW[kind] else CENTRES[order[kind].index(label) % len(CENTRES)]
        x, y = rng.normal(centre, 0.55)
        distance = {"KNOWN": 0.2, "UNFAMILIAR": 0.8, "NOISE": 0.6, "AMBIGUOUS": 0.5}[category] + rng.uniform(-0.08, 0.08)
        noise = 0.92 if category == "NOISE" else float(rng.uniform(0.03, 0.2))
        decisions.append({
            "unit_id": unit_id, "obs_id": obs["obs_id"], "unit_type": kind, "space": space, "category": category,
            "species": [label] if category == "KNOWN" else [], "confidence": float(rng.uniform(0.7, 0.97)),
            "fallback_rank": None, "fallback_name": None, "fallback_score": None,
            "gate_trace_json": json.dumps([
                {"gate": "quality", "value": round(quality, 2), "threshold": 0.45, "passed": quality >= 0.45},
                {"gate": "noise", "value": round(noise, 2), "threshold": 0.8, "passed": noise < 0.8},
                {"gate": "distance", "value": round(float(distance), 2), "threshold": 0.55, "passed": bool(distance < 0.55)}]),
            "score_breakdown_json": json.dumps({
                "probe": round(1 - float(distance), 2), "distance": round(-float(distance), 2),
                "quality": round(quality, 2), "noise": round(-noise, 2)}),
            "eco_plausibility": None, "eco_flag": "no_data",
            "reason": REASONS[category].format(label=label),
        })
        predictions.append({"unit_id": unit_id, "obs_id": obs["obs_id"], "unit_type": kind, "space": space,
                            "probe_top_labels": order[kind][:1], "probe_top_probs": [0.5] * len(order[kind][:1]),
                            "margin": 0.1, "entropy": 0.5, "knn_dist": float(distance), "proto_dist": float(distance),
                            "nearest_ref_unit_ids": []})
        points.append({"unit_id": unit_id, "space": space, "cluster_id": 0 if category == "UNFAMILIAR" else -1,
                       "membership_prob": 1.0 if category == "UNFAMILIAR" else 0.0, "umap_x": float(x), "umap_y": float(y)})

    for obs in observations:
        if not obs["readable"]:
            continue
        quality = float(rng.uniform(0.4, 1))
        if obs["modality"] == "audio":
            # One-second windows give the map enough points. Real ones are longer.
            for i, start in enumerate(np.arange(0, max(0.5, obs["duration_s"] - 0.99), 0.5)):
                unit_id = audio_unit_id(obs["obs_id"], i)
                windows.append({"unit_id": unit_id, "obs_id": obs["obs_id"], "start_s": float(start),
                                "end_s": float(min(start + 1, obs["duration_s"])), "model": "sample", "emb_row": len(windows),
                                "ssl_emb_row": None, "rms_db": -30.0, "snr_db_est": 10.0, "clipping_frac": 0.0,
                                "quality": quality, "noise_prob": None, "pt_top_labels": [], "pt_top_scores": []})
                decide(unit_id, obs, "audio", quality)
            continue
        empty = bool(obs["is_noise_label"]) or obs["label"] is None
        unit_id = image_unit_id(obs["obs_id"], -1 if empty else 0)
        box = (0.25, 0.3, 0.5, 0.45)
        dets.append({"unit_id": unit_id, "obs_id": obs["obs_id"], "det_idx": -1 if empty else 0,
                     "det_category": "empty" if empty else "animal", "det_conf": None if empty else 0.8,
                     **{f"bbox_{k}": None if empty else v for k, v in zip("xywh", box)}, "crop_path": None,
                     "bioclip_emb_row": None if empty else len(dets), "dino_emb_row": None if empty else len(dets),
                     "blur_var": 100.0, "brightness": 100.0, "contrast": 40.0, "bbox_area_frac": None if empty else 0.22,
                     "quality": quality, "pt_top_labels": [], "pt_top_scores": [], "taxo_json": "{}"})
        decide(unit_id, obs, "image", quality)

    for p in predictions:  # nearest examples must exist, so fill them once all units do
        pool = [d["unit_id"] for d in decisions if d["unit_type"] == p["unit_type"] and d["category"] == "KNOWN"]
        p["nearest_ref_unit_ids"] = [str(u) for u in rng.choice(pool, min(3, len(pool)), replace=False)]

    cases = []
    for number, (kind, space) in enumerate((("audio", "perch"), ("image", "bioclip")), 1):
        members = [d for d in decisions if d["unit_type"] == kind and d["category"] == "UNFAMILIAR"]
        if not members:
            continue
        sources = {d["obs_id"] for d in members}
        sites = {o["site_id"] for o in observations if o["obs_id"] in sources and o["site_id"]}
        cases.append({
            "case_id": f"C-{number:02d}", "space": space, "cluster_id": 0, "size": len(members), "status": "candidate",
            "coherence": 0.8, "stability": 0.7, "source_entropy": 0.9, "n_sources": len(sources),
            "nearest_known": order[kind][0] if order[kind] else None, "nearest_known_dist": 0.8,
            "fallback": None, "time_span": [], "sites": sorted(sites), "priority": 0.8 - 0.2 * number,
            "priority_breakdown": {"dissimilarity": 0.2, "recurrence": 0.12, "coherence": 0.12, "quality": 0.08, "noise_penalty": -0.02},
            "representatives": [d["unit_id"] for d in members[:3]], "contradictions": [],
            "next_step": "Listen to the three examples, then ask for a recording at first light."
            if kind == "audio" else "Compare the three photos, then check the camera's other nights."})

    # The tables point at embeddings, so the files must exist. The map does not use them.
    for space, size, count in (("perch", 1536, len(windows)), ("bioclip", 768, len(dets)), ("dinov2", 384, len(dets))):
        write_embeddings(cfg, space, rng.normal(size=(count, size)).astype("float32"), model="sample", model_version="0")
    write_table(cfg, "audio_windows", windows)
    write_table(cfg, "image_dets", dets)
    write_table(cfg, "decisions", decisions)
    write_table(cfg, "predictions", predictions)
    write_table(cfg, "clusters", points)
    write_json(cfg.artifacts / "cases.json", cases)
    write_json(cfg.artifacts / "FIXTURE.json", {"note": "made-up decisions on real files; never report from this folder"})
    return cfg


if __name__ == "__main__":
    config = load_config("configs/sample.yaml")
    if not config.root.is_dir():
        sys.exit("data/smoke is missing. Build it with: python -m scripts.data.make_smoke")
    print(f"wrote {make_sample(config).artifacts}")
