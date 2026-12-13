"""Unit tests for the dashboard data and visualization helpers."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from dashboard_core import apply_filters, build_figure, calculate_metric, load_dataset  # noqa: E402


class DashboardCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.iris = load_dataset(ROOT / "datasets" / "iris.csv")

    def test_load_dataset_reads_expected_rows(self):
        self.assertEqual(len(self.iris), 150)
        self.assertIn("species", self.iris.columns)

    def test_categorical_filter(self):
        result = apply_filters(self.iris, {"species": ["setosa"]})
        self.assertEqual(len(result), 50)
        self.assertEqual(result["species"].nunique(), 1)

    def test_numeric_filter(self):
        result = apply_filters(self.iris, {"petal_length_cm": {"min": 1.0, "max": 2.0}})
        self.assertTrue(result["petal_length_cm"].between(1.0, 2.0).all())

    def test_kpi_count_and_mean(self):
        count = calculate_metric(self.iris, {"column": "__rows__", "aggregation": "count"})
        mean = calculate_metric(self.iris, {
            "column": "petal_length_cm", "aggregation": "mean", "decimals": 2, "suffix": " cm"
        })
        self.assertEqual(count, "150")
        self.assertTrue(mean.endswith(" cm"))

    def test_scatter_chart_builds(self):
        figure = build_figure(self.iris, {
            "type": "scatter", "x": "sepal_length_cm", "y": "petal_length_cm", "color": "species"
        })
        self.assertGreater(len(figure.data), 0)

    def test_aggregated_bar_chart_builds(self):
        figure = build_figure(self.iris, {
            "type": "bar", "x": "species", "y": "petal_length_cm", "aggregation": "mean"
        })
        self.assertEqual(len(figure.data), 1)


    def test_date_filter(self):
        from datetime import date
        frame = pd.DataFrame({"when": ["2024-01-01", "2024-02-01", "2024-03-01"], "value": [1, 2, 3]})
        result = apply_filters(frame, {"when": {"start": date(2024, 2, 1), "end": date(2024, 3, 1)}})
        self.assertEqual(result["value"].tolist(), [2, 3])

    def test_histogram_chart_builds(self):
        figure = build_figure(self.iris, {"type": "histogram", "x": "petal_length_cm", "color": "species"})
        self.assertGreater(len(figure.data), 0)

    def test_chart_does_not_mutate_source_data(self):
        before = self.iris.copy(deep=True)
        build_figure(self.iris, {"type": "bar", "x": "species", "y": "petal_length_cm", "aggregation": "mean"})
        pd.testing.assert_frame_equal(self.iris, before)

    def test_missing_column_is_reported(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            build_figure(self.iris, {"type": "bar", "x": "not_a_column", "y": "petal_length_cm"})


if __name__ == "__main__":
    unittest.main()
