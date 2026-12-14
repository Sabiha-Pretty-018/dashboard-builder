"""Core data and chart helpers shared by generated dashboard applications."""
from __future__ import annotations

from pathlib import Path
from typing import Any
import csv
import io

import pandas as pd
import plotly.express as px

SUPPORTED_CHARTS = {"line", "bar", "scatter", "histogram", "box", "pie"}
SUPPORTED_AGGREGATIONS = {"sum", "mean", "median", "count", "nunique", "min", "max"}
SUPPORTED_FORMATS = {".csv", ".xlsx", ".xlsm", ".json"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def read_uploaded_csv(file_name: str, content: bytes, max_bytes: int = MAX_UPLOAD_BYTES) -> pd.DataFrame:
    """Safely parse an in-memory CSV upload without writing it to disk."""
    if Path(file_name).suffix.lower() != ".csv":
        raise ValueError("Please upload a file with the .csv extension.")
    if not content:
        raise ValueError("The uploaded file is empty.")
    if len(content) > max_bytes:
        raise ValueError(f"The file exceeds the {max_bytes // (1024 * 1024)} MB upload limit.")
    decoded = None
    encoding_used = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            decoded = content.decode(encoding)
            encoding_used = encoding
            break
        except UnicodeDecodeError:
            continue
    if decoded is None:
        raise ValueError("Could not decode this CSV. Save it as UTF-8 and upload it again.")
    if "\x00" in decoded:
        raise ValueError("The file contains binary or invalid text data, not a readable CSV.")
    try:
        header = next(csv.reader(io.StringIO(decoded), strict=True), None)
    except csv.Error as exc:
        raise ValueError(f"Malformed CSV header: {exc}") from exc
    if not header or all(not str(item).strip() for item in header):
        raise ValueError("The CSV is missing a header row.")
    cleaned = [str(item).strip() for item in header]
    if any(not name for name in cleaned):
        raise ValueError("Every column must have a non-empty header.")
    duplicates = sorted({name for name in cleaned if cleaned.count(name) > 1})
    if duplicates:
        raise ValueError("Duplicate column names are not supported: " + ", ".join(duplicates))
    try:
        frame = pd.read_csv(io.StringIO(decoded), encoding=encoding_used, on_bad_lines="error")
    except (pd.errors.ParserError, UnicodeError, csv.Error, ValueError) as exc:
        raise ValueError(f"Could not parse this CSV: {exc}") from exc
    if frame.empty:
        raise ValueError("The CSV has headers but no data rows.")
    if frame.shape[1] == 0:
        raise ValueError("The CSV has no columns.")
    frame.columns = cleaned
    return frame.copy()


def profile_frame(frame: pd.DataFrame, source: str = "uploaded CSV") -> dict[str, Any]:
    """Return a JSON-friendly profile for display, without modifying frame."""
    dates, numeric, categorical = [], [], []
    columns = []
    for column in frame.columns:
        series = frame[column]
        name_hint = any(token in str(column).lower() for token in ("date", "time", "timestamp"))
        date_shaped = (not pd.api.types.is_numeric_dtype(series) and
                       series.dropna().astype(str).head(30).str.contains(
                           r"(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})",
                           regex=True).mean() >= 0.6)
        parsed = pd.to_datetime(series, errors="coerce") if name_hint or date_shaped else None
        is_date = parsed is not None and len(series) > 0 and parsed.notna().mean() >= 0.8
        if is_date:
            dates.append(column)
        elif pd.api.types.is_numeric_dtype(series):
            numeric.append(column)
        else:
            categorical.append(column)
        columns.append({"name": str(column), "dtype": str(series.dtype),
                        "missing": int(series.isna().sum()), "unique": int(series.nunique(dropna=True)),
                        "kind": "date" if is_date else "numeric" if column in numeric else "categorical"})
    return {"source": source, "rows": int(len(frame)), "columns_count": int(len(frame.columns)),
            "duplicate_rows": int(frame.duplicated().sum()), "numeric": numeric,
            "categorical": categorical, "dates": dates, "columns": columns,
            "summary": frame[numeric].describe().round(3).to_dict() if numeric else {}}


def generate_dashboard_spec(frame: pd.DataFrame, prompt: str, title: str | None = None) -> dict[str, Any]:
    """Generate a useful rule-based dashboard specification; no model call is made."""
    profile = profile_frame(frame)
    numeric, categories, dates = profile["numeric"], profile["categorical"], profile["dates"]
    if not (numeric or categories):
        raise ValueError("This dataset has no usable numeric or categorical columns for charts.")
    prompt_lower = prompt.lower()
    metric = next((c for token in ("sales", "revenue", "amount", "price", "value", "quantity")
                   for c in numeric if token in str(c).lower()), numeric[0] if numeric else None)
    top_match = __import__("re").search(r"top\s+(\d+)", prompt_lower)
    top_category = next((c for c in categories if str(c).lower().rstrip("s") in prompt_lower), None) if top_match else None
    mentioned_categories = [c for c in categories if str(c).lower() in prompt_lower]
    category = top_category or (mentioned_categories[0] if mentioned_categories else None) or next(
        (c for token in ("region", "product", "category", "species", "type")
         for c in categories if token in str(c).lower()), categories[0] if categories else None
    )
    day = dates[0] if dates else None
    charts: list[dict[str, Any]] = []
    if day and metric:
        charts.append({"type": "line", "title": f"{metric} over time", "x": day, "y": metric,
                       "aggregation": "sum", "group_by": "month", "x_label": day, "y_label": metric})
    if category and metric:
        item_limit = min(50, max(1, int(top_match.group(1)))) if top_match else 15
        charts.append({"type": "bar", "title": f"{metric} by {category}", "x": category, "y": metric,
                       "aggregation": "sum", "sort_desc": True, "limit": item_limit,
                       "x_label": category, "y_label": metric})
    elif category:
        charts.append({"type": "bar", "title": f"Records by {category}", "x": category, "aggregation": "count"})
    if metric and category:
        charts.append({"type": "box", "title": f"{metric} distribution by {category}", "x": category,
                       "y": metric, "x_label": category, "y_label": metric})
    elif metric:
        charts.append({"type": "histogram", "title": f"{metric} distribution", "x": metric, "x_label": metric})
    if len(charts) < 3 and len(numeric) >= 2:
        charts.append({"type": "scatter", "title": f"{numeric[0]} vs {numeric[1]}", "x": numeric[0],
                       "y": numeric[1], "color": category, "x_label": numeric[0], "y_label": numeric[1]})
    if len(charts) < 3 and category:
        charts.append({"type": "pie", "title": f"Share by {category}", "x": category, "aggregation": "count"})
    if len(charts) < 3 and numeric:
        charts.append({"type": "histogram", "title": f"{numeric[0]} distribution", "x": numeric[0]})
    if not charts and categories:
        charts.append({"type": "bar", "title": f"Records by {categories[0]}", "x": categories[0], "aggregation": "count"})
    kpis = [{"label": "Records", "column": "__rows__", "aggregation": "count"}]
    if metric:
        kpis.extend([{"label": f"Total {metric}", "column": metric, "aggregation": "sum", "decimals": 2},
                     {"label": f"Average {metric}", "column": metric, "aggregation": "mean", "decimals": 2}])
    if category:
        kpis.append({"label": f"Unique {category}", "column": category, "aggregation": "nunique"})
    if "scatter" in prompt_lower and len(numeric) >= 2:
        charts[-1] = {"type": "scatter", "title": f"{numeric[0]} vs {numeric[1]}", "x": numeric[0],
                      "y": numeric[1], "color": category, "x_label": numeric[0], "y_label": numeric[1]}
    elif "histogram" in prompt_lower and metric:
        charts[-1] = {"type": "histogram", "title": f"{metric} distribution", "x": metric, "x_label": metric}
    elif "pie" in prompt_lower and category:
        charts[-1] = {"type": "pie", "title": f"Share by {category}", "x": category, "aggregation": "count"}
    filter_columns = list(dict.fromkeys(categories[:3] + ([day] if day else [])))
    filters = [{"column": c, "label": str(c), "type": "auto"} for c in filter_columns]
    return {"title": title or "Data Explorer", "subtitle": "Generated from your uploaded dataset and dashboard request.",
            "filters": filters, "kpis": kpis[:4], "charts": charts[:4], "generation_mode": "rule-based"}


def load_dataset(path: str | Path) -> pd.DataFrame:
    """Read a supported local dataset without changing the source file."""
    file_path = Path(path)
    suffix = file_path.suffix.lower()
    if suffix not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported file type '{suffix}'. Supported formats: CSV, XLSX, XLSM, JSON."
        )
    if not file_path.is_file():
        raise FileNotFoundError(f"Dataset not found: {file_path}")

    if suffix == ".csv":
        frame = pd.read_csv(
            file_path,
            sep=None,
            engine="python",
            encoding="utf-8-sig",
            encoding_errors="replace",
        )
    elif suffix in {".xlsx", ".xlsm"}:
        frame = pd.read_excel(file_path)
    else:
        frame = pd.read_json(file_path)

    if frame.empty:
        raise ValueError("The dataset has no rows.")
    if len(frame.columns) == 0:
        raise ValueError("The dataset has no columns.")
    return frame.copy()


def apply_filters(data: pd.DataFrame, filter_values: dict[str, Any] | None) -> pd.DataFrame:
    """Apply simple UI filter values to a copy of the input frame."""
    filtered = data.copy()
    for column, selection in (filter_values or {}).items():
        if column not in filtered.columns or selection is None:
            continue
        if isinstance(selection, dict) and {"min", "max"}.issubset(selection):
            numeric = pd.to_numeric(filtered[column], errors="coerce")
            filtered = filtered.loc[numeric.between(selection["min"], selection["max"], inclusive="both")]
        elif isinstance(selection, dict) and ("start" in selection or "end" in selection):
            dates = pd.to_datetime(filtered[column], errors="coerce")
            mask = dates.notna()
            if selection.get("start") is not None:
                mask &= dates.dt.date >= selection["start"]
            if selection.get("end") is not None:
                mask &= dates.dt.date <= selection["end"]
            filtered = filtered.loc[mask]
        elif isinstance(selection, (list, tuple, set)):
            values = list(selection)
            if values:
                filtered = filtered.loc[filtered[column].isin(values)]
        else:
            filtered = filtered.loc[filtered[column] == selection]
    return filtered.copy()


def calculate_metric(data: pd.DataFrame, spec: dict[str, Any]) -> str:
    """Calculate and format a KPI value from the currently filtered data."""
    column = spec.get("column", "__rows__")
    aggregation = str(spec.get("aggregation", "count")).lower()
    decimals = int(spec.get("decimals", 0))
    prefix = str(spec.get("prefix", ""))
    suffix = str(spec.get("suffix", ""))

    if aggregation not in SUPPORTED_AGGREGATIONS:
        return "N/A"
    if column == "__rows__":
        value: Any = len(data)
    elif column not in data.columns:
        return "N/A"
    else:
        series = data[column]
        if aggregation == "count":
            value = int(series.count())
        elif aggregation == "nunique":
            value = int(series.nunique(dropna=True))
        else:
            numeric = pd.to_numeric(series, errors="coerce")
            if aggregation == "sum":
                value = numeric.sum(min_count=1)
            elif aggregation == "mean":
                value = numeric.mean()
            elif aggregation == "median":
                value = numeric.median()
            elif aggregation == "min":
                value = numeric.min()
            elif aggregation == "max":
                value = numeric.max()
            else:
                value = None

    if value is None or pd.isna(value):
        return "—"
    if isinstance(value, (int,)) or (hasattr(value, "is_integer") and value.is_integer()):
        rendered = f"{int(value):,}"
    elif isinstance(value, (float,)) or hasattr(value, "__float__"):
        rendered = f"{float(value):,.{max(0, min(decimals, 6))}f}"
    else:
        rendered = str(value)
    return f"{prefix}{rendered}{suffix}"


def _validate_column(data: pd.DataFrame, column: str | None, role: str) -> None:
    if column and column not in data.columns:
        raise ValueError(f"Column '{column}' configured for {role} does not exist in the dataset.")


def _prepare_grouped_data(data: pd.DataFrame, spec: dict[str, Any], chart_type: str) -> tuple[pd.DataFrame, str, str | None]:
    x = spec.get("x")
    y = spec.get("y")
    color = spec.get("color")
    _validate_column(data, x, "x-axis")
    _validate_column(data, y, "y-axis")
    _validate_column(data, color, "color")
    if not x:
        raise ValueError(f"A '{chart_type}' chart requires an x column.")

    frame = data.copy()
    x_work = x
    group_by = str(spec.get("group_by", "")).lower()
    if group_by:
        if group_by not in {"month", "quarter", "year", "week"}:
            raise ValueError("group_by must be one of: month, quarter, year, week.")
        parsed = pd.to_datetime(frame[x], errors="coerce")
        if group_by == "month":
            frame["__chart_period__"] = parsed.dt.to_period("M").dt.to_timestamp()
        elif group_by == "quarter":
            frame["__chart_period__"] = parsed.dt.to_period("Q").dt.to_timestamp()
        elif group_by == "year":
            frame["__chart_period__"] = parsed.dt.to_period("Y").dt.to_timestamp()
        else:
            frame["__chart_period__"] = parsed.dt.to_period("W").dt.start_time
        x_work = "__chart_period__"

    required = [x_work]
    if y:
        required.append(y)
    if color and color not in required:
        required.append(color)
    frame = frame.dropna(subset=required)
    if frame.empty:
        raise ValueError("No complete rows remain for this chart after excluding missing values.")

    aggregation = str(spec.get("aggregation", "sum" if y else "count")).lower()
    if aggregation not in SUPPORTED_AGGREGATIONS:
        raise ValueError(f"Unsupported aggregation '{aggregation}'.")

    group_columns = [x_work]
    if color and color != x and color != x_work:
        group_columns.append(color)

    if y:
        numeric = pd.to_numeric(frame[y], errors="coerce")
        frame = frame.assign(__chart_value__=numeric).dropna(subset=["__chart_value__"])
        if frame.empty:
            raise ValueError(f"Column '{y}' has no usable numeric values for this chart.")
        if aggregation == "count":
            grouped = frame.groupby(group_columns, dropna=False)["__chart_value__"].count().reset_index(name="__value__")
        elif aggregation == "nunique":
            grouped = frame.groupby(group_columns, dropna=False)["__chart_value__"].nunique().reset_index(name="__value__")
        else:
            grouped = frame.groupby(group_columns, dropna=False)["__chart_value__"].agg(aggregation).reset_index(name="__value__")
    else:
        grouped = frame.groupby(group_columns, dropna=False).size().reset_index(name="__value__")

    grouped = grouped.rename(columns={x_work: x})
    multiplier = spec.get("value_multiplier", 1)
    if isinstance(multiplier, (int, float)) and multiplier != 1:
        grouped["__value__"] = grouped["__value__"] * multiplier
    if spec.get("sort_desc"):
        grouped = grouped.sort_values("__value__", ascending=False)
    elif chart_type == "line":
        grouped = grouped.sort_values(x)

    limit = spec.get("limit")
    if isinstance(limit, int) and limit > 0 and chart_type in {"bar", "pie"}:
        grouped = grouped.nlargest(limit, "__value__")

    return grouped, x, color if color and color in grouped.columns else None


def build_figure(data: pd.DataFrame, spec: dict[str, Any]):
    """Build a Plotly figure from a validated chart specification."""
    chart_type = str(spec.get("type", "")).lower()
    if chart_type not in SUPPORTED_CHARTS:
        raise ValueError(f"Unsupported chart type '{chart_type}'.")

    x = spec.get("x")
    y = spec.get("y")
    color = spec.get("color")
    _validate_column(data, x, "x-axis")
    _validate_column(data, y, "y-axis")
    _validate_column(data, color, "color")

    labels = dict(spec.get("labels", {}))
    if x and spec.get("x_label"):
        labels[x] = spec["x_label"]
    if y and spec.get("y_label"):
        labels[y] = spec["y_label"]
    if "__value__" in labels:
        labels["__value__"] = labels["__value__"]

    if chart_type in {"bar", "line", "pie"}:
        grouped, x_column, color_column = _prepare_grouped_data(data, spec, chart_type)
        value_label = spec.get("y_label") or spec.get("value_label") or y or "Records"
        labels["__value__"] = value_label
        if chart_type == "bar":
            orientation = str(spec.get("orientation", "v")).lower()
            if orientation in {"h", "horizontal"}:
                fig = px.bar(
                    grouped, x="__value__", y=x_column, color=color_column,
                    orientation="h", title=spec.get("title"), labels=labels,
                )
            else:
                fig = px.bar(
                    grouped, x=x_column, y="__value__", color=color_column,
                    title=spec.get("title"), labels=labels,
                )
        elif chart_type == "line":
            fig = px.line(
                grouped, x=x_column, y="__value__", color=color_column,
                markers=True, title=spec.get("title"), labels=labels,
            )
        else:
            names = color_column or x_column
            if color_column and color_column != x_column:
                pie_data = grouped.groupby(color_column, dropna=False)["__value__"].sum().reset_index()
                names = color_column
            else:
                pie_data = grouped
            fig = px.pie(
                pie_data, names=names, values="__value__", title=spec.get("title"),
                hole=float(spec.get("hole", 0.35)),
            )
    else:
        if not x:
            raise ValueError(f"A '{chart_type}' chart requires an x column.")
        required = [x]
        if chart_type in {"scatter", "box"} and y:
            required.append(y)
        if chart_type == "scatter" and not y:
            raise ValueError("A scatter chart requires both x and y columns.")
        if chart_type == "box" and not y:
            raise ValueError("A box chart requires a numeric y column.")
        if color:
            required.append(color)
        frame = data.dropna(subset=list(dict.fromkeys(required))).copy()
        if frame.empty:
            raise ValueError("No complete rows remain for this chart after excluding missing values.")
        if chart_type in {"scatter", "box"} and y:
            frame[y] = pd.to_numeric(frame[y], errors="coerce")
            frame = frame.dropna(subset=[y])
        if chart_type == "scatter":
            fig = px.scatter(frame, x=x, y=y, color=color, title=spec.get("title"), labels=labels,
                             hover_data=spec.get("hover_data"))
        elif chart_type == "histogram":
            fig = px.histogram(frame, x=x, color=color, nbins=spec.get("nbins"),
                               title=spec.get("title"), labels=labels)
        else:
            fig = px.box(frame, x=x, y=y, color=color, points="outliers",
                         title=spec.get("title"), labels=labels)

    fig.update_layout(
        template="plotly_dark",
        height=int(spec.get("height", 360)),
        margin={"l": 18, "r": 18, "t": 58, "b": 24},
        legend_title_text=spec.get("legend_title", ""),
        font={"family": "Arial, sans-serif", "size": 12},
    )
    fig.update_xaxes(showgrid=False, automargin=True)
    fig.update_yaxes(gridcolor="rgba(148, 163, 184, 0.18)", automargin=True)
    return fig
