"""Fast preparation checks; these toy rows are never dataset observations."""
from __future__ import annotations

import random
from pathlib import Path
from unittest.mock import patch
from io import BytesIO

import pytest

from canopy.common import load_config
from scripts.data.make_smoke import Downloader, image_rows, select_rows


def test_selection_rejects_repeated_source_groups() -> None:
    rows = [{'label': 'fixture', 'session': 'same'} for _ in range(3)]
    with pytest.raises(ValueError, match='distinct sessions'):
        select_rows(rows, ['fixture'], 3, 'label', 'session', random.Random(42))


def test_noise_selection_excludes_animal_sessions() -> None:
    rows = [{'label': 'noise-fixture', 'session': s} for s in ['animal', 'noise']]
    chosen = select_rows(rows, ['noise-fixture'], 1, 'label', 'session',
                         random.Random(42), excluded={'animal'})
    assert chosen[0]['session'] == 'noise'


def test_multilabel_images_are_not_given_a_single_label() -> None:
    metadata = {'categories': [{'id': 1, 'name': 'fixture-a'}, {'id': 2, 'name': 'fixture-b'}],
                'images': [{'id': 'both', 'file_name': 'both.jpg'}, {'id': 'one', 'file_name': 'one.jpg'}],
                'annotations': [{'image_id': 'both', 'category_id': 1},
                                {'image_id': 'both', 'category_id': 2},
                                {'image_id': 'one', 'category_id': 1}]}
    rows = image_rows(metadata, {'file_key': 'file_name'})
    assert [r['id'] for r in rows] == ['one']


def test_download_cap_leaves_no_published_partial(tmp_path: Path) -> None:
    downloader = Downloader({'cache': str(tmp_path), 'max_bytes': 2,
                             'timeout_s': 1, 'user_agent': 'Canopy-Data/1.0'})
    with patch('scripts.data.make_smoke.urlopen', return_value=BytesIO(b'too large')):
        with pytest.raises(ValueError, match='max_bytes'):
            downloader.fetch('https://example.invalid/fixture')
    assert list(tmp_path.iterdir()) == []


def test_successful_download_is_reused(tmp_path: Path) -> None:
    downloader = Downloader({'cache': str(tmp_path), 'max_bytes': 20,
                             'timeout_s': 1, 'user_agent': 'Canopy-Data/1.0'})
    with patch('scripts.data.make_smoke.urlopen', return_value=BytesIO(b'fixture')) as fetch:
        first = downloader.fetch('https://example.invalid/fixture')
        assert downloader.fetch('https://example.invalid/fixture') == first
        assert first.read_bytes() == b'fixture'
        assert fetch.call_count == 1


def test_smoke_uses_disjoint_single_species_holdouts() -> None:
    cfg = load_config('configs/smoke.yaml')
    split = cfg['split']
    assert split['holdout_species_per_set'] == 1
    assert len(split['holdout_val_species']) == len(split['holdout_test_species']) == 1
    assert set(split['holdout_val_species']).isdisjoint(split['holdout_test_species'])
    assert split['holdout_min_units'] == 3
    assert cfg['linkage']['method'] == 'none'
