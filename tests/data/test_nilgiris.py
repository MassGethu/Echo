"""Fast DAT-02 provenance tests; fixture observations never enter real outputs."""
from copy import deepcopy

import pytest
import yaml

from scripts.data.nilgiris import license_open, photo_candidate


@pytest.mark.parametrize('url', [None, '', 'https://example.invalid/by/4.0',
                                'https://creativecommons.org/licenses/by-nd/4.0/'])
def test_unusable_media_licenses_are_rejected(url: str | None) -> None:
    assert not license_open(url)


def test_media_license_is_not_inferred_from_occurrence_license() -> None:
    settings = yaml.safe_load(open('scripts/data/nilgiris_sources.yaml'))
    record = {'key': 1, 'species': 'Fixture taxon', 'recordedBy': 'Fixture observer',
              'eventDate': '2000-01-01', 'basisOfRecord':'HUMAN_OBSERVATION',
              'license':'https://creativecommons.org/licenses/by/4.0/',
              'media':[{'type':'StillImage','identifier':'https://example.invalid/photo.jpg'}]}
    assert photo_candidate(record, settings) is None
    record['media'][0]['license'] = record['license']
    candidate = photo_candidate(record, settings)
    assert candidate['author'] is None
    assert candidate['lat'] is candidate['lon'] is None
    assert candidate['timestamp'] == record['eventDate']
    specimen = deepcopy(record)
    specimen['basisOfRecord'] = 'PRESERVED_SPECIMEN'
    assert photo_candidate(specimen, settings) is None
    record['occurrenceRemarks'] = 'footprints only'
    assert photo_candidate(record, settings) is None


def test_first_handoff_has_sourced_taxonomy_and_no_invented_audio_counts() -> None:
    import csv
    rows = list(csv.DictReader(open('configs/reference/nilgiris_species.csv')))
    assert len(rows) in {30,60}
    assert len({r['gbif_key'] for r in rows}) == len(rows)
    assert {'Aves','Mammalia','Amphibia'} <= {r['class'] for r in rows}
    for row in rows:
        assert all(row[k] for k in ['scientific_name','common_name','genus','family','order','class','gbif_key'])
        assert int(row['regional_evidence_count']) > 0
        assert row['taxonomy_url'].startswith('https://api.gbif.org/')
        assert row['recording_count'] == '' or int(row['recording_count']) >= 0
