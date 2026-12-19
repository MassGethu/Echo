"""Synthetic metadata checks; no network or wildlife conclusions."""
import csv
import json

import yaml

from scripts.data.make_smoke import sha1
from scripts.data.smartwilds import build, slot


def test_fixed_slots_do_not_widen_boundary():
    first = slot('2025-06-30T00:04:59', 300, 'America/New_York')
    second = slot('2025-06-30T00:05:00', 300, 'America/New_York')
    assert (second-first).total_seconds() == 300
    assert slot('', 300, 'America/New_York') is None


def test_corrected_inventory_includes_all_four_modalities_and_caps_proposal(tmp_path):
    settings = yaml.safe_load(open('scripts/data/smartwilds_sources.yaml'))
    settings.update(root=str(tmp_path/'source'), output=str(tmp_path/'plan'),
                    campaigns=['thewilds_20250630_20250630'], media_cap_bytes=100)
    root = tmp_path/'source'
    campaign = settings['campaigns'][0]
    a, b = f'media/{campaign}/a.wav', f'media/{campaign}/b.wav'
    x, y = f'media/{campaign}/x.jpg', f'media/{campaign}/y.jpg'
    tables = {
        'audio': [
            {'deploymentID':'TW06-SM03','release_path':a,'recording_date':'2025-06-30',
             'recording_time':'00:00:00','release_disposition':'included_as_AudioRecording_Event'},
            {'deploymentID':'TW06-SM03','release_path':b,'recording_date':'2025-06-30',
             'recording_time':'00:05:00','release_disposition':'included_as_AudioRecording_Event'}],
        'images': [
            {'camera_id':'TW06-CT04','release_path':x,'dataset':campaign,
             'raw_timestamp':'2025-06-29T12:00:00','corrected_timestamp':'2025-06-30T00:01:00',
             'correction_confidence':'medium'},
            {'camera_id':'TW06-CT04','release_path':y,'dataset':campaign,
             'raw_timestamp':'','corrected_timestamp':'2025-06-30T00:10:00',
             'correction_confidence':'high'}],
        'audio_manifest': [{'release_path':a,'bytes':40,'include':'true'},
                           {'release_path':b,'bytes':30,'include':'true'}],
        'camera_manifest': [{'release_path':x,'bytes':20,'include':'true'},
                            {'release_path':y,'bytes':20,'include':'true'}],
        'audio_events': [{'eventID':'audio','eventType':'SensorDeployment','locationID':'TW06',
                          'eventDate':'2025-06-30/2025-06-30','decimalLatitude':'39.8','decimalLongitude':'-81.7'}],
        'camera_events': [{'eventID':'camera','eventType':'SensorDeployment','locationID':'TW06',
                           'eventDate':'2025-06-30/2025-06-30','decimalLatitude':'39.9','decimalLongitude':'-81.7'}],
    }
    files = []
    for key, rows in tables.items():
        dest = root/settings['paths'][key]
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader(); writer.writerows(rows)
        files.append({'file':settings['paths'][key], 'sha1':sha1(dest)})
    (root/'canopy_manifest.json').write_text(json.dumps({'revision':settings['revision'],'files':files}))
    summary = build(settings)
    assert summary['counts'] == {'both':1,'audio_only':1,'camera_only':1,'neither':285}
    assert summary['fewer_than_20_both']
    assert summary['inventory_media_bytes'] == 110
    assert summary['proposal_media_bytes'] == 90
    assert summary['proposal_media_bytes'] <= settings['media_cap_bytes']
    assert summary['coordinate_checks'][0]['distance_m'] > 1000
    assert summary['unknown_sizes'] == 0
