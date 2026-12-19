"""A small made-up dataset, so these tests need no data folder and no models."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("django")
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "app"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "canopyweb.settings")
os.environ.setdefault("CANOPY_SECRET_KEY", "tests-only")

import django  # noqa: E402

django.setup()

from django.core.management import call_command  # noqa: E402
from django.test import Client, override_settings  # noqa: E402
from django.test.utils import setup_databases, setup_test_environment, teardown_databases  # noqa: E402

CONFIG = """
dataset_id: {id}
root: {root}
files: {{audio_glob: [audio/*.wav], image_glob: [images/*.jpg], label_from: table}}
tables:
  - {{path: metadata.csv, file_key: file, columns: {{label: label, site_id: site}}}}
labels: {{noise_labels: [rain]}}
linkage: {{method: none}}
"""


@pytest.fixture(scope="session", autouse=True)
def _database():
    """An in-memory database, so a test run never touches the team's decisions."""
    setup_test_environment()
    old = setup_databases(verbosity=0, interactive=False)
    yield
    teardown_databases(old, verbosity=0)


@pytest.fixture(scope="session")
def repo(tmp_path_factory):
    """A folder with one finished dataset, ``demo``, and one that was never run, ``empty``."""
    import soundfile as sf
    from PIL import Image

    from canopy.common import load_config
    from make_sample import make_sample

    folder = tmp_path_factory.mktemp("repo")
    data = folder / "data"
    for name in ("audio", "images", "../configs"):
        (data / name).mkdir(parents=True, exist_ok=True)
    rows, rng = ["file,label,site"], np.random.default_rng(0)
    for i, label in enumerate(["cat", "cat", "dog", "dog", "rain", "rain"]):
        sf.write(data / f"audio/{i}.wav", rng.normal(0, 0.1, 16000 * 3), 16000)
        rows.append(f"{i}.wav,{label},s{i}")
    for i, label in enumerate(["deer", "deer", "cow"]):
        Image.new("RGB", (80, 60), (90, 40 * i, 60)).save(data / f"images/p{i}.jpg")
        rows.append(f"p{i}.jpg,{label},s{i}")
    (data / "metadata.csv").write_text("\n".join(rows))
    for name in ("demo", "empty"):
        (folder / f"configs/{name}.yaml").write_text(CONFIG.format(id=name, root=data))
    make_sample(load_config(folder / "configs/demo.yaml", folder / "artifacts"))
    return folder


@pytest.fixture
def client(repo):
    call_command("flush", verbosity=0, interactive=False)
    with override_settings(CANOPY_REPO=repo, CANOPY_CONFIGS=repo / "configs", CANOPY_ARTIFACTS=repo / "artifacts"):
        yield Client()
