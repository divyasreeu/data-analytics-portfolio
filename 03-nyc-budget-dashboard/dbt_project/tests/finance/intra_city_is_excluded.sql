-- Rebuild the net total straight from staging, using the raw purchase code rather than the
-- derived flag, and compare it with what the reporting layer shows.
with net as (
    select s.fiscal_year, sum(s.financial_plan_amount) as amt
    from {{ ref('stg_expense_budget') }} s
    join {{ ref('dim_publication') }} p on p.publication_date = s.publication_date
    where p.budget_stage = 'Adopted' and s.intra_city_purchase_code is null
    group by s.fiscal_year
)
select net.fiscal_year, net.amt as expected, r.adopted_amount as reported
from net
left join {{ ref('rpt_city_budget_annual') }} r on r.fiscal_year = net.fiscal_year
where r.adopted_amount is distinct from net.amt
