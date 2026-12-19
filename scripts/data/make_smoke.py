"""Build DAT-01 from real ESC-50 and Caltech media; never synthesize labels.

Run from the repository root with ``python -m scripts.data.make_smoke``.
Downloads are bounded, cached and retried. Outputs include a provenance manifest
and explicitly identified ingestion faults; source media are never modified.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import random
import re
import shutil
from pathlib import Path, PurePosixPath
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import ZipFile

import yaml
from PIL import Image

from canopy.common import Config, load_config


def sha1(path: Path) -> str:
    """Return the SHA-1 of a local file without loading it all into memory."""
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha1').hexdigest()


class Downloader:
    """Cache complete downloads atomically with a total cache size cap."""

    def __init__(self, settings: dict) -> None:
        self.settings = settings
        self.cache = Path(settings['cache'])
        self.cache.mkdir(parents=True, exist_ok=True)

    def fetch(self, url: str) -> Path:
        """Reuse a completed URL-addressed file; retry failures without publishing partials."""
        path = self.cache / hashlib.sha1(url.encode()).hexdigest()
        if path.is_file():
            return path
        partial = path.with_suffix('.part')
        for attempt in range(3):
            try:
                used = sum(p.stat().st_size for p in self.cache.iterdir() if p.is_file() and p != partial)
                with urlopen(Request(url, headers={'User-Agent': self.settings['user_agent']}),
                             timeout=self.settings['timeout_s']) as response, partial.open('wb') as out:
                    while chunk := response.read(65536):
                        used += len(chunk)
                        if used > self.settings['max_bytes']:
                            raise ValueError('Download cache exceeds configured max_bytes')
                        out.write(chunk)
                partial.replace(path)
                return path
            except (OSError, ValueError) as error:
                partial.unlink(missing_ok=True)
                print(f'download attempt {attempt + 1} failed: {url}: {error}', flush=True)
                if attempt == 2 or isinstance(error, ValueError):
                    raise
        raise RuntimeError('Unreachable')


def select_rows(rows: list[dict], labels: list[str], count: int, label_key: str,
                session_key: str, rng: random.Random) -> list[dict]:
    """Select distinct real source sessions per label, deterministically."""
    ordered = list(rows)
    rng.shuffle(ordered)
    chosen = []
    used = set()
    for label in labels:
        selected = []
        for row in ordered:
            session = row.get(session_key)
            if row.get(label_key) == label and session not in (None, '') and session not in used:
                selected.append(row)
                used.add(session)
                if len(selected) == count:
                    break
        if len(selected) != count:
            raise ValueError(f'{label}: need {count} distinct sessions, found {len(selected)}')
        chosen.extend(selected)
    return chosen


def image_rows(metadata: dict, settings: dict) -> list[dict]:
    """Read single-category COCO images; preserve source metadata verbatim."""
    names = {row['id']: row['name'] for row in metadata['categories']}
    annotations: dict[str, set[str]] = {}
    for row in metadata['annotations']:
        annotations.setdefault(row['image_id'], set()).add(names[row['category_id']])
    rows = []
    for row in sorted(metadata['images'], key=lambda r: r[settings['file_key']]):
        labels = annotations.get(row['id'], set())
        if len(labels) == 1:
            rows.append({**row, 'label': next(iter(labels))})
    return rows


def build(config_path: Path, sources_path: Path, output: Path | None = None) -> dict:
    """Download configured proxies and write media, metadata and manifest locally.

    Existing output must contain no unexpected files. Cached successful downloads
    survive failed runs. No test metrics or cross-modal linkage are fabricated.
    """
    cfg = load_config(config_path)
    settings = yaml.safe_load(sources_path.read_text())
    root = output or cfg.root
    downloader = Downloader(settings)
    rng = random.Random(cfg['seed'])
    rows, records, sources = [], [], []
    for modality in ('audio', 'image'):
        spec = settings[modality]
        metadata_path = downloader.fetch(spec['metadata_url'])
        license_path = downloader.fetch(spec['license_url'])
        sources.extend({'url': spec[k], 'sha1': sha1(p)} for k, p in
                       [('metadata_url', metadata_path), ('license_url', license_path)])
        if modality == 'audio':
            source_rows = list(csv.DictReader(io.StringIO(metadata_path.read_text())))
            label_key = spec['label_key']
        else:
            with ZipFile(metadata_path) as archive:
                member, = [n for n in archive.namelist() if n.endswith('.json')]
                source_rows = image_rows(json.loads(archive.read(member)), spec)
            label_key = 'label'
        selected = select_rows(source_rows, spec['classes'], settings['per_class'],
                               label_key, spec['session_key'], rng)
        animal_sessions = {row[spec['session_key']] for row in selected}
        noise_rows = [row for row in source_rows if row.get(spec['session_key']) not in animal_sessions]
        selected += select_rows(noise_rows, [spec['noise_label']], settings['noise_count'],
                                label_key, spec['session_key'], rng)
        for index, source in enumerate(selected, 1):
            relative = PurePosixPath(source[spec['file_key']])
            if relative.is_absolute() or '..' in relative.parts or '\\' in str(relative):
                raise ValueError(f'Unsafe source path: {relative}')
            filename = str(PurePosixPath('audio' if modality == 'audio' else 'images') / relative)
            url = spec['media_url'] + quote(str(relative))
            print(f'{modality}: {index}/{len(selected)} {relative}', flush=True)
            cached = downloader.fetch(url)
            if modality == 'image':
                with Image.open(cached) as image:
                    image.load()
            else:
                import soundfile as sf
                with sf.SoundFile(cached) as sound:
                    if not len(sound):
                        raise ValueError(f'Empty audio: {url}')
            row = {'filename': filename, 'label': source[label_key],
                   'session_id': source[spec['session_key']],
                   'site_id': source.get(spec.get('site_key')),
                   'timestamp': source.get(spec.get('timestamp_key'))}
            author, clip_license, original_url = None, None, None
            if modality == 'audio':
                # ESC-50 LICENSE names each source clip by its pre-WAV stem.
                stem = relative.stem.rsplit('-', 1)[0]
                line = next((s for s in license_path.read_text().splitlines()
                             if f'[{stem}.ogg]' in s), None)
                if not line:
                    raise ValueError(f'Missing source attribution: {relative}')
                match = re.search(r'\((https?://[^)]+)\) by (.+) \[([^]]+)\]', line)
                if not match:
                    raise ValueError(f'Unparseable attribution: {line}')
                original_url, author, clip_license = match.groups()
            records.append({'file': filename, 'modality': modality, 'source_url': url,
                            'source_metadata_url': spec['metadata_url'], 'license': spec['dataset_license'],
                            'license_url': spec['license_url'], 'author': author,
                            'rights_holder': source.get(spec.get('rights_holder_key')),
                            'dataset_credit': spec['credit'], 'original_url': original_url,
                            'original_license': clip_license, 'sha1': sha1(cached),
                            'bytes': cached.stat().st_size, 'fixture': None,
                            'label': row['label'], 'session_id': row['session_id']})
            rows.append(row)
            destination = root / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(cached, destination)

    # Intentional ingestion faults are declared separately from genuine observations.
    duplicate = {**rows[0], 'filename': 'audio/duplicate.wav'}
    shutil.copyfile(root / rows[0]['filename'], root / duplicate['filename'])
    records.append({**records[0], 'file': duplicate['filename'], 'fixture': 'exact_duplicate',
                    'derived_from': rows[0]['filename']})
    rows.append(duplicate)
    corrupt = 'images/unreadable.jpg'
    (root / corrupt).write_bytes(b'Canopy intentional unreadable-image fixture\n')
    records.append({'file': corrupt, 'modality': 'image', 'source_url': None, 'license': None,
                    'author': None, 'sha1': sha1(root / corrupt), 'bytes': (root / corrupt).stat().st_size,
                    'fixture': 'unreadable', 'label': None, 'session_id': None})
    rows.append({'filename': corrupt})
    missing = next(r for r in rows if r['label'] == settings['image']['noise_label'])
    original_timestamp = missing['timestamp']
    missing['timestamp'] = None
    manifest = {'sources': sources, 'files': records,
                'faults': {'duplicate': duplicate['filename'], 'unreadable': corrupt,
                           'missing_timestamp': {'file': missing['filename'], 'source_value': original_timestamp}},
                'disclosures': ['Proxy labels are categories, not verified scientific species.',
                                'Audio and images are unlinked.',
                                'Image authors are unavailable in source metadata and remain null.']}
    expected = {r['file'] for r in records} | {'metadata.csv', 'manifest.json'}
    unexpected = {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()} - expected
    if unexpected:
        raise ValueError(f'Output has unexpected files; use a fresh directory: {sorted(unexpected)}')
    with (root / 'metadata.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['filename', 'label', 'session_id', 'site_id', 'timestamp'])
        writer.writeheader()
        writer.writerows(rows)
    (root / 'manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
    return verify(root, cfg, settings)


def verify(root: Path, cfg: Config, settings: dict) -> dict:
    """Check real media, SHA-1s, class/session coverage and declared edge cases."""
    import soundfile as sf

    manifest = json.loads((root / 'manifest.json').read_text())
    records = manifest['files']
    counts = {}
    for modality in ('audio', 'image'):
        media = [r for r in records if r['modality'] == modality]
        assert len(media) <= 20, (modality, len(media))
        counts[modality] = len(media)
        real = [r for r in media if r['fixture'] is None]
        for label in settings[modality]['classes']:
            groups = {r['session_id'] for r in real if r['label'] == label}
            assert len(groups) >= 3, (modality, label, groups)
        assert sum(r['label'] == settings[modality]['noise_label'] for r in real) >= 2
        for r in media:
            path = root / r['file']
            assert sha1(path) == r['sha1'], r['file']
            if r['fixture'] == 'unreadable':
                try:
                    with Image.open(path) as image:
                        image.load()
                except OSError:
                    pass
                else:
                    raise AssertionError('Unreadable fixture decoded')
            elif modality == 'image':
                with Image.open(path) as image:
                    image.load()
            else:
                with sf.SoundFile(path) as sound:
                    assert len(sound) > 0
            if r['fixture'] is None:
                assert r['source_url'] and r['license'] and 'author' in r
        # Explicit shared labels keep two known classes in each modality.
        held = set(cfg['split']['holdout_val_species']) | set(cfg['split']['holdout_test_species'])
        assert len(set(settings[modality]['classes']) - held) >= 2
        assert held <= set(settings[modality]['classes'])
    duplicate = next(r for r in records if r['fixture'] == 'exact_duplicate')
    assert sha1(root / duplicate['file']) == sha1(root / duplicate['derived_from'])
    with (root / 'metadata.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    missing = manifest['faults']['missing_timestamp']
    assert missing['source_value']
    assert next(r for r in rows if r['filename'] == missing['file'])['timestamp'] == ''
    assert sum(r['bytes'] for r in records) <= settings['max_bytes']
    return {'files': counts, 'metadata_rows': len(rows),
            'bytes': sum(r['bytes'] for r in records), 'classes': {m: settings[m]['classes'] for m in counts},
            'coverage': 'PASS: real media, provenance, sessions, noise, empty, unreadable, duplicate, missing metadata'}


def main() -> None:
    """CLI: build or verify the local smoke dataset using shared config validation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=Path('configs/smoke.yaml'))
    parser.add_argument('--sources', type=Path, default=Path('scripts/data/smoke_sources.yaml'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.verify_only:
        cfg = load_config(args.config)
        result = verify(args.output or cfg.root, cfg, yaml.safe_load(args.sources.read_text()))
    else:
        result = build(args.config, args.sources, args.output)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
