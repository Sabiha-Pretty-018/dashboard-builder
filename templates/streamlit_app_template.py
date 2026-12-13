"""Reusable Streamlit dashboard template. Configuration and data are local files."""
from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard_core import apply_filters, build_figure, calculate_metric, load_dataset

APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "dashboard_config.json"

st.set_page_config(
    page_title="Dashboard Builder",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .main .block-container { padding-top: 2rem; padding-bottom: 2.5rem; max-width: 1440px; }
      .dashboard-eyebrow { color: #64748b; font-size: 0.78rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
      .dashboard-title { color: #0f172a; font-size: clamp(1.8rem, 3vw, 2.55rem); font-weight: 750; letter-spacing: -.04em; margin: .2rem 0 .35rem 0; }
      .dashboard-subtitle { color: #64748b; font-size: 1rem; margin-bottom: 1.1rem; }
      div[data-testid="stMetric"] { background: #ffffff; border: 1px solid #e2e8f0; padding: 1rem 1.1rem; border-radius: 14px; box-shadow: 0 3px 12px rgba(15,23,42,.035); }
      div[data-testid="stMetricLabel"] { color: #64748b; font-weight: 600; white-space: normal; line-height: 1.3; min-height: 2.3rem; }
      div[data-testid="stMetricValue"] { color: #0f172a; font-weight: 750; white-space: normal; overflow-wrap: anywhere; font-size: clamp(1.45rem, 2vw, 2rem); }
      .section-heading { color: #0f172a; font-size: 1.05rem; font-weight: 700; margin: 1.1rem 0 .5rem 0; }
      .chart-heading { color: #0f172a; font-size: .98rem; font-weight: 650; margin: .35rem 0 .45rem 0; }
      [data-testid="stSidebar"] { border-right: 1px solid #e2e8f0; }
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
            else:
                parsed = pd.to_datetime(series, errors="coerce")
                if parsed.notna().mean() >= 0.8 and parsed.notna().any():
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
