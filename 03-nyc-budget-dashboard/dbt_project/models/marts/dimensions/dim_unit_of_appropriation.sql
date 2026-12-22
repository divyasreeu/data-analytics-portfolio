-- Unit of appropriation: the legal level at which the City Council appropriates money.
with ranked as (
    select
        ua_key, agency_number, ua_number, ua_name, ps_otps_code,
        row_number() over (partition by ua_key
                           order by publication_date desc, ua_name, ps_otps_code) as rn
    from {{ ref('stg_expense_budget') }}
)

select
    ua_key,
    agency_number,
    ua_number,
    ua_name,
    ps_otps_code,
    case ps_otps_code when 'P' then 'Personal Services'
                      when 'O' then 'Other Than Personal Services'
                      else 'Unknown' end as ps_otps
from ranked
where rn = 1
