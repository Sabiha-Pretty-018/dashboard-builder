# Loan Dashboard – Configuration Guide

This is a configuration recipe for the assignment's example request. It is not tied to a particular loan file. First profile the user's actual dataset and replace every example column name with a column that exists in that file.

**Request:** Monthly disbursement trend, NPL percentage by branch, top 10 borrowers, and a product-type filter.

| Request | Suggested configuration | Notes |
|---|---|---|
| Monthly disbursement trend | `type: line`, `x: disbursement_date`, `y: disbursement_amount`, `aggregation: sum`, `group_by: month` | Confirm the date and amount columns and currency unit. |
| NPL percentage by branch | `type: bar`, `x: branch`, `y: npl_flag`, `aggregation: mean`, `value_multiplier: 100` | Use this multiplier only if the flag is encoded as 0/1. If the field already contains percentages, do not multiply. |
| Top 10 borrowers | `type: bar`, `x: borrower_name`, `y: loan_amount`, `aggregation: sum`, `sort_desc: true`, `limit: 10`, `orientation: horizontal` | Confirm whether multiple records per borrower should be summed or whether a single loan record should be ranked. |
| Product filter | `filters: [{"column": "product_type", "label": "Product type", "type": "categorical"}]` | The filter updates all KPIs and charts. |

Do not use these example column names blindly. The data profile is the source of truth. If the dataset does not contain a valid NPL measure, explain that the requested metric cannot be calculated from the available fields and ask for the correct field or definition.
