-- DIMENSIONS for the Power BI star schema.

-- Each publication is one snapshot of one fiscal year's budget at one stage of the
-- NYC budget cycle: Preliminary (Jan/Feb) -> Executive (Apr/May) -> Adopted (June).
CREATE OR REPLACE TABLE dim_publication AS
WITH pubs AS (
    SELECT DISTINCT publication_date, fiscal_year FROM stg_expense_budget
)
SELECT
    publication_date,
    fiscal_year,
    CASE WHEN month(publication_date) BETWEEN 1 AND 3 THEN 'Preliminary'
         WHEN month(publication_date) BETWEEN 4 AND 5 THEN 'Executive'
         ELSE 'Adopted' END                                             AS budget_stage,
    CASE WHEN month(publication_date) BETWEEN 1 AND 3 THEN 1
         WHEN month(publication_date) BETWEEN 4 AND 5 THEN 2
         ELSE 3 END                                                     AS budget_stage_order,
    row_number() OVER (PARTITION BY fiscal_year ORDER BY publication_date DESC) = 1
                                                                        AS is_latest_for_fy
FROM pubs;

-- NYC fiscal year N runs July 1 (N-1) to June 30 (N).
CREATE OR REPLACE TABLE dim_fiscal_year AS
WITH years AS (
    SELECT DISTINCT fiscal_year FROM stg_expense_budget
    UNION SELECT DISTINCT fiscal_year - 1 FROM stg_expense_budget  -- prior-year columns reach one year back
)
SELECT
    fiscal_year,
    'FY' || right(CAST(fiscal_year AS VARCHAR), 2)                     AS fy_label,
    make_date(fiscal_year - 1, 7, 1)                                    AS fy_start_date,
    make_date(fiscal_year, 6, 30)                                       AS fy_end_date
FROM years;

-- Agencies are keyed by agency_number. Names change over time (e.g. 866 Consumer
-- Affairs -> Consumer & Worker Protection), so take the name from the latest
-- publication (SCD type 1) and attach a service area from a hand-maintained seed.
CREATE OR REPLACE TABLE dim_agency AS
WITH latest_name AS (
    SELECT agency_number, agency_name
    FROM stg_expense_budget
    QUALIFY row_number() OVER (PARTITION BY agency_number ORDER BY publication_date DESC) = 1
)
SELECT
    l.agency_number,
    l.agency_name,
    coalesce(s.agency_short_name, l.agency_name)              AS agency_short_name,
    coalesce(s.service_area,
             CASE WHEN l.agency_name LIKE '%COMMUNITY BOARD%' THEN 'Community Boards' END,
             'Other')                                                   AS service_area
FROM latest_name l
LEFT JOIN seed_agency_service_area s USING (agency_number);

-- Unit of appropriation = the legal level at which the City Council appropriates money.
CREATE OR REPLACE TABLE dim_unit_of_appropriation AS
SELECT
    agency_number || '-' || ua_number                                   AS ua_key,
    agency_number,
    ua_number,
    ua_name,
    ps_otps_code,
    CASE ps_otps_code WHEN 'P' THEN 'Personal Services'
                      WHEN 'O' THEN 'Other Than Personal Services'
                      ELSE 'Unknown' END                                AS ps_otps
FROM stg_expense_budget
QUALIFY row_number() OVER (PARTITION BY agency_number, ua_number ORDER BY publication_date DESC) = 1;

CREATE OR REPLACE TABLE dim_object_class AS
SELECT object_class_number, object_class_name
FROM stg_expense_budget
QUALIFY row_number() OVER (PARTITION BY object_class_number ORDER BY publication_date DESC) = 1;
