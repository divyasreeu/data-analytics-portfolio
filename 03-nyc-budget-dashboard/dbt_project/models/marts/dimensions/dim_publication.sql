-- One row per publication: a snapshot of one fiscal year's budget at one stage of the cycle,
-- Preliminary (Jan/Feb) -> Executive (Apr/May) -> Adopted (June).
with pubs as (
    select distinct publication_date, fiscal_year from {{ ref('stg_expense_budget') }}
)

select
    publication_date,
    fiscal_year,
    case when month(publication_date) between 1 and 3 then 'Preliminary'
         when month(publication_date) between 4 and 5 then 'Executive'
         else 'Adopted' end as budget_stage,
    case when month(publication_date) between 1 and 3 then 1
         when month(publication_date) between 4 and 5 then 2
         else 3 end         as budget_stage_order,
    row_number() over (partition by fiscal_year order by publication_date desc) = 1 as is_latest_for_fy
from pubs
