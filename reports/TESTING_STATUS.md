# Build Validation Status

## Current local validation

- Python 3.11.9 with the dependencies in `requirements.txt` installed.
- Automated unit and integration tests cover CSV parsing, profiling, chart creation, filtering, KPI calculations, data integrity, and the Streamlit upload/prompt/generation flow using both Iris and synthetic sales data.
- Invalid extension, empty file, missing header, duplicate columns, malformed CSV, file-size limit, CP1252 decoding, and missing-value handling are covered.
- `python scripts/verify_app.py --app-dir generated/iris` passed AppTest execution and a local Streamlit health check.
- The Iris generation manifest's previous SHA-256 values did not match either checked-in Iris CSV; the manifest was corrected to the matching source and bundled file digest.

Cross-harness execution with a local model and screenshots still require the user's target harnesses and should be recorded only after those runs occur. The Streamlit upload generator is intentionally rule-based because this repository has no model connection.
