# Dashboard Builder – Testing Report

**Course:** CSE 628 – Data Visualization  
**Project:** Portable Dashboard Builder Agent Skill  
**Group members:** [Add names and IDs]  
**Submission date:** [Add date]

## 1. Objective and approach

The project implements a reusable agent skill that profiles a local dataset, selects suitable visualizations from a user's request, generates a Streamlit dashboard, and verifies the generated application. The same skill package is evaluated in two different agent harnesses.

## 2. Prompts and datasets

**Prompt 1 – Iris:**  
"Build an interactive dashboard for the Iris dataset. Compare the three species using flower measurements, include summary KPIs, and add a species filter."

**Prompt 2 – Wine:**  
"Build an interactive dashboard for the Wine dataset. Compare chemical measurements across wine classes, include summary KPIs, and add class and alcohol-range filters."

| Dataset | Public source | Dashboard focus | Screenshot file |
|---|---|---|---|
| Iris | UCI, DOI: 10.24432/C56C76 | Species comparison and flower measurements | [Add actual screenshot path] |
| Wine | UCI, DOI: 10.24432/C5PC7J | Chemical measurements and class comparison | [Add actual screenshot path] |

## 3. Harness and model evaluation

Complete this table only after running the tests. Include the actual model name/version and whether it was local or hosted.

| Harness | Model and version | Dataset | Result | Evidence |
|---|---|---|---|---|
| [Harness 1] | [Model/version; local or hosted] | Iris | [Pass/fail and notes] | [Screenshot/log] |
| [Harness 1] | [Model/version; local or hosted] | Wine | [Pass/fail and notes] | [Screenshot/log] |
| [Harness 2] | [Model/version] | Iris | [Pass/fail and notes] | [Screenshot/log] |
| [Harness 2] | [Model/version] | Wine | [Pass/fail and notes] | [Screenshot/log] |

At least one harness must use a local model. Record the exact version used.

## 4. Issues and fixes

| Issue observed | Cause | Fix applied | Retest result |
|---|---|---|---|
| [Record an actual issue, or write "No issues observed" if accurate] | [Cause] | [Fix] | [Result] |

## 5. Conclusion

[Summarize what worked, portability observations, and one improvement you would make next. Keep this report within two pages and attach screenshots of the dashboards actually generated and tested.]
