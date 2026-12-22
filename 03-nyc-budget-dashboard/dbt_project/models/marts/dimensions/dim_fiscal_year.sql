-- NYC fiscal year N runs July 1 (N-1) to June 30 (N).
with years as (
    select fiscal_year from {{ ref('stg_expense_budget') }}
    union
    select fiscal_year - 1 from {{ ref('stg_expense_budget') }}  -- prior-year columns reach one year back
)

select
    fiscal_year,
    'FY' || right(cast(fiscal_year as string), 2) as fy_label,
    make_date(fiscal_year - 1, 7, 1)              as fy_start_date,
    make_date(fiscal_year, 6, 30)                 as fy_end_date
from years
