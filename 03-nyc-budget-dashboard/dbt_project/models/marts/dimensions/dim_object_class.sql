-- Expenditure category. Includes an UNSPECIFIED member for lines published without one.
with ranked as (
    select
        object_class_number, object_class_name,
        row_number() over (partition by object_class_number
                           order by publication_date desc, object_class_name) as rn
    from {{ ref('stg_expense_budget') }}
)

select object_class_number, object_class_name
from ranked
where rn = 1
