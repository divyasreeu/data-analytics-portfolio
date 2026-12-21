-- FACTS
--
-- How the source encodes time (verified against city-wide totals):
--   In a publication for fiscal_year N,
--     financial_plan_amount          = budget for FY N at that stage (Prelim/Exec/Adopted)
--     adopted_budget_amount          = the ADOPTED budget for FY N-1
--     current_modified_budget_amount = the MODIFIED budget for FY N-1 as of that publication
--
-- So for one row per agency-year we take:
--   Adopted  FY N : financial_plan_amount from the Adopted (June) publication of FY N
--                   (falls back to adopted_budget_amount in FY N+1's publications for the
--                   earliest year, which has no June publication of its own)
--   Modified FY N : current_modified_budget_amount from the latest publication of FY N+1
--                   (the closest thing to year-end spending in this dataset; blank for the
--                   newest fiscal year, whose year is still in progress)

CREATE OR REPLACE TABLE fact_budget_annual AS
WITH adopted_from_june AS (
    SELECT s.fiscal_year, s.agency_number, s.ua_number, s.object_class_number,
           s.ps_otps_code, s.is_intra_city,
           s.financial_plan_amount   AS adopted_amount,
           s.financial_plan_position AS adopted_positions,
           NULL::DECIMAL(18,2)       AS modified_amount,
           NULL::DECIMAL(18,2)       AS modified_positions
    FROM stg_expense_budget s
    JOIN dim_publication p USING (publication_date)
    WHERE p.budget_stage = 'Adopted'
),
adopted_backfill AS (
    SELECT s.fiscal_year - 1, s.agency_number, s.ua_number, s.object_class_number,
           s.ps_otps_code, s.is_intra_city,
           s.adopted_budget_amount, s.adopted_budget_position, NULL, NULL
    FROM stg_expense_budget s
    JOIN dim_publication p USING (publication_date)
    WHERE p.is_latest_for_fy
      AND s.fiscal_year - 1 NOT IN (SELECT DISTINCT fiscal_year FROM adopted_from_june)
),
modified AS (
    SELECT s.fiscal_year - 1, s.agency_number, s.ua_number, s.object_class_number,
           s.ps_otps_code, s.is_intra_city,
           NULL, NULL,
           s.current_modified_budget_amount, s.current_modified_budget_position
    FROM stg_expense_budget s
    JOIN dim_publication p USING (publication_date)
    WHERE p.is_latest_for_fy
),
unioned AS (
    SELECT * FROM adopted_from_june
    UNION ALL SELECT * FROM adopted_backfill
    UNION ALL SELECT * FROM modified
)
SELECT
    fiscal_year,
    agency_number,
    agency_number || '-' || ua_number      AS ua_key,
    object_class_number,
    ps_otps_code,
    is_intra_city,
    sum(adopted_amount)                     AS adopted_amount,      -- SUM ignores NULL: stays NULL if no source
    sum(modified_amount)                    AS modified_amount,
    sum(adopted_positions)                  AS adopted_positions,
    sum(modified_positions)                 AS modified_positions
FROM unioned
GROUP BY ALL
HAVING coalesce(sum(adopted_amount), 0) <> 0
    OR coalesce(sum(modified_amount), 0) <> 0
    OR coalesce(sum(adopted_positions), 0) <> 0
    OR coalesce(sum(modified_positions), 0) <> 0;

-- Budget-cycle snapshots: how each fiscal year's plan moved from the Mayor's
-- Preliminary budget, to the Executive budget, to the Council-adopted budget.
CREATE OR REPLACE TABLE fact_budget_cycle AS
SELECT
    s.fiscal_year,
    s.publication_date,
    s.agency_number,
    s.agency_number || '-' || s.ua_number   AS ua_key,
    s.ps_otps_code,
    s.is_intra_city,
    sum(s.financial_plan_amount)            AS plan_amount,
    sum(s.financial_plan_position)          AS plan_positions,
    sum(s.financial_plan_number_of_contracts) AS plan_contracts
FROM stg_expense_budget s
GROUP BY ALL;
