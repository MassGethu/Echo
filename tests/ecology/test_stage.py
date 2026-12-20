"""DAT-04 acceptance, leakage and cold-start tests using explicitly synthetic fixtures."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from canopy.common import (Config, check_dataset, file_obs_id, image_unit_id,
                           load_config, read_table, write_table)
from canopy.common.schemas import TABLES
from canopy.ecology.stage import DEFAULT_SETTINGS, context, fit, main, score

A, B = 'Fixture species A', 'Fixture species B'


def make_inputs(root: Path) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Create isolated toy inputs, not biodiversity observations or measured counts."""
    root.mkdir(parents=True, exist_ok=True)
    settings = yaml.safe_load(DEFAULT_SETTINGS.read_text())
    settings.update(lon_edges=[74.5,78], regional_strength=2., hour_min_groups=2,
                    species_counts=str(root/'species.csv'), class_counts=str(root/'classes.csv'),
                    own_ledger=str(root/'own.csv'))
    species, classes = [], []
    for cell, ca, cb in [('0:0',90,10),('1:0',10,90)]:
        species.extend([{'month':1,'cell_id':cell,'class':'Fixture class','species':A,'n_records':ca},
                        {'month':1,'cell_id':cell,'class':'Fixture class','species':B,'n_records':cb}])
        classes.append({'month':1,'cell_id':cell,'class':'Fixture class','n_records':ca+cb})
    pd.DataFrame(species).to_csv(settings['species_counts'],index=False)
    pd.DataFrame(classes).to_csv(settings['class_counts'],index=False)
    obs = pd.DataFrame([
        {'obs_id':f'{1:016x}','label':A,'lat':9.,'lon':75.,'timestamp':pd.Timestamp('2026-01-02',tz='UTC'),
         'timestamp_raw':'2026-01-02','env_json':None,'readable':True,'modality':'image'},
        {'obs_id':f'{2:016x}','label':B,'lat':12.,'lon':75.,'timestamp':pd.Timestamp('2026-01-03',tz='UTC'),
         'timestamp_raw':'2026-01-03','env_json':None,'readable':True,'modality':'image'},
        {'obs_id':f'{3:016x}','label':A,'lat':12.,'lon':75.,'timestamp':pd.Timestamp('2026-01-04',tz='UTC'),
         'timestamp_raw':'2026-01-04','env_json':None,'readable':True,'modality':'image'},
    ])
    splits = pd.DataFrame([{'obs_id':f'{i:016x}','group_id':f'fixture-group-{i}',
                           'split':'train' if i<3 else 'val','role':'known'} for i in range(1,4)])
    return settings, obs, splits


def test_unexpected_place_lowers_plausibility_without_changing_category(tmp_path: Path) -> None:
    settings, obs, splits = make_inputs(tmp_path)
    model = fit(obs,splits,settings,lambda _:None)
    rows = score(model,obs)
    known = next(r for r in rows if r['obs_id']==obs.iloc[0]['obs_id'] and r['species']==A)
    unexpected = next(r for r in rows if r['obs_id']==obs.iloc[2]['obs_id'] and r['species']==A)
    assert unexpected['eco_plausibility'] < known['eco_plausibility']
    assert 0 < unexpected['eco_plausibility'] < 1
    assert all('category' not in r for r in rows)
    assert unexpected['n_support']==2  # training groups, not the 200 public records


def test_holdout_and_validation_labels_never_fit(tmp_path: Path) -> None:
    settings,obs,splits=make_inputs(tmp_path)
    baseline=score(fit(obs,splits,settings,lambda _:None),obs)
    for assignment in ['val','test','holdout_val','holdout_test','excluded','unlabelled']:
        changed=obs.copy()
        changed.loc[2,'label']='Must never become a fitted candidate'
        changed_splits=splits.copy()
        changed_splits.loc[2,['split','role']]=[assignment,'heldout']
        assert score(fit(changed,changed_splits,settings,lambda _:None),changed)==baseline


def test_no_metadata_produces_no_rows(tmp_path: Path) -> None:
    settings,obs,splits=make_inputs(tmp_path)
    obs[['timestamp','timestamp_raw','lat','lon']]=None
    assert score(fit(obs,splits,settings,lambda _:None),obs)==[]


def test_date_only_midnight_does_not_create_clock_evidence(tmp_path: Path) -> None:
    settings,obs,splits=make_inputs(tmp_path)
    settings['hour_min_groups']=1
    assert context(obs.iloc[0].to_dict(),settings)[2] is None
    rows=score(fit(obs,splits,settings,lambda _:None),obs)
    assert all(json.loads(r['context_json'])['hour_bin'] is None for r in rows)
    obs.loc[0,'timestamp_raw']='2026-01-02T00:00:00Z'
    rows=score(fit(obs,splits,settings,lambda _:None),obs.iloc[:1])
    assert all(json.loads(r['context_json'])['hour_bin']==0 for r in rows)


def test_duplicate_group_does_not_inflate_training_support(tmp_path: Path) -> None:
    settings,obs,splits=make_inputs(tmp_path)
    duplicate=obs.iloc[[0]].copy()
    duplicate['obs_id']=f'{4:016x}'
    dup_split=pd.DataFrame([{'obs_id':f'{4:016x}','group_id':'fixture-group-1','split':'train','role':'known'}])
    baseline=score(fit(obs,splits,settings,lambda _:None),obs)
    assert score(fit(pd.concat([obs,duplicate]),pd.concat([splits,dup_split]),settings,lambda _:None),obs)==baseline


def test_own_ids_in_query_rows_removed_once_without_reading_their_labels(tmp_path: Path) -> None:
    settings,obs,splits=make_inputs(tmp_path)
    obs.loc[2,'env_json']=json.dumps({'source':'GBIF','record_id':'123'})
    pd.DataFrame([{'gbif_id':'123','membership_verified':True,'included':True,'month':1,'cell_id':'0:0',
                   'class':'Fixture class','species':A}]).to_csv(settings['own_ledger'],index=False)
    original=Path(settings['species_counts']).read_bytes()
    model=fit(obs,splits,settings,lambda _:None)
    assert model.local_species[(A,1,'0:0')]==90  # 90 public - 1 own + 1 train group
    assert model.local_class[('Fixture class',1,'0:0')]==100
    assert Path(settings['species_counts']).read_bytes()==original


def test_unresolved_own_id_disables_public_counts(tmp_path: Path) -> None:
    settings,obs,splits=make_inputs(tmp_path)
    obs.loc[2,'env_json']=json.dumps({'source':'GBIF','record_id':'123'})
    warnings=[]
    model=fit(obs,splits,settings,warnings.append)
    assert model.local_species[(A,1,'0:0')]==1
    assert any('disabled' in w for w in warnings)


def test_stage_contract_idempotence_and_existing_decisions_unchanged(tmp_path: Path, monkeypatch) -> None:
    settings,obs,splits=make_inputs(tmp_path)
    monkeypatch.chdir(tmp_path)
    config_path=tmp_path/'dataset.yaml'
    config_path.write_text(yaml.safe_dump({'dataset_id':'ecology_fixture','root':'raw'}))
    settings_path=tmp_path/'ecology.yaml'
    settings_path.write_text(yaml.safe_dump(settings))
    cfg=load_config(config_path)
    rows=[]
    for record in obs.to_dict('records'):
        rows.append({**dict.fromkeys(TABLES['observations']),**record,'dataset_id':cfg.dataset_id,
                     'label_source':'table','label_conflict':False,'is_noise_label':False})
    write_table(cfg,'observations',rows)
    write_table(cfg,'splits',splits)
    decision={**dict.fromkeys(TABLES['decisions']),'unit_id':image_unit_id(obs.iloc[2]['obs_id'],0),
              'obs_id':obs.iloc[2]['obs_id'],'unit_type':'image','space':'bioclip','category':'KNOWN',
              'species':[A],'confidence':0.9,'gate_trace_json':'[]','score_breakdown_json':'{}',
              'eco_flag':'no_data','reason':'Explicitly synthetic contract fixture'}
    decision_path=write_table(cfg,'decisions',[decision])
    decision_bytes=decision_path.read_bytes()
    args=['--config',str(config_path),'--settings',str(settings_path)]
    main(args)
    assert decision_path.read_bytes()==decision_bytes
    out=cfg.artifacts/'eco_scores.parquet'
    original_time=out.stat().st_mtime_ns
    assert len(read_table(cfg,'eco_scores'))==6
    assert check_dataset(cfg.artifacts)==[]
    main(args)
    assert out.stat().st_mtime_ns==original_time
    main([*args,'--limit','1'])
    assert len(read_table(cfg,'eco_scores'))==2
    main(args)
    assert len(read_table(cfg,'eco_scores'))==6
    for r in rows:
        r.update(lat=None,lon=None,timestamp=None,timestamp_raw=None)
    write_table(cfg,'observations',rows)
    main(args)
    assert read_table(cfg,'eco_scores').empty
    assert check_dataset(cfg.artifacts)==[]


def test_hour_support_is_local_and_non_train_clocks_do_not_enable_it(tmp_path: Path) -> None:
    settings,obs,splits=make_inputs(tmp_path)
    settings['hour_min_groups']=2
    obs['timestamp_raw']='2026-01-02T00:00:00Z'
    rows=score(fit(obs,splits,settings,lambda _:None),obs)
    assert all(json.loads(r['context_json'])['hour_bin'] is None for r in rows)


def test_incompatible_own_ledger_fails_closed(tmp_path: Path) -> None:
    settings,obs,splits=make_inputs(tmp_path)
    obs.loc[2,'env_json']=json.dumps({'source':'GBIF','record_id':'123'})
    pd.DataFrame([{'gbif_id':'123','membership_verified':True,'included':True,'month':1,'cell_id':'outside',
                   'class':'Fixture class','species':A}]).to_csv(settings['own_ledger'],index=False)
    model=fit(obs,splits,settings,lambda _:None)
    assert model.local_species[(A,1,'0:0')]==1


def test_gbif_membership_uses_backend_not_raw_status_string(tmp_path: Path) -> None:
    """Synthetic API fixture reproduces a real DETECTED/PRESENT synonym mismatch."""
    from canopy.ecology.counts import own_ledger
    settings,_,_=make_inputs(tmp_path)
    frame=pd.DataFrame({'env_json':[json.dumps({'source':'GBIF','record_id':'123'})]})
    path=tmp_path/'provenance.parquet'
    frame.to_parquet(path,index=False)

    class FakeClient:
        def __init__(self):
            self.settings=settings
            self.params=None
        def get(self,endpoint,params=None):
            if endpoint=='/occurrence/123':
                return {'key':123,'decimalLatitude':9.,'decimalLongitude':75.,'month':1,
                        'class':'Fixture class','classKey':1,'speciesKey':1,'species':A,
                        'occurrenceStatus':'DETECTED','occurrenceID':'fixture-occurrence',
                        'datasetKey':'fixture-dataset'},'https://example.invalid/fixture','fixture-sha'
            self.params=params
            return {'results':[{'key':123}],'endOfRecords':True},'https://example.invalid/membership','fixture-sha'
    client=FakeClient()
    own_ledger(client,path,[{'scientific_name':A,'gbif_key':'1','class':'Fixture class'}])
    ledger=pd.read_csv(settings['own_ledger'])
    assert bool(ledger.iloc[0]['included'])
    assert bool(ledger.iloc[0]['membership_verified'])
    assert client.params['occurrenceStatus']=='PRESENT'
    assert client.params['occurrenceID']=='fixture-occurrence'


def test_own_ledger_checkpoints_and_resumes_from_response_cache(tmp_path: Path) -> None:
    """A failed request leaves a fail-closed partial ledger; retry fills all IDs."""
    from canopy.ecology.counts import own_ledger
    settings, _, _ = make_inputs(tmp_path)
    settings['workers'] = 1
    path = tmp_path/'provenance.parquet'
    pd.DataFrame({'env_json': [json.dumps({'source':'GBIF','record_id':str(i)})
                               for i in range(1, 4)]}).to_parquet(path, index=False)

    class FakeClient:
        def __init__(self):
            self.settings = settings
            self.cache = {}
            self.failed = False
            self.fetched = []
        def get(self, endpoint, params=None):
            if endpoint.endswith('/2') and not self.failed:
                self.failed = True
                raise OSError('fixture interrupted request')
            if endpoint not in self.cache:
                self.fetched.append(endpoint)
                # Outside the grid: no membership query is needed.
                self.cache[endpoint] = ({}, 'https://example.invalid/record', 'sha')
            return self.cache[endpoint]

    client = FakeClient()
    with pytest.raises(OSError, match='interrupted'):
        own_ledger(client, path, [])
    partial = pd.read_csv(settings['own_ledger'])
    assert len(partial) < 3
    assert set(partial['gbif_id'].astype(str)) <= {'1', '3'}
    assert own_ledger(client, path, []) == 3
    assert len(pd.read_csv(settings['own_ledger'])) == 3
    assert client.fetched.count('/occurrence/1') == 1


def test_rate_limit_stops_without_retry_or_later_network(tmp_path: Path, monkeypatch) -> None:
    """HTTP 429 ends network work immediately while successful cache stays usable."""
    import hashlib
    from urllib.error import HTTPError
    from canopy.ecology import counts
    settings=yaml.safe_load(DEFAULT_SETTINGS.read_text())
    settings['cache']=str(tmp_path/'cache')
    client=counts.Client(settings)
    calls=[]
    def limited(request, **kwargs):
        calls.append(request.full_url)
        raise HTTPError(request.full_url,429,'Too Many Requests',None,None)
    monkeypatch.setattr(counts,'urlopen',limited)
    with pytest.raises(HTTPError) as caught:
        client.get('/fixture/blocked')
    assert caught.value.code==429
    with pytest.raises(RuntimeError,match='no further network'):
        client.get('/fixture/another')
    assert len(calls)==1
    url=settings['api']+'/fixture/cached'
    cached=Path(settings['cache'])/hashlib.sha1(url.encode()).hexdigest()
    cached.write_text('{"fixture": true}')
    assert client.get('/fixture/cached')[0]=={'fixture':True}
    assert len(calls)==1


def test_resume_reverifies_prior_ids_before_new_requests_and_keeps_completions(tmp_path: Path) -> None:
    """A new low-sorted ID failing cannot discard already cached verification work."""
    from canopy.ecology.counts import own_ledger
    settings,_,_=make_inputs(tmp_path)
    settings['workers']=1
    pd.DataFrame([{'gbif_id':'2','membership_verified':True,'included':True}]).to_csv(settings['own_ledger'],index=False)
    path=tmp_path/'provenance.parquet'
    pd.DataFrame({'env_json':[json.dumps({'source':'GBIF','record_id':str(i)}) for i in [1,2]]}).to_parquet(path,index=False)
    class FakeClient:
        def __init__(self):
            self.settings=settings
            self.calls=[]
        def get(self,endpoint,params=None):
            self.calls.append(endpoint)
            if endpoint.endswith('/1'):
                raise OSError('fixture rate limit')
            return {},'https://example.invalid/cached','fixture-sha'
    client=FakeClient()
    with pytest.raises(OSError,match='rate limit'):
        own_ledger(client,path,[])
    assert client.calls==['/occurrence/2','/occurrence/1']
    ledger=pd.read_csv(settings['own_ledger'])
    assert ledger.gbif_id.tolist()==[2]
    assert not bool(ledger.iloc[0].included)  # Did not trust the checkpoint's old True.
