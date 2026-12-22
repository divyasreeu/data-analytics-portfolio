-- Budget by stage and agency for Tableau. Net of intra-city.
select
    c.fiscal_year,
    y.fy_label,
    p.budget_stage,
    p.budget_stage_order,
    c.publication_date,
    a.agency_short_name as agency,
    a.service_area,
    cast(sum(c.plan_amount) as decimal(18,2))    as plan_amount,
    cast(sum(c.plan_positions) as decimal(18,2)) as plan_positions
from {{ ref('fact_budget_cycle') }} c
join {{ ref('dim_publication') }} p on p.publication_date = c.publication_date
join {{ ref('dim_fiscal_year') }} y on y.fiscal_year = c.fiscal_year
join {{ ref('dim_agency') }} a on a.agency_number = c.agency_number
where not c.is_intra_city
group by c.fiscal_year, y.fy_label, p.budget_stage, p.budget_stage_order,
         c.publication_date, a.agency_short_name, a.service_area
