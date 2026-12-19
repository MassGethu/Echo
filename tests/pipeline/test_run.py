"""Pipeline behaviour, with the real ingest stage and small stand-ins for the others."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

from canopy.common import load_config, read_json, read_table
from canopy.pipeline import run as pipeline
from canopy.pipeline.stages import STEPS, Step
from tests.ingest.test_ingest import jpg, wav

STAND_IN = '''
from canopy.common import is_fresh, load_config, read_table, stage_parser, stage_run, table_path, write_json, write_table
args = stage_parser("x").parse_args(); cfg = load_config(args.config)
out, src = table_path(cfg, "splits"), table_path(cfg, "observations")
if args.force or not is_fresh([out], [cfg.path, src]):
    with stage_run(cfg, "split") as run:
        obs = read_table(cfg, "observations")
        write_table(cfg, "splits", [dict(obs_id=o, group_id=o, split="unlabelled", role="unlabelled") for o in obs["obs_id"]])
        write_json(cfg.artifacts / "splits_summary.json", {})
'''


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A temporary working folder where every step runs on this interpreter."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Step, "python", property(lambda self: Path(sys.executable)))
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    for i in range(6):
        wav(tmp_path / f"raw/{i}.wav", seed=i)
    (tmp_path / "c.yaml").write_text(yaml.safe_dump({"dataset_id": "t", "root": "raw"}))

    def stand_in(name: str, code: str, **kw) -> Step:
        path = tmp_path / f"{name}.py"
        path.write_text(code)
        monkeypatch.setattr(Step, "source", property(
            lambda self: tmp_path / f"{self.module}.py" if "." not in self.module else REAL.fget(self)))
        return Step(name, name, "Test", **kw)

    return stand_in


REAL = Step.source
INGEST, PROFILE = STEPS[0], STEPS[1]
SPLIT_OUT = ("splits.parquet", "splits_summary.json")


def statuses(results):
    return [r["status"] for r in results]


def test_second_run_skips_and_force_does_not(repo):
    steps, cfg = [INGEST, PROFILE, repo("split", STAND_IN, outputs=SPLIT_OUT)], load_config("c.yaml")
    assert statuses(pipeline.run(cfg, steps)) == ["done"] * 3
    assert statuses(pipeline.run(cfg, steps)) == ["up to date"] * 3
    assert statuses(pipeline.run(cfg, steps, force=True)) == ["done"] * 3


def test_trial_run_leaves_the_full_results_alone(repo):
    steps, cfg = [INGEST, repo("split", STAND_IN, outputs=SPLIT_OUT)], load_config("c.yaml")
    pipeline.run(cfg, steps)
    before = (cfg.artifacts / "observations.parquet").read_bytes()
    pipeline.run(cfg, steps, limit=2)
    trial = load_config("artifacts/t_limit2/config.yaml")
    assert len(read_table(trial, "observations")) == len(read_table(trial, "splits")) == 2
    assert (cfg.artifacts / "observations.parquet").read_bytes() == before
    assert statuses(pipeline.run(cfg, steps)) == ["up to date"] * 2


def test_failure_stops_the_run_and_names_the_log(repo):
    bad = repo("bad", "print('half way'); raise SystemExit(3)")
    cfg = load_config("c.yaml")
    with pytest.raises(pipeline.PipelineError, match=r"'bad' failed .*exit code 3.*bad\.log"):
        pipeline.run(cfg, [INGEST, bad, PROFILE])
    assert "half way" in (cfg.artifacts / "logs/output/bad.log").read_text()
    assert not (cfg.artifacts / "profile.json").exists()
    log = read_json(cfg.artifacts / "logs/pipeline.json")
    assert statuses(log["steps"]) == ["done", "failed"] and "bad" in log["warnings"][0]


@pytest.mark.parametrize("code, message", [
    ("", "did not write"),
    (STAND_IN.replace("write_table(cfg, \"splits\", [", "import pandas as pd; pd.DataFrame([")
     .replace("for o in obs[\"obs_id\"]])", "for o in obs[\"obs_id\"]]).assign(split='training').to_parquet(out)"), "broke the contract"),
])
def test_missing_or_invalid_output_stops_at_that_stage(repo, code, message):
    with pytest.raises(pipeline.PipelineError, match=message):
        pipeline.run(load_config("c.yaml"), [INGEST, repo("split", code, outputs=SPLIT_OUT), PROFILE])


def test_missing_module_is_named_before_any_work(repo):
    ghost, cfg = Step("predict", "canopy.brain.ghost", "Brain"), load_config("c.yaml")
    with pytest.raises(pipeline.PipelineError, match=r"canopy.brain.ghost does not exist yet \(owner: Brain\)"):
        pipeline.run(cfg, [INGEST, ghost])
    assert not cfg.artifacts.exists()
    assert statuses(pipeline.run(cfg, [INGEST, ghost, PROFILE], available=True)) == ["done", "missing", "done"]


def test_modality_steps_run_only_when_there_are_files(repo):
    look = repo("look", "", modality="image")
    cfg = load_config("c.yaml")
    assert statuses(pipeline.run(cfg, [INGEST, look])) == ["done", "not needed"]
    jpg(Path("raw/p.jpg"))
    assert statuses(pipeline.run(cfg, [INGEST, look])) == ["done", "done"]


def test_missing_environment_is_named(monkeypatch, tmp_path):
    monkeypatch.setattr(Step, "python", property(lambda self: tmp_path / "none"))
    assert "requirements-core.txt" in INGEST.problem()


def test_stage_selection():
    assert [s.stage for s in pipeline.select("profile, ingest")] == ["ingest", "profile"]
    assert [s.module for s in pipeline.select("fit")] == ["canopy.audio.fit", "canopy.brain.fit"]
    for wrong in ("ingset", ""):
        with pytest.raises(pipeline.PipelineError, match="unknown stage"):
            pipeline.select(wrong)


def test_command_line_reports_failure(repo, capsys):
    assert pipeline.main(["--config", "c.yaml", "--stages", "ingest,profile"]) == 0
    assert pipeline.main(["--config", "absent.yaml"]) == 1
    assert "STOPPED" in capsys.readouterr().err
