"""Write explicit synthetic DAT-04 CLI artifacts; never report these as biodiversity results."""
from pathlib import Path
import yaml

from canopy.common import load_config, write_table, image_unit_id
from canopy.common.schemas import TABLES
from .test_stage import make_inputs, A


def main() -> None:
    """Create three synthetic observations/two train groups for reproducible CLI acceptance."""
    root=Path('data/ecology/acceptance').resolve()
    settings,obs,splits=make_inputs(root)
    config=root/'config.yaml'
    config.write_text(yaml.safe_dump({'dataset_id':'ecology_acceptance_fixture','root':'raw'}))
    (root/'settings.yaml').write_text(yaml.safe_dump(settings))
    cfg=load_config(config)
    write_table(cfg,'observations',[
        {**dict.fromkeys(TABLES['observations']),**r,'dataset_id':cfg.dataset_id,
         'label_source':'table','label_conflict':False,'is_noise_label':False} for r in obs.to_dict('records')])
    write_table(cfg,'splits',splits)
    write_table(cfg,'decisions',[{**dict.fromkeys(TABLES['decisions']),
        'unit_id':image_unit_id(obs.iloc[2]['obs_id'],0),'obs_id':obs.iloc[2]['obs_id'],
        'unit_type':'image','space':'bioclip','category':'KNOWN','species':[A],
        'confidence':0.9,'gate_trace_json':'[]','score_breakdown_json':'{}','eco_flag':'no_data',
        'reason':'Explicitly synthetic functional check, not a biodiversity result'}])
    print('Synthetic CLI fixture: 3 observations, 2 train groups, 2 species. No real evaluation results.')


if __name__=='__main__':
    main()
