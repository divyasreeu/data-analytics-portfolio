-- Star schema flattened for Tableau, so the workbook needs no joins. Net of intra-city.
select
    f.fiscal_year,
    y.fy_label,
    a.agency_number,
    a.agency_short_name as agency,
    a.agency_name,
    a.service_area,
    u.ua_name           as unit_of_appropriation,
    case f.ps_otps_code when 'P' then 'Personal Services'
                        else 'Other Than Personal Services' end as ps_otps,
    o.object_class_name as object_class,
    f.adopted_amount,
    f.modified_amount,
    f.adopted_positions,
    f.modified_positions
from {{ ref('fact_budget_annual') }} f
join {{ ref('dim_fiscal_year') }} y on y.fiscal_year = f.fiscal_year
join {{ ref('dim_agency') }} a on a.agency_number = f.agency_number
join {{ ref('dim_unit_of_appropriation') }} u on u.ua_key = f.ua_key
join {{ ref('dim_object_class') }} o on o.object_class_number = f.object_class_number
where not f.is_intra_city
