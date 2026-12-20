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


@pytest.mark.parametrize('media_dir,source_filename', [('audio','XC1.wav'), ('','audio/Fixture/XC1.wav')])
def test_audio_handoff_joins_sourced_alias_without_fabricating_metadata(tmp_path,media_dir,source_filename) -> None:
    """Synthetic fixture checks the absent teammate-input boundary, not species accuracy."""
    import csv
    import json
    import wave
    settings=yaml.safe_load(open('scripts/data/nilgiris_sources.yaml'))
    recordings=tmp_path/'xc'
    audio=recordings/media_dir/source_filename
    audio.parent.mkdir(parents=True)
    with wave.open(str(audio),'wb') as stream:
        stream.setparams((1,2,8000,0,'NONE','not compressed'))
        stream.writeframes(b'\0\0'*8)
    table=recordings/'recordings.csv'
    row={'filename':source_filename,'species':'Fixture source name','recording_id':'1',
         'recordist':'Fixture recordist','timestamp':'','license':'https://creativecommons.org/licenses/by/4.0/',
         'source_url':'https://example.invalid/recording/1'}
    with table.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(row));writer.writeheader();writer.writerow(row)
    noise_manifest=tmp_path/'noise.json'
    noise_manifest.write_text(json.dumps({'files':[{'file':str(audio.relative_to(tmp_path)),'label':'rain','fixture':None,
        'session_id':'fixture-noise','sha1':digest(audio),'license':row['license'],
        'author':'Fixture recordist','source_url':row['source_url']}]}))
    settings.update(root=str(tmp_path/'dataset'),reference=str(tmp_path/'reference.csv'),
                    config=str(tmp_path/'nilgiris.yaml'),audio_tables=[str(table)],audio_media_directory=media_dir,
                    noise_smoke_manifest=str(noise_manifest),noise_smoke_root=str(tmp_path))
    taxa=[{'scientific_name':'Fixture canonical name','source_names':'["Fixture source name"]',
           'recording_count':None}]
    taxa.extend({'scientific_name': 'Eudynamys scolopaceus' if i == 0 else f'Fixture species {i}', 'recording_count': None} for i in range(59))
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
    assert taxa[1]['common_name']=='Asian Koel'
    manifest=json.loads((tmp_path/'dataset'/settings['audio_manifest']).read_text())
    assert manifest[0]['sha1']==digest(audio)

    # Rebuild after an audio-only exclusion: neither the downloaded source nor
    # the old normalized copy is lost, and the latter cannot enter an ingest glob.
    settings['audio_exclusions']=str(tmp_path/'audio_exclusions.csv')
    (tmp_path/'audio_exclusions.csv').write_text('record_id,species,reason\n1,Fixture canonical name,Fixture split conflict\n')
    normalized=tmp_path/'dataset'/manifest[0]['filename']
    assemble(settings,taxa)
    assert audio.is_file()
    assert not normalized.exists()
    assert (tmp_path/'dataset'/settings['audio_quarantine']/manifest[0]['filename']).is_file()
    assert json.loads((tmp_path/'dataset'/settings['audio_manifest']).read_text())==[]
    assert list(csv.DictReader(open(tmp_path/'dataset'/settings['audio_table'])))==[]
    assert taxa[0]['recording_count']==0
    assemble(settings,taxa)
    assert audio.is_file()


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


@pytest.mark.parametrize('value,accepted', [
    ('organism', True), (['track','organism'], True), ('ORGANISM; scat', True),
    ('track', False), (['scat','track'], False), ('feather', False),
    ('construction', False), ('notorganism', False), ('', False), (None, False),
])
def test_declared_evidence_requires_organism(value, accepted):
    import json
    from scripts.data.nilgiris import organism_evidence, evidence_of_presence
    for properties in ({'evidenceOfPresence':value}, json.dumps({'evidenceOfPresence':value})):
        record={'dynamicProperties':properties}
        assert bool(organism_evidence(record)) is accepted
        assert evidence_of_presence(record)==(True,value)
    assert organism_evidence({})


def test_candidate_preserves_evidence_and_respects_manual_exclusion(tmp_path):
    import json
    settings=yaml.safe_load(open('scripts/data/nilgiris_sources.yaml'))
    settings['exclusions']=str(tmp_path/'exclusions.csv')
    record={'key':123,'species':'Fixture species','recordedBy':'Fixture author',
            'eventDate':'2026-01-01','dynamicProperties':json.dumps({'evidenceOfPresence':['organism','track']}),
            'media':[{'type':'StillImage','identifier':'https://example.invalid/photo.jpg',
                      'license':'https://creativecommons.org/licenses/by/4.0/'}]}
    assert photo_candidate(record,settings)['evidenceOfPresence']==['organism','track']
    record['dynamicProperties']={'evidenceOfPresence':'scat'}
    assert photo_candidate(record,settings) is None
    record['dynamicProperties']={}
    (tmp_path/'exclusions.csv').write_text('record_id,species,reason\n123,Fixture species,No visible animal\n')
    assert photo_candidate(record,settings) is None


def test_existing_downloads_are_rechecked_offline_and_quarantined(tmp_path):
    import json,hashlib
    from scripts.data.nilgiris import curate_existing
    settings=yaml.safe_load(open('scripts/data/nilgiris_sources.yaml'))
    settings.update(root=str(tmp_path/'dataset'),cache=str(tmp_path/'cache'),exclusions=str(tmp_path/'exclusions.csv'),
                    split_conflicts=str(tmp_path/'split.csv'))
    root=tmp_path/'dataset'; (root/'images').mkdir(parents=True)
    cache=tmp_path/'cache';cache.mkdir()
    url='https://example.invalid/cached-page'
    rows=[]
    for identifier in ['1','2','3','4']:
        (root/f'images/{identifier}.jpg').write_bytes(b'fixture')
        rows.append({'record_id':identifier,'species':'Fixture species','filename':f'images/{identifier}.jpg',
                     'metadata_url':url,'sha1':'fixture'})
    (root/settings['manifest']).write_text(json.dumps(rows))
    (cache/hashlib.sha1(url.encode()).hexdigest()).write_text(json.dumps({'results':[
        {'key':1,'dynamicProperties':{'evidenceOfPresence':'scat'}},
        {'key':2,'dynamicProperties':{'evidenceOfPresence':'organism'}}, {'key':3}, {'key':4}]}))
    (tmp_path/'exclusions.csv').write_text('record_id,species,reason\n2,Fixture species,Bare ground\n')
    (tmp_path/'split.csv').write_text('record_id,species,reason\n4,Fixture species,Cross-set observer/day\n')
    kept=curate_existing(settings)
    assert [r['record_id'] for r in kept]==['3']
    removed=json.loads((root/settings['curation_rejections']).read_text())
    assert {r['removal_method'] for r in removed}=={'evidence_rule','visual_exclusion','split_conflict'}
    assert removed[0]['evidenceOfPresence']=='scat'
    assert not (root/'images/1.jpg').exists()
    assert (root/settings['quarantine']/'1.jpg').exists()
    assert curate_existing(settings)==kept
    assert len(json.loads((root/settings['curation_rejections']).read_text()))==3


@pytest.mark.parametrize('species,observer,stamp,expected', [
    ('Test species','Fixture observer','2026-05-12T23:59:00',True),
    ('Test species','Fixture observer','2026-05-13',False),
    ('Test species','Other observer','2026-05-12',False),
    ('Val species','Fixture observer','2026-05-12',False),
    ('Known species','Fixture observer','2026-05-12',False),
])
def test_new_photo_cannot_join_opposite_holdout_observer_day(species, observer, stamp, expected):
    from scripts.data.nilgiris import holdout_conflict
    settings={'holdout_val_species':['Val species'],'holdout_test_species':['Test species']}
    existing=[{'species':'Val species','observer':'Fixture observer','timestamp':'2026-05-12T01:00:00'}]
    candidate={'species':species,'observer':observer,'timestamp':stamp}
    assert holdout_conflict(candidate,existing,settings) is expected
    # Reversing which set arrived first must give the same protection.
    if expected:
        assert holdout_conflict(existing[0],[candidate],settings)


def test_split_rejections_are_separate_from_visible_animal_exclusions(tmp_path):
    from scripts.data.nilgiris import record_split_conflict, exclusions
    settings=yaml.safe_load(open('scripts/data/nilgiris_sources.yaml'))
    settings.update(exclusions=str(tmp_path/'visual.csv'),split_conflicts=str(tmp_path/'split.csv'))
    candidate={'record_id':'123','species':'Fixture species','observer':'Fixture observer','timestamp':'2026-05-12'}
    record_split_conflict(candidate,settings)
    record_split_conflict(candidate,settings)
    assert not exclusions(settings)
    assert list(exclusions(settings,'split_conflicts'))==['123']
    record={'key':123,'species':'Fixture species','recordedBy':'Fixture observer','eventDate':'2026-05-12',
            'media':[{'type':'StillImage','identifier':'https://example.invalid/animal.jpg',
                      'license':'https://creativecommons.org/licenses/by/4.0/'}]}
    assert photo_candidate(record,settings) is None


@pytest.mark.parametrize('directory,filename,format_name', [
    ('audio','XC1.wav','WAV'), ('','audio/Fixture species/XC1.flac','FLAC'),
])
def test_import_audio_handoff_supports_configured_table_relative_media(tmp_path,directory,filename,format_name):
    import csv,hashlib,io
    from pathlib import PurePosixPath
    from zipfile import ZipFile
    import numpy as np
    import soundfile as sf
    from scripts.data.import_audio_handoff import import_handoff
    stream=io.BytesIO()
    sf.write(stream,np.zeros(32),8000,format=format_name,subtype='PCM_16')
    row={'filename':filename,'species':'Fixture species','recording_id':'1','recordist':'Fixture recordist',
         'license':'https://creativecommons.org/licenses/by-sa/4.0/','source_url':'https://example.invalid/1',
         'timestamp':'2026-01-01','lat':'','lon':''}
    table=io.StringIO();writer=csv.DictWriter(table,fieldnames=list(row));writer.writeheader();writer.writerow(row)
    archive=tmp_path/'fixture.zip'
    with ZipFile(archive,'w') as z:
        z.writestr('recordings.csv',table.getvalue());z.writestr(str(PurePosixPath(directory)/filename),stream.getvalue())
    raw=archive.read_bytes()
    settings={'audio_media_directory':directory,'audio_release':{'archive':str(archive),'extract_root':str(tmp_path/'extracted'),
              'size_bytes':len(raw),'max_extract_bytes':100000,'url':'https://example.invalid/release',
              'sha1':hashlib.sha1(raw).hexdigest(),'sha256':hashlib.sha256(raw).hexdigest()}}
    sources=tmp_path/'sources.yaml';sources.write_text(yaml.safe_dump(settings))
    receipt=import_handoff(sources)
    assert receipt['recordings']==1
    assert receipt['decoded_formats']=={format_name:1}
    assert list(csv.DictReader(open(receipt['audio_tables'][0])))==[row]
    assert yaml.safe_load(sources.read_text())['audio_media_directory']==directory


@pytest.mark.parametrize('n_val,n_test,dropped_side', [(1,3,'val'),(3,2,'test'),(2,2,'val')])
def test_audio_conflicts_drop_smaller_recording_side_and_val_on_tie(n_val,n_test,dropped_side):
    from scripts.data.nilgiris import derive_audio_exclusions
    settings={'holdout_val_species':['Val species'],'holdout_test_species':['Test species']}
    rows=[]
    for side,count in [('val',n_val),('test',n_test),('known',5)]:
        for i in range(count):
            rows.append({'recording_id':f'{side}-{i}','species':f'{side.title()} species',
                         'recordist':'Fixture recordist','date':'2026-01-01'})
    # Another day and a missing-date recording-ID fallback must not join this group.
    rows.extend([{'recording_id':'other-day','species':'Val species','recordist':'Fixture recordist','date':'2026-01-02'},
                 {'recording_id':'undated','species':'Test species','recordist':'Fixture recordist','date':None}])
    drops=derive_audio_exclusions(rows,settings)
    count=n_val if dropped_side=='val' else n_test
    assert {r['record_id'] for r in drops}=={f'{dropped_side}-{i}' for i in range(count)}
    assert all('tie drops holdout_val' in r['reason'] for r in drops)
    assert derive_audio_exclusions(list(reversed(rows)),settings)==drops


def test_committed_audio_exclusions_match_manager_approved_ids():
    import csv
    rows=list(csv.DictReader(open('configs/reference/nilgiris_audio_exclusions.csv')))
    expected={'163890':'Eudynamys scolopaceus','208590':'Eudynamys scolopaceus','208905':'Eudynamys scolopaceus',
              '241381':'Eudynamys scolopaceus','393239':'Eudynamys scolopaceus',
              '208672':'Pavo cristatus','747070':'Pavo cristatus','208916':'Pavo cristatus'}
    assert len(rows)==8
    assert {r['record_id']:r['species'] for r in rows}==expected
    assert all(r['reason'] for r in rows)
