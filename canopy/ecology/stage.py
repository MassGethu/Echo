"""Write eco_scores.parquet from train groups and decontaminated public counts."""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
import yaml
from tqdm import tqdm

from canopy.common import (Config, is_fresh, load_config, read_table, stage_parser,
                           stage_run, table_path, write_table)

DEFAULT_SETTINGS = Path(__file__).resolve().parents[2] / 'configs/reference/ecology.yaml'


def load_settings(path: str | Path) -> dict:
    """Read Data-owned settings without extending the shared dataset schema."""
    settings = yaml.safe_load(Path(path).read_text())
    for key in ('lat_edges', 'lon_edges', 'hour_edges'):
        edges = settings[key]
        if len(edges) < 2 or any(b <= a for a, b in zip(edges, edges[1:])):
            raise ValueError(f'{key} must be increasing edges')
    if settings['regional_strength'] <= 0 or settings['hour_strength'] <= 0:
        raise ValueError('Smoothing strengths must be positive')
    if settings['hour_min_groups'] < 1 or not 0 < settings['probability_floor'] < 1:
        raise ValueError('Invalid hour support or probability floor')
    return settings


def bin_index(value: float, edges: list[float]) -> int | None:
    """Return a half-open bin index, with no extrapolation or location imputation."""
    for index, (left, right) in enumerate(zip(edges, edges[1:])):
        if left <= value < right:
            return index
    return None


def grid_cell(lat: object, lon: object, settings: dict) -> str | None:
    """Map actual coordinates to a configured coarse cell, or return no data."""
    try:
        latitude, longitude = float(lat), float(lon)
        if not math.isfinite(latitude) or not math.isfinite(longitude):
            return None
        i = bin_index(latitude, settings['lat_edges'])
        j = bin_index(longitude, settings['lon_edges'])
        return None if i is None or j is None else f'{i}:{j}'
    except (ValueError, TypeError):
        return None


def context(row: dict, settings: dict) -> tuple[int, str, int | None] | None:
    """Use month/cell; use UTC hour only if the original string contains a clock."""
    stamp = pd.to_datetime(row.get('timestamp'), utc=True, errors='coerce')
    cell = grid_cell(row.get('lat'), row.get('lon'), settings)
    if pd.isna(stamp) or cell is None:
        return None
    raw = row.get('timestamp_raw')
    real_clock = isinstance(raw, str) and bool(re.search(r'(?:T|\s)\d{2}:\d{2}', raw))
    hour = bin_index(stamp.hour, settings['hour_edges']) if real_clock else None
    return int(stamp.month), cell, hour


def own_ids(observations: pd.DataFrame, settings: dict) -> tuple[set[str], bool]:
    """Read provenance IDs only, including query rows; never inspect their labels."""
    identifiers, missing = set(), False
    for value in observations.get('env_json', pd.Series(dtype=object)):
        try:
            env = json.loads(value) if isinstance(value, str) else {}
        except (ValueError, TypeError):
            missing = True
            continue
        found = None
        for key in settings['own_id_keys']:
            value = env.get(key)
            if isinstance(value, (int, float)) and np.isfinite(value) and int(value) == value:
                value = str(int(value))
            if isinstance(value, str) and value.isdecimal():
                found = value
                break
        if found:
            identifiers.add(found)
        elif env.get('source') in settings['gbif_source_names']:
            missing = True
    return identifiers, missing


def reference_counts(observations: pd.DataFrame, settings: dict,
                     warn: Callable[[str], None]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Subtract own record IDs before fitting; unsafe/missing ledgers disable public counts."""
    species = pd.read_csv(settings['species_counts'])
    classes = pd.read_csv(settings['class_counts'])
    for frame in (species, classes):
        if (not np.isfinite(frame['n_records']).all() or (frame['n_records'] < 0).any() or
                (frame['n_records'] % 1 != 0).any()):
            raise ValueError('Reference counts must be nonnegative integers')
    identifiers, missing = own_ids(observations, settings)
    ledger_path = Path(settings['own_ledger'])
    ledger = pd.read_csv(ledger_path, dtype={'gbif_id': str}) if ledger_path.exists() else pd.DataFrame()
    if missing or (identifiers and (ledger.empty or 'membership_verified' not in ledger or
                                   not identifiers <= set(ledger['gbif_id']) or
                                   not ledger.loc[ledger['gbif_id'].isin(identifiers), 'membership_verified'].eq(True).all())):
        warn('Own GBIF provenance incomplete: public counts disabled; using train groups only')
        species['n_records'] = 0
        classes['n_records'] = 0
        return species, classes
    if not identifiers:
        return species, classes
    if ledger['gbif_id'].duplicated().any():
        raise ValueError('Own-record ledger has duplicate IDs')
    removed = 0
    for row in ledger[ledger['gbif_id'].isin(identifiers)].to_dict('records'):
        if str(row['included']).lower() != 'true':
            continue
        for frame in (classes, species):
            mask = ((frame['month'] == row['month']) & (frame['cell_id'] == row['cell_id']) &
                    (frame['class'] == row['class']))
            if frame is classes and int(mask.sum()) != 1:
                warn('Own ledger outside count grid: public counts disabled; using train groups only')
                species['n_records'] = 0
                classes['n_records'] = 0
                return species, classes
            if frame is species:
                mask &= frame['species'] == row['species']
            frame.loc[mask, 'n_records'] -= 1
        removed += 1
    if any((frame['n_records'] < 0).any() for frame in (species, classes)):
        warn('Own ledger conflicts with count snapshot: public counts disabled; using train groups only')
        species['n_records'] = 0
        classes['n_records'] = 0
    else:
        warn(f'Removed {removed} counted own GBIF records; verified {len(identifiers)} provenance IDs before fitting')
    return species, classes


@dataclass
class Model:
    """In-memory group counts; candidates and hour support come only from train/known."""
    settings: dict
    candidates: dict[str, str]
    local_species: Counter
    local_class: Counter
    regional_species: Counter
    regional_class: Counter
    hour_species: Counter
    hour_class: Counter
    groups: dict[str, set[str]]
    clock_groups: dict[tuple[str, int, str], set[str]]


def fit(observations: pd.DataFrame, splits: pd.DataFrame, settings: dict,
        warn: Callable[[str], None]) -> Model:
    """Fit only train/known labels, deduplicating group/species/month/cell contributions."""
    species, classes = reference_counts(observations, settings, warn)
    taxonomy = dict(zip(species['species'], species['class']))
    assigned = splits[(splits['split'] == 'train') & (splits['role'] == 'known')][['obs_id', 'group_id']]
    train = observations.merge(assigned, on='obs_id', how='inner', validate='one_to_one')
    if 'readable' in train:
        train = train[train['readable']]
    candidates = {s: taxonomy[s] for s in train['label'].dropna().unique() if s in taxonomy}
    local_species, local_class = Counter(), Counter()
    for row in species.to_dict('records'):
        local_species[(row['species'], int(row['month']), row['cell_id'])] += int(row['n_records'])
    for row in classes.to_dict('records'):
        local_class[(row['class'], int(row['month']), row['cell_id'])] += int(row['n_records'])
    groups, clock_groups = defaultdict(set), defaultdict(set)
    hour_species, hour_class = Counter(), Counter()
    seen, hour_seen = set(), set()
    for row in train.to_dict('records'):
        label, group = row['label'], row['group_id']
        ctx = context(row, settings)
        if label not in candidates or pd.isna(group) or ctx is None:
            continue
        month, cell, hour = ctx
        tax_class = candidates[label]
        groups[tax_class].add(str(group))
        key = (str(group), label, month, cell)
        if key not in seen:
            seen.add(key)
            local_species[(label, month, cell)] += 1
            local_class[(tax_class, month, cell)] += 1
        if hour is not None:
            clock_groups[(tax_class, month, cell)].add(str(group))
            key = (*key, hour)
            if key not in hour_seen:
                hour_seen.add(key)
                hour_species[(label, month, cell, hour)] += 1
                hour_class[(tax_class, month, cell, hour)] += 1
    regional_species, regional_class = Counter(), Counter()
    for (label, _, _), n in local_species.items():
        regional_species[label] += n
    for (tax_class, _, _), n in local_class.items():
        regional_class[tax_class] += n
    return Model(settings, candidates, local_species, local_class, regional_species, regional_class,
                 hour_species, hour_class, groups, clock_groups)


def score(model: Model, queries: pd.DataFrame) -> list[dict]:
    """Predict from metadata only. Return evidence rows; never read/write categories or labels."""
    rows = []
    settings = model.settings
    # Explicitly discard labels before transforming any query observations.
    features = queries[[c for c in ('obs_id', 'timestamp', 'timestamp_raw', 'lat', 'lon', 'readable') if c in queries]]
    for row in tqdm(features.to_dict('records'), desc='Ecology', disable=len(features) < 100):
        ctx = context(row, settings)
        if ctx is None or row.get('readable') is False:
            continue
        month, cell, hour = ctx
        shares, contexts = {}, {}
        for label, tax_class in model.candidates.items():
            regional_total = model.regional_class[tax_class]
            if regional_total <= 0:
                continue
            regional = model.regional_species[label] / regional_total
            alpha = settings['regional_strength']
            value = (model.local_species[(label, month, cell)] + alpha * regional) / (
                model.local_class[(tax_class, month, cell)] + alpha)
            used_hour = hour is not None and len(model.clock_groups[(tax_class, month, cell)]) >= settings['hour_min_groups']
            if used_hour:
                strength = settings['hour_strength']
                value = (model.hour_species[(label, month, cell, hour)] + strength * value) / (
                    model.hour_class[(tax_class, month, cell, hour)] + strength)
            shares[label] = max(float(value), settings['probability_floor'])
            contexts[label] = {'month': month, 'cell_id': cell, 'class': tax_class,
                               'hour_bin': int(hour) if used_hour else None,
                               'clock_basis': 'UTC; verified in timestamp_raw' if used_hour else None}
        total, best = sum(shares.values()), max(shares.values(), default=0)
        if total <= 0:
            continue
        for label, value in shares.items():
            rows.append({'obs_id': row['obs_id'], 'species': label, 'log_prior': math.log(value / total),
                         'eco_plausibility': value / best, 'n_support': len(model.groups[model.candidates[label]]),
                         'context_json': json.dumps(contexts[label], sort_keys=True)})
    return rows


def main(argv: list[str] | None = None) -> None:
    """Read shared config/artifacts, fit train groups, atomically write eco_scores and stage log."""
    parser = stage_parser(__doc__)
    parser.add_argument('--settings', default=str(DEFAULT_SETTINGS))
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    settings = load_settings(args.settings)
    output = table_path(cfg, 'eco_scores')
    inputs = [cfg.path, Path(args.settings), Path(__file__), table_path(cfg, 'observations'),
              table_path(cfg, 'splits'), *(Path(settings[k]) for k in ('species_counts', 'class_counts', 'own_ledger'))]
    if args.limit is None and not args.force and is_fresh([output], inputs):
        print(f'[ecology] {cfg.dataset_id}: up to date')
        return
    with stage_run(cfg, 'ecology') as run:
        observations = read_table(cfg, 'observations')
        splits = read_table(cfg, 'splits')
        run.n_in = len(observations)
        model = fit(observations, splits, settings, run.warn)
        queries = observations
        if args.limit is not None:
            if args.limit < 0:
                raise ValueError('--limit must be nonnegative')
            queries = observations.groupby('modality', sort=False).head(args.limit)
        rows = score(model, queries)
        write_table(cfg, 'eco_scores', rows)
        run.n_out = len(rows)
        if not rows:
            run.warn('No usable metadata or supported train species; wrote valid empty eco_scores')
        if args.limit is not None:
            import os
            os.utime(output, (0, 0))


if __name__ == '__main__':
    main()
