-- Grain: publication x agency x unit of appropriation x PS/OTPS x intra-city flag.
-- Shows how each year's plan moved from Preliminary to Executive to Adopted.
select
    fiscal_year,
    publication_date,
    agency_number,
    ua_key,
    ps_otps_code,
    is_intra_city,
    cast(sum(financial_plan_amount) as decimal(18,2))          as plan_amount,
    cast(sum(financial_plan_position) as decimal(18,2))        as plan_positions,
    cast(sum(financial_plan_number_of_contracts) as bigint)    as plan_contracts
from {{ ref('stg_expense_budget') }}
group by fiscal_year, publication_date, agency_number, ua_key, ps_otps_code, is_intra_city
