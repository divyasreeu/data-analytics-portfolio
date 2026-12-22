-- One row per fiscal year and agency, net of intra-city transfers.
with metrics as (
    {{ annual_metrics_by('agency_number', ref('dim_agency')) }}
)

select a.agency_short_name as agency, a.agency_name, a.service_area, m.*
from metrics m
join {{ ref('dim_agency') }} a on a.agency_number = m.agency_number
