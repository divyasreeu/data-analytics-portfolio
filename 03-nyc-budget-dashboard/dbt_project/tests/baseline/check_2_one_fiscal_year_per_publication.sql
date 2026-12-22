select publication_date, count(distinct fiscal_year) as n_years
from {{ ref('stg_expense_budget') }}
group by publication_date
having count(distinct fiscal_year) <> 1
