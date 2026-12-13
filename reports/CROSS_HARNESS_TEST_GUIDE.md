# Cross-Harness Test Guide

The assignment requires the same skill folder to be used in two different agent harnesses, with at least one local model, and two different datasets. Keep the `dashboard-builder/` skill files unchanged between runs so the comparison is meaningful.

## Before testing

1. Complete the local setup in the main README.
2. Confirm both included demo dashboards can be generated and launched locally.
3. Identify two compatible agent harnesses that support the open `SKILL.md` format.
4. Make one local model available through your local model runner for at least one of the harness tests.

## Test sequence

1. Install or register the `dashboard-builder/` folder as a skill in Harness 1.
2. Start the local model if Harness 1 is the local-model test.
3. Ask the Iris prompt from `submission_report_template.md` and provide `datasets/iris.csv`.
4. Confirm that the agent profiles the file, chooses charts, generates the app, and runs the verification script. Launch the dashboard and inspect its filters and charts.
5. Install the same, unchanged skill folder in Harness 2.
6. Ask the Wine prompt and provide `datasets/wine.csv`.
7. Repeat the generation, verification, and browser checks.
8. For stronger evidence, run both prompts in both harnesses and complete all four rows in the report table.
9. Save genuine screenshots in `reports/screenshots/`. Include the dashboard title and visible charts/filters in each screenshot.

## Evidence to record

For every run, record:

- Harness name and version
- Model name and exact version; indicate local or hosted
- Dataset filename
- Exact prompt used
- Whether profiling, generation, verification, and dashboard launch succeeded
- Any error message, its cause, the change made, and the retest result
- Screenshot filename and, if useful, the generated app folder

Do not report a run as successful unless you observed the generated dashboard and checked its interactions. If a harness does not discover the skill automatically, record that result and follow that harness's documented skill-installation method.
