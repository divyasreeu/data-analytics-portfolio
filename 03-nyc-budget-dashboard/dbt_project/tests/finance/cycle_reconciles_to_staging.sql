with fact as (
    select publication_date, sum(plan_amount) as amt from {{ ref('fact_budget_cycle') }} group by publication_date
),
src as (
    select publication_date, sum(financial_plan_amount) as amt from {{ ref('stg_expense_budget') }} group by publication_date
)
select src.publication_date, src.amt as staging_amount, fact.amt as fact_amount
from src
left join fact on fact.publication_date = src.publication_date
where fact.amt is distinct from src.amt
