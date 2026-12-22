"""Verify and import Aryan's published audio archive without changing source metadata."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import stat
from collections import Counter
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
import zlib

import soundfile as sf
import yaml
from tqdm import tqdm

from scripts.data.nilgiris import license_open


def checked_members(archive: ZipFile, max_bytes: int) -> list:
    """Reject traversal, links and oversized extraction before writing any archive member."""
    members = archive.infolist()
    if sum(m.file_size for m in members) > max_bytes:
        raise ValueError('Audio archive exceeds configured extraction budget')
    for member in members:
        path = PurePosixPath(member.filename)
        if path.is_absolute() or '..' in path.parts or '\\' in member.filename:
            raise ValueError(f'Unsafe archive member: {member.filename}')
        if stat.S_ISLNK(member.external_attr >> 16):
            raise ValueError(f'Archive symlink is not accepted: {member.filename}')
    return members


def crc32(path: Path) -> int:
    """Return a streaming ZIP compatibility checksum for resumable extraction."""
    value = 0
    with path.open('rb') as stream:
        while chunk := stream.read(65536):
            value = zlib.crc32(chunk, value)
    return value


def import_handoff(sources_path: Path) -> dict:
    """Verify configured fingerprints, resume extraction, decode audio, register real CSV paths."""
    settings = yaml.safe_load(sources_path.read_text())
    spec = settings['audio_release']
    archive_path = Path(spec['archive'])
    if archive_path.stat().st_size != spec['size_bytes']:
        raise ValueError('Archive incomplete or wrong size; resume the release download first')
    fingerprints = {}
    for algorithm in ('sha1', 'sha256'):
        with archive_path.open('rb') as stream:
            fingerprints[algorithm] = hashlib.file_digest(stream, algorithm).hexdigest()
        if fingerprints[algorithm] != spec[algorithm]:
            raise ValueError(f'Published archive {algorithm} mismatch')
    destination = Path(spec['extract_root'])
    destination.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive_path) as archive:
        members = checked_members(archive, spec['max_extract_bytes'])
        for member in tqdm(members, desc='Audio handoff extraction', unit='entry'):
            path = destination / member.filename
            if not path.resolve().is_relative_to(destination.resolve()):
                raise ValueError('Extraction path escapes destination')
            if member.is_dir():
                path.mkdir(parents=True, exist_ok=True)
                continue
            if path.is_file() and path.stat().st_size == member.file_size and crc32(path) == member.CRC:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            partial = path.with_suffix(path.suffix + '.part')
            with archive.open(member) as source, partial.open('wb') as output:
                shutil.copyfileobj(source, output, length=65536)
            if crc32(partial) != member.CRC:
                partial.unlink()
                raise ValueError(f'Archive CRC mismatch: {member.filename}')
            partial.replace(path)
    tables = sorted(destination.rglob('recordings.csv'))
    if not tables:
        raise ValueError('No recordings.csv in the verified handoff')
    rows = []
    formats, extensions, identifiers = Counter(), Counter(), set()
    for table in tables:
        with table.open() as stream:
            for row in csv.DictReader(stream):
                name = PurePosixPath(row['filename'])
                if name.is_absolute() or '..' in name.parts or '\\' in row['filename']:
                    raise ValueError('Unsafe recording metadata filename')
                path = table.parent / settings.get('audio_media_directory', 'audio') / row['filename']
                identifier = row['recording_id']
                if identifier in identifiers:
                    raise ValueError(f'Duplicate recording ID in release: {identifier}')
                if not license_open(row.get('license')) or not row.get('recordist'):
                    raise ValueError(f'Missing open licence/recordist: {identifier}')
                decoded = 0
                with sf.SoundFile(path) as audio:
                    formats[audio.format] += 1
                    for block in audio.blocks(blocksize=65536):
                        decoded += len(block)
                    if decoded != len(audio) or decoded == 0:
                        raise ValueError(f'Incomplete audio decode: {identifier}')
                identifiers.add(identifier)
                extensions[path.suffix] += 1
                rows.append(row)
    settings['audio_tables'] = [p.as_posix() for p in tables]
    sources_path.write_text(yaml.safe_dump(settings, sort_keys=False))
    receipt = {'release_url': spec['url'], 'archive': str(archive_path), 'size_bytes': archive_path.stat().st_size,
               **fingerprints, 'recordings': len(rows), 'species': dict(Counter(r['species'] for r in rows)),
               'extensions': dict(extensions), 'decoded_formats': dict(formats),
               'audio_tables': settings['audio_tables']}
    (destination / 'handoff_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main() -> None:
    """CLI for a previously downloaded, bounded GitHub release; source CSVs remain unchanged."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources', type=Path, default=Path('scripts/data/nilgiris_sources.yaml'))
    args = parser.parse_args()
    print(json.dumps(import_handoff(args.sources), indent=2))


if __name__ == '__main__':
    main()
