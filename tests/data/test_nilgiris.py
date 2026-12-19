"""Fast DAT-02 provenance tests; fixture observations never enter real outputs."""
from copy import deepcopy

import pytest
import yaml

from scripts.data.nilgiris import license_open, photo_candidate, common_name, assemble, digest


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
    record.pop('occurrenceRemarks')
    record['eventDate'] = '2000-01'
    assert photo_candidate(record, settings) is None
    record['eventDate'] = '2000-01-01'
    record['media'][0]['identifier'] = 'https://example.invalid/spectrogram/fixture.png'
    assert photo_candidate(record, settings) is None


def test_preferred_common_name_beats_arbitrary_api_order() -> None:
    assert common_name([{'language':'eng','vernacularName':'Fixture abbreviation'},
                        {'language':'eng','vernacularName':'Fixture preferred name','preferred':True}]) == 'Fixture preferred name'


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


def test_audio_handoff_joins_sourced_alias_without_fabricating_metadata(tmp_path) -> None:
    """Synthetic fixture checks the absent teammate-input boundary, not species accuracy."""
    import csv
    import json
    import wave
    settings=yaml.safe_load(open('scripts/data/nilgiris_sources.yaml'))
    recordings=tmp_path/'xc'
    (recordings/'audio').mkdir(parents=True)
    audio=recordings/'audio'/'XC1.wav'
    with wave.open(str(audio),'wb') as stream:
        stream.setparams((1,2,8000,0,'NONE','not compressed'))
        stream.writeframes(b'\0\0'*8)
    table=recordings/'recordings.csv'
    row={'filename':'XC1.wav','species':'Fixture source name','recording_id':'1',
         'recordist':'Fixture recordist','timestamp':'','license':'https://creativecommons.org/licenses/by/4.0/',
         'source_url':'https://example.invalid/recording/1'}
    with table.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(row));writer.writeheader();writer.writerow(row)
    noise_manifest=tmp_path/'noise.json'
    noise_manifest.write_text(json.dumps({'files':[{'file':'xc/audio/XC1.wav','label':'rain','fixture':None,
        'session_id':'fixture-noise','sha1':digest(audio),'license':row['license'],
        'author':'Fixture recordist','source_url':row['source_url']}]}))
    settings.update(root=str(tmp_path/'dataset'),reference=str(tmp_path/'reference.csv'),
                    config=str(tmp_path/'nilgiris.yaml'),audio_tables=[str(table)],
                    noise_smoke_manifest=str(noise_manifest),noise_smoke_root=str(tmp_path))
    taxa=[{'scientific_name':'Fixture canonical name','source_names':'["Fixture source name"]',
           'recording_count':None}]
    taxa.extend({'scientific_name': f'Fixture species {i}', 'recording_count': None} for i in range(59))
    assemble(settings,taxa)
    with (tmp_path/'dataset'/settings['audio_table']).open() as stream:
        joined=list(csv.DictReader(stream))
    assert joined[0]['species']=='Fixture canonical name'
    assert joined[0]['source_species']=='Fixture source name'
    assert joined[0]['recording_id']=='1'
    config=yaml.safe_load((tmp_path/'nilgiris.yaml').read_text())
    assert config['split']['group_priority'][0]=='session_id'
    for key in ('holdout_val_species', 'holdout_test_species'):
        assert config['split'][key] == settings[key]
        assert config['split'][key] == yaml.safe_load(open('configs/nilgiris.yaml'))['split'][key]
        assert len(config['split'][key]) == 10
    assert json.loads(joined[0]['session_id'])==['Xeno-canto','1']
    assert joined[0]['timestamp']==''
    assert joined[0]['lat']==joined[0]['lon']==''
    assert taxa[0]['recording_count']==1
    manifest=json.loads((tmp_path/'dataset'/settings['audio_manifest']).read_text())
    assert manifest[0]['sha1']==digest(audio)


def test_unavailable_recording_date_stays_null() -> None:
    from scripts.data.nilgiris import source_timestamp
    assert source_timestamp({'timestamp':'','date':'0000-00-00'}) is None
    assert source_timestamp({'timestamp':'','date':'2025-09-01'})=='2025-09-01'
    assert source_timestamp({'timestamp':'2025-09-01 08:30:00'})=='2025-09-01 08:30:00'


def test_audio_globs_follow_actual_extensions() -> None:
    from scripts.data.nilgiris import media_globs
    assert media_globs([{'filename':'audio/XC1.flac'},{'filename':'audio/XC2.mp3'},
                        {'filename':'noise/fixture.wav'}])==['audio/*.flac','audio/*.mp3','noise/*.wav']


def test_noise_credit_stem_typo_requires_unique_source_id() -> None:
    from scripts.data.nilgiris import noise_attribution
    line='- [5-123-Ad.ogg]: clip derived from fixture (http://www.freesound.org/people/fixture/sounds/123/) by Fixture author [CC0]'
    result=noise_attribution([line],'5-123-A-35.wav','123')
    assert result==('http://www.freesound.org/people/fixture/sounds/123/','Fixture author','CC0','source_recording_id')
    with pytest.raises(ValueError,match='ambiguous'):
        noise_attribution([line,line],'5-123-A-35.wav','123')


def test_handoff_archive_rejects_path_traversal_and_size_overrun(tmp_path) -> None:
    from zipfile import ZipFile
    from scripts.data.import_audio_handoff import checked_members
    archive=tmp_path/'fixture.zip'
    with ZipFile(archive,'w') as z:
        z.writestr('../escape','fixture')
    with ZipFile(archive) as z:
        with pytest.raises(ValueError,match='Unsafe archive'):
            checked_members(z,100)
        with pytest.raises(ValueError,match='budget'):
            checked_members(z,1)


def test_audio_recordist_day_groups_keep_recording_ids_separate() -> None:
    import json
    from scripts.data.nilgiris import audio_session_id
    first = {'recordist': 'Fixture recordist', 'date': '2025-09-01', 'recording_id': '1'}
    second = {**first, 'recording_id': '2'}
    assert audio_session_id(first) == audio_session_id(second)
    assert json.loads(audio_session_id(first)) == ['Xeno-canto', 'Fixture recordist', '2025-09-01']
    assert first['recording_id'] == '1' and second['recording_id'] == '2'
    assert audio_session_id(first) != audio_session_id({**first, 'date': '2025-09-02'})
    assert audio_session_id(first) != audio_session_id({**first, 'recordist': 'Other fixture'})


@pytest.mark.parametrize('missing_date', [None, '', '0000-00-00'])
def test_audio_missing_date_falls_back_to_recording_id(missing_date) -> None:
    import json
    from scripts.data.nilgiris import audio_session_id
    row = {'recordist': 'Fixture recordist', 'date': missing_date, 'recording_id': '778578'}
    assert json.loads(audio_session_id(row)) == ['Xeno-canto', '778578']
    assert audio_session_id(row) != audio_session_id({**row, 'recording_id': '2'})
