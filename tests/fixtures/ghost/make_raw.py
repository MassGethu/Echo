"""Small synthetic Ghost dataset with known truth, in the organisers' raw format and with their kinds of dirt.

    python -m tests.fixtures.ghost.make_raw            # writes data/raw/ghost_fixture/

Same six CSV files as the real data, plus ``fixture_full_truth.csv`` (truth for every site,
BLIND included) so tests can check that a model recovers it. The clean stage must ignore that file.
The survey design copies the real one: field effort halves in NORTH and CENTRAL from W2, and the
noisier, more sensitive firmware F2 runs everywhere in SOUTH and at night elsewhere from W2.
Values are synthetic. Never report numbers computed from them.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

REGIONS = ("NORTH", "CENTRAL", "SOUTH")
WAVES = ("W0", "W1", "W2", "W3")
TIMES = ("dawn", "day", "night")
SITES_PER_REGION = 8
N_SPECIES = 6
REPLICATES = 6
FALSE_POSITIVE = {"F1": 0.04, "F2": 0.09}
F2_BOOST = 1.5
# True change in occupancy from W0-W1 to W2-W3, by region: CENTRAL loses most, SOUTH is flat.
REGION_LOSS = {"NORTH": 0.10, "CENTRAL": 0.25, "SOUTH": 0.02}


def clean_frames(seed: int = 7) -> dict[str, pd.DataFrame]:
    """The clean tables and the full truth, before any dirt is added."""
    rng = np.random.default_rng(seed)
    sites = pd.DataFrame([
        {"site_id": f"SITE-{i + 1:03d}", "region": region, "elevation_m": int(rng.integers(700, 2100)),
         "initial_canopy": round(rng.uniform(0.3, 0.95), 3), "initial_isolation": round(rng.uniform(0.05, 0.95), 3),
         "audit_cost": int(rng.integers(1, 6))}
        for i, region in enumerate(r for r in REGIONS for _ in range(SITES_PER_REGION))
    ])
    sites["site_set"] = ["CAL" if i % 2 == 0 else "BLIND" for i in range(len(sites))]
    species = pd.DataFrame([
        {"species_id": f"SP{j + 1:02d}", "guild": ("canopy_bird", "ground_mammal", "amphibian")[j % 3],
         "audio_suitability": round(rng.uniform(0.3, 0.9), 3), "camera_suitability": round(rng.uniform(0.25, 0.7), 3),
         "conservation_weight": int(rng.integers(1, 5))}
        for j in range(N_SPECIES)
    ])
    truth, surveys, detections, habitat = [], [], [], []
    for site in sites.itertuples():
        base = rng.uniform(0.25, 0.8, N_SPECIES)
        canopy = site.initial_canopy
        for w, wave in enumerate(WAVES):
            late = w >= 2
            canopy = float(np.clip(canopy - (0.06 if late and site.region == "CENTRAL" else 0.0) + rng.normal(0, 0.02), 0, 1))
            habitat.append({"site_id": site.site_id, "wave": wave, "canopy_fraction": round(canopy, 3),
                            "fragmentation": round(rng.uniform(0.1, 0.9), 3),
                            "disturbance_index": round(rng.uniform(0.1, 0.7) + (0.1 if late else 0), 3),
                            "water_availability": round(rng.uniform(0.2, 0.9), 3)})
            psi = np.clip(base - (REGION_LOSS[site.region] if late else 0.0), 0.02, 0.98)
            occupied = (rng.random(N_SPECIES) < psi).astype(int)
            for j in range(N_SPECIES):
                truth.append({"site_id": site.site_id, "species_id": f"SP{j + 1:02d}", "wave": wave,
                              "occupied": int(occupied[j])})
            for rep in range(1, REPLICATES + 1):
                tod = TIMES[(rep - 1) % 3]
                f2 = late and (site.region == "SOUTH" or tod == "night")
                firmware = "F2" if f2 else "F1"
                for modality, minutes in (("audio", 60), ("camera", 240)):
                    share = rng.uniform(0.25, 0.6) if late and site.region != "SOUTH" else rng.uniform(0.6, 0.95)
                    active = round(minutes * share)
                    survey_id = f"{site.site_id}-{wave}-V{rep:02d}"
                    if modality == "camera":
                        survey_id = f"{site.site_id}-{wave}-V{rep + REPLICATES:02d}"
                    noise = rng.uniform(0.05, 0.8)
                    surveys.append({"survey_id": survey_id, "site_id": site.site_id, "wave": wave,
                                    "replicate": rep if modality == "audio" else rep + REPLICATES,
                                    "modality": modality, "scheduled_minutes": minutes, "active_minutes": active,
                                    "noise_index": round(noise, 3), "obstruction_index": round(rng.uniform(0.05, 0.8), 3),
                                    "rain_index": round(rng.uniform(0.05, 0.8), 3), "firmware": firmware,
                                    "time_of_day": tod})
                    for j, sp in enumerate(species.itertuples()):
                        suit = sp.audio_suitability if modality == "audio" else sp.camera_suitability
                        rate = 0.45 * suit * share * (1 - 0.5 * noise) * (F2_BOOST if f2 else 1.0)
                        hit = occupied[j] and rng.random() < min(rate, 0.95)
                        hit = hit or rng.random() < FALSE_POSITIVE[firmware]
                        score = float(np.clip(rng.normal(0.75 if hit else 0.18, 0.12), 0, 1))
                        detections.append({"survey_id": survey_id, "species_id": sp.species_id,
                                           "reported_detection": int(hit), "model_score": round(score, 4),
                                           "event_count": int(rng.integers(1, 6)) if hit else 0})
    truth = pd.DataFrame(truth)
    return {"sites": sites, "species": species, "surveys": pd.DataFrame(surveys),
            "detections": pd.DataFrame(detections), "habitat": pd.DataFrame(habitat), "truth": truth}


def _jitter(values: pd.Series, rng, share: float) -> pd.Series:
    """Spread case and whitespace variants over a share of the values."""
    out = values.astype(str).copy()
    pick = rng.random(len(out)) < share
    styles = rng.integers(0, 3, len(out))
    out[pick & (styles == 0)] = " " + out[pick & (styles == 0)] + " "
    out[pick & (styles == 1)] = out[pick & (styles == 1)] + " "
    out[pick & (styles == 2)] = out[pick & (styles == 2)].str.lower()
    return out


def write_raw(folder: Path, seed: int = 7) -> dict[str, pd.DataFrame]:
    """Write dirty raw CSVs into ``folder``. Returns the clean frames."""
    rng = np.random.default_rng(seed + 1)
    frames = clean_frames(seed)
    folder.mkdir(parents=True, exist_ok=True)
    sites = frames["sites"].drop(columns="site_set")
    sites.to_csv(folder / "sites.csv", index=False)
    frames["species"].to_csv(folder / "species.csv", index=False)

    surveys = frames["surveys"].copy().astype(object)
    for column in ("site_id", "wave", "modality", "firmware", "time_of_day"):
        surveys[column] = _jitter(surveys[column], rng, 0.03)
    for column in ("noise_index", "obstruction_index", "rain_index", "active_minutes"):
        rows = rng.choice(len(surveys), 4, replace=False)
        surveys.loc[rows[:2], column] = np.nan
        surveys.loc[rows[2], column] = -0.05 if column != "active_minutes" else -3
        surveys.loc[rows[3], column] = 1.27 if column != "active_minutes" else 300
    surveys = pd.concat([surveys, surveys.sample(6, random_state=seed)], ignore_index=True)
    surveys.to_csv(folder / "surveys.csv", index=False)

    det = frames["detections"].copy().astype(object)
    det["survey_id"] = _jitter(det["survey_id"], rng, 0.02)
    det["species_id"] = _jitter(det["species_id"], rng, 0.02)
    words = rng.random(len(det)) < 0.01
    det.loc[words, "reported_detection"] = det.loc[words, "reported_detection"].map({0: "false", 1: "true"})
    pct = rng.random(len(det)) < 0.01
    det.loc[pct, "model_score"] = det.loc[pct, "model_score"].map(lambda v: f"{100 * v:.2f}%")
    gone = rng.random(len(det)) < 0.05
    det.loc[gone, ["reported_detection", "model_score", "event_count"]] = np.nan
    orphans = det.sample(20, random_state=seed).copy()
    orphans["survey_id"] = [f"SITE-{900 + i:03d}-W0-V01" for i in range(len(orphans))]
    det = pd.concat([det, det.sample(30, random_state=seed + 2), orphans], ignore_index=True)
    det.to_csv(folder / "detector_outputs.csv", index=False)

    hab = frames["habitat"].copy()
    hab.loc[rng.choice(len(hab), 3, replace=False), "fragmentation"] = np.nan
    hab.loc[rng.choice(len(hab), 2, replace=False), "canopy_fraction"] = 1.27
    hab = pd.concat([hab, hab.sample(3, random_state=seed)], ignore_index=True)
    hab.to_csv(folder / "habitat_by_wave.csv", index=False, na_rep="NA")

    cal = set(frames["sites"].loc[frames["sites"]["site_set"] == "CAL", "site_id"])
    frames["truth"][frames["truth"]["site_id"].isin(cal)].to_csv(folder / "reference_occupancy.csv", index=False)
    frames["truth"].to_csv(folder / "fixture_full_truth.csv", index=False)
    return frames


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="data/raw/ghost_fixture")
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args(argv)
    write_raw(Path(args.out), args.seed)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
