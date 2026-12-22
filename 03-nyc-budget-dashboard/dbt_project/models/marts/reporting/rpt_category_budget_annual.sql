-- One row per fiscal year and object class (expenditure category), net of intra-city transfers.
with metrics as (
    {{ annual_metrics_by('object_class_number', ref('dim_object_class')) }}
)

select o.object_class_name as object_class, m.*
from metrics m
join {{ ref('dim_object_class') }} o on o.object_class_number = m.object_class_number
