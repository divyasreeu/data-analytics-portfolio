-- City-wide adopted budget must round to the City's published figure. Reconciling items the
-- line-item dataset does not carry are listed, with a reason, in the seed official_adopted_budget.
select o.fiscal_year, o.official_adopted_billions, r.adopted_amount, o.adjustment_millions
from {{ ref('official_adopted_budget') }} o
left join {{ ref('rpt_city_budget_annual') }} r on r.fiscal_year = o.fiscal_year
where r.adopted_amount is null
   or round(r.adopted_amount / 1000000000 + o.adjustment_millions / 1000, 1) <> o.official_adopted_billions
