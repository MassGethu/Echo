"""Prepare DAT-02 reference taxonomy and attributed GBIF photos.

All live responses are cached with source URLs. No absent record count, observer,
date, coordinate or author is invented. Use --size 30 and hand off before --size 60.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import shutil
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path, PurePosixPath
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

import yaml
from PIL import Image, ImageOps, ImageDraw
from tqdm import tqdm

from canopy.common import load_config


def write_csv(path: Path, rows: list[dict]) -> None:
    """Atomically write homogeneous dictionaries, leaving None cells empty."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    with temporary.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


class Source:
    """Bounded, retryable URL cache with provenance sidecars and a shared budget."""

    def __init__(self, settings: dict) -> None:
        self.settings = settings
        self.cache = Path(settings['cache'])
        self.cache.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.used = sum(p.stat().st_size for p in self.cache.iterdir() if p.is_file())

    def fetch(self, url: str, media: bool = False) -> Path:
        """Download one public resource atomically; reuse successful cached bytes."""
        key = hashlib.sha1(url.encode()).hexdigest()
        path = self.cache / key
        if path.is_file():
            return path
        partial = path.with_suffix('.part')
        for attempt in range(3):
            reserved = 0
            try:
                with urlopen(Request(url, headers={'User-Agent': self.settings['user_agent']}),
                             timeout=self.settings['timeout_s']) as response, partial.open('wb') as out:
                    limit = self.settings['max_file_bytes']
                    while chunk := response.read(65536):
                        with self.lock:
                            if reserved + len(chunk) > limit or self.used + len(chunk) > self.settings['max_bytes']:
                                raise ValueError('Configured download size cap reached')
                            self.used += len(chunk)
                            reserved += len(chunk)
                        out.write(chunk)
                if media:
                    with Image.open(partial) as image:
                        image.load()
                partial.replace(path)
                path.with_suffix('.json').write_text(json.dumps({'url': url, 'sha1': digest(path)}))
                return path
            except (OSError, ValueError) as error:
                partial.unlink(missing_ok=True)
                with self.lock:
                    self.used -= reserved
                print(f'Request attempt {attempt+1} failed: {url}: {error}', flush=True)
                if attempt == 2 or isinstance(error, ValueError):
                    raise
                time.sleep(attempt + 1)
        raise RuntimeError('Unreachable')

    def api(self, endpoint: str, params: dict | None = None) -> tuple[dict, str]:
        """Return a cached GBIF response and the exact request URL."""
        url = self.settings['api'] + endpoint
        if params:
            url += '?' + urlencode(params, doseq=True)
        return json.loads(self.fetch(url).read_text()), url


def digest(path: Path) -> str:
    """SHA-1 of the exact stored bytes."""
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha1').hexdigest()


def common_name(records: list[dict]) -> str | None:
    """Prefer explicitly preferred English names, then the most corroborated name."""
    english = [r for r in records if r.get('language') in {'eng', 'en'}]
    counts = Counter(r['vernacularName'].casefold() for r in english)
    english.sort(key=lambda r: (not r.get('preferred', False),
                               -counts[r['vernacularName'].casefold()], r['vernacularName']))
    return english[0]['vernacularName'] if english else None


def reference(source: Source, size: int) -> list[dict]:
    """Resolve sourced candidates and regional species facets into reference rows."""
    s = source.settings
    candidates = []
    aliases: dict[int,list[str]] = {}
    for name in tqdm(s['audio_candidates'] + s['required_species'], desc='Resolve seed taxa'):
        result, url = source.api('/species/match', {'name': name, 'rank': 'SPECIES', 'strict': 'true'})
        key = result.get('acceptedUsageKey') or result.get('usageKey')
        if key:
            candidates.append((int(key), url))
            aliases.setdefault(int(key),[]).append(name)
        else:
            print(f'No exact taxonomy match: {name}', flush=True)
    pools = []
    for name in s['classes']:
        taxon, _ = source.api('/species/match', {'name': name, 'rank': 'CLASS', 'strict': 'true'})
        result, url = source.api('/occurrence/search', {**s['nilgiris_evidence'],
                                   'classKey': taxon['usageKey'], 'mediaType': 'StillImage',
                                   'limit': 0, 'facet': 'speciesKey', 'facetLimit': size})
        pools.append([(int(v['name']), url) for v in result['facets'][0]['counts']])
    # Round-robin additions retain a mix rather than filling entirely with birds.
    for index in range(max(map(len, pools))):
        candidates.extend(pool[index] for pool in pools if index < len(pool))
    keys = list(dict.fromkeys(key for key, _ in candidates))
    old_path = Path(s['reference'])
    if size == 60 and old_path.exists():
        with old_path.open() as stream:
            old_keys = [int(row['gbif_key']) for row in csv.DictReader(stream)]
        keys = list(dict.fromkeys(old_keys + keys))
    provenance = dict(candidates)

    def describe(key: int) -> dict | None:
        taxon, taxonomy_url = source.api(f'/species/{key}')
        if taxon.get('rank') != 'SPECIES' or taxon.get('class') not in s['classes']:
            return None
        evidence, evidence_url = source.api('/occurrence/search', {**s['nilgiris_evidence'],
                                                   'taxonKey': key, 'limit': 0, 'occurrenceStatus': 'PRESENT'})
        if not evidence['count']:
            return None
        common, common_url = source.api(f'/species/{key}/vernacularNames', {'limit': 100})
        counts = {}
        count_urls = {}
        for kind, media in [('photo_count', 'StillImage'), ('gbif_sound_count', 'Sound')]:
            result, url = source.api('/occurrence/search', {**s['region'], 'taxonKey': key,
                                      'mediaType': media, 'license': s['licenses'], 'limit': 0})
            counts[kind], count_urls[kind] = result['count'], url
        return {'scientific_name': taxon.get('canonicalName'), 'common_name': s.get('common_name_overrides', {}).get(taxon.get('canonicalName'), common_name(common.get('results', []))),
                'genus': taxon.get('genus'), 'family': taxon.get('family'), 'order': taxon.get('order'),
                'class': taxon.get('class'), 'gbif_key': key, **counts, 'recording_count': None,
                'source_names':json.dumps(aliases.get(key,[])),
                'taxonomy_url': taxonomy_url, 'common_name_url': common_url,
                'regional_evidence_count': evidence['count'], 'regional_evidence_url': evidence_url,
                'photo_count_url': count_urls['photo_count'], 'gbif_sound_count_url': count_urls['gbif_sound_count'],
                'candidate_source_url': provenance[key]}

    rows = []
    # Process small batches so the first handoff does not query all 60 taxa.
    with ThreadPoolExecutor(max_workers=s['workers']) as pool:
        for start in range(0, len(keys), s['workers']):
            for result in pool.map(describe, keys[start:start+s['workers']]):
                if result:
                    rows.append(result)
                    print(f'Reference {len(rows)}: {result["scientific_name"]}', flush=True)
                if len(rows) == size:
                    write_csv(Path(s['reference']), rows)
                    return rows
    raise ValueError(f'Only {len(rows)} verified candidates; need {size}')


def license_open(value: str | None) -> bool:
    """Accept explicit CC0/CC BY variants; never infer media rights from record rights."""
    if not value:
        return False
    u = urlsplit(value)
    return u.hostname in {'creativecommons.org', 'www.creativecommons.org'} and bool(
        re.fullmatch(r'/(publicdomain/zero|licenses/by(?:-nc)?(?:-sa)?)/[0-9.]+/?', u.path))



def evidence_of_presence(record: dict) -> tuple[bool, object]:
    """Read GBIF's optional dynamic property without inventing absent evidence."""
    properties = record.get('dynamicProperties')
    if isinstance(properties, str):
        try:
            properties = json.loads(properties)
        except ValueError:
            properties = {}
    if not isinstance(properties, dict):
        return False, None
    return 'evidenceOfPresence' in properties, properties.get('evidenceOfPresence')


def organism_evidence(record: dict) -> bool:
    """Accept missing evidence or a string/list explicitly containing organism."""
    present, value = evidence_of_presence(record)
    values = value if isinstance(value, list) else [value]
    return not present or any(isinstance(v, str) and re.search(r'\borganism\b', v, re.I) for v in values)


def exclusions(settings: dict, key: str = 'exclusions') -> dict[str, dict]:
    """Read the configured reasoned exclusion list, keeping curation causes separate."""
    path = Path(settings.get(key, ''))
    if not path.is_file():
        return {}
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    if any(not r.get('record_id') or not r.get('species') or not r.get('reason') for r in rows):
        raise ValueError('Exclusions require record_id, species and reason')
    return {r['record_id']: r for r in rows}


def holdout_conflict(candidate: dict, rows: list[dict], settings: dict) -> bool:
    """Reject a new photo when its observer/day already has the opposite holdout set."""
    val = set(settings.get('holdout_val_species', []))
    test = set(settings.get('holdout_test_species', []))
    opposite = test if candidate['species'] in val else val if candidate['species'] in test else set()
    return any(row['species'] in opposite and row['observer'] == candidate['observer'] and
               row['timestamp'][:10] == candidate['timestamp'][:10] for row in rows)


def record_split_conflict(candidate: dict, settings: dict) -> None:
    """Persist a metadata-only rejection separately from no-visible-animal exclusions."""
    rows = exclusions(settings, 'split_conflicts')
    rows[candidate['record_id']] = {
        'record_id': candidate['record_id'], 'species': candidate['species'],
        'reason': 'Observer/day group would contain species from both fixed holdout sets',
    }
    write_csv(Path(settings['split_conflicts']), list(rows.values()))


def curate_existing(settings: dict) -> list[dict]:
    """Recheck downloaded evidence from exact cached GBIF pages and quarantine removals."""
    root = Path(settings['root'])
    path = root/settings['manifest']
    if not path.exists():
        return []
    rows = json.loads(path.read_text())
    rejected_path = root/settings['curation_rejections']
    rejected = json.loads(rejected_path.read_text()) if rejected_path.exists() else []
    excluded = exclusions(settings)
    conflicts = exclusions(settings, 'split_conflicts')
    pages = {}
    retained = []
    for row in rows:
        url = row['metadata_url']
        if url not in pages:
            cached = Path(settings['cache'])/hashlib.sha1(url.encode()).hexdigest()
            records = json.loads(cached.read_text()).get('results', [])
            pages[url] = {str(r['key']):r for r in records}
        record = pages[url].get(row['record_id'])
        if record is None:
            raise ValueError('Downloaded photo missing from cached provenance: '+row['record_id'])
        present, evidence = evidence_of_presence(record)
        row['evidenceOfPresence'] = evidence if present else None
        reason = ('evidence_rule' if not organism_evidence(record) else
                  'visual_exclusion' if row['record_id'] in excluded else
                  'split_conflict' if row['record_id'] in conflicts else None)
        if reason:
            target = root/settings['quarantine']/Path(row['filename']).name
            target.parent.mkdir(parents=True, exist_ok=True)
            origin = root/row['filename']
            if origin.exists():
                origin.replace(target)
            rejected.append({**row, 'removal_method':reason,
                             'reason':excluded[row['record_id']]['reason'] if reason=='visual_exclusion'
                             else conflicts[row['record_id']]['reason'] if reason=='split_conflict'
                             else 'Declared evidence does not include organism',
                             'quarantined_file':str(target)})
        else:
            retained.append(row)
    path.write_text(json.dumps(retained, indent=2, ensure_ascii=False)+'\n')
    rejected_path.write_text(json.dumps(rejected, indent=2, ensure_ascii=False)+'\n')
    return retained


def photo_candidate(record: dict, settings: dict) -> dict | None:
    """Reject specimens and declared non-animal subjects; retain only licensed media."""
    if (not organism_evidence(record) or str(record.get('key')) in exclusions(settings)
            or str(record.get('key')) in exclusions(settings, 'split_conflicts')):
        return None
    if record.get('basisOfRecord') in settings['excluded_basis']:
        return None
    fields = ['occurrenceRemarks', 'organismRemarks', 'samplingProtocol', 'type', 'description']
    description = ' '.join(str(record.get(k) or '') for k in fields).lower()
    if any(re.search(r'\b' + re.escape(term) + r'\b', description) for term in settings['excluded_terms']):
        return None
    observer = record.get('recordedBy')
    event = record.get('eventDate')
    if not observer or not event:
        return None
    try:
        date.fromisoformat(event[:10])
    except ValueError:
        return None
    if '/' in event:
        return None  # A date interval is not an exact observer/day group.
    for media in record.get('media', []):
        if media.get('type') != 'StillImage' or not license_open(media.get('license')):
            continue
        url = media.get('identifier')
        if not url or urlsplit(url).scheme not in {'http', 'https'}:
            continue
        if any(term in url.lower() for term in settings.get('excluded_media_url_terms', [])):
            continue
        return {'filename': f'images/{record["key"]}.jpg', 'species': record.get('species'),
                'record_id': str(record['key']), 'observer': observer, 'timestamp': event,
                'lat': record.get('decimalLatitude'), 'lon': record.get('decimalLongitude'),
                'site_id': record.get('locality'), 'session_id': json.dumps([observer, event[:10]], ensure_ascii=False),
                'license': media['license'], 'author': media.get('creator') or None,
                'rights_holder': media.get('rightsHolder'), 'source_url': url,
                'source': 'GBIF', 'evidenceOfPresence': evidence_of_presence(record)[1], 'occurrence_url': f'https://www.gbif.org/occurrence/{record["key"]}'}
    return None


def photos(source: Source, taxa: list[dict]) -> list[dict]:
    """Resume attributed photos, reserving recent records first and capping observers."""
    s = source.settings
    root = Path(s['root'])
    root.mkdir(parents=True, exist_ok=True)
    manifest = root / s['manifest']
    existing = curate_existing(s) if manifest.exists() else []
    existing = [r for r in existing if (root/r['filename']).is_file() and digest(root/r['filename']) == r['sha1']]
    duplicates_path=root/s['duplicates_file']
    duplicates=json.loads(duplicates_path.read_text()) if duplicates_path.exists() else []
    review_path=root/s['review_sample']
    reviewed={r['record_id'] for r in json.loads(review_path.read_text())['photos']} if review_path.exists() else set()
    unique={}
    for row in sorted(existing,key=lambda r:r['record_id'] not in reviewed):
        if row['sha1'] in unique:
            duplicates.append({**row,'duplicate_of':unique[row['sha1']]['record_id']})
            (root/row['filename']).unlink()
        else:
            unique[row['sha1']]=row
    existing=list(unique.values())
    hashes=set(unique)
    duplicates_path.write_text(json.dumps(duplicates,indent=2)+'\n')
    seen = {r['record_id'] for r in existing+duplicates}
    urls = {r['source_url'] for r in existing+duplicates}
    observers = Counter(r['observer'] for r in existing)
    for taxon in taxa:
        species = taxon['scientific_name']
        chosen = [r for r in existing if r['species'] == species]
        recent = sum(r['timestamp'][:10] >= s['recent_after'] for r in chosen)
        for recent_only in (True, False):
            for page in range(s['max_pages']):
                if len(chosen) >= s['photos_per_species'] or (recent_only and recent >= s['recent_per_species']):
                    break
                params = {**s['region'], 'taxonKey': taxon['gbif_key'], 'mediaType': 'StillImage',
                          'license': s['licenses'], 'occurrenceStatus': 'PRESENT',
                          'limit': s['page_limit'], 'offset': page*s['page_limit']}
                if recent_only:
                    params['eventDate'] = s['recent_after'] + ',' + date.today().isoformat()
                result, url = source.api('/occurrence/search', params)
                candidates = []
                for record in result.get('results', []):
                    row = photo_candidate(record, s)
                    if not row or row['record_id'] in seen or row['source_url'] in urls or row['species'] != species:
                        continue
                    if observers[row['observer']] >= s['observer_cap']:
                        continue
                    if holdout_conflict(row, existing+candidates, s):
                        record_split_conflict(row, s)
                        continue
                    if len(chosen) + len(candidates) >= s['photos_per_species']:
                        break
                    if recent_only and recent + len(candidates) >= s['recent_per_species']:
                        break
                    row['metadata_url'] = url
                    candidates.append(row)
                    observers[row['observer']] += 1
                    seen.add(row['record_id'])
                    urls.add(row['source_url'])

                def download(row: dict) -> dict | None:
                    try:
                        cached = source.fetch(row['source_url'], media=True)
                        dest = root/row['filename']
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(cached, dest)
                        return {**row, 'sha1': digest(dest), 'bytes': dest.stat().st_size}
                    except (OSError, ValueError) as error:
                        print(f'Photo failed {row["record_id"]}: {error}', flush=True)
                        return None

                with ThreadPoolExecutor(max_workers=s['workers']) as pool:
                    for row, downloaded in zip(candidates, tqdm(pool.map(download, candidates), total=len(candidates),
                                                              desc=species, unit='photo')):
                        if downloaded:
                            if downloaded['sha1'] in hashes:
                                duplicates.append({**downloaded,'duplicate_of':next(r['record_id'] for r in existing
                                                                  if r['sha1']==downloaded['sha1'])})
                                (root/downloaded['filename']).unlink()
                                observers[row['observer']]-=1
                                continue
                            hashes.add(downloaded['sha1'])
                            existing.append(downloaded)
                            chosen.append(downloaded)
                            recent += downloaded['timestamp'][:10] >= s['recent_after']
                        else:
                            observers[row['observer']] -= 1
                            seen.remove(row['record_id'])
                            urls.remove(row['source_url'])
                manifest.write_text(json.dumps(existing, indent=2, ensure_ascii=False)+'\n')
                duplicates_path.write_text(json.dumps(duplicates,indent=2)+'\n')
                if result.get('endOfRecords'):
                    break
        print(f'{species}: {len(chosen)} photos, {recent} recent', flush=True)
        if existing:
            write_csv(root/s['photos_table'], [{k:v for k,v in r.items() if k not in {'sha1','bytes'}} for r in existing])
    return existing


def source_timestamp(row: dict) -> str | None:
    """Keep a real source date/clock or null; never turn an unavailable date into an old date."""
    for value in (row.get('timestamp'), row.get('date')):
        if not value:
            continue
        try:
            date.fromisoformat(value[:10])
            if len(value)>10:
                datetime.fromisoformat(value.replace('Z','+00:00'))
        except ValueError:
            continue
        return value
    return None


def audio_session_id(row: dict) -> str:
    """Group Xeno-canto clips by source recordist/day, falling back to recording ID."""
    stamp = source_timestamp({'date': row.get('date')})
    if stamp and row.get('recordist'):
        return json.dumps(['Xeno-canto', row['recordist'], stamp[:10]])
    return json.dumps(['Xeno-canto', row['recording_id']])


def derive_audio_exclusions(rows: list[dict], settings: dict) -> list[dict]:
    """Choose the smaller heldout side per recordist/day conflict; ties drop val.

    Input rows are sourced audio metadata. Grouping reuses audio_session_id;
    known-species rows are retained and do not contribute to either side's size.
    Returns a deterministic exclusion table without changing any files.
    """
    groups = defaultdict(list)
    for row in rows:
        groups[audio_session_id(row)].append(row)
    val_species = set(settings['holdout_val_species'])
    test_species = set(settings['holdout_test_species'])
    dropped = []
    for group, members in sorted(groups.items()):
        val = [row for row in members if row['species'] in val_species]
        test = [row for row in members if row['species'] in test_species]
        if not val or not test:
            continue
        side = 'holdout_val' if len(val) <= len(test) else 'holdout_test'
        selected = val if side == 'holdout_val' else test
        reason = (f'Split conflict: smaller heldout side; tie drops holdout_val; '
                  f'dropped {side}; val={len(val)}, test={len(test)}; group={group}')
        dropped.extend({'record_id': str(row['recording_id']), 'species': row['species'],
                        'reason': reason} for row in selected)
    return sorted(dropped, key=lambda row: (row['species'], row['record_id']))


def media_globs(rows: list[dict]) -> list[str]:
    """Derive case-preserving globs from actual imported media suffixes and directories."""
    return sorted({str(PurePosixPath(r['filename']).parent / ('*'+PurePosixPath(r['filename']).suffix)) for r in rows})


def noise_attribution(lines: list[str], filename: str, source_id: str) -> tuple[str,str,str,str]:
    """Prefer exact clip credits; handle upstream stem typos only via a unique source recording ID."""
    stem=Path(filename).stem.rsplit('-',1)[0]
    matches=[v for v in lines if f'[{stem}.ogg]' in v]
    method='clip_stem'
    if not matches:
        matches=[v for v in lines if re.search(r'/sounds/'+re.escape(str(source_id))+r'/',v)]
        method='source_recording_id'
    if len(matches)!=1:
        raise ValueError('Missing or ambiguous original noise attribution')
    match=re.search(r'\((https?://[^)]+)\) by (.+) \[([^]]+)\]',matches[0])
    if not match:
        raise ValueError('Unparseable original noise attribution')
    return (*match.groups(),method)


def assemble(settings: dict, taxa: list[dict]) -> None:
    """Join available attributed audio and noise without inventing missing wildlife rows."""
    root = Path(settings['root'])
    root.mkdir(parents=True, exist_ok=True)
    manifest = root/settings['manifest']
    media = curate_existing(settings) if manifest.exists() else []
    if media:
        write_csv(root/settings['photos_table'], [{k:v for k,v in row.items() if k not in {'sha1','bytes'}} for row in media])
    fields = ['filename', 'species', 'recording_id', 'recordist', 'timestamp', 'site_id',
              'lat', 'lon', 'license', 'source_url', 'source', 'source_species','session_id','date','time']
    audio = []
    audio_excluded = exclusions(settings, 'audio_exclusions')
    names={r['scientific_name']:r['scientific_name'] for r in taxa}
    for taxon in taxa:
        names.update({n:taxon['scientific_name'] for n in json.loads(taxon.get('source_names') or '[]')})
    for table in settings['audio_tables']:
        path = Path(table)
        with path.open() as stream:
            for row in csv.DictReader(stream):
                if row['species'] not in names:
                    continue
                filename = 'audio/'+row['filename']
                if row.get('recording_id') in audio_excluded:
                    exclusion = audio_excluded[row['recording_id']]
                    if names[row['species']] != exclusion['species']:
                        raise ValueError('Audio exclusion species mismatch: '+row['recording_id'])
                    # Old normalized copies must leave the glob, but all release
                    # files and any existing normalized copy remain available.
                    previous = root/filename
                    if previous.exists():
                        target = root/settings['audio_quarantine']/filename
                        target.parent.mkdir(parents=True, exist_ok=True)
                        previous.replace(target)
                    continue
                origin = path.parent/settings.get('audio_media_directory', 'audio')/row['filename']
                if not origin.is_file() or not row.get('license') or not row.get('recording_id'):
                    print(f'Skipped missing/unlicensed recording: {origin}', flush=True)
                    continue
                dest = root/filename
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(origin, dest)
                audio.append({**{k: row.get(k) for k in fields}, 'filename': filename, 'source': 'Xeno-canto',
                              'species':names[row['species']], 'source_species':row['species'],
                              'timestamp':source_timestamp(row),
                              'session_id':audio_session_id(row)})
    (root/settings['audio_manifest']).write_text(json.dumps([
        {**r, 'author':r['recordist'], 'sha1':digest(root/r['filename']),
         'bytes':(root/r['filename']).stat().st_size} for r in audio],indent=2)+'\n')
    for name, rows in [(settings['audio_table'], audio)]:
        if rows:
            write_csv(root/name, rows)
        else:
            with (root/name).open('w', newline='') as stream:
                csv.DictWriter(stream, fieldnames=fields).writeheader()
    # Reuse the attributed real smoke noise if a full ESC-50 handoff is absent.
    proxy = load_config(settings['noise_config'])
    noise = []
    noise_manifest = Path(settings['noise_smoke_manifest'])
    full_noise=root/settings['noise_manifest']
    if full_noise.exists():
        noise=json.loads(full_noise.read_text())
    elif noise_manifest.exists():
        for row in json.loads(noise_manifest.read_text())['files']:
            if row.get('label') not in proxy['labels']['noise_labels'] or row.get('fixture'):
                continue
            origin = Path(settings['noise_smoke_root'])/row['file']
            if digest(origin) != row['sha1']:
                print(f'Skipped noise checksum mismatch: {origin}', flush=True)
                continue
            filename = 'noise/'+origin.name
            dest = root/filename
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origin, dest)
            noise.append({'filename': filename, 'species': row['label'], 'session_id': row['session_id'],
                          'license': row['license'], 'author': row['author'], 'source_url': row['source_url'],
                          'source': 'ESC-50', 'sha1': row['sha1']})
    if noise:
        noise=[{**r,'source_session_id':r.get('source_session_id',r['session_id']),
                'session_id':json.dumps(['ESC-50',r.get('source_session_id',r['session_id'])])} for r in noise]
        write_csv(root/settings['noise_table'], noise)
    else:
        raise ValueError('No attributed ESC-50 noise available')
    # The reference records only actual handoff recordings, not GBIF sound counts.
    for taxon in taxa:
        taxon['common_name'] = settings.get('common_name_overrides', {}).get(taxon['scientific_name'], taxon.get('common_name'))
        taxon['recording_count'] = sum(r['species'] == taxon['scientific_name'] for r in audio) if settings['audio_tables'] else None
    write_csv(Path(settings['reference']), taxa)
    config = {'dataset_id': settings['dataset_id'], 'root': str(root), 'device': 'cpu', 'seed': settings['seed'],
              'files': {'audio_glob': media_globs(audio+noise), 'image_glob': ['images/*.jpg'], 'label_from': 'table'},
              'tables': [
                  {'path': settings['photos_table'], 'file_key': 'filename',
                   'columns': {'label':'species','timestamp':'timestamp','session_id':'session_id',
                               'site_id':'site_id','lat':'lat','lon':'lon'},
                   'extra_columns': ['record_id','observer','license','author','source_url','source'], 'timezone':settings['timezone']},
                  {'path': settings['audio_table'], 'file_key':'filename',
                   'columns':{'label':'species','timestamp':'timestamp','session_id':'session_id',
                              'site_id':'site_id','lat':'lat','lon':'lon'},
                   'extra_columns':['recordist','license','source_url','source','source_species','recording_id','date','time'], 'timezone':settings['timezone']},
                  {'path': settings['noise_table'],'file_key':'filename',
                   'columns':{'label':'species','session_id':'session_id'},
                   'extra_columns':['license','author','source_url','source','source_session_id']}],
              'taxonomy': {'path':settings['taxonomy_relative'],
                           'columns':{'species':'scientific_name','common':'common_name','genus':'genus',
                                      'family':'family','order':'order','class':'class'}},
              'labels':{'noise_labels':proxy['labels']['noise_labels']},
              'linkage':{'method':'none'},
              'evaluation':{'unseen_after':settings['recent_after']},
              'split':{'group_priority':settings['group_priority'],
                       'holdout_species_per_set':4 if len(taxa)==30 else 10}}
    # The approved lists apply only to the complete reference set.
    if len(taxa) == 60:
        for key in ('holdout_val_species', 'holdout_test_species'):
            config['split'][key] = settings[key]
    Path(settings['config']).write_text(yaml.safe_dump(config, sort_keys=False))
    load_config(settings['config'])
    coverage = []
    for taxon in taxa:
        for modality, rows in [('image',media),('audio',audio)]:
            selected = [r for r in rows if r['species']==taxon['scientific_name']]
            stamps = [r.get('timestamp') for r in selected]
            recent = sum(bool(v) and len(v)>=10 and v[:10]>=settings['recent_after'] for v in stamps)
            older = sum(bool(v) and len(v)>=10 and v[:10]<settings['recent_after'] for v in stamps)
            coverage.append({'species':taxon['scientific_name'],'modality':modality,'files':len(selected),
                             'recent':recent,'older':older,'date_unknown':len(selected)-recent-older,
                             'availability':'provided' if modality=='image' or settings['audio_tables'] else 'handoff_missing'})
    write_csv(root/settings['coverage_table'], coverage)
    print(json.dumps({'reference_species':len(taxa),'photos':len(media),'wildlife_audio':len(audio),
                      'noise_files':len(noise),'config':'PASS','audio_handoff':bool(settings['audio_tables'])}))


def prepare_noise(settings: dict) -> None:
    """Resume all configured ESC-50 noise labels with original authors/licences/SHA-1s."""
    import soundfile as sf
    spec=yaml.safe_load(Path(settings['noise_sources']).read_text())['audio']
    source=Source({**settings,'cache':settings['noise_cache'],'max_bytes':settings['noise_max_bytes']})
    metadata=source.fetch(spec['metadata_url'])
    attribution=source.fetch(spec['license_url']).read_text().splitlines()
    labels=set(load_config(settings['noise_config'])['labels']['noise_labels'])
    rows=[r for r in csv.DictReader(metadata.open()) if r[spec['label_key']] in labels]
    root=Path(settings['root'])
    target=root/settings['noise_manifest']
    completed=json.loads(target.read_text()) if target.exists() else []
    for record in completed:
        record.setdefault('attribution_match','clip_stem')
    known={r['filename'] for r in completed if (root/r['filename']).is_file()}

    def download(row: dict) -> dict | None:
        filename='noise/'+row[spec['file_key']]
        if filename in known:
            return None
        try:
            url=spec['media_url']+row[spec['file_key']]
            cached=source.fetch(url)
            with sf.SoundFile(cached) as audio:
                if not len(audio):
                    raise ValueError('Empty noise recording')
            original_url,author,original_license,method=noise_attribution(attribution,filename,row[spec['session_key']])
            dest=root/filename
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(cached,dest)
            return {'filename':filename,'species':row[spec['label_key']],
                    'session_id':row[spec['session_key']],'source':'ESC-50',
                    'source_url':url,'license':spec['dataset_license'],'author':author,
                    'original_url':original_url,'original_license':original_license,'sha1':digest(dest),
                    'attribution_match':method}
        except (OSError,ValueError) as error:
            print(f'Noise failed {filename}: {error}',flush=True)
            return None

    with ThreadPoolExecutor(max_workers=settings['workers']) as pool:
        for result in tqdm(pool.map(download,rows),total=len(rows),desc='ESC-50 noise',unit='clip'):
            if result:
                completed.append(result)
                temporary=target.with_suffix('.tmp')
                temporary.write_text(json.dumps(completed,indent=2)+'\n')
                temporary.replace(target)
    print(json.dumps({'noise_target':len(rows),'noise_files':len(completed),
                      'noise_labels':len({r['species'] for r in completed})}))


def review_sample(settings: dict) -> None:
    """Create a seeded human-review sample and a contact sheet of real downloads."""
    root = Path(settings['root'])
    rows = json.loads((root/settings['manifest']).read_text())
    count = settings['review_count']
    if len(rows) < count:
        raise ValueError(f'Need {count} downloaded photos for review')
    chosen = random.Random(settings['review_seed']).sample(sorted(rows,key=lambda r:r['record_id']),count)
    sheet = Image.new('RGB',(1400,4*260),'white')
    draw = ImageDraw.Draw(sheet)
    for index,row in enumerate(chosen):
        with Image.open(root/row['filename']) as image:
            thumb = ImageOps.contain(ImageOps.exif_transpose(image).convert('RGB'),(275,215))
        x,y=(index%5)*280,(index//5)*260
        sheet.paste(thumb,(x,y))
        draw.text((x+3,y+218),f'{index+1}: {row["record_id"]}',fill='black')
        draw.text((x+3,y+233),row['species'],fill='black')
    sheet.save(root/settings['review_sheet'])
    (root/settings['review_sample']).write_text(json.dumps({'population':len(rows),'seed':settings['review_seed'],
                                                          'photos':chosen},indent=2)+'\n')
    print(f'{root/settings["review_sheet"]}: {count} random photos from {len(rows)} downloaded records; human approval pending')


def audit(settings: dict, taxa: list[dict]) -> None:
    """Check provenance/content and report every unmet quota without inventing success."""
    root=Path(settings['root'])
    media=json.loads((root/settings['manifest']).read_text())
    counts=Counter(r['species'] for r in media)
    recent_counts=Counter(r['species'] for r in media if r['timestamp'][:10]>=settings['recent_after'])
    observers=Counter(r['observer'] for r in media)
    errors=[]
    for row in media:
        try:
            if not license_open(row.get('license')) or digest(root/row['filename'])!=row['sha1']:
                errors.append('Licence/checksum: '+row['record_id'])
            with Image.open(root/row['filename']) as image:
                image.verify()
        except (OSError,ValueError) as error:
            errors.append(f'Unreadable photo {row["record_id"]}: {error}')
        if any(term in row['source_url'].lower() for term in settings['excluded_media_url_terms']):
            errors.append('Non-photo: '+row['record_id'])
    if len({r['sha1'] for r in media})!=len(media):
        errors.append('Exact duplicate photo bytes remain')
    if observers and max(observers.values())>settings['observer_cap']:
        errors.append('Observer cap exceeded')
    if not settings['audio_tables']:
        errors.append('Aryan wildlife recording handoff missing')
    supporting=[]
    for name in ('audio_manifest','noise_manifest'):
        path=root/settings[name]
        supporting.extend(json.loads(path.read_text()) if path.exists() else [])
    noise_spec=yaml.safe_load(Path(settings['noise_sources']).read_text())['audio']
    noise_metadata=Path(settings['noise_cache'])/hashlib.sha1(noise_spec['metadata_url'].encode()).hexdigest()
    noise_target=None
    if noise_metadata.exists():
        noise_labels=set(load_config(settings['noise_config'])['labels']['noise_labels'])
        with noise_metadata.open() as stream:
            noise_target=sum(r[noise_spec['label_key']] in noise_labels for r in csv.DictReader(stream))
        if sum(r.get('source')=='ESC-50' for r in supporting)<noise_target:
            errors.append('Configured ESC-50 noise subset incomplete')
    for row in supporting:
        try:
            if not row.get('license') or digest(root/row['filename'])!=row['sha1']:
                errors.append('Audio licence/checksum: '+row['filename'])
        except OSError as error:
            errors.append(f'Missing audio {row["filename"]}: {error}')
    deficits={r['scientific_name']:settings['photos_per_species']-counts[r['scientific_name']]
              for r in taxa if counts[r['scientific_name']]<settings['photos_per_species']}
    review_path=root/settings['review_file']
    review=json.loads(review_path.read_text()) if review_path.exists() else {}
    checked=review.get('photos',[])
    media_hashes={r['filename']:r['sha1'] for r in media}
    if not (review.get('reviewer') and len(checked)==settings['review_count'] and
            len({r['filename'] for r in checked})==settings['review_count'] and
            all(r.get('checked') is True and r['filename'] in media_hashes and
                media_hashes[r['filename']]==r.get('sha1') for r in checked)):
        errors.append('Human 20-photo review pending')
    report={'reference_species':len(taxa),'photos':len(media),'licensed_files':sum(license_open(r['license']) for r in media),
            'supporting_audio_files':len(supporting),
            'noise_target':noise_target,
            'missing_authors':sum(not r.get('author') for r in media),
            'max_per_observer':max(observers.values(),default=0),'media_bytes':sum(r['bytes'] for r in media),
            'photo_deficits':deficits,'recent_below_target':{r['scientific_name']:recent_counts[r['scientific_name']]
                 for r in taxa if recent_counts[r['scientific_name']]<settings['recent_per_species']},'errors':errors}
    print(json.dumps(report,indent=2))
    if errors or deficits:
        raise SystemExit(1)


def main() -> None:
    """Build a staged reference handoff or resume only its photo downloads."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources', type=Path, default=Path('scripts/data/nilgiris_sources.yaml'))
    parser.add_argument('--size', type=int, choices=[30,60], default=30)
    parser.add_argument('--curate-existing', action='store_true')
    parser.add_argument('--photos', action='store_true')
    parser.add_argument('--assemble', action='store_true')
    parser.add_argument('--review-sample', action='store_true')
    parser.add_argument('--audit', action='store_true')
    parser.add_argument('--noise', action='store_true')
    args = parser.parse_args()
    settings = yaml.safe_load(args.sources.read_text())
    source = Source(settings)
    if args.curate_existing or args.photos or args.assemble or args.review_sample or args.audit or args.noise:
        with Path(settings['reference']).open() as stream:
            taxa = list(csv.DictReader(stream))
        if len(taxa) != args.size:
            raise ValueError('Reference size does not match requested handoff')
        if args.curate_existing:
            curate_existing(settings)
        elif args.noise:
            prepare_noise(settings)
        elif args.review_sample:
            review_sample(settings)
        elif args.audit:
            audit(settings,taxa)
        elif args.photos:
            photos(source, taxa)
        if args.photos or args.assemble or args.noise:
            assemble(settings, taxa)
    else:
        reference(source, args.size)


if __name__ == '__main__':
    main()
