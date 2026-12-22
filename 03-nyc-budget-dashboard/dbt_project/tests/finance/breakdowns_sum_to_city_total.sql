-- Every breakdown must add up to the city total, its shares to 100%, and its contributions
-- to growth to 100%.
with parts as (
    select 'agency' as breakdown, fiscal_year, adopted_amount, modified_amount,
           share_of_city_budget, contribution_to_city_growth
    from {{ ref('rpt_agency_budget_annual') }}
    union all
    select 'category', fiscal_year, adopted_amount, modified_amount,
           share_of_city_budget, contribution_to_city_growth
    from {{ ref('rpt_category_budget_annual') }}
),
totals as (
    select breakdown, fiscal_year,
           sum(adopted_amount) as adopted, sum(modified_amount) as modified,
           sum(share_of_city_budget) as share, sum(contribution_to_city_growth) as contribution
    from parts
    group by breakdown, fiscal_year
)
select t.*, c.adopted_amount, c.modified_amount
from totals t
join {{ ref('rpt_city_budget_annual') }} c on c.fiscal_year = t.fiscal_year
where t.adopted is distinct from c.adopted_amount
   or t.modified is distinct from c.modified_amount
   or abs(t.share - 1) > 0.000001
   or abs(t.contribution - 1) > 0.000001
