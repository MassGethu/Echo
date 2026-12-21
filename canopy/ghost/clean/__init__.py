"""Conservative, deterministic cleaning for the Ghost survey tables."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from collections import Counter

import numpy as np
import pandas as pd

from canopy.common import Config, stage_run
from canopy.common.io import write_json, write_table
from canopy.common.schemas import TABLES, KEYS
from canopy.ghost.config import RAW_FILES

TABLE_NAMES = ('ghost_sites', 'ghost_species', 'ghost_surveys', 'ghost_detections',
               'ghost_habitat', 'ghost_truth')
INDEXES = {'initial_canopy', 'initial_isolation', 'audio_suitability', 'camera_suitability',
           'noise_index', 'obstruction_index', 'rain_index', 'canopy_fraction',
           'fragmentation', 'disturbance_index', 'water_availability', 'model_score'}
NUMERIC = INDEXES | {'elevation_m', 'audit_cost', 'conservation_weight', 'replicate',
                     'scheduled_minutes', 'active_minutes', 'event_count'}
INTEGER = {'audit_cost', 'conservation_weight', 'replicate', 'event_count'}
ENUMS = {'region': {'NORTH', 'CENTRAL', 'SOUTH'}, 'modality': {'audio', 'camera'},
         'firmware': {'F1', 'F2'}, 'time_of_day': {'dawn', 'day', 'night'}}
PATTERNS = {'site_id': (r'SITE[- ]?(\d+)', lambda m: f'SITE-{int(m[1]):03d}'),
            'species_id': (r'SP[- ]?(\d+)', lambda m: f'SP{int(m[1]):02d}'),
            'survey_id': (r'SITE[- ]?(\d+)-W(\d+)-V(\d+)',
                          lambda m: f'SITE-{int(m[1]):03d}-W{int(m[2])}-V{int(m[3]):02d}')}


def run(cfg: Config) -> None:
    """Read only the six contracted CSVs; write clean tables, report and stage log.

    Invalid nullable cells become null; invalid required cells and ambiguous keys
    are quarantined by dropping and counting them, never by guessing a value.
    """
    fixes = Counter()
    inputs = {}
    frames = {}
    flags = {}

    def mark(file, index, issue, action='flag'):
        fixes[file, issue, action] += 1
        flags[file][index].add(issue)

    with stage_run(cfg, 'clean') as log:
        for file, table in zip(RAW_FILES, TABLE_NAMES):
            path = cfg.root / file
            raw = pd.read_csv(path, dtype=str, keep_default_na=False)
            inputs[file] = {'rows': len(raw), 'sha1': hashlib.sha1(path.read_bytes()).hexdigest()}
            log.n_in += len(raw)
            flags[file] = {i: set() for i in raw.index}
            # Exact input duplicates are counted separately from canonical key collisions.
            dup = raw.duplicated()
            fixes[file, 'exact_duplicate', 'drop'] += int(dup.sum())
            duplicate_keys = set(map(tuple, raw.loc[raw.duplicated(keep=False), list(KEYS[table])].values))
            df = raw.loc[~dup].astype(object).copy()
            signatures = {}
            for i, row in df.iterrows():
                signatures[i] = []
                if tuple(row[k] for k in KEYS[table]) in duplicate_keys:
                    flags[file][i].add('exact_duplicate')
                for col, value in row.items():
                    text = value.strip()
                    if text.upper() in {'', 'NA', 'N/A', 'NULL', 'NAN'}:
                        df.at[i, col] = None
                        mark(file, i, f'missing_{col}', 'null')
                        signatures[i].append(None)
                        continue
                    result = text
                    if col in PATTERNS:
                        pattern, formatter = PATTERNS[col]
                        match = re.fullmatch(pattern, text.upper())
                        try:
                            result = formatter(match) if match else None
                        except ValueError:
                            result = None
                    elif col == 'wave':
                        match = re.fullmatch(r'W(\d+)', text.upper())
                        result = f'W{int(match[1])}' if match else None
                        if result not in cfg['waves']:
                            result = None
                    elif col in ENUMS:
                        result = text.lower() if col in {'modality', 'time_of_day'} else text.upper()
                        if result not in ENUMS[col]:
                            result = None
                    elif col in {'reported_detection', 'occupied'}:
                        result = {'0': 0, '1': 1, 'false': 0, 'true': 1}.get(text.lower())
                    elif col in NUMERIC:
                        percent = col == 'model_score' and text.endswith('%')
                        try:
                            result = float(text[:-1] if percent else text)
                            if percent:
                                result /= 100
                                mark(file, i, 'percentage_model_score', 'divide_100')
                            if (not np.isfinite(result) or
                                (col in INDEXES and not 0 <= result <= 1) or
                                (col in {'scheduled_minutes', 'active_minutes', 'event_count', 'replicate'} and result < 0) or
                                (col == 'audit_cost' and result < 1) or
                                (col in INTEGER and (result != int(result) or not -(2**63) <= result < 2**63))):
                                result = None
                        except (ValueError, OverflowError):
                            result = None
                    df.at[i, col] = result
                    if col in TABLES[table] and TABLES[table][col].pattern and result is not None:
                        if not re.fullmatch(TABLES[table][col].pattern, str(result)):
                            result = None
                            df.at[i, col] = None
                    if result is None:
                        mark(file, i, f'invalid_{col}', 'null')
                    elif col not in NUMERIC and col not in {'reported_detection', 'occupied'} and result != value:
                        mark(file, i, f'normalized_{col}', 'normalize')
                    elif col in {'reported_detection', 'occupied'} and text.lower() in {'true', 'false'}:
                        mark(file, i, f'boolean_{col}', 'normalize')
                    signatures[i].append(result if result is not None else ('invalid', text))
            if table == 'ghost_truth':
                cal_membership = set(df.site_id.dropna())
            # No truth or categorical/key value can be fabricated to satisfy a non-null schema.
            required = [c for c, spec in TABLES[table].items() if not spec.null and c in df]
            bad = df[required].isna().any(axis=1)
            fixes[file, 'invalid_required_row', 'drop'] += int(bad.sum())
            df = df.loc[~bad].copy()
            keys = KEYS[table]
            fixes[file, 'conflicting_duplicate', 'drop_all_key_rows'] += 0
            collisions = df.duplicated(keys, keep=False)
            drop = set()
            for _, group in df.loc[collisions].groupby(keys, dropna=False):
                if len({tuple(signatures[i]) for i in group.index}) == 1:
                    drop.update(group.index[1:])
                    flags[file][group.index[0]].add('canonical_duplicate')
                    fixes[file, 'canonical_duplicate', 'drop'] += len(group) - 1
                else:
                    drop.update(group.index)
                    fixes[file, 'conflicting_duplicate', 'drop_all_key_rows'] += len(group)
            df = df.drop(index=list(drop))
            frames[table] = df

        sites, species, surveys, detections, habitat, truth = (frames[t] for t in TABLE_NAMES)
        cal = cal_membership
        sites['site_set'] = np.where(sites.site_id.isin(cal), 'CAL', 'BLIND')
        valid_sites, valid_species = set(sites.site_id), set(species.species_id)
        for table, file in zip(TABLE_NAMES, RAW_FILES):
            df = frames[table]
            bad = pd.Series(False, index=df.index)
            if 'site_id' in df and table != 'ghost_sites':
                bad |= ~df.site_id.isin(valid_sites)
            if 'species_id' in df and table != 'ghost_species':
                bad |= ~df.species_id.isin(valid_species)
            fixes[file, 'unknown_reference', 'drop'] += int(bad.sum())
            frames[table] = df.loc[~bad].copy()
        surveys = frames['ghost_surveys']
        for i, row in surveys.iterrows():
            if row.active_minutes is not None and row.scheduled_minutes is not None and row.active_minutes > row.scheduled_minutes:
                surveys.at[i, 'active_minutes'] = None
                mark('surveys.csv', i, 'active_above_scheduled', 'null')
            if not row.survey_id.startswith(f'{row.site_id}-{row.wave}-'):
                mark('surveys.csv', i, 'survey_id_mismatch')
        surveys['effort_fraction'] = [a / s if a is not None and s is not None and s > 0 else None
                                      for a, s in zip(surveys.active_minutes, surveys.scheduled_minutes)]
        for i in surveys.index[surveys.effort_fraction.isna()]:
            mark('surveys.csv', i, 'missing_effort_fraction', 'null')
        detections = frames['ghost_detections']
        orphan = ~detections.survey_id.isin(set(surveys.survey_id))
        fixes['detector_outputs.csv', 'orphan_survey', 'drop'] += int(orphan.sum())
        detections = detections.loc[~orphan].copy()
        lookup = surveys.set_index('survey_id')
        for col in ('site_id', 'wave'):
            detections[col] = detections.survey_id.map(lookup[col])
        for i, row in detections.iterrows():
            if not row.survey_id.startswith(f'{row.site_id}-{row.wave}-'):
                mark('detector_outputs.csv', i, 'survey_id_mismatch')
        detections = detections.rename(columns={'reported_detection': 'detected'})
        frames['ghost_detections'] = detections
        for i in surveys.index[~surveys.survey_id.isin(set(detections.survey_id))]:
            mark('surveys.csv', i, 'no_detector_rows', 'keep')
        fixes['surveys.csv', 'no_detector_rows', 'keep'] += 0
        rows_out = {}
        for file, table in zip(RAW_FILES, TABLE_NAMES):
            df = frames[table]
            if 'quality_flags' in TABLES[table]:
                df['quality_flags'] = [';'.join(sorted(flags[file][i])) for i in df.index]
            df = df[list(TABLES[table])].sort_values(KEYS[table]).reset_index(drop=True)
            write_table(cfg, table, df)
            rows_out[table] = len(df)
        # Source modification time makes reruns byte-identical, including the report.
        created = datetime.fromtimestamp(max((cfg.root / f).stat().st_mtime for f in RAW_FILES), timezone.utc).isoformat()
        write_json(cfg.artifacts / 'cleaning_report.json', {
            'created_at': created, 'inputs': inputs,
            'fixes': [{'file': f, 'issue': issue, 'rows': n, 'action': action}
                      for (f, issue, action), n in sorted(fixes.items())],
            'rows_out': rows_out})
        log.n_out = sum(rows_out.values())
        for (file, issue, action), n in sorted(fixes.items()):
            if n and issue == 'conflicting_duplicate':
                log.warn(f'{file}: {n} conflicting key rows quarantined')
