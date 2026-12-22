"""Build a small raw dataset from the committed marts, for testing without a download.

    python -m etl.fixture        # writes data/fixture/

It writes about 90k source-shaped rows that aggregate to the same facts as the real 1.1M rows.
That lets CI check the dbt transformations against data/marts. It is NOT source data: line-level
detail is collapsed, so it cannot prove anything about cleaning messy raw values. Use the full
download for that.
"""
from __future__ import annotations

import json

import duckdb

from etl.warehouse import ROOT

MARTS, OUT = ROOT / "data" / "marts", ROOT / "data" / "fixture"

LINES = """
WITH pub AS (SELECT * FROM '{m}/dim_publication.parquet'),
annual AS (SELECT * FROM '{m}/fact_budget_annual.parquet'),
cycle AS (SELECT * FROM '{m}/fact_budget_cycle.parquet'),
lines AS (
    -- Adopted (June) publications: this year's plan, by object class
    SELECT p.publication_date, p.fiscal_year, a.agency_number, a.ua_key, a.object_class_number, a.ps_otps_code,
           a.is_intra_city, a.adopted_amount AS plan, a.adopted_positions AS plan_pos,
           0 AS adopted, 0 AS adopted_pos, 0 AS modified, 0 AS modified_pos, 0 AS contracts
    FROM annual a JOIN pub p ON p.fiscal_year = a.fiscal_year AND p.budget_stage = 'Adopted'
    WHERE a.adopted_amount IS NOT NULL
    UNION ALL
    -- Latest publication of the next year: last year's adopted and modified columns
    SELECT p.publication_date, p.fiscal_year, a.agency_number, a.ua_key, a.object_class_number, a.ps_otps_code,
           a.is_intra_city, 0, 0, a.adopted_amount, a.adopted_positions, a.modified_amount, a.modified_positions, 0
    FROM annual a JOIN pub p ON p.fiscal_year = a.fiscal_year + 1 AND p.is_latest_for_fy
    UNION ALL
    -- Every publication: contracts, plus the plan for Preliminary and Executive. Uses object class 21
    -- (Buildings), which never carries dollars, so these rows cannot turn a missing amount into a zero.
    SELECT c.publication_date, c.fiscal_year, c.agency_number, c.ua_key, '21', c.ps_otps_code, c.is_intra_city,
           CASE WHEN p.budget_stage = 'Adopted' THEN 0 ELSE c.plan_amount END,
           CASE WHEN p.budget_stage = 'Adopted' THEN 0 ELSE c.plan_positions END,
           0, 0, 0, 0, c.plan_contracts
    FROM cycle c JOIN pub p USING (publication_date)
)
SELECT
    strftime(l.publication_date, '%Y%m%d')  AS publication_date,
    l.fiscal_year,
    ltrim(l.agency_number, '0')             AS agency_number,  -- older files drop leading zeros
    ag.agency_name,
    u.ua_number                             AS unit_appropriation_number,
    u.ua_name                               AS unit_appropriation_name,
    NULL AS budget_code_number, NULL AS budget_code_name,
    l.object_class_number, o.object_class_name,
    NULL AS object_code, NULL AS object_code_name,
    CASE WHEN l.is_intra_city THEN 'X' END  AS intra_city_purchase_code,
    NULL AS responsibility_center_code, NULL AS responsibility_center_name,
    l.ps_otps_code                          AS personal_service_other_than_personal_service_indicator,
    'N'                                     AS financial_plan_savings_flag,
    l.adopted     AS adopted_budget_amount,
    l.modified    AS current_modified_budget_amount,
    l.plan        AS financial_plan_amount,
    l.adopted_pos AS adopted_budget_position,
    l.modified_pos AS current_modified_budget_position,
    l.plan_pos    AS financial_plan_position,
    CAST(l.contracts AS BIGINT) AS financial_plan_number_of_contracts
FROM lines l
JOIN '{m}/dim_agency.parquet' ag USING (agency_number)
JOIN '{m}/dim_unit_of_appropriation.parquet' u USING (ua_key)
LEFT JOIN '{m}/dim_object_class.parquet' o ON o.object_class_number = l.object_class_number
"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("CREATE TABLE lines AS " + LINES.format(m=MARTS))
    manifest = dict(con.execute("SELECT publication_date, count(*) FROM lines GROUP BY 1 ORDER BY 1").fetchall())
    for pub in manifest:
        con.execute(f"COPY (SELECT * FROM lines WHERE publication_date = '{pub}') "
                    f"TO '{OUT}/expense_budget_{pub}.csv' (HEADER)")
    (OUT / "_manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"wrote {sum(manifest.values())} rows in {len(manifest)} publications to {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
