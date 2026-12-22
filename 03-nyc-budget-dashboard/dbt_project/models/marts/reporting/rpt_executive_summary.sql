-- Top 10 answers to each of the three executive questions, ranked by size of change
-- in either direction. Feeds the dashboard's summary page.
with latest as (
    select
        max(fiscal_year) as adopted_fy,
        max(case when modified_amount is not null then fiscal_year end) as modified_fy
    from {{ ref('rpt_city_budget_annual') }}
),

answers as (
    select 'agency_change' as question_id, r.fiscal_year, r.agency as item,
           r.adopted_change_amount as change_amount, r.adopted_yoy_growth_pct as change_pct,
           r.contribution_to_city_growth
    from {{ ref('rpt_agency_budget_annual') }} r
    join latest on r.fiscal_year = latest.adopted_fy

    union all

    select 'category_change', r.fiscal_year, r.object_class,
           r.adopted_change_amount, r.adopted_yoy_growth_pct, r.contribution_to_city_growth
    from {{ ref('rpt_category_budget_annual') }} r
    join latest on r.fiscal_year = latest.adopted_fy

    union all

    select 'midyear_variance', r.fiscal_year, r.agency,
           r.budget_variance_amount, r.budget_variance_pct, cast(null as double)
    from {{ ref('rpt_agency_budget_annual') }} r
    join latest on r.fiscal_year = latest.modified_fy
),

ranked as (
    select *,
           row_number() over (partition by question_id order by abs(change_amount) desc, item) as item_rank
    from answers
    where change_amount <> 0
)

select
    question_id,
    case question_id
        when 'agency_change'    then 'Which agencies had the largest budget changes?'
        when 'category_change'  then 'Which expenditure categories drove growth?'
        when 'midyear_variance' then 'Where did modified differ most from adopted?'
    end as question,
    fiscal_year, item_rank, item, change_amount, change_pct, contribution_to_city_growth
from ranked
where item_rank <= 10
