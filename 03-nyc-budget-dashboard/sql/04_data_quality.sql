-- DATA QUALITY CHECKS
-- Each check is a query that returns the rows that FAIL it. The pipeline stops if any
-- check returns rows. Each check starts with a "-- check: <description>" line.

-- check: every publication covers exactly one fiscal year
SELECT publication_date, count(DISTINCT fiscal_year) AS n_years
FROM stg_expense_budget GROUP BY 1 HAVING count(DISTINCT fiscal_year) <> 1;

-- check: at most one publication per fiscal year per budget stage
SELECT fiscal_year, budget_stage, count(*) AS n
FROM dim_publication GROUP BY 1, 2 HAVING count(*) > 1;

-- check: no missing keys in staging
SELECT count(*) AS bad_rows FROM stg_expense_budget
WHERE fiscal_year IS NULL OR agency_number IS NULL OR ua_number IS NULL OR publication_date IS NULL
HAVING count(*) > 0;

-- check: every fact row joins to an agency and a unit of appropriation
SELECT f.agency_number, f.ua_key FROM fact_budget_annual f
LEFT JOIN dim_agency a USING (agency_number)
LEFT JOIN dim_unit_of_appropriation u USING (ua_key)
WHERE a.agency_number IS NULL OR u.ua_key IS NULL;

-- check: every fact row joins to a fiscal year
SELECT DISTINCT f.fiscal_year FROM fact_budget_annual f
LEFT JOIN dim_fiscal_year d USING (fiscal_year) WHERE d.fiscal_year IS NULL;

-- check: fact adopted totals reconcile to staging (no rows lost or double-counted)
WITH fact AS (
    SELECT fiscal_year, sum(adopted_amount) AS amt FROM fact_budget_annual GROUP BY 1
), src AS (
    SELECT s.fiscal_year, sum(s.financial_plan_amount) AS amt
    FROM stg_expense_budget s JOIN dim_publication p USING (publication_date)
    WHERE p.budget_stage = 'Adopted' GROUP BY 1
)
SELECT src.fiscal_year, src.amt AS staging, fact.amt AS fact
FROM src LEFT JOIN fact USING (fiscal_year)
WHERE fact.amt IS DISTINCT FROM src.amt;

-- check: cross-publication reconciliation. The Adopted budget for FY N (June
-- publication) must equal the "adopted" column restated in FY N+1's publications.
-- Tolerance 0.5% city-wide to allow for small post-adoption restatements.
WITH june AS (
    SELECT s.fiscal_year, sum(s.financial_plan_amount) AS amt
    FROM stg_expense_budget s JOIN dim_publication p USING (publication_date)
    WHERE p.budget_stage = 'Adopted' GROUP BY 1
), restated AS (
    SELECT s.fiscal_year - 1 AS fiscal_year, sum(s.adopted_budget_amount) AS amt
    FROM stg_expense_budget s JOIN dim_publication p USING (publication_date)
    WHERE p.is_latest_for_fy GROUP BY 1
)
SELECT june.fiscal_year, june.amt AS june_publication, restated.amt AS restated_next_year,
       round(100 * abs(june.amt - restated.amt) / june.amt, 3) AS pct_diff
FROM june JOIN restated USING (fiscal_year)
WHERE abs(june.amt - restated.amt) / june.amt > 0.005;

-- check: no duplicate grain in the annual fact
SELECT fiscal_year, agency_number, ua_key, object_class_number, ps_otps_code, is_intra_city, count(*)
FROM fact_budget_annual GROUP BY ALL HAVING count(*) > 1;
