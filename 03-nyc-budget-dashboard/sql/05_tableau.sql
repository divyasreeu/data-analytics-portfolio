-- FLAT EXTRACTS for Tableau: the star schema joined into two wide tables, so the
-- workbook needs no joins. Dollars are NET OF INTRA-CITY (intra-city lines removed).

CREATE OR REPLACE TABLE tableau_budget_annual AS
SELECT
    f.fiscal_year,
    y.fy_label,
    a.agency_number,
    a.agency_short_name                     AS agency,
    a.agency_name,
    a.service_area,
    u.ua_name                               AS unit_of_appropriation,
    CASE f.ps_otps_code WHEN 'P' THEN 'Personal Services'
                        ELSE 'Other Than Personal Services' END AS ps_otps,
    o.object_class_name                     AS object_class,
    f.adopted_amount,
    f.modified_amount,
    f.adopted_positions,
    f.modified_positions
FROM fact_budget_annual f
JOIN dim_fiscal_year y USING (fiscal_year)
JOIN dim_agency a USING (agency_number)
JOIN dim_unit_of_appropriation u USING (ua_key)
LEFT JOIN dim_object_class o USING (object_class_number)
WHERE NOT f.is_intra_city;

CREATE OR REPLACE TABLE tableau_budget_cycle AS
SELECT
    c.fiscal_year,
    y.fy_label,
    p.budget_stage,
    p.budget_stage_order,
    c.publication_date,
    a.agency_short_name                     AS agency,
    a.service_area,
    sum(c.plan_amount)                      AS plan_amount,
    sum(c.plan_positions)                   AS plan_positions
FROM fact_budget_cycle c
JOIN dim_publication p USING (publication_date)
JOIN dim_fiscal_year y ON y.fiscal_year = c.fiscal_year
JOIN dim_agency a USING (agency_number)
WHERE NOT c.is_intra_city
GROUP BY ALL;
