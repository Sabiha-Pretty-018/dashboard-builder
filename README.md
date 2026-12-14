# Dashboard Builder

A portable Agent Skill and Streamlit application for profiling datasets and building interactive dashboards. The existing **Iris Species Explorer** remains available, alongside an in-memory CSV upload workflow that creates dashboards from the uploaded columns.

## Features

- Upload CSV files up to 20 MB; files are parsed and kept in Streamlit session memory, not saved to disk.
- Preview the first 10 rows and inspect column types, missing values, unique counts, duplicate records, and numeric summaries.
- Describe the dashboard in plain language. The current generator is explicitly rule-based; this repository has no configured LLM integration or credentials.
- Generate KPI cards, filters, and charts from the actual dataset: bar, line, pie, scatter, histogram, and box plots.
- Keep the Iris and Wine examples, portable generator, profiling helper, reusable template, and cross-harness Agent Skill workflow.
- Filter numeric ranges, categories, and dates. The filters update KPIs and charts together.

## Requirements and installation

- Python 3.10 or newer
- Windows 10/11 or Linux
- Packages listed in `requirements.txt`
- Network access is needed only to install packages if they are not already available.

### Windows

In PowerShell, open the project directory and run:

```powershell
.\setup_windows.bat
python -m streamlit run generated/iris/dashboard_app.py
```

### Linux

```bash
chmod +x setup_unix.sh
./setup_unix.sh
python -m streamlit run generated/iris/dashboard_app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`). The CSV builder is at the top of the app; the Iris Species Explorer remains below it.

## Upload a CSV and build a dashboard

1. Choose a `.csv` file in **Upload a CSV file** (maximum 20 MB).
2. Review the filename, size, row and column counts, first 10 rows, and dataset profile.
3. Enter a request, for example: “Create a sales dashboard showing monthly sales trends, regional performance, top 10 products, total revenue, and interactive region filters.”
4. Select **Generate Dashboard**. The rule-based generator uses the available columns and reports its mode in the app.

CSV input is checked for empty files, missing or duplicate headers, malformed records, unsupported extensions, and common text encodings. Uploaded bytes are never written to disk or modified. Missing values remain in the data and are excluded only from calculations that require a valid value.

## Profiling and generating standalone dashboards

The portable command-line workflow is still available. For example:

```bash
python scripts/profile_data.py --data datasets/iris.csv --output reports/iris_profile.json
python scripts/generate_app.py --data datasets/iris.csv --config examples/iris_dashboard.json --output-dir generated/iris-custom
python scripts/verify_app.py --app-dir generated/iris-custom
python -m streamlit run generated/iris-custom/dashboard_app.py
```

The generator copies source data unchanged into the generated app and records SHA-256 checksums. Use `examples/iris_dashboard.json` and `examples/wine_dashboard.json` as configuration references. The profiling helper handles CSV, Excel, and JSON files; the interactive upload UI intentionally accepts CSV only.

## Chart selection and filters

Supported charts are bar, line, pie, scatter, histogram, and box. The generated app chooses charts based on detected numeric, categorical, and date columns. Plain-language prompts can request a top-N ranking (for example, “top 10 products”) or a supported chart type. It adds categorical/date filters when matching columns exist, and numeric KPI summaries when numeric columns are available. With very small or limited datasets, some chart choices may be less informative; inspect the generated view before using it for decisions.

## LLM integration

No LLM client, local model connection, or API credential configuration exists in this repository. The upload workflow therefore makes no external calls and labels output as rule-based. The core Agent Skill remains harness-agnostic and can guide a compatible agent to write a dashboard specification using an available model, but the Streamlit app does not claim model-generated interpretation.

## Tests and verification

Install dependencies first, then run:

```bash
python -m unittest discover -s tests -v
python scripts/verify_app.py --app-dir generated/iris
```

`datasets/sales_test.csv` is a small synthetic fixture for upload and dashboard tests. The startup verifier runs Streamlit AppTest and checks a local health endpoint.

## Streamlit Community Cloud deployment

Push the updated repository to a GitHub branch you control, then create or update a Streamlit Community Cloud app using that repository and the entry point `generated/iris/dashboard_app.py`. Set Python/dependency configuration to use the repository’s `requirements.txt`. The app has no secrets or model credentials to configure. Deploy the selected branch and test the public URL with both the Iris view and a small CSV upload. Uploaded files remain in the app session and should be uploaded again in a new session.

## Known limitations

- The upload experience supports CSV only, with a 20 MB cap. XLSX, XLSM, and JSON remain supported by command-line profiling/generation workflows.
- The in-app generator uses deterministic rules rather than an LLM. It does not guarantee that it understands every phrase or business definition.
- Large category counts are reduced in ranking charts; users should check filtering and aggregation choices against their own business rules.
- Streamlit session memory is temporary. A restart or new session requires uploading the source CSV again.

## Project structure

```text
SKILL.md
scripts/       profiling, generation, chart core, verification
templates/     reusable Streamlit app template
generated/     existing Iris dashboard and bundled dataset
datasets/      Iris, Wine, and synthetic sales test fixture
examples/      reusable dashboard specifications
tests/         unit and integration coverage
reports/       cross-harness and validation notes
```
