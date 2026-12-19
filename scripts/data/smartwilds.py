"""Plan SmartWilds site/time groups from pinned corrected tables; never fetch media."""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import shutil
from collections import Counter
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import yaml

from scripts.data.make_smoke import Downloader, sha1



def fetch_tables(settings: dict) -> None:
    """Cache only the configured metadata allowlist, with retries and byte cap."""
    root = Path(settings['root'])
    downloader = Downloader({**settings, 'cache': str(root/'cache'),
                             'max_bytes': settings['metadata_cap_bytes']})
    files = []
    manifest_path = root/'canopy_manifest.json'
    existing = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    verified = {r['file']: r for r in existing.get('files', [])
                if existing.get('revision') == settings['revision']}
    for name in dict.fromkeys([*settings['paths'].values(), *settings['documentation']]):
        if not name.endswith(('.csv', '.md', '.json')):
            raise ValueError('Metadata only: unsupported table/document suffix')
        destination = root/name
        url = (settings['base_url']+'/datasets/'+settings['repository']+
               '/resolve/'+settings['revision']+'/'+name)
        if not (destination.exists() and name in verified and sha1(destination) == verified[name]['sha1']):
            cached = downloader.fetch(url)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(cached, destination)
        files.append({'file':name, 'url':url, 'sha1':sha1(destination),
                      'bytes':destination.stat().st_size, 'license':settings['license'],
                      'author':settings['author']})
        manifest_path.write_text(json.dumps({'revision':settings['revision'], 'files':files}, indent=2))


def read_rows(path: Path) -> Iterator[dict[str, str]]:
    """Stream a source CSV without changing missing values or labels."""
    with path.open(newline='') as stream:
        yield from csv.DictReader(stream)


def slot(stamp: str, seconds: int, timezone: str) -> pd.Timestamp | None:
    """Localize a real source clock and return its fixed half-open UTC slot."""
    if not stamp:
        return None
    parsed = pd.to_datetime(stamp, errors='coerce')
    if pd.isna(parsed):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.tz_localize(timezone, ambiguous='NaT', nonexistent='NaT')
    if pd.isna(parsed):
        return None
    return parsed.tz_convert('UTC').floor(f'{seconds}s')


def modality(audio: int, image: int) -> str:
    """Classify media availability, never animal presence or species agreement."""
    return 'both' if audio and image else 'audio_only' if audio else 'camera_only' if image else 'neither'


def distance_m(a: dict, b: dict) -> float | None:
    """Return spherical distance between published points, with missing left null."""
    try:
        lat1, lon1 = (float(a[k]) for k in ('decimalLatitude', 'decimalLongitude'))
        lat2, lon2 = (float(b[k]) for k in ('decimalLatitude', 'decimalLongitude'))
    except (ValueError, KeyError, TypeError):
        return None
    p1, p2 = math.radians(lat1), math.radians(lat2)
    hav = math.sin((p2-p1)/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(math.radians(lon2-lon1)/2)**2
    return 6371000 * 2 * math.asin(min(1, math.sqrt(hav)))


def build(settings: dict) -> dict:
    """Write local candidate slots, a bounded media proposal, and provenance summary.

    Only source file start/capture times are compared, not guessed WAV durations.
    Five-minute slots cover the source's inclusive campaign date bounds; neither
    slots include possible deployment downtime. No label tables are used.
    """
    root, output = Path(settings['root']), Path(settings['output'])
    output.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((root/'canopy_manifest.json').read_text())
    if manifest['revision'] != settings['revision']:
        raise ValueError('Metadata revision mismatch')
    indexed = {r['file']: r for r in manifest['files']}
    for name in settings['paths'].values():
        if name not in indexed or sha1(root/name) != indexed[name]['sha1']:
            raise ValueError(f'Unverified metadata table: {name}')
    columns = settings['columns']
    seconds, timezone, site = settings['time_window_s'], settings['timezone'], settings['site']
    if seconds <= 0:
        raise ValueError('time_window_s must be positive')
    cells = {}
    for campaign in settings['campaigns']:
        _, start, stop = campaign.split('_')
        first = pd.Timestamp(start).tz_localize(timezone).tz_convert('UTC')
        end = (pd.Timestamp(stop)+pd.Timedelta(days=1)).tz_localize(timezone).tz_convert('UTC')
        for timestamp in pd.date_range(first, end, freq=f'{seconds}s', inclusive='left'):
            cells[(campaign, timestamp)] = {'audio': set(), 'image': set(), 'corrections': Counter()}
    sizes, eligible = {}, set()
    for kind in ('audio_manifest', 'camera_manifest'):
        for row in read_rows(root/settings['paths'][kind]):
            path = row[columns['path']]
            sizes[path] = int(row['bytes']) if row.get('bytes') else None
            if row.get('include', '').lower() == 'true':
                eligible.add(path)
    warnings = Counter()
    clock_confidence = Counter()
    for kind in ('audio', 'images'):
        for row in read_rows(root/settings['paths'][kind]):
            device = row[columns['audio_device' if kind == 'audio' else 'image_device']]
            if not device.startswith(site+'-'):
                continue
            path = row[columns['path']]
            campaign = path.split('/')[1] if kind == 'audio' else row[columns['image_campaign']]
            if kind == 'audio':
                if row.get('release_disposition') != 'included_as_AudioRecording_Event':
                    warnings['audio_not_released_as_recording'] += 1
                    continue
                stamp = row[columns['audio_date']]+'T'+row[columns['audio_time']] if row[columns['audio_date']] and row[columns['audio_time']] else ''
            else:
                stamp = row[columns['image_time']]
            key = (campaign, slot(stamp, seconds, timezone))
            if key not in cells:
                warnings['missing_clock_or_outside_campaign'] += 1
                continue
            cells[key]['audio' if kind == 'audio' else 'image'].add(path)
            if kind != 'audio':
                cells[key]['corrections'][row['correction_confidence']] += 1
                clock_confidence[row['correction_confidence']] += 1
    rows, media = [], {}
    for (campaign, stamp), cell in sorted(cells.items()):
        paths = cell['audio'] | cell['image']
        missing = sum(sizes.get(p) is None for p in paths)
        unavailable = sum(p not in eligible for p in paths)
        group = f'{site}/{campaign}/{stamp.isoformat()}'
        media[group] = sorted(paths)
        rows.append({'group_id': group, 'campaign': campaign, 'start_utc': stamp.isoformat(),
                     'end_utc': (stamp+pd.Timedelta(seconds=seconds)).isoformat(),
                     'modality': modality(len(cell['audio']), len(cell['image'])),
                     'audio_files': len(cell['audio']), 'camera_files': len(cell['image']),
                     'media_bytes': sum(sizes[p] for p in paths) if not missing else None,
                     'unknown_sizes': missing, 'not_included_files': unavailable,
                     'camera_clock_confidence_json': json.dumps(cell['corrections'], sort_keys=True)})
    rng = random.Random(settings['seed'])
    proposal, selected_paths, used = [], set(), 0
    for category in ('both', 'audio_only', 'camera_only', 'neither'):
        options = [r for r in rows if r['modality'] == category and not r['unknown_sizes'] and not r['not_included_files']]
        rng.shuffle(options)
        chosen = 0
        for row in options:
            extra = set(media[row['group_id']]) - selected_paths
            size = sum(sizes[p] for p in extra)
            if used + size > settings['media_cap_bytes']:
                continue
            proposal.append(row)
            selected_paths.update(extra)
            used += size
            chosen += 1
            if chosen == settings['groups_per_category']:
                break
    distances = []
    events = {kind: [r for r in read_rows(root/settings['paths'][kind])
                     if r['eventType'] == 'SensorDeployment' and r['locationID'] == site]
              for kind in ('audio_events', 'camera_events')}
    for a in events['audio_events']:
        for b in events['camera_events']:
            if a['eventDate'] == b['eventDate']:
                distances.append({'audio_deployment': a['eventID'], 'camera_deployment': b['eventID'],
                                  'campaign_dates': a['eventDate'], 'distance_m': distance_m(a,b),
                                  'audio_coordinates': [a['decimalLatitude'],a['decimalLongitude']],
                                  'camera_coordinates': [b['decimalLatitude'],b['decimalLongitude']]})
    summary = {'revision': settings['revision'], 'release_build': settings['release_build'],
               'site': site, 'time_window_s': seconds, 'timezone': timezone,
               'grouping': 'fixed half-open slots; source start/capture timestamps; site code + campaign',
               'counts': dict(Counter(r['modality'] for r in rows)),
               'by_campaign': {c: dict(Counter(r['modality'] for r in rows if r['campaign']==c)) for c in settings['campaigns']},
               'proposal_counts': dict(Counter(r['modality'] for r in proposal)),
               'bytes_by_modality': {k: sum(r['media_bytes'] or 0 for r in rows if r['modality']==k) for k in ('both','audio_only','camera_only','neither')},
               'proposal_bytes_by_modality': {k: sum(r['media_bytes'] or 0 for r in proposal if r['modality']==k) for k in ('both','audio_only','camera_only','neither')},
               'verified_linked_groups': 0,
               'fewer_than_20_verified_groups': True,
               'proposal_media_bytes': used, 'proposal_files': len(selected_paths),
               'inventory_media_bytes': sum(r['media_bytes'] or 0 for r in rows),
               'unknown_sizes': sum(r['unknown_sizes'] for r in rows),
               'fewer_than_20_both': sum(r['modality']=='both' for r in rows)<20,
               'coordinate_checks': distances, 'camera_clock_confidence': dict(clock_confidence), 'warnings': dict(warnings),
               'limits': ['Site/time candidates only; coordinate disagreement requires manager review.',
                          'Neither means no listed file, not animal absence; campaign boundary hours may be inactive.',
                          'Camera clock reconstruction uncertainty remains; no individual linkage verified.',
                          'Manifest include is inventory intent, not proof of public media availability.',
                          'Labels unused; BirdNET and most camera labels are model evidence, not ground truth.',
                          'No media downloaded; five human-checked groups still required before linked fusion.']}
    for name, table in [('groups.csv', rows), ('proposal_groups.csv', proposal)]:
        with (output/name).open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader(); writer.writerows(table)
    (output/'proposal_media.json').write_text(json.dumps([{'file':p,'bytes':sizes[p]} for p in sorted(selected_paths)], indent=2))
    (output/'summary.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    return summary


def main() -> None:
    """Read verified metadata only; write an ignored, reviewable media proposal."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--settings', default='scripts/data/smartwilds_sources.yaml')
    parser.add_argument('--fetch-tables', action='store_true')
    args = parser.parse_args()
    settings = yaml.safe_load(Path(args.settings).read_text())
    if args.fetch_tables:
        fetch_tables(settings)
    build(settings)


if __name__ == '__main__':
    main()
