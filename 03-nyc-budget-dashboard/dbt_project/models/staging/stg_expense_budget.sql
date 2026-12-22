-- Type-cast and clean the raw extract. Raw columns are all text so codes such as
-- agency '056' keep their leading zeros; older publications drop them, so pad them back.
-- No rows are removed here. One row = one budget line in one publication.
with source as (
    select * from {{ source('bronze', 'raw_expense_budget') }}
)

select
    {{ parse_yyyymmdd('trim(publication_date)') }}                  as publication_date,
    cast(fiscal_year as int)                                        as fiscal_year,
    lpad(trim(agency_number), 3, '0')                               as agency_number,
    upper(trim(agency_name))                                        as agency_name,
    lpad(trim(unit_appropriation_number), 3, '0')                   as ua_number,
    lpad(trim(agency_number), 3, '0') || '-' ||
        lpad(trim(unit_appropriation_number), 3, '0')               as ua_key,
    trim(unit_appropriation_name)                                   as ua_name,
    trim(budget_code_number)                                        as budget_code_number,
    trim(budget_code_name)                                          as budget_code_name,
    -- A few lines are published with no object class. Give them an explicit member so
    -- their dollars survive a join to dim_object_class.
    coalesce(lpad(nullif(trim(object_class_number), ''), 2, '0'),
             '{{ var("unspecified_code") }}')                       as object_class_number,
    coalesce(nullif(trim(object_class_name), ''), 'UNSPECIFIED')    as object_class_name,
    trim(object_code)                                               as object_code,
    trim(object_code_name)                                          as object_code_name,
    nullif(trim(intra_city_purchase_code), '')                      as intra_city_purchase_code,
    -- One agency paying another. Flagged so city-wide totals do not count it twice.
    nullif(trim(intra_city_purchase_code), '') is not null          as is_intra_city,
    trim(responsibility_center_code)                                as responsibility_center_code,
    trim(responsibility_center_name)                                as responsibility_center_name,
    upper(trim(personal_service_other_than_personal_service_indicator)) as ps_otps_code,
    coalesce(upper(trim(financial_plan_savings_flag)) = 'Y', false) as is_savings_line,
    -- Blank measures mean "nothing budgeted", so they become 0.
    coalesce(try_cast(adopted_budget_amount            as decimal(18,2)), 0) as adopted_budget_amount,
    coalesce(try_cast(current_modified_budget_amount   as decimal(18,2)), 0) as current_modified_budget_amount,
    coalesce(try_cast(financial_plan_amount            as decimal(18,2)), 0) as financial_plan_amount,
    coalesce(try_cast(adopted_budget_position          as decimal(18,2)), 0) as adopted_budget_position,
    coalesce(try_cast(current_modified_budget_position as decimal(18,2)), 0) as current_modified_budget_position,
    coalesce(try_cast(financial_plan_position          as decimal(18,2)), 0) as financial_plan_position,
    coalesce(try_cast(financial_plan_number_of_contracts as int), 0)         as financial_plan_number_of_contracts
from source
