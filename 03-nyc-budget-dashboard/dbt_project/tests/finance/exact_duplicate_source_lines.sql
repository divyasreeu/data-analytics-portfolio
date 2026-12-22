-- Warning only. Identical lines in one publication may be real (the City publishes no line
-- id), and removing them would break reconciliation, so they are reported and kept.
{{ config(severity='warn') }}
select publication_date, agency_number, ua_number, budget_code_number, object_class_number, object_code,
       intra_city_purchase_code, responsibility_center_code, is_savings_line,
       financial_plan_amount, adopted_budget_amount, current_modified_budget_amount,
       count(*) as n_copies
from {{ ref('stg_expense_budget') }}
where financial_plan_amount <> 0 or adopted_budget_amount <> 0 or current_modified_budget_amount <> 0
group by publication_date, agency_number, ua_number, budget_code_number, object_class_number, object_code,
         intra_city_purchase_code, responsibility_center_code, is_savings_line,
         financial_plan_amount, adopted_budget_amount, current_modified_budget_amount
having count(*) > 1
