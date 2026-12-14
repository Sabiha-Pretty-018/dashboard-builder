"""Generate a self-contained Streamlit dashboard from a dataset and JSON config."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from dashboard_core import SUPPORTED_AGGREGATIONS, SUPPORTED_CHARTS, load_dataset  # noqa: E402


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_config(config: dict[str, Any], columns: set[str]) -> None:
    if not isinstance(config.get("title"), str) or not config["title"].strip():
        raise ValueError("The configuration must include a non-empty 'title'.")
    charts = config.get("charts")
    if not isinstance(charts, list) or len(charts) < 3:
        raise ValueError("The configuration must include at least three charts.")

    for index, chart in enumerate(charts, start=1):
        if not isinstance(chart, dict):
            raise ValueError(f"Chart {index} must be a JSON object.")
        chart_type = str(chart.get("type", "")).lower()
        if chart_type not in SUPPORTED_CHARTS:
            raise ValueError(f"Chart {index} has unsupported type '{chart_type}'.")
        if not chart.get("x"):
            raise ValueError(f"Chart {index} ({chart_type}) must define an x column.")
        if chart_type in {"scatter", "box"} and not chart.get("y"):
            raise ValueError(f"Chart {index} ({chart_type}) must define a y column.")
        for key in ("x", "y", "color"):
            column = chart.get(key)
            if column and column not in columns:
                raise ValueError(f"Chart {index}: column '{column}' in '{key}' does not exist.")
        aggregation = chart.get("aggregation")
        if aggregation and str(aggregation).lower() not in SUPPORTED_AGGREGATIONS:
            raise ValueError(f"Chart {index}: unsupported aggregation '{aggregation}'.")

    for index, item in enumerate(config.get("filters", []), start=1):
        column = item.get("column")
        if column not in columns:
            raise ValueError(f"Filter {index}: column '{column}' does not exist.")
        if item.get("type", "auto") not in {"auto", "categorical", "numeric", "date"}:
            raise ValueError(f"Filter {index}: unsupported filter type '{item.get('type')}'.")

    for index, item in enumerate(config.get("kpis", []), start=1):
        column = item.get("column", "__rows__")
        if column != "__rows__" and column not in columns:
            raise ValueError(f"KPI {index}: column '{column}' does not exist.")
        aggregation = str(item.get("aggregation", "count")).lower()
        if aggregation not in SUPPORTED_AGGREGATIONS:
            raise ValueError(f"KPI {index}: unsupported aggregation '{aggregation}'.")


def write_generated_readme(app_dir: Path, title: str) -> None:
    text = f"""# {title}\n\nThis dashboard was generated from a local dataset and a JSON dashboard specification.\n\n## Run locally\n\nFrom this folder, activate the project environment and run:\n\n```bash\npython -m streamlit run dashboard_app.py\n```\n\nThe application reads the dataset in `data/` and the configuration in `dashboard_config.json`.\n"""
    (app_dir / "README.md").write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a Streamlit dashboard application.")
    parser.add_argument("--data", required=True, help="Path to a CSV, Excel, or JSON dataset")
    parser.add_argument("--config", required=True, help="Path to the dashboard JSON configuration")
    parser.add_argument("--output-dir", default="generated_dashboard", help="Generated app folder")
    parser.add_argument("--overwrite", action="store_true", help="Replace the output folder if it already exists")
    args = parser.parse_args()

    try:
        data_path = Path(args.data).expanduser().resolve()
        config_path = Path(args.config).expanduser().resolve()
        template_path = PROJECT_ROOT / "templates" / "streamlit_app_template.py"
        core_path = SCRIPT_DIR / "dashboard_core.py"
        if not template_path.is_file() or not core_path.is_file():
            raise FileNotFoundError("The dashboard template or core helper file is missing from the skill package.")
        if not config_path.is_file():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")

        frame = load_dataset(data_path)
        config = json.loads(config_path.read_text(encoding="utf-8"))
        validate_config(config, set(map(str, frame.columns)))
        source_hash_before = sha256_file(data_path)

        output_dir = Path(args.output_dir).expanduser().resolve()
        if output_dir == data_path or output_dir in data_path.parents:
            raise ValueError("The output folder cannot be the dataset file or one of its parent folders.")
        if output_dir.exists():
            if not args.overwrite:
                raise FileExistsError(f"Output folder already exists: {output_dir}. Use --overwrite to replace it.")
            shutil.rmtree(output_dir)

        (output_dir / "data").mkdir(parents=True, exist_ok=True)
        shutil.copy2(template_path, output_dir / "dashboard_app.py")
        shutil.copy2(core_path, output_dir / "dashboard_core.py")
        copied_data = output_dir / "data" / data_path.name
        shutil.copy2(data_path, copied_data)

        generated_config = dict(config)
        generated_config["data_file"] = f"data/{data_path.name}"
        generated_config["source_file_name"] = data_path.name
        (output_dir / "dashboard_config.json").write_text(
            json.dumps(generated_config, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (output_dir / ".streamlit").mkdir(exist_ok=True)
        (output_dir / ".streamlit" / "config.toml").write_text(
            "[browser]\ngatherUsageStats = false\n\n[server]\nheadless = true\nmaxUploadSize = 20\n\n[theme]\nbase = \"dark\"\nprimaryColor = \"#7c9cff\"\nbackgroundColor = \"#0b1020\"\nsecondaryBackgroundColor = \"#151d31\"\ntextColor = \"#e5e7eb\"\n\n",
            encoding="utf-8",
        )
        write_generated_readme(output_dir, str(config["title"]))

        source_hash_after = sha256_file(data_path)
        copied_hash = sha256_file(copied_data)
        if source_hash_before != source_hash_after or source_hash_before != copied_hash:
            shutil.rmtree(output_dir, ignore_errors=True)
            raise RuntimeError("Dataset integrity check failed. The generated output was removed.")

        manifest = {
            "dashboard_title": config["title"],
            "source_file": data_path.name,
            "copied_file": f"data/{data_path.name}",
            "source_sha256": source_hash_before,
            "copy_sha256": copied_hash,
            "row_count": int(frame.shape[0]),
            "column_count": int(frame.shape[1]),
            "chart_count": len(config["charts"]),
            "source_file_modified": False,
        }
        (output_dir / "generation_manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Dashboard generated: {output_dir}")
        print(f"Dataset integrity verified (SHA-256): {source_hash_before}")
        print("Next: python scripts/verify_app.py --app-dir " + str(output_dir))
        return 0
    except Exception as exc:
        print(f"Dashboard generation failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
