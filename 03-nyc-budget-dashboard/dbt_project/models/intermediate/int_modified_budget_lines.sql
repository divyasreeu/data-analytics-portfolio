-- Modified budget for fiscal year N, at budget-line level.
-- Source: current_modified_budget_amount in FY N+1's latest publication, because that column
-- always describes the previous fiscal year. The newest year has no modified budget yet.
select
    s.fiscal_year - 1                  as fiscal_year,
    s.agency_number,
    s.ua_key,
    s.object_class_number,
    s.ps_otps_code,
    s.is_intra_city,
    s.current_modified_budget_amount   as modified_amount,
    s.current_modified_budget_position as modified_positions
from {{ ref('stg_expense_budget') }} s
join {{ ref('dim_publication') }} p on p.publication_date = s.publication_date
where p.is_latest_for_fy
