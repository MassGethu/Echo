"""Exercise sample selection and handoff artifacts without network or models."""

import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import yaml
from PIL import Image, UnidentifiedImageError


class TestLilaSample(unittest.TestCase):
    def test_sample_keeps_group_metadata_and_builds_smoke_zip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            source = temporary / "remote"
            source.mkdir()
            images, annotations = [], []
            categories = ["fox", "deer", "rabbit", "blank"]
            for class_id, label in enumerate(categories):
                for frame in range(4):
                    image_id = f"{label}-{frame}"
                    filename = f"{image_id}.jpg"
                    Image.new("RGB", (8, 8), (class_id * 50, frame * 50, 0)).save(source / filename)
                    images.append(
                        {"id": image_id, "file_name": filename, "burst": f"{label}-{min(frame, 2)}",
                         "camera": "camera-a", "recorded": "2013-08-07 01:02:03"}
                    )
                    annotations.append({"image_id": image_id, "category_id": class_id})
            metadata = temporary / "source.json"
            metadata.write_text(json.dumps(
                {"images": images, "annotations": annotations,
                 "categories": [{"id": i, "name": label} for i, label in enumerate(categories)]}
            ))
            root = temporary / "sample"
            config = temporary / "sample.yaml"
            config.write_text(yaml.safe_dump({
                "dataset_id": "test_lila", "root": str(root), "seed": 42,
                "files": {"image_glob": ["pictures/*.jpg"]},
                "labels": {"noise_labels": ["blank"], "ignore_labels": []},
                "tables": [{"path": "camera.csv", "file_key": "path",
                            "columns": {"label": "tag", "site_id": "camera", "session_id": "burst",
                                        "timestamp": "recorded"}}],
            }))
            smoke = temporary / "smoke.zip"
            command = [
                sys.executable, "-m", "scripts.sample_lila", "--config", str(config),
                "--metadata", str(metadata), "--image-url", source.as_uri(), "--image-dir", "pictures",
                "--count", "11", "--classes", "3", "--empty-count", "2", "--smoke-zip", str(smoke),
            ]
            subprocess.run(command, capture_output=True, check=True)
            manifest = root / "camera.csv"
            original = manifest.read_text()
            rows = list(csv.DictReader(io.StringIO(original)))
            self.assertEqual(len(rows), 11)
            self.assertEqual(len({row["burst"] for row in rows}), 11)
            self.assertEqual({row["camera"] for row in rows}, {"camera-a"})
            self.assertEqual(sum(row["tag"] == "blank" for row in rows), 2)
            self.assertTrue(all((root / row["path"]).is_file() for row in rows))

            with ZipFile(smoke) as archive:
                self.assertIsNone(archive.testzip())
                smoke_rows = list(csv.DictReader(io.StringIO(archive.read("camera.csv").decode())))
                self.assertEqual(len(smoke_rows), 13)
                self.assertEqual(sum(not row["recorded"] for row in smoke_rows), 2)
                self.assertEqual(archive.read(smoke_rows[0]["path"]), archive.read(smoke_rows[-2]["path"]))
                with self.assertRaises(UnidentifiedImageError):
                    Image.open(io.BytesIO(archive.read(smoke_rows[-1]["path"])))

            source.rename(temporary / "offline")
            subprocess.run(command, capture_output=True, check=True)
            self.assertEqual(manifest.read_text(), original)
