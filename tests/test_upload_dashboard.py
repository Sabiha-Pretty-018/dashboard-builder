"""Coverage for in-memory CSV upload and data-driven dashboard creation."""
from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from dashboard_core import (  # noqa: E402
    MAX_UPLOAD_BYTES, apply_filters, build_figure, calculate_metric,
    generate_dashboard_spec, profile_frame, read_uploaded_csv,
)
from streamlit.testing.v1 import AppTest  # noqa: E402


class UploadDashboardTests(unittest.TestCase):
    def test_generated_app_uses_its_local_core_despite_stale_module_cache(self):
        # Streamlit can keep imported modules cached across reruns. Simulate a
        # conflicting module already loaded under the generic dashboard_core name.
        stale_core = types.ModuleType("dashboard_core")
        previous_core = sys.modules.get("dashboard_core")
        sys.modules["dashboard_core"] = stale_core
        try:
            app = AppTest.from_file(str(ROOT / "generated" / "iris" / "dashboard_app.py")).run()
            self.assertEqual(len(app.exception), 0)
            loaded_core = sys.modules["_dashboard_builder_generated_core"]
            self.assertEqual(
                Path(loaded_core.__file__).resolve(),
                (ROOT / "generated" / "iris" / "dashboard_core.py").resolve(),
            )
            for name in (
                "MAX_UPLOAD_BYTES", "apply_filters", "build_figure", "calculate_metric",
                "generate_dashboard_spec", "load_dataset", "profile_frame", "read_uploaded_csv",
            ):
                self.assertTrue(hasattr(loaded_core, name), name)
        finally:
            if previous_core is None:
                sys.modules.pop("dashboard_core", None)
            else:
                sys.modules["dashboard_core"] = previous_core

    def test_iris_profile_and_dynamic_charts(self):
        frame = pd.read_csv(ROOT / "datasets" / "iris.csv")
        profile = profile_frame(frame, "iris.csv")
        spec = generate_dashboard_spec(frame, "Show species and measurements")
        self.assertEqual(profile["rows"], 150)
        self.assertGreaterEqual(len(spec["charts"]), 3)
        self.assertTrue(all(chart["x"] in frame.columns for chart in spec["charts"]))

    def test_sales_profile_kpis_charts_and_filters(self):
        raw = (ROOT / "datasets" / "sales_test.csv").read_bytes()
        frame = read_uploaded_csv("sales.csv", raw)
        original = frame.copy(deep=True)
        spec = generate_dashboard_spec(frame, "monthly sales trends and top 10 products by region")
        self.assertEqual(profile_frame(frame)["dates"], ["Date"])
        self.assertIn("Region", [item["column"] for item in spec["filters"]])
        self.assertEqual(spec["charts"][0]["type"], "line")
        self.assertEqual(spec["charts"][1]["x"], "Product")
        self.assertEqual(spec["charts"][1]["limit"], 10)
        self.assertEqual(calculate_metric(frame, {"column": "Sales", "aggregation": "sum", "decimals": 0}), "11,645")
        self.assertEqual(len(apply_filters(frame, {"Region": ["North"]})), 3)
        for chart in spec["charts"]:
            self.assertGreater(len(build_figure(frame, chart).data), 0)
        pd.testing.assert_frame_equal(frame, original)

    def test_csv_validation_errors(self):
        for name, data, message in [
            ("wrong.txt", b"a\nb", "extension"),
            ("empty.csv", b"", "empty"),
            ("header.csv", b",b\n1,2", "header"),
            ("duplicate.csv", b"a,a\n1,2", "Duplicate"),
            ("invalid.csv", b"a,b\n1,\"unclosed", "parse"),
        ]:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, message):
                read_uploaded_csv(name, data)
        with self.assertRaisesRegex(ValueError, "20 MB"):
            read_uploaded_csv("large.csv", b"a" * (MAX_UPLOAD_BYTES + 1))

    def test_csv_encoding_fallback_and_missing_values(self):
        frame = read_uploaded_csv("legacy.csv", "label,value\ncafé,\n".encode("cp1252"))
        self.assertEqual(frame.iloc[0, 0], "café")
        profile = profile_frame(frame)
        self.assertEqual(profile["columns"][1]["missing"], 1)

    def test_streamlit_upload_prompt_and_generation_flow(self):
        app = AppTest.from_file(str(ROOT / "generated" / "iris" / "dashboard_app.py")).run()
        self.assertEqual(len(app.exception), 0)
        app.file_uploader[0].upload(
            "sales.csv", (ROOT / "datasets" / "sales_test.csv").read_bytes(), "text/csv"
        ).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("sales.csv uploaded successfully" in item.value for item in app.success))
        app.text_area[0].set_value("monthly sales trends and top 10 products").run()
        generate_button = next(button for button in app.button if button.label == "Generate Dashboard")
        generate_button.click().run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("rule-based generator" in item.value for item in app.success))


if __name__ == "__main__":
    unittest.main()
