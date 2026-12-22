with fact as (
    select fiscal_year, sum(modified_amount) as amt
    from {{ ref('fact_budget_annual') }} where modified_amount is not null group by fiscal_year
),
src as (
    select s.fiscal_year - 1 as fiscal_year, sum(s.current_modified_budget_amount) as amt
    from {{ ref('stg_expense_budget') }} s
    join {{ ref('dim_publication') }} p on p.publication_date = s.publication_date
    where p.is_latest_for_fy
    group by s.fiscal_year - 1
)
select src.fiscal_year, src.amt as staging_amount, fact.amt as fact_amount
from src
left join fact on fact.fiscal_year = src.fiscal_year
where fact.amt is distinct from src.amt
