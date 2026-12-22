-- The June adopted figure for FY N must match the "adopted" column restated in FY N+1's
-- publications. Allows 0.5% for small corrections after adoption.
with june as (
    select s.fiscal_year, sum(s.financial_plan_amount) as amt
    from {{ ref('stg_expense_budget') }} s
    join {{ ref('dim_publication') }} p on p.publication_date = s.publication_date
    where p.budget_stage = 'Adopted'
    group by s.fiscal_year
),
restated as (
    select s.fiscal_year - 1 as fiscal_year, sum(s.adopted_budget_amount) as amt
    from {{ ref('stg_expense_budget') }} s
    join {{ ref('dim_publication') }} p on p.publication_date = s.publication_date
    where p.is_latest_for_fy
    group by s.fiscal_year - 1
)
select june.fiscal_year, june.amt as june_amount, restated.amt as restated_amount
from june
join restated on restated.fiscal_year = june.fiscal_year
where abs(june.amt - restated.amt) > 0.005 * june.amt
