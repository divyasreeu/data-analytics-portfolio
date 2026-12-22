# Data dictionary

Generated from the dbt model descriptions. `make docs` builds a searchable version with lineage.

## silver.stg_expense_budget

Cleaned budget lines, one row per line per publication. In a publication for fiscal year N, financial_plan_amount describes FY N, but adopted_budget_amount and current_modified_budget_amount describe FY N-1.

| Column | Type | Description |
|---|---|---|
| `publication_date` | date | Date of the snapshot. |
| `fiscal_year` | integer | Fiscal year the publication covers. |
| `agency_number` | varchar | Three-character agency code. |
| `agency_name` | varchar |  |
| `ua_number` | varchar | Unit of appropriation within the agency. |
| `ua_key` | varchar | Agency number and unit of appropriation joined by a dash. |
| `ua_name` | varchar |  |
| `budget_code_number` | varchar |  |
| `budget_code_name` | varchar |  |
| `object_class_number` | varchar | Expenditure category code; NA when the City left it blank. |
| `object_class_name` | varchar |  |
| `object_code` | varchar |  |
| `object_code_name` | varchar |  |
| `intra_city_purchase_code` | varchar |  |
| `is_intra_city` | boolean | True when one City agency is paying another. |
| `responsibility_center_code` | varchar |  |
| `responsibility_center_name` | varchar |  |
| `ps_otps_code` | varchar | P = personal services (staff), O = other than personal services. |
| `is_savings_line` | boolean |  |
| `adopted_budget_amount` | decimal(18,2) | Adopted budget for the PRIOR fiscal year. |
| `current_modified_budget_amount` | decimal(18,2) | Modified budget for the PRIOR fiscal year. |
| `financial_plan_amount` | decimal(18,2) | Budget for this fiscal year at this stage. |
| `adopted_budget_position` | decimal(18,2) |  |
| `current_modified_budget_position` | decimal(18,2) |  |
| `financial_plan_position` | decimal(18,2) |  |
| `financial_plan_number_of_contracts` | integer |  |

## gold.dim_agency

One row per agency, with its most recent name.

| Column | Type | Description |
|---|---|---|
| `agency_number` | varchar | Primary key. |
| `agency_name` | varchar |  |
| `agency_short_name` | varchar | Display name. |
| `service_area` | varchar | This project's grouping of agencies. |

## gold.dim_fiscal_year

One row per fiscal year. FY N runs July 1 of N-1 to June 30 of N.

| Column | Type | Description |
|---|---|---|
| `fiscal_year` | integer | Primary key. |
| `fy_label` | varchar | Display label, such as FY27. |
| `fy_start_date` | date |  |
| `fy_end_date` | date |  |

## gold.dim_object_class

One row per expenditure category, including UNSPECIFIED (NA).

| Column | Type | Description |
|---|---|---|
| `object_class_number` | varchar | Primary key. |
| `object_class_name` | varchar | Category name. |

## gold.dim_publication

One row per publication, with its fiscal year and budget stage.

| Column | Type | Description |
|---|---|---|
| `publication_date` | date | Primary key. |
| `fiscal_year` | integer |  |
| `budget_stage` | varchar | Preliminary, Executive or Adopted. |
| `budget_stage_order` | integer |  |
| `is_latest_for_fy` | boolean | True for the last publication of its fiscal year. |

## gold.dim_unit_of_appropriation

One row per unit of appropriation, the level at which the Council appropriates money.

| Column | Type | Description |
|---|---|---|
| `ua_key` | varchar | Primary key. |
| `agency_number` | varchar | Foreign key to dim_agency. |
| `ua_number` | varchar |  |
| `ua_name` | varchar |  |
| `ps_otps_code` | varchar |  |
| `ps_otps` | varchar | Personal Services or Other Than Personal Services. |

## gold.fact_budget_annual

Adopted and modified budget per fiscal year. Grain: fiscal year x agency x unit of appropriation x object class x PS/OTPS x intra-city flag. Filter out is_intra_city for city-wide totals.

| Column | Type | Description |
|---|---|---|
| `fiscal_year` | integer | Foreign key to dim_fiscal_year. |
| `agency_number` | varchar | Foreign key to dim_agency. |
| `ua_key` | varchar | Foreign key to dim_unit_of_appropriation. |
| `object_class_number` | varchar | Foreign key to dim_object_class. |
| `ps_otps_code` | varchar |  |
| `is_intra_city` | boolean | True for payments between City agencies. |
| `adopted_amount` | decimal(18,2) | Dollars approved by the City Council in June. |
| `modified_amount` | decimal(18,2) | Dollars after changes made during the year. NULL for the newest year. |
| `adopted_positions` | decimal(18,2) | Budgeted headcount at adoption. |
| `modified_positions` | decimal(18,2) | Budgeted headcount after changes. |

## gold.fact_budget_cycle

Budget plan at each stage of the cycle. Grain: publication x agency x unit of appropriation x PS/OTPS x intra-city flag.

| Column | Type | Description |
|---|---|---|
| `fiscal_year` | integer | Foreign key to dim_fiscal_year. |
| `publication_date` | date | Foreign key to dim_publication. |
| `agency_number` | varchar | Foreign key to dim_agency. |
| `ua_key` | varchar | Foreign key to dim_unit_of_appropriation. |
| `ps_otps_code` | varchar |  |
| `is_intra_city` | boolean |  |
| `plan_amount` | decimal(18,2) | Dollars planned at this stage. |
| `plan_positions` | decimal(18,2) |  |
| `plan_contracts` | bigint |  |

## gold.rpt_agency_budget_annual

Annual metrics by agency, net of intra-city. Percentages are fractions (0.05 = 5%).

| Column | Type | Description |
|---|---|---|
| `agency` | varchar |  |
| `agency_name` | varchar |  |
| `service_area` | varchar |  |
| `fiscal_year` | integer | Fiscal year. |
| `agency_number` | varchar | Breakdown key. |
| `adopted_amount` | decimal(38,2) | Originally approved budget. |
| `modified_amount` | decimal(38,2) | Budget after in-year changes. NULL until published. |
| `budget_variance_amount` | decimal(38,2) | Modified minus adopted. |
| `budget_variance_pct` | double | Variance / adopted. NULL when adopted is 0. |
| `prior_year_adopted_amount` | decimal(38,2) | Adopted budget one fiscal year earlier. |
| `adopted_change_amount` | decimal(38,2) | Adopted minus prior-year adopted. |
| `adopted_yoy_growth_pct` | double | Change / prior-year adopted. NULL when the prior year is 0 or missing. |
| `share_of_city_budget` | double | Adopted / city-wide adopted. Sums to 1 each year. |
| `contribution_to_city_growth` | double | Change / city-wide change. Sums to 1 each year; negative when moving against the city. |

## gold.rpt_category_budget_annual

Annual metrics by expenditure category (object class), net of intra-city. Percentages are fractions (0.05 = 5%).

| Column | Type | Description |
|---|---|---|
| `object_class` | varchar |  |
| `fiscal_year` | integer | Fiscal year. |
| `object_class_number` | varchar | Breakdown key. |
| `adopted_amount` | decimal(38,2) | Originally approved budget. |
| `modified_amount` | decimal(38,2) | Budget after in-year changes. NULL until published. |
| `budget_variance_amount` | decimal(38,2) | Modified minus adopted. |
| `budget_variance_pct` | double | Variance / adopted. NULL when adopted is 0. |
| `prior_year_adopted_amount` | decimal(38,2) | Adopted budget one fiscal year earlier. |
| `adopted_change_amount` | decimal(38,2) | Adopted minus prior-year adopted. |
| `adopted_yoy_growth_pct` | double | Change / prior-year adopted. NULL when the prior year is 0 or missing. |
| `share_of_city_budget` | double | Adopted / city-wide adopted. Sums to 1 each year. |
| `contribution_to_city_growth` | double | Change / city-wide change. Sums to 1 each year; negative when moving against the city. |

## gold.rpt_city_budget_annual

City-wide annual metrics, net of intra-city. Percentages are fractions (0.05 = 5%).

| Column | Type | Description |
|---|---|---|
| `fiscal_year` | integer | Primary key. |
| `adopted_amount` | decimal(18,2) | Originally approved budget. |
| `modified_amount` | decimal(18,2) | Budget after in-year changes. NULL until published. |
| `budget_variance_amount` | decimal(19,2) | Modified minus adopted. |
| `budget_variance_pct` | double | Variance / adopted. NULL when adopted is 0. |
| `prior_year_adopted_amount` | decimal(18,2) | Adopted budget one fiscal year earlier. |
| `adopted_change_amount` | decimal(19,2) | Adopted minus prior-year adopted. |
| `adopted_yoy_growth_pct` | double | Change / prior-year adopted. NULL when the prior year is 0 or missing. |
| `personal_services_share` | double | Personal services / adopted. |
| `adopted_positions` | decimal(18,2) | Budgeted headcount at adoption. |

## gold.rpt_executive_summary

Top 10 answers to each executive question, ranked by absolute dollar change.

| Column | Type | Description |
|---|---|---|
| `question_id` | varchar | Which question the row answers. |
| `question` | varchar |  |
| `fiscal_year` | integer |  |
| `item_rank` | bigint |  |
| `item` | varchar |  |
| `change_amount` | decimal(38,2) | Dollar change; year over year, or modified minus adopted for midyear_variance. |
| `change_pct` | double | Change as a fraction of its starting amount. |
| `contribution_to_city_growth` | double |  |

## gold.tableau_budget_annual

Star schema flattened for Tableau. Net of intra-city.

| Column | Type | Description |
|---|---|---|
| `fiscal_year` | integer |  |
| `fy_label` | varchar |  |
| `agency_number` | varchar |  |
| `agency` | varchar |  |
| `agency_name` | varchar |  |
| `service_area` | varchar |  |
| `unit_of_appropriation` | varchar |  |
| `ps_otps` | varchar |  |
| `object_class` | varchar |  |
| `adopted_amount` | decimal(18,2) |  |
| `modified_amount` | decimal(18,2) |  |
| `adopted_positions` | decimal(18,2) |  |
| `modified_positions` | decimal(18,2) |  |

## gold.tableau_budget_cycle

Budget by stage and agency for Tableau. Net of intra-city.

| Column | Type | Description |
|---|---|---|
| `fiscal_year` | integer |  |
| `fy_label` | varchar |  |
| `budget_stage` | varchar |  |
| `budget_stage_order` | integer |  |
| `publication_date` | date |  |
| `agency` | varchar |  |
| `service_area` | varchar |  |
| `plan_amount` | decimal(18,2) |  |
| `plan_positions` | decimal(18,2) |  |
