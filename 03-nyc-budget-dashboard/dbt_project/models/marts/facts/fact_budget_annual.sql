-- Grain: fiscal year x agency x unit of appropriation x object class x PS/OTPS x intra-city flag.
-- Adopted and modified lines are stacked and then summed. Joining them instead would repeat
-- dollars wherever one side has more lines than the other.
with stacked as (
    select
        fiscal_year, agency_number, ua_key, object_class_number, ps_otps_code, is_intra_city,
        adopted_amount,
        adopted_positions,
        cast(null as decimal(18,2)) as modified_amount,
        cast(null as decimal(18,2)) as modified_positions
    from {{ ref('int_adopted_budget_lines') }}

    union all

    select
        fiscal_year, agency_number, ua_key, object_class_number, ps_otps_code, is_intra_city,
        cast(null as decimal(18,2)),
        cast(null as decimal(18,2)),
        modified_amount,
        modified_positions
    from {{ ref('int_modified_budget_lines') }}
)

select
    fiscal_year,
    agency_number,
    ua_key,
    object_class_number,
    ps_otps_code,
    is_intra_city,
    cast(sum(adopted_amount) as decimal(18,2))     as adopted_amount,   -- stays NULL when there is no source line
    cast(sum(modified_amount) as decimal(18,2))    as modified_amount,
    cast(sum(adopted_positions) as decimal(18,2))  as adopted_positions,
    cast(sum(modified_positions) as decimal(18,2)) as modified_positions
from stacked
group by fiscal_year, agency_number, ua_key, object_class_number, ps_otps_code, is_intra_city
having coalesce(sum(adopted_amount), 0) <> 0
    or coalesce(sum(modified_amount), 0) <> 0
    or coalesce(sum(adopted_positions), 0) <> 0
    or coalesce(sum(modified_positions), 0) <> 0
