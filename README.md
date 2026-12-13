# Dashboard Builder

A portable agent skill for turning a dataset and a plain-language analysis request into an interactive Python dashboard. The generated application uses Streamlit for the interface and Plotly for interactive charts.

## Features

- Profiles CSV, Excel, and JSON datasets before visualization.
- Reports columns, data types, missing values, unique values, numeric summaries, and sample rows.
- Generates dashboards from a small JSON specification.
- Includes KPI cards, categorical/numeric/date filters, and six chart types.
- Handles missing values without changing the original dataset.
- Copies source data unchanged into the generated app and records a SHA-256 checksum.
- Includes a startup verification script and cross-platform setup/run scripts.
- Uses relative paths and has no external network dependency in the dashboard application.

## Requirements

- Python 3.10 or newer
- Windows 10/11 or Linux
- Internet access only for the initial Python package installation, if packages are not already available

## Setup

### Windows (PowerShell)

1. Extract the ZIP file.
2. Open the `dashboard-builder` folder in VS Code.
3. Open Terminal → New Terminal.
4. Run:

```powershell
.\setup_windows.bat
```

The script creates `.venv` and installs the packages in `requirements.txt`.

### Linux

```bash
chmod +x setup_unix.sh run_iris_demo.sh run_wine_demo.sh
./setup_unix.sh
```

## Run the included demos

After setup, run either:

**Windows:** double-click `run_iris_demo.bat` or `run_wine_demo.bat`.

**Linux:** run `./run_iris_demo.sh` or `./run_wine_demo.sh`.

The demo scripts generate the app from the included dataset and configuration, then launch it locally. The browser address is normally `http://localhost:8501`.

## Build a dashboard from another dataset

1. Put the dataset in a local folder, for example `datasets/`.
2. Profile it:

```bash
python scripts/profile_data.py --data datasets/your_data.csv --output reports/your_data_profile.json
```

3. Create a JSON configuration using `examples/iris_dashboard.json` or `examples/wine_dashboard.json` as a guide. Choose chart columns and filters based on the profile; do not assume that columns exist.
4. Generate the app:

```bash
python scripts/generate_app.py --data datasets/your_data.csv --config examples/your_dashboard.json --output-dir generated/your_dashboard
```

5. Verify the generated app:

```bash
python scripts/verify_app.py --app-dir generated/your_dashboard
```

6. Launch it:

```bash
python -m streamlit run generated/your_dashboard/dashboard_app.py --server.address=127.0.0.1 --browser.gatherUsageStats=false
```

The generator copies the dataset into the generated app folder. It does not edit the original file.

## Dashboard configuration

A configuration contains:

- `title` and optional `subtitle`
- `filters`: categorical, numeric, or date filters
- `kpis`: metrics using `count`, `sum`, `mean`, `median`, `nunique`, `min`, or `max`
- `charts`: at least three charts using `line`, `bar`, `scatter`, `histogram`, `box`, or `pie`

See `SKILL.md` for the workflow and full example schema. `examples/loan_dashboard_recipe.md` maps the assignment's loan-disbursement/NPL/top-borrowers request to chart settings; its sample column names must be checked against the actual loan dataset.

## Data profiling and tests

Run the included unit tests:

```bash
python -m unittest discover -s tests -v
```

Run a static and configuration verification without launching Streamlit:

```bash
python scripts/verify_app.py --app-dir generated/iris --static-only
```

For a full startup check, omit `--static-only`. The verifier starts the app on the local loopback interface, checks its health endpoint, and then stops it.

## Included public datasets

The `datasets/` folder contains two small UCI Machine Learning Repository datasets for repeatable demonstrations. Their sources, citations, and CC BY 4.0 attribution are recorded in `datasets/README.md`.

## Cross-harness evaluation

The skill instructions are kept independent of any specific agent harness. To complete the assignment evaluation, install this skill in two different compatible harnesses, use at least one local model, and run the same skill with two different datasets. Record the exact harness/model versions, prompts, results, failures, and fixes in `reports/submission_report_template.md`. Add screenshots from the dashboards you actually ran to `reports/screenshots/`.

## Project structure

```text
dashboard-builder/
├── SKILL.md
├── README.md
├── LICENSE
├── requirements.txt
├── setup_windows.bat
├── setup_unix.sh
├── run_iris_demo.bat
├── run_wine_demo.bat
├── run_iris_demo.sh
├── run_wine_demo.sh
├── scripts/
│   ├── profile_data.py
│   ├── dashboard_core.py
│   ├── generate_app.py
│   └── verify_app.py
├── templates/
│   └── streamlit_app_template.py
├── examples/
│   ├── iris_dashboard.json
│   └── wine_dashboard.json
├── datasets/
│   ├── iris.csv
│   ├── wine.csv
│   └── README.md
├── tests/
│   ├── test_dashboard_core.py
│   └── test_generation.py
└── reports/
    ├── TESTING_STATUS.md
    ├── CROSS_HARNESS_TEST_GUIDE.md
    ├── submission_report_template.md
    └── screenshots/
```
