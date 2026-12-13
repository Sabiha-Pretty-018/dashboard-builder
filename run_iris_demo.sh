#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
if [ ! -x ".venv/bin/python" ]; then
  ./setup_unix.sh
fi
source .venv/bin/activate
python scripts/generate_app.py --data "datasets/iris.csv" --config "examples/iris_dashboard.json" --output-dir "generated/iris" --overwrite
python scripts/verify_app.py --app-dir "generated/iris"
python -m streamlit run "generated/iris/dashboard_app.py" --server.address=127.0.0.1 --browser.gatherUsageStats=false
