-- Adopted budget for fiscal year N, at budget-line level.
-- Source: financial_plan_amount in FY N's Adopted (June) publication. The earliest year has
-- no June publication, so it comes from the prior-year "adopted" column one year later.
with lines as (
    select s.*, p.budget_stage, p.is_latest_for_fy
    from {{ ref('stg_expense_budget') }} s
    join {{ ref('dim_publication') }} p on p.publication_date = s.publication_date
),

june as (
    select fiscal_year, agency_number, ua_key, object_class_number, ps_otps_code, is_intra_city,
           financial_plan_amount   as adopted_amount,
           financial_plan_position as adopted_positions
    from lines
    where budget_stage = 'Adopted'
),

backfill as (
    select fiscal_year - 1 as fiscal_year, agency_number, ua_key, object_class_number, ps_otps_code, is_intra_city,
           adopted_budget_amount   as adopted_amount,
           adopted_budget_position as adopted_positions
    from lines
    where is_latest_for_fy
      and fiscal_year - 1 not in (select distinct fiscal_year from june)
)

select * from june
union all
select * from backfill
