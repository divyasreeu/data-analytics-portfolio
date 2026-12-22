{# Single definition of every business metric. Reporting models call these, and
   dashboards read the reporting models, so a definition only ever changes here. #}

{# Ratio that returns NULL, not an error or infinity, when the denominator is 0 or missing. #}
{% macro safe_divide(numerator, denominator) -%}
    CAST({{ numerator }} AS DOUBLE) / nullif(CAST({{ denominator }} AS DOUBLE), 0)
{%- endmacro %}

{# Modified minus adopted. NULL until the City publishes a modified budget for that year. #}
{% macro budget_variance(modified, adopted) -%}
    ({{ modified }} - {{ adopted }})
{%- endmacro %}

{% macro budget_variance_pct(modified, adopted) -%}
    {{ safe_divide(budget_variance(modified, adopted), adopted) }}
{%- endmacro %}

{# Growth from a zero or missing prior year is undefined, so it is NULL. #}
{% macro yoy_growth_pct(current, prior) -%}
    {{ safe_divide('(' ~ current ~ ' - ' ~ prior ~ ')', prior) }}
{%- endmacro %}

{# All annual metrics for one breakdown of the budget (agency, object class, ...).

   A row is built for every member in every year before looking back a year. Without that,
   a member missing in one year would be compared with the wrong year, and members that
   disappear would be left out of the total change. #}
{% macro annual_metrics_by(key, dimension) %}
with annual as (
    select
        fiscal_year,
        {{ key }},
        sum(adopted_amount)  as adopted_amount,
        sum(modified_amount) as modified_amount
    from {{ ref('fact_budget_annual') }}
    where not is_intra_city
    group by fiscal_year, {{ key }}
),

city as (
    select * from {{ ref('rpt_city_budget_annual') }}
),

spine as (
    select
        city.fiscal_year,
        d.{{ key }},
        coalesce(annual.adopted_amount, 0) as adopted_amount,
        case when city.modified_amount is not null
             then coalesce(annual.modified_amount, 0) end as modified_amount,
        city.adopted_amount        as city_adopted_amount,
        city.adopted_change_amount as city_adopted_change_amount
    from city
    cross join {{ dimension }} d
    left join annual
        on annual.fiscal_year = city.fiscal_year
       and annual.{{ key }} = d.{{ key }}
),

with_prior as (
    select
        *,
        lag(adopted_amount) over (partition by {{ key }} order by fiscal_year) as prior_year_adopted_amount
    from spine
)

select
    fiscal_year,
    {{ key }},
    adopted_amount,
    modified_amount,
    {{ budget_variance('modified_amount', 'adopted_amount') }}     as budget_variance_amount,
    {{ budget_variance_pct('modified_amount', 'adopted_amount') }} as budget_variance_pct,
    prior_year_adopted_amount,
    adopted_amount - prior_year_adopted_amount                     as adopted_change_amount,
    {{ yoy_growth_pct('adopted_amount', 'prior_year_adopted_amount') }} as adopted_yoy_growth_pct,
    {{ safe_divide('adopted_amount', 'city_adopted_amount') }}     as share_of_city_budget,
    {{ safe_divide('(adopted_amount - prior_year_adopted_amount)', 'city_adopted_change_amount') }}
                                                                   as contribution_to_city_growth
from with_prior
where adopted_amount <> 0
   or coalesce(modified_amount, 0) <> 0
   or coalesce(prior_year_adopted_amount, 0) <> 0
{% endmacro %}
