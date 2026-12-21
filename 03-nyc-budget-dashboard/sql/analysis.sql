-- Ad-hoc analysis queries against the warehouse. Run with:
--   .venv/bin/python -m etl.analyze
-- Each query starts with a "-- q: <title>" line. All dollar figures are net of intra-city.

-- q: City-wide adopted budget by fiscal year ($B) and year-over-year growth
SELECT fiscal_year,
       round(sum(adopted_amount) / 1e9, 2)                                   AS adopted_b,
       round(100 * (sum(adopted_amount) / lag(sum(adopted_amount)) OVER (ORDER BY fiscal_year) - 1), 1) AS yoy_pct,
       round(sum(modified_amount) / 1e9, 2)                                  AS modified_b
FROM fact_budget_annual WHERE NOT is_intra_city
GROUP BY 1 ORDER BY 1;

-- q: Service-area mix, FY17 vs latest adopted year
WITH latest AS (SELECT max(fiscal_year) AS fy FROM fact_budget_annual WHERE adopted_amount IS NOT NULL)
SELECT a.service_area,
       round(sum(adopted_amount) FILTER (WHERE fiscal_year = 2017) / 1e9, 2)                    AS fy17_b,
       round(sum(adopted_amount) FILTER (WHERE fiscal_year = (SELECT fy FROM latest)) / 1e9, 2) AS latest_b,
       round(100 * (pow(sum(adopted_amount) FILTER (WHERE fiscal_year = (SELECT fy FROM latest))
                      / sum(adopted_amount) FILTER (WHERE fiscal_year = 2017),
                    1.0 / ((SELECT fy FROM latest) - 2017)) - 1), 1)                            AS cagr_pct
FROM fact_budget_annual f JOIN dim_agency a USING (agency_number)
WHERE NOT is_intra_city
GROUP BY 1 ORDER BY latest_b DESC;

-- q: Fastest-growing agencies with at least $500M budget in the latest year (FY17 -> latest CAGR)
WITH latest AS (SELECT max(fiscal_year) AS fy FROM fact_budget_annual WHERE adopted_amount IS NOT NULL),
agg AS (
    SELECT a.agency_short_name,
           sum(adopted_amount) FILTER (WHERE fiscal_year = 2017)                    AS fy17,
           sum(adopted_amount) FILTER (WHERE fiscal_year = (SELECT fy FROM latest)) AS fyl
    FROM fact_budget_annual f JOIN dim_agency a USING (agency_number)
    WHERE NOT is_intra_city GROUP BY 1
)
SELECT agency_short_name, round(fy17 / 1e9, 2) AS fy17_b, round(fyl / 1e9, 2) AS latest_b,
       round(100 * (pow(fyl / fy17, 1.0 / ((SELECT fy FROM latest) - 2017)) - 1), 1) AS cagr_pct
FROM agg WHERE fyl >= 5e8 AND fy17 > 0
ORDER BY cagr_pct DESC LIMIT 10;

-- q: Biggest mid-year increases: Modified minus Adopted, by fiscal year ($B)
SELECT fiscal_year,
       round(sum(adopted_amount) / 1e9, 2)                         AS adopted_b,
       round(sum(modified_amount) / 1e9, 2)                        AS modified_b,
       round(100 * (sum(modified_amount) / sum(adopted_amount) - 1), 1) AS pct_added_midyear
FROM fact_budget_annual WHERE NOT is_intra_city AND modified_amount IS NOT NULL
GROUP BY 1 ORDER BY 1;

-- q: Budget cycle: Preliminary -> Executive -> Adopted, city-wide ($B)
SELECT c.fiscal_year,
       round(sum(plan_amount) FILTER (WHERE p.budget_stage = 'Preliminary') / 1e9, 2) AS prelim_b,
       round(sum(plan_amount) FILTER (WHERE p.budget_stage = 'Executive')   / 1e9, 2) AS exec_b,
       round(sum(plan_amount) FILTER (WHERE p.budget_stage = 'Adopted')     / 1e9, 2) AS adopted_b
FROM fact_budget_cycle c JOIN dim_publication p USING (publication_date)
WHERE NOT is_intra_city
GROUP BY 1 ORDER BY 1;

-- q: Personal Services share of adopted budget and budgeted headcount
SELECT fiscal_year,
       round(100 * sum(adopted_amount) FILTER (WHERE ps_otps_code = 'P') / sum(adopted_amount), 1) AS ps_share_pct,
       round(sum(adopted_positions))                                                               AS adopted_positions
FROM fact_budget_annual WHERE NOT is_intra_city AND adopted_amount IS NOT NULL
GROUP BY 1 ORDER BY 1;
