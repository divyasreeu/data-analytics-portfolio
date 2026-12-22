-- Agencies are keyed on number because names change (866 Consumer Affairs became Consumer &
-- Worker Protection). The latest name wins (a type 1 slowly changing dimension).
with ranked as (
    select
        agency_number,
        agency_name,
        row_number() over (partition by agency_number
                           order by publication_date desc, agency_name) as rn
    from {{ ref('stg_expense_budget') }}
)

select
    l.agency_number,
    l.agency_name,
    coalesce(s.agency_short_name, l.agency_name) as agency_short_name,
    coalesce(s.service_area,
             case when l.agency_name like '%COMMUNITY BOARD%' then 'Community Boards' end,
             'Other')                            as service_area
from ranked l
left join {{ ref('agency_service_area') }} s on s.agency_number = l.agency_number
where l.rn = 1
