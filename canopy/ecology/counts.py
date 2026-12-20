"""Fetch small GBIF month/cell counts; never write or modify the 60-species source list."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd
from tqdm import tqdm

from canopy.common import utc_now, write_json, write_text
from .stage import DEFAULT_SETTINGS, grid_cell, load_settings, own_ids


class Client:
    """Bounded public-response cache; successful files survive interrupted retries."""

    def __init__(self, settings: dict) -> None:
        self.settings = settings
        self.cache = Path(settings['cache'])
        self.cache.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.used = sum(p.stat().st_size for p in self.cache.iterdir() if p.is_file())
        self.sources: dict[str, str] = {}
        self.rate_limited = threading.Event()

    def get(self, endpoint: str, params: dict | None = None) -> tuple[dict, str, str]:
        """Read verified HTTPS JSON with a generic agent, retries and byte limits."""
        url = self.settings['api'] + endpoint
        if params:
            url += '?' + urlencode(params, doseq=True)
        path = self.cache / hashlib.sha1(url.encode()).hexdigest()
        if not path.exists():
            for attempt in range(3):
                if self.rate_limited.is_set():
                    raise RuntimeError('GBIF HTTP 429 already received; no further network requests this run')
                reserved = 0
                try:
                    data = bytearray()
                    with urlopen(Request(url, headers={'User-Agent': self.settings['user_agent']}),
                                 timeout=self.settings['timeout_s']) as response:
                        while chunk := response.read(65536):
                            with self.lock:
                                if (len(data) + len(chunk) > self.settings['request_max_bytes'] or
                                        self.used + len(chunk) > self.settings['cache_max_bytes']):
                                    raise ValueError('Configured GBIF response/cache byte cap reached')
                                self.used += len(chunk)
                                reserved += len(chunk)
                            data.extend(chunk)
                    json.loads(data)
                    write_text(path, data.decode('utf-8'))
                    break
                except (OSError, ValueError) as error:
                    with self.lock:
                        self.used -= reserved
                    limited = isinstance(error, HTTPError) and error.code == 429
                    if limited:
                        self.rate_limited.set()
                    print(f'GBIF attempt {attempt+1}: {url}: {error}', flush=True)
                    if limited or attempt == 2 or isinstance(error, ValueError):
                        raise
                    time.sleep(attempt + 1)
        content = path.read_bytes()
        sha1 = hashlib.sha1(content).hexdigest()
        with self.lock:
            self.sources[url] = sha1
        return json.loads(content), url, sha1


def csv_text(rows: list[dict], fields: list[str] | None = None) -> str:
    """Serialize count rows deterministically with LF, preserving unknown cells as empty."""
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def reference(settings: dict) -> tuple[list[dict], str]:
    """Read the remote Git object, not the working DAT-02 checkout or a mutable local list."""
    commit = subprocess.check_output(['git', 'rev-parse', settings['reference_ref']], text=True).strip()
    content = subprocess.check_output(['git', 'show', f'{commit}:{settings["reference_path"]}'], text=True)
    rows = list(csv.DictReader(io.StringIO(content)))
    if len(rows) != 60 or len({r['gbif_key'] for r in rows}) != 60:
        raise ValueError('Expected the read-only 60-species DAT-02 reference')
    return rows, commit


def collect(client: Client, taxa: list[dict]) -> tuple[list[dict], list[dict]]:
    """Count all PRESENT records of each class, not just photos or the chosen species."""
    settings = client.settings
    class_keys = {}
    for name in sorted({t['class'] for t in taxa}):
        result, _, _ = client.get('/species/match', {'name': name, 'rank': 'CLASS', 'strict': 'true'})
        if result.get('matchType') != 'EXACT':
            raise ValueError(f'No exact GBIF class match for {name}')
        class_keys[str(result['usageKey'])] = name
    jobs = [(month, i, j) for month in range(1, 13)
            for i in range(len(settings['lat_edges'])-1) for j in range(len(settings['lon_edges'])-1)]

    def query(job: tuple[int, int, int]) -> tuple[list[dict], list[dict]]:
        month, i, j = job
        params = {'taxonKey': list(class_keys), 'occurrenceStatus': 'PRESENT', 'month': month,
                  'decimalLatitude': f'{settings["lat_edges"][i]},{math.nextafter(settings["lat_edges"][i+1], -math.inf)}',
                  'decimalLongitude': f'{settings["lon_edges"][j]},{math.nextafter(settings["lon_edges"][j+1], -math.inf)}',
                  'limit': 0, 'facet': ['classKey', 'speciesKey'], 'facetLimit': settings['facet_limit']}
        result, url, sha1 = client.get('/occurrence/search', params)
        facets = {f['field']: f['counts'] for f in result['facets']}
        if len(facets['SPECIES_KEY']) >= settings['facet_limit']:
            raise ValueError('Species facet may be truncated; do not invent zero counts')
        species = {r['name']: int(r['count']) for r in facets['SPECIES_KEY']}
        classes = {class_keys[r['name']]: int(r['count']) for r in facets['CLASS_KEY']}
        base = {'month': month, 'cell_id': f'{i}:{j}'}
        species_rows = [{**base, 'species': t['scientific_name'], 'class': t['class'],
                         'gbif_key': int(t['gbif_key']), 'n_records': species.get(t['gbif_key'], 0),
                         'query_url': url, 'response_sha1': sha1} for t in taxa]
        class_rows = [{**base, 'class': name, 'n_records': classes.get(name, 0),
                       'query_url': url, 'response_sha1': sha1} for name in sorted(class_keys.values())]
        for row in species_rows:
            if row['n_records'] > classes.get(row['class'], 0):
                raise ValueError('Species count exceeds its class denominator')
        return species_rows, class_rows

    species_rows, class_rows = [], []
    with ThreadPoolExecutor(max_workers=settings['workers']) as pool:
        for species, classes in tqdm(pool.map(query, jobs), total=len(jobs), desc='GBIF month/cell counts'):
            species_rows.extend(species)
            class_rows.extend(classes)
    return species_rows, class_rows


def own_ledger(client: Client, observations: Path, taxa: list[dict]) -> int:
    """Fetch exclusion contributions using only observation provenance IDs, never their labels."""
    settings = client.settings
    frame = pd.read_parquet(observations, columns=['env_json'])
    identifiers, missing = own_ids(frame, settings)
    if missing:
        raise ValueError('Some GBIF observations lack a usable record ID')
    names = {str(t['gbif_key']): t['scientific_name'] for t in taxa}
    classes = {t['class'] for t in taxa}
    def contribution(identifier: str) -> dict:
        record, url, _ = client.get('/occurrence/' + identifier)
        cell = grid_cell(record.get('decimalLatitude'), record.get('decimalLongitude'), settings)
        month = record.get('month')
        in_grid = cell is not None and month in range(1, 13) and record.get('class') in classes
        included = False
        if in_grid:
            if not record.get('occurrenceID') or not record.get('datasetKey') or not record.get('classKey'):
                raise ValueError('Cannot verify query membership for own GBIF record ' + identifier)
            i, j = map(int, cell.split(':'))
            membership, _, _ = client.get('/occurrence/search', {
                'classKey': record['classKey'], 'month': month, 'occurrenceStatus': 'PRESENT',
                'decimalLatitude': f'{settings["lat_edges"][i]},{math.nextafter(settings["lat_edges"][i+1], -math.inf)}',
                'decimalLongitude': f'{settings["lon_edges"][j]},{math.nextafter(settings["lon_edges"][j+1], -math.inf)}',
                'datasetKey': record['datasetKey'], 'occurrenceID': record['occurrenceID'], 'limit': 300})
            included = any(str(r['key']) == identifier for r in membership['results'])
            if not included and not membership.get('endOfRecords'):
                raise ValueError('Own-record membership response truncated; cannot infer exclusion')
        return {'gbif_id': identifier, 'membership_verified': True, 'included': included,
                'month': month if included else None, 'cell_id': cell if included else None,
                'class': record.get('class') if included else None,
                'species': names.get(str(record.get('speciesKey')), record.get('species')) if included else None,
                'query_url': url}
    # Resume verified contributions from the bounded response cache, never from
    # a potentially stale ledger. Checkpoint completed rows even on interruption;
    # the scorer rejects partial ledgers until every input ID is verified.
    # Prior ledger IDs only order work; every contribution is verified again
    # from API responses/cache, never accepted from checkpoint values.
    checkpoint = Path(settings['own_ledger'])
    prior_ids = set()
    if checkpoint.exists():
        with checkpoint.open() as stream:
            prior_ids = {row['gbif_id'] for row in csv.DictReader(stream)}
    rows = []
    fields = ['gbif_id','membership_verified','included','month','cell_id','class','species','query_url']
    pool = ThreadPoolExecutor(max_workers=settings['workers'])
    futures = []
    try:
        futures = [pool.submit(contribution, identifier) for identifier in sorted(identifiers, key=lambda i: (i not in prior_ids, i))]
        for future in tqdm(as_completed(futures), total=len(futures), desc='Own GBIF exclusions'):
            rows.append(future.result())
            if len(rows) % 25 == 0:
                write_text(settings['own_ledger'], csv_text(sorted(rows, key=lambda r: r['gbif_id']), fields))
    finally:
        # Do not drain the entire request queue after one exhausted retry or
        # KeyboardInterrupt: preserve evidence and let a later run resume.
        for future in futures:
            future.cancel()
        pool.shutdown(wait=True, cancel_futures=True)
        # Preserve verified completions even if the error future was yielded first.
        completed = {row['gbif_id']: row for row in rows}
        for future in futures:
            if not future.cancelled() and future.done() and future.exception() is None:
                row = future.result()
                completed[row['gbif_id']] = row
        rows = list(completed.values())
        write_text(settings['own_ledger'], csv_text(sorted(rows, key=lambda r: r['gbif_id']), fields))
    return len(rows)


def main() -> None:
    """Fetch reproducible aggregate tables and optional private own-ID exclusion ledger."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--settings', default=str(DEFAULT_SETTINGS))
    parser.add_argument('--observations', type=Path)
    parser.add_argument('--own-only', action='store_true')
    args = parser.parse_args()
    settings = load_settings(args.settings)
    taxa, commit = reference(settings)
    client = Client(settings)
    if not args.own_only:
        species, classes = collect(client, taxa)
        write_text(settings['species_counts'], csv_text(species))
        write_text(settings['class_counts'], csv_text(classes))
        files = []
        for key in ('species_counts', 'class_counts'):
            path = Path(settings[key])
            files.append({'file': str(path), 'sha1': hashlib.sha1(path.read_bytes()).hexdigest(),
                          'source_url': settings['api'] + '/occurrence/search', 'author': None, 'license': None})
        write_json(settings['manifest'], {'built_at': utc_now(), 'reference_commit': commit,
                   'reference_path': settings['reference_path'], 'reference_species': len(taxa),
                   'scope': 'PRESENT occurrences, all records of selected classes, month and half-open cell; no media filter',
                   'files': files, 'requests': client.sources,
                   'rights_note': 'Derived factual counts; aggregate response supplies no author/licence. Individual records retain publisher rights.'})
        print(json.dumps({'species_rows': len(species), 'class_rows': len(classes),
                          'reference_species': len(taxa), 'reference_commit': commit}))
    if args.observations:
        print(json.dumps({'own_records': own_ledger(client, args.observations, taxa)}))
    elif args.own_only:
        parser.error('--own-only requires --observations')


if __name__ == '__main__':
    main()
