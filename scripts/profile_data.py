"""Profile a local CSV, Excel, or JSON dataset and write a JSON summary."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from dashboard_core import load_dataset  # noqa: E402


def _json_value(value: Any) -> Any:
    if value is None or value is pd.NA:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if pd.isna(value):
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value if isinstance(value, (str, int, float, bool)) else str(value)


def profile_frame(frame: pd.DataFrame, source: str, sample_rows: int = 5) -> dict[str, Any]:
    columns: list[dict[str, Any]] = []
    for column in frame.columns:
        series = frame[column]
        sample_values = [_json_value(value) for value in series.dropna().head(5).tolist()]
        columns.append({
            "name": str(column),
            "dtype": str(series.dtype),
            "missing_count": int(series.isna().sum()),
            "missing_percent": round(float(series.isna().mean() * 100), 2),
            "unique_count": int(series.nunique(dropna=True)),
            "sample_values": sample_values,
        })

    numeric_summary: dict[str, Any] = {}
    numeric = frame.select_dtypes(include=["number"])
    if not numeric.empty:
        describe = numeric.describe().transpose()
        for column, row in describe.iterrows():
            numeric_summary[str(column)] = {
                str(stat): _json_value(value) for stat, value in row.items()
            }

    date_candidates: list[dict[str, Any]] = []
    for column in frame.columns:
        name_hint = any(token in str(column).lower() for token in ("date", "time", "timestamp"))
        if not name_hint:
            if frame[column].dtype != "object":
                continue
            sample_text = frame[column].dropna().astype(str).head(50)
            if sample_text.empty:
                continue
            date_pattern = r"(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})"
            if sample_text.str.contains(date_pattern, regex=True).mean() < 0.6:
                continue
        parsed = pd.to_datetime(frame[column], errors="coerce")
        valid_ratio = float(parsed.notna().mean()) if len(parsed) else 0.0
        if valid_ratio >= 0.8 and parsed.notna().any():
            date_candidates.append({
                "column": str(column),
                "valid_parse_percent": round(valid_ratio * 100, 2),
                "min": _json_value(parsed.min()),
                "max": _json_value(parsed.max()),
            })

    sample = [
        {str(key): _json_value(value) for key, value in row.items()}
        for row in frame.head(max(0, sample_rows)).to_dict(orient="records")
    ]
    return {
        "source_file": str(source),
        "row_count": int(frame.shape[0]),
        "column_count": int(frame.shape[1]),
        "memory_usage_bytes": int(frame.memory_usage(index=True, deep=True).sum()),
        "columns": columns,
        "numeric_summary": numeric_summary,
        "date_candidates": date_candidates,
        "sample_rows": sample,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Profile a CSV, Excel, or JSON dataset.")
    parser.add_argument("--data", required=True, help="Path to the source dataset")
    parser.add_argument("--output", help="Optional path for the JSON profile")
    parser.add_argument("--sample-rows", type=int, default=5, help="Number of sample rows (default: 5)")
    args = parser.parse_args()

    try:
        frame = load_dataset(args.data)
        profile = profile_frame(frame, args.data, args.sample_rows)
        rendered = json.dumps(profile, indent=2, ensure_ascii=False, default=str)
        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(rendered + "\n", encoding="utf-8")
            print(f"Profile saved to: {output_path}")
        print(rendered)
        return 0
    except Exception as exc:
        print(f"Data profiling failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
