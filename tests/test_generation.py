"""Integration checks for dashboard generation and source-file integrity."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class GenerationTests(unittest.TestCase):
    def test_generator_copies_dataset_without_modifying_source(self):
        source = ROOT / "datasets" / "iris.csv"
        config = ROOT / "examples" / "iris_dashboard.json"
        before = sha256(source)
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "iris_app"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "generate_app.py"),
                    "--data", str(source),
                    "--config", str(config),
                    "--output-dir", str(output),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
            manifest = json.loads((output / "generation_manifest.json").read_text(encoding="utf-8"))
            self.assertFalse(manifest["source_file_modified"])
            self.assertEqual(manifest["source_sha256"], manifest["copy_sha256"])
            self.assertEqual(sha256(source), before)
            self.assertEqual(sha256(output / "data" / "iris.csv"), before)

    def test_generator_rejects_missing_chart_column(self):
        source = ROOT / "datasets" / "iris.csv"
        with tempfile.TemporaryDirectory() as temporary:
            temp = Path(temporary)
            config = json.loads((ROOT / "examples" / "iris_dashboard.json").read_text(encoding="utf-8"))
            config["charts"][0]["x"] = "column_that_does_not_exist"
            config_path = temp / "invalid_config.json"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            output = temp / "invalid_app"
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "generate_app.py"),
                    "--data", str(source),
                    "--config", str(config_path),
                    "--output-dir", str(output),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("does not exist", result.stderr)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
