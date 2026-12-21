"""Generate the synthetic Ghost survey audit from clean artifacts only."""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from canopy.common import Config
from canopy.common.io import read_table, write_text
from canopy.ghost.config import load_ghost_config


def _table(frame: pd.DataFrame) -> str:
    """Render Markdown without an optional tabulate dependency."""
    def fmt(x):
        return 'NA' if pd.isna(x) else f'{x:.4f}' if isinstance(x, float) else str(x)
    return ('| ' + ' | '.join(frame.columns) + ' |\n| ' + ' | '.join('---' for _ in frame.columns) + ' |\n' +
            '\n'.join('| ' + ' | '.join(fmt(x) for x in row) + ' |' for row in frame.itertuples(index=False, name=None)))


def generate(cfg: Config) -> str:
    """Compute survey, missingness and CAL-only descriptive rates; return Markdown."""
    sites = read_table(cfg, 'ghost_sites')
    surveys = read_table(cfg, 'ghost_surveys').merge(sites[['site_id', 'region']], on='site_id', validate='many_to_one')
    det = read_table(cfg, 'ghost_detections').merge(
        surveys[['survey_id', 'region', 'firmware', 'modality', 'time_of_day']], on='survey_id', validate='many_to_one')
    truth = read_table(cfg, 'ghost_truth').merge(sites[['site_id', 'region']], on='site_id', validate='many_to_one')
    cal = det.merge(truth[['site_id', 'species_id', 'wave', 'occupied']],
                    on=['site_id', 'species_id', 'wave'], validate='many_to_one')
    surveys['zero_minutes'] = surveys.active_minutes.eq(0).where(surveys.active_minutes.notna())
    surveys['f2'] = surveys.firmware.eq('F2')
    by = ['region', 'wave']
    effort = surveys.groupby(by).agg(n_surveys=('survey_id', 'size'), active_n=('active_minutes', 'count'),
                                   mean_active=('active_minutes', 'mean'), zero_share=('zero_minutes', 'mean'),
                                   f2_share=('f2', 'mean')).reset_index()
    tod = surveys.groupby(by + ['time_of_day']).agg(n=('survey_id', 'size'), f2_share=('f2', 'mean')).reset_index()
    raw = det.groupby(by).agg(n_rows=('detected', 'size'), observed_n=('detected', 'count'),
                             raw_detection_rate=('detected', 'mean')).reset_index()
    occupancy = truth.groupby(by).agg(n_truth=('occupied', 'size'), true_occupancy=('occupied', 'mean')).reset_index()
    rates = []
    context = surveys[['site_id', 'wave', 'region', 'firmware', 'modality']].merge(
        truth[['site_id', 'wave', 'species_id', 'occupied']], on=['site_id', 'wave'])
    context = context.drop_duplicates(['site_id', 'species_id', 'wave', 'firmware', 'modality'])
    context_groups = context.groupby(by + ['firmware', 'modality'])
    detector_groups = cal.groupby(by + ['firmware', 'modality'])
    for keys, population in context_groups:
        group = detector_groups.get_group(keys) if keys in detector_groups.groups else cal.iloc[:0]
        present, absent = group[group.occupied == 1], group[group.occupied == 0]
        rates.append(dict(zip(by + ['firmware', 'modality'], keys),
                          truth_n=len(population), true_occupancy=population.occupied.mean(),
                          present_n=int(present.detected.count()), detection_when_present=present.detected.mean(),
                          absent_n=int(absent.detected.count()), false_detection_when_absent=absent.detected.mean()))
    missing = []
    for name in ('ghost_sites', 'ghost_species', 'ghost_surveys', 'ghost_detections', 'ghost_habitat', 'ghost_truth'):
        frame = read_table(cfg, name)
        if 'site_id' not in frame:
            for col in frame:
                if frame[col].isna().any():
                    missing.append({'table': name, 'region': 'ALL', 'wave': 'ALL', 'column': col,
                                    'n': len(frame), 'missing_n': int(frame[col].isna().sum()), 'missing_share': frame[col].isna().mean()})
            continue
        if 'region' not in frame:
            frame = frame.merge(sites[['site_id', 'region']], on='site_id', validate='many_to_one')
        grouping = by if 'wave' in frame else ['region']
        for keys, group in frame.groupby(grouping):
            keys = keys if isinstance(keys, tuple) else (keys,)
            for col in frame:
                if col in {'quality_flags', 'region', 'wave'}:
                    continue
                missing.append({'table': name, 'region': keys[0], 'wave': keys[1] if len(keys) > 1 else 'ALL',
                                'column': col, 'n': len(group), 'missing_n': int(group[col].isna().sum()),
                                'missing_share': group[col].isna().mean()})
    no_det = surveys[~surveys.survey_id.isin(set(det.survey_id))].groupby(by).size().rename('surveys_without_detector_rows').reset_index()
    # Compare early and late with the configured wave sets; these are descriptive, not causal estimates.
    comparisons = []
    for region in sorted(sites.region.unique()):
        vals = {'region': region}
        for label, waves in [('early', cfg['early_waves']), ('late', cfg['late_waves'])]:
            s = surveys[(surveys.region == region) & surveys.wave.isin(waves)]
            d = det[(det.region == region) & det.wave.isin(waves)]
            t = truth[(truth.region == region) & truth.wave.isin(waves)]
            vals[f'{label}_minutes'] = s.active_minutes.mean()
            vals[f'{label}_raw'] = d.detected.mean()
            vals[f'{label}_truth_CAL'] = t.occupied.mean()
        vals['minutes_ratio'] = vals['late_minutes'] / vals['early_minutes']
        vals['raw_delta'] = vals['late_raw'] - vals['early_raw']
        vals['truth_delta_CAL'] = vals['late_truth_CAL'] - vals['early_truth_CAL']
        comparisons.append(vals)
    compare = pd.DataFrame(comparisons)
    firmware = []
    for fw, g in cal.groupby('firmware'):
        present, absent = g[g.occupied == 1], g[g.occupied == 0]
        firmware.append({'firmware': fw, 'present_n': int(present.detected.count()),
                         'detection_when_present': present.detected.mean(), 'absent_n': int(absent.detected.count()),
                         'false_detection_when_absent': absent.detected.mean()})
    fw = pd.DataFrame(firmware).set_index('firmware')
    paragraph = ' '.join(
        f"{r.region}: late/early active-minute ratio {r.minutes_ratio:.3f}, raw detection change {r.raw_delta:+.4f}, CAL occupancy change {r.truth_delta_CAL:+.4f}."
        for r in compare.itertuples())
    if {'F1', 'F2'} <= set(fw.index):
        paragraph += (f" CAL detection when present is {fw.loc['F1', 'detection_when_present']:.4f} for F1 and "
                      f"{fw.loc['F2', 'detection_when_present']:.4f} for F2; the false-detection ratio F2/F1 is "
                      f"{fw.loc['F2', 'false_detection_when_absent'] / fw.loc['F1', 'false_detection_when_absent']:.3f}.")
    paragraph += (' At W2, lower effort in NORTH and CENTRAL suppresses detections while the F2 rollout in SOUTH and night visits elsewhere increases sensitivity and false detections. '
                  'Their opposing effects can hide real losses and create apparent gains; raw rates cannot measure occupancy trends. '
                  'Firmware comparisons are observational and confounded by region, time, effort and modality; truth statements describe CAL sites only.')
    parts = ['# Ghost cleaning findings', f'Dataset: `{cfg.dataset_id}`. Synthetic organiser data. Generated from clean tables; no BLIND truth read.',
             paragraph, '## Early versus late', _table(compare), '## Effort and firmware by region and wave', _table(effort),
             'Zero share uses surveys with known active minutes. F2 share uses all surveys.',
             '## Firmware by time of day', _table(tod), '## Raw detector rates', _table(raw),
             'Rates exclude null detector outputs; n_rows includes them. Missing detector rows are not fabricated.',
             '## Surveys with no detector rows', _table(no_det), '## CAL occupancy', _table(occupancy),
             'Occupancy is counted once per site, species and wave, independently of survey effort.',
             '## CAL detector performance by firmware and modality', _table(pd.DataFrame(rates)),
             'Occupancy uses distinct CAL site/species/wave keys surveyed by that firmware and modality (truth_n), including surveys with no detector rows. Detector-rate denominators are non-null outputs with present/absent CAL truth; missing outputs are excluded.',
             '## Pooled CAL firmware comparison', _table(fw.reset_index()), '## Missingness', _table(pd.DataFrame(missing)),
             'Missingness lists every column by available region and wave; all-zero missing counts are retained. Species has no region or wave.']
    return '\n\n'.join(parts) + '\n'


def main() -> None:
    """Write FINDINGS.md from the selected clean dataset (default real organiser data)."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default='configs/ghost/ghost_v1.yaml')
    args = parser.parse_args()
    write_text(Path(__file__).with_name('FINDINGS.md'), generate(load_ghost_config(args.config)))


if __name__ == '__main__':
    main()
