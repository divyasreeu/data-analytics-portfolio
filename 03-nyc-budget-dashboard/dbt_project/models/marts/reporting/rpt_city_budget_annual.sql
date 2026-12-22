-- One row per fiscal year, city-wide, net of intra-city transfers.
with annual as (
    select
        fiscal_year,
        cast(sum(adopted_amount) as decimal(18,2))  as adopted_amount,
        cast(sum(modified_amount) as decimal(18,2)) as modified_amount,
        cast(sum(case when ps_otps_code = 'P' then adopted_amount end) as decimal(18,2)) as adopted_ps_amount,
        cast(sum(adopted_positions) as decimal(18,2)) as adopted_positions
    from {{ ref('fact_budget_annual') }}
    where not is_intra_city
    group by fiscal_year
),

with_prior as (
    select *, lag(adopted_amount) over (order by fiscal_year) as prior_year_adopted_amount
    from annual
)

select
    fiscal_year,
    adopted_amount,
    modified_amount,
    {{ budget_variance('modified_amount', 'adopted_amount') }}          as budget_variance_amount,
    {{ budget_variance_pct('modified_amount', 'adopted_amount') }}      as budget_variance_pct,
    prior_year_adopted_amount,
    adopted_amount - prior_year_adopted_amount                          as adopted_change_amount,
    {{ yoy_growth_pct('adopted_amount', 'prior_year_adopted_amount') }} as adopted_yoy_growth_pct,
    {{ safe_divide('adopted_ps_amount', 'adopted_amount') }}            as personal_services_share,
    adopted_positions
from with_prior
