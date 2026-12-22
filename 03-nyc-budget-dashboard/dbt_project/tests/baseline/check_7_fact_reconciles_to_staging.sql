-- Adopted dollars in the fact must equal staging to the cent: nothing lost, nothing doubled.
with fact as (
    select fiscal_year, sum(adopted_amount) as amt from {{ ref('fact_budget_annual') }} group by fiscal_year
),
src as (
    select s.fiscal_year, sum(s.financial_plan_amount) as amt
    from {{ ref('stg_expense_budget') }} s
    join {{ ref('dim_publication') }} p on p.publication_date = s.publication_date
    where p.budget_stage = 'Adopted'
    group by s.fiscal_year
)
select src.fiscal_year, src.amt as staging_amount, fact.amt as fact_amount
from src
left join fact on fact.fiscal_year = src.fiscal_year
where fact.amt is distinct from src.amt
