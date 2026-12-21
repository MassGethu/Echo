"""Known-dirt counts, null policy, reference boundaries and reproducibility."""
import json
from pathlib import Path

import pandas as pd
import pytest

from canopy.common.config import Config
from canopy.common.validate import check_dataset
from canopy.ghost.clean import run
from tests.fixtures.ghost.make_raw import write_raw


@pytest.fixture
def cfg(tmp_path):
    raw = tmp_path / 'raw'
    write_raw(raw)
    return Config(path=Path('configs/ghost/ghost_fixture.yaml'),
                  data={'dataset_id': 'clean_test', 'root': str(raw), 'waves': ['W0', 'W1', 'W2', 'W3']},
                  artifacts_root=tmp_path / 'artifacts')


def read(cfg, name):
    return pd.read_parquet(cfg.artifacts / f'ghost_{name}.parquet')


def counts(cfg):
    report = json.loads((cfg.artifacts / 'cleaning_report.json').read_text())
    return {(r['file'], r['issue']): r['rows'] for r in report['fixes']}


def test_known_dirt_and_nulls(cfg):
    run(cfg)
    assert check_dataset(cfg.artifacts) == []
    c = counts(cfg)
    assert c['surveys.csv', 'exact_duplicate'] == 6
    assert c['detector_outputs.csv', 'exact_duplicate'] == 30
    assert c['habitat_by_wave.csv', 'exact_duplicate'] == 3
    assert c['detector_outputs.csv', 'orphan_survey'] == 20
    assert c['detector_outputs.csv', 'missing_reported_detection'] == 339
    assert c['detector_outputs.csv', 'percentage_model_score'] == 66
    for col in ['noise_index', 'obstruction_index', 'rain_index']:
        assert c['surveys.csv', f'invalid_{col}'] == 2
        assert c['surveys.csv', f'missing_{col}'] == 2
    assert c['surveys.csv', 'active_above_scheduled'] == 1
    assert c['surveys.csv', 'invalid_active_minutes'] == 1
    assert c['surveys.csv', 'missing_effort_fraction'] == 4
    assert c['habitat_by_wave.csv', 'invalid_canopy_fraction'] == 2
    assert c['habitat_by_wave.csv', 'missing_fragmentation'] == 3
    for name, n, flagged in [('surveys', 1152, 134), ('detections', 6912, 769), ('habitat', 96, 8)]:
        table = read(cfg, name)
        assert len(table) == n
        assert table.quality_flags.ne('').sum() == flagged
    sites, truth = read(cfg, 'sites'), read(cfg, 'truth')
    assert len(truth) == 288
    assert not set(sites.loc[sites.site_set == 'BLIND', 'site_id']) & set(truth.site_id)
    assert sites.groupby(['region', 'site_set']).size().eq(4).all()
    detections = read(cfg, 'detections')
    assert detections.detected.isna().sum() == 338  # one missing orphan is discarded
    raw = pd.read_csv(cfg.root / 'detector_outputs.csv', dtype=str)
    blank = raw.loc[raw.reported_detection.isna(), ['survey_id', 'species_id']].copy()
    for col in blank:
        blank[col] = blank[col].str.strip().str.upper()
    matched = blank.merge(detections, on=['survey_id', 'species_id'])
    assert len(matched) > 0
    assert matched.detected.isna().all()
    before = {p.name: p.read_bytes() for p in cfg.artifacts.iterdir() if p.is_file()}
    run(cfg)
    assert {p.name: p.read_bytes() for p in cfg.artifacts.iterdir() if p.is_file()} == before


def test_malformed_row_does_not_stop_stage(cfg):
    path = cfg.root / 'surveys.csv'
    df = pd.read_csv(path, dtype=str)
    df.loc[0, 'noise_index'] = 'broken'
    bad = df.iloc[[1]].copy()
    bad['survey_id'] = 'invalid-id'
    pd.concat([df, bad], ignore_index=True).to_csv(path, index=False)
    run(cfg)
    assert check_dataset(cfg.artifacts) == []
    assert counts(cfg)['surveys.csv', 'invalid_required_row'] == 1
    assert read(cfg, 'surveys').noise_index.isna().sum() == 5


def test_conflicts_missing_survey_outputs_and_id_mismatch(cfg):
    path = cfg.root / 'surveys.csv'
    df = pd.read_csv(path, dtype=str)
    # Mismatch is retained and flagged; neither source is silently preferred.
    df.loc[0, 'site_id'] = 'SITE-003'
    df.to_csv(path, index=False)
    path = cfg.root / 'detector_outputs.csv'
    df = pd.read_csv(path, dtype=str)
    survey = 'SITE-001-W0-V02'
    df = df[df.survey_id.str.strip().str.upper() != survey]
    conflict = df.iloc[[0]].copy()
    conflict['model_score'] = '0.999999'
    pd.concat([df, conflict], ignore_index=True).to_csv(path, index=False)
    run(cfg)
    assert check_dataset(cfg.artifacts) == []
    assert counts(cfg)['detector_outputs.csv', 'conflicting_duplicate'] == 2
    surveys = read(cfg, 'surveys')
    assert surveys.loc[surveys.survey_id == survey, 'quality_flags'].str.contains('no_detector_rows').all()
    assert surveys.loc[surveys.survey_id == 'SITE-001-W0-V01', 'quality_flags'].str.contains('survey_id_mismatch').all()
    assert read(cfg, 'detections').quality_flags.str.contains('survey_id_mismatch').sum() == 5


def test_certain_transforms_and_invalid_cells(cfg):
    path = cfg.root / 'detector_outputs.csv'
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df.loc[0, ['model_score', 'reported_detection', 'event_count']] = ['54.60%', 'true', '-2']
    df.loc[1, 'model_score'] = '-0.12'
    df.loc[2, 'model_score'] = '1.14'
    df.to_csv(path, index=False)
    path = cfg.root / 'sites.csv'
    df = pd.read_csv(path, dtype=str)
    df.loc[0, 'site_id'] = ' site-1 '
    df.to_csv(path, index=False)
    path = cfg.root / 'species.csv'
    df = pd.read_csv(path, dtype=str)
    df.loc[0, 'species_id'] = ' sp1 '
    df.to_csv(path, index=False)
    run(cfg)
    assert check_dataset(cfg.artifacts) == []
    det = read(cfg, 'detections').set_index(['survey_id', 'species_id'])
    first = det.loc['SITE-001-W0-V01', 'SP01']
    assert first.model_score == pytest.approx(.546)
    assert first.detected == 1
    assert pd.isna(first.event_count)
    assert {'percentage_model_score', 'invalid_event_count', 'boolean_reported_detection'} <= set(first.quality_flags.split(';'))
    assert det.loc[[('SITE-001-W0-V01', 'SP02'), ('SITE-001-W0-V01', 'SP03')], 'model_score'].isna().all()
    assert 'SITE-001' in set(read(cfg, 'sites').site_id)
    assert 'SP01' in set(read(cfg, 'species').species_id)


def test_disagreeing_invalid_duplicates_are_not_silently_collapsed(cfg):
    path = cfg.root / 'detector_outputs.csv'
    df = pd.read_csv(path, dtype=str)
    # Different invalid values are still a conflict even though both would clean to null.
    df.loc[0, 'model_score'] = '-0.12'
    conflict = df.iloc[[0]].copy()
    conflict['model_score'] = '1.14'
    pd.concat([df, conflict], ignore_index=True).to_csv(path, index=False)
    run(cfg)
    assert counts(cfg)['detector_outputs.csv', 'conflicting_duplicate'] == 2
    assert check_dataset(cfg.artifacts) == []


def test_cal_membership_survives_invalid_truth_values(cfg):
    path = cfg.root / 'reference_occupancy.csv'
    df = pd.read_csv(path, dtype=str)
    df.loc[df.site_id == 'SITE-001', 'occupied'] = 'bad'
    df.to_csv(path, index=False)
    run(cfg)
    assert read(cfg, 'sites').set_index('site_id').loc['SITE-001', 'site_set'] == 'CAL'
    assert 'SITE-001' not in set(read(cfg, 'truth').site_id)
    assert counts(cfg)['reference_occupancy.csv', 'invalid_required_row'] == 24
    assert check_dataset(cfg.artifacts) == []
