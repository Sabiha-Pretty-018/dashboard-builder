"""Reusable Streamlit dashboard template. Configuration and data are local files."""
from __future__ import annotations

import html
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "dashboard_config.json"

# Load the core beside this generated app explicitly. This avoids a different
# dashboard_core.py elsewhere on sys.path (or cached by Streamlit) being used.
CORE_PATH = APP_DIR / "dashboard_core.py"
CORE_MODULE_NAME = "_dashboard_builder_generated_core"
core_spec = importlib.util.spec_from_file_location(CORE_MODULE_NAME, CORE_PATH)
if core_spec is None or core_spec.loader is None:
    raise ImportError(f"Could not load dashboard core from {CORE_PATH}")
dashboard_core = importlib.util.module_from_spec(core_spec)
sys.modules[CORE_MODULE_NAME] = dashboard_core
core_spec.loader.exec_module(dashboard_core)

MAX_UPLOAD_BYTES = dashboard_core.MAX_UPLOAD_BYTES
apply_filters = dashboard_core.apply_filters
build_figure = dashboard_core.build_figure
calculate_metric = dashboard_core.calculate_metric
generate_dashboard_spec = dashboard_core.generate_dashboard_spec
load_dataset = dashboard_core.load_dataset
profile_frame = dashboard_core.profile_frame
read_uploaded_csv = dashboard_core.read_uploaded_csv


def _format_file_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"

st.set_page_config(
    page_title="Dashboard Builder",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .stApp { background: #0b1020; color: #e5e7eb; }
      .main .block-container { padding-top: 1.5rem; padding-bottom: 2.5rem; max-width: 1440px; }
      .main [data-testid="stMarkdownContainer"] p, .main label { color: #d1d5db; }
      .dashboard-eyebrow { color: #64748b; font-size: 0.78rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
      .dashboard-title { color: #f8fafc; font-size: clamp(1.8rem, 3vw, 2.55rem); font-weight: 750; letter-spacing: -.04em; margin: .2rem 0 .35rem 0; }
      .dashboard-subtitle { color: #aab6ca; font-size: 1rem; margin-bottom: 1.1rem; }
      div[data-testid="stMetric"] { background: #151d31; border: 1px solid #28344d; padding: 1rem 1.1rem; border-radius: 14px; }
      div[data-testid="stMetricLabel"] { color: #aab6ca; font-weight: 600; white-space: normal; line-height: 1.3; min-height: 2.3rem; }
      div[data-testid="stMetricValue"] { color: #f8fafc; font-weight: 750; white-space: normal; overflow-wrap: anywhere; font-size: clamp(1.45rem, 2vw, 2rem); }
      .section-heading { color: #f8fafc; font-size: 1.05rem; font-weight: 700; margin: 1.1rem 0 .5rem 0; }
      .chart-heading { color: #f8fafc; font-size: .98rem; font-weight: 650; margin: .35rem 0 .45rem 0; }
      [data-testid="stSidebar"] { border-right: 1px solid #28344d; }
      @media (max-width: 1200px) {
        .st-key-kpi-grid [data-testid="stHorizontalBlock"] {
          display: grid !important;
          grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
          gap: .85rem !important;
        }
        .st-key-kpi-grid [data-testid="column"] {
          width: auto !important;
          min-width: 0 !important;
          flex: initial !important;
        }
      }
      @media (max-width: 1000px) {
        [class*="st-key-chart-row-"] [data-testid="stHorizontalBlock"] {
          display: grid !important;
          grid-template-columns: minmax(0, 1fr) !important;
          gap: 1.1rem !important;
        }
        [class*="st-key-chart-row-"] [data-testid="column"] {
          width: auto !important;
          min-width: 0 !important;
          flex: initial !important;
        }
      }
    </style>
    """,
    unsafe_allow_html=True,
)


def _load_config() -> dict:
    if not CONFIG_PATH.is_file():
        st.error("Dashboard configuration file is missing.")
        st.stop()
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"Could not read dashboard configuration: {exc}")
        st.stop()


def _safe_dataset_path(relative_path: str) -> Path:
    candidate = Path(relative_path)
    if candidate.is_absolute():
        raise ValueError("The dashboard dataset path must be relative.")
    resolved = (APP_DIR / candidate).resolve()
    if APP_DIR not in resolved.parents or not resolved.is_file():
        raise FileNotFoundError("The configured dataset is missing or outside the dashboard folder.")
    return resolved


def _filter_sidebar(data: pd.DataFrame, filter_specs: list[dict]) -> dict:
    selections: dict = {}
    date_columns = set(profile_frame(data).get("dates", []))
    st.sidebar.markdown("## Filters")
    st.sidebar.caption("Selections update all KPI cards and charts.")

    for spec in filter_specs:
        column = spec.get("column")
        if column not in data.columns:
            st.sidebar.warning(f"Filter skipped: '{column}' is not in the dataset.")
            continue
        label = spec.get("label", column)
        filter_type = str(spec.get("type", "auto")).lower()
        series = data[column]

        if filter_type == "auto":
            if pd.api.types.is_numeric_dtype(series):
                filter_type = "numeric"
            elif column in date_columns:
                filter_type = "date"
            else:
                filter_type = "categorical"

        if filter_type == "categorical":
            values = sorted(series.dropna().unique().tolist(), key=lambda value: str(value).casefold())
            if not values:
                st.sidebar.caption(f"No values available for {label}.")
                continue
            if len(values) <= 40:
                chosen = st.sidebar.multiselect(label, values, default=values, key=f"filter_{column}")
                if len(chosen) < len(values):
                    selections[column] = chosen
            else:
                chosen = st.sidebar.selectbox(label, ["All"] + values, key=f"filter_{column}")
                if chosen != "All":
                    selections[column] = chosen

        elif filter_type == "numeric":
            numeric = pd.to_numeric(series, errors="coerce").dropna()
            if numeric.empty:
                st.sidebar.caption(f"No numeric values available for {label}.")
                continue
            minimum, maximum = float(numeric.min()), float(numeric.max())
            if minimum == maximum:
                st.sidebar.caption(f"{label}: all records have the same value ({minimum:g}).")
                continue
            if pd.api.types.is_integer_dtype(series):
                low, high = st.sidebar.slider(
                    label, min_value=int(minimum), max_value=int(maximum),
                    value=(int(minimum), int(maximum)), key=f"filter_{column}",
                )
            else:
                step = max((maximum - minimum) / 100, 0.01)
                low, high = st.sidebar.slider(
                    label, min_value=minimum, max_value=maximum,
                    value=(minimum, maximum), step=step, key=f"filter_{column}",
                )
            if low != minimum or high != maximum:
                selections[column] = {"min": low, "max": high}

        elif filter_type == "date":
            dates = pd.to_datetime(series, errors="coerce").dropna()
            if dates.empty:
                st.sidebar.caption(f"No valid dates available for {label}.")
                continue
            start_date, end_date = dates.min().date(), dates.max().date()
            if start_date == end_date:
                st.sidebar.caption(f"{label}: {start_date.isoformat()}")
                continue
            selected = st.sidebar.date_input(
                label, value=(start_date, end_date), min_value=start_date,
                max_value=end_date, key=f"filter_{column}",
            )
            if isinstance(selected, (tuple, list)) and len(selected) == 2:
                if selected[0] != start_date or selected[1] != end_date:
                    selections[column] = {"start": selected[0], "end": selected[1]}
        else:
            st.sidebar.warning(f"Unknown filter type '{filter_type}' for {label}.")

    if not filter_specs:
        st.sidebar.info("No filters were configured for this dashboard.")
    return selections


def main() -> None:
    st.markdown('<div class="dashboard-eyebrow">DASHBOARD BUILDER</div>', unsafe_allow_html=True)
    st.markdown('<div class="dashboard-title">Build a dashboard from your CSV</div>', unsafe_allow_html=True)
    st.markdown('<div class="dashboard-subtitle">Upload a dataset, review its profile, then describe the view you want.</div>', unsafe_allow_html=True)
    upload = st.file_uploader("Upload a CSV file", type=["csv"], help=f"Maximum file size: {MAX_UPLOAD_BYTES // (1024 * 1024)} MB. Files stay in memory for this session.")
    uploaded_frame = st.session_state.get("uploaded_frame")
    if upload is not None:
        content = upload.getvalue()
        fingerprint = hashlib.sha256(content).hexdigest()
        if st.session_state.get("uploaded_fingerprint") != fingerprint:
            try:
                uploaded_frame = read_uploaded_csv(upload.name, content)
                st.session_state["uploaded_frame"] = uploaded_frame
                st.session_state["uploaded_fingerprint"] = fingerprint
                st.session_state["uploaded_name"] = upload.name
                st.session_state["uploaded_size"] = len(content)
                st.session_state.pop("generated_spec", None)
            except ValueError as exc:
                st.error(str(exc))
                st.session_state.pop("uploaded_frame", None)
                uploaded_frame = None
        else:
            uploaded_frame = st.session_state.get("uploaded_frame")
    if uploaded_frame is not None:
        safe_name = html.escape(str(st.session_state.get("uploaded_name", "CSV")))
        st.success(f"{safe_name} uploaded successfully · {len(uploaded_frame):,} rows · {len(uploaded_frame.columns):,} columns · {_format_file_size(st.session_state.get('uploaded_size', 0))}")
        st.markdown("### Data preview")
        st.dataframe(uploaded_frame.head(10), width="stretch", hide_index=True)
        profile = profile_frame(uploaded_frame, st.session_state.get("uploaded_name", "uploaded CSV"))
        st.markdown("### Dataset profile")
        st.caption(f"{profile['rows']:,} rows · {profile['columns_count']:,} columns · {profile['duplicate_rows']:,} duplicate records")
        st.dataframe(pd.DataFrame(profile["columns"]), width="stretch", hide_index=True)
        if profile["summary"]:
            with st.expander("Numeric summary", expanded=False):
                st.dataframe(pd.DataFrame(profile["summary"]).T, width="stretch")
        st.markdown("### Describe Your Dashboard")
        prompt = st.text_area("Dashboard request", placeholder="Create a sales dashboard showing monthly sales trends, regional performance, top 10 products, total revenue, and interactive region filters.", key="dashboard_prompt", label_visibility="collapsed")
        generate = st.button("Generate Dashboard", type="primary", disabled=uploaded_frame is None or not bool(prompt.strip()), use_container_width=True)
        if generate:
            with st.spinner("Building your dashboard from the uploaded data…"):
                try:
                    spec = generate_dashboard_spec(uploaded_frame, prompt.strip(), title="Custom Data Dashboard")
                    st.session_state["generated_spec"] = spec
                    st.session_state["generated_prompt"] = prompt.strip()
                except (ValueError, TypeError, KeyError) as exc:
                    st.error(f"Dashboard generation failed: {exc}")
        spec = st.session_state.get("generated_spec")
        if spec:
            st.success("Dashboard generated using the transparent rule-based generator. No LLM or external service was used.")
            st.caption("Request: " + st.session_state.get("generated_prompt", ""))
            selections = _filter_sidebar(uploaded_frame, spec.get("filters", []))
            filtered = apply_filters(uploaded_frame, selections)
            st.markdown("### Key metrics")
            with st.container(key="dynamic-kpi-grid"):
                cols = st.columns(min(4, len(spec["kpis"])))
                for index, kpi in enumerate(spec["kpis"]):
                    with cols[index]:
                        st.metric(kpi["label"], calculate_metric(filtered, kpi))
            st.markdown("### Visual analysis")
            for start in range(0, len(spec["charts"]), 2):
                chart_cols = st.columns(2)
                for offset, chart in enumerate(spec["charts"][start:start + 2]):
                    with chart_cols[offset]:
                        st.markdown(f"**{html.escape(str(chart['title']))}**")
                        try:
                            st.plotly_chart(build_figure(filtered, chart), width="stretch", config={"displaylogo": False})
                        except (ValueError, TypeError, KeyError) as exc:
                            st.info(f"This chart is not available for the current data: {exc}")
            st.caption(f"Showing {len(filtered):,} filtered rows. Missing values are excluded only where a metric or chart requires them.")

    st.divider()
    st.markdown("### Iris Species Explorer")
    config = _load_config()
    try:
        dataset_path = _safe_dataset_path(config.get("data_file", ""))
        data = load_dataset(dataset_path)
    except Exception as exc:
        st.error(f"Could not load the dashboard dataset: {exc}")
        st.stop()

    st.markdown('<div class="dashboard-eyebrow">DATA EXPLORATION</div>', unsafe_allow_html=True)
    title = html.escape(str(config.get("title", "Data Dashboard")))
    st.markdown(f'<div class="dashboard-title">{title}</div>', unsafe_allow_html=True)
    subtitle = html.escape(str(config.get("subtitle", "Explore the dataset using interactive filters and charts.")))
    st.markdown(f'<div class="dashboard-subtitle">{subtitle}</div>', unsafe_allow_html=True)
    st.caption(
        f"Source: {config.get('data_label', config.get('source_file_name', dataset_path.name))}  ·  "
        f"{len(data):,} rows  ·  {len(data.columns):,} columns"
    )

    selections = _filter_sidebar(data, config.get("filters", []))
    filtered = apply_filters(data, selections)
    missing_cells = int(filtered.isna().sum().sum())

    if not config.get("kpis"):
        st.info("No KPI cards were configured.")
    else:
        st.markdown('<div class="section-heading">At a glance</div>', unsafe_allow_html=True)
        with st.container(key="kpi-grid"):
            kpi_columns = st.columns(min(4, len(config["kpis"])))
            for index, kpi in enumerate(config["kpis"]):
                with kpi_columns[index % len(kpi_columns)]:
                    st.metric(
                        label=kpi.get("label", "Metric"),
                        value=calculate_metric(filtered, kpi),
                        help=kpi.get("help"),
                    )

    st.markdown('<div class="section-heading">Visual analysis</div>', unsafe_allow_html=True)
    charts = config.get("charts", [])
    for start in range(0, len(charts), 2):
        with st.container(key=f"chart-row-{start // 2}"):
            chart_columns = st.columns(2)
            for offset, spec in enumerate(charts[start:start + 2]):
                with chart_columns[offset]:
                    try:
                        # Render the chart title once in Streamlit and suppress the
                        # Plotly layout title so it cannot appear a second time.
                        chart_title = html.escape(str(spec.get("title", "Chart")))
                        st.markdown(
                            f'<div class="chart-heading">{chart_title}</div>',
                            unsafe_allow_html=True,
                        )
                        figure = build_figure(filtered, spec)
                        figure.update_layout(title=None)
                        st.plotly_chart(figure, width="stretch", config={"displaylogo": False})
                    except Exception as exc:
                        st.warning(f"This chart could not be displayed: {exc}")

    with st.expander("View filtered data", expanded=False):
        st.caption(f"Showing {len(filtered):,} of {len(data):,} rows.")
        st.dataframe(filtered, width="stretch", hide_index=True)
        csv_bytes = filtered.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "Download filtered data (CSV)",
            data=csv_bytes,
            file_name="filtered_data.csv",
            mime="text/csv",
        )

    st.divider()
    st.caption(
        f"Filtered records: {len(filtered):,}  ·  Missing cells in current view: {missing_cells:,}. "
        "Missing values are excluded only where a metric or chart requires a valid value."
    )


if __name__ == "__main__":
    main()
