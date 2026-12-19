-- One row per region and month. Feeds the dashboard trend lines and the battery question.
--
-- battery_spread_aud_mwh: evening peak price minus midday solar price. A home battery
-- charges at midday and discharges in the evening, so this spread is (roughly) what each
-- MWh it shifts is worth. If batteries are flattening the curve, this number should shrink.
with slots as (
    select * from {{ ref('int_price_demand_30min') }}
)

select
    region,
    month_start,
    year(month_start)                                                          as year,
    round(avg(price_aud_mwh), 2)                                               as time_weighted_avg_price,
    round(100 * sum(minutes_zero_or_negative) / sum(minutes_covered), 2)
                                                                               as pct_time_zero_or_negative,
    round(avg(case when hour_of_day in ({{ var('solar_soak_hours') | join(', ') }})
                   then price_aud_mwh end), 2)                                 as midday_avg_price,
    round(avg(case when hour_of_day in ({{ var('evening_peak_hours') | join(', ') }})
                   then price_aud_mwh end), 2)                                 as evening_avg_price,
    round(avg(case when hour_of_day in ({{ var('evening_peak_hours') | join(', ') }})
                   then price_aud_mwh end)
        - avg(case when hour_of_day in ({{ var('solar_soak_hours') | join(', ') }})
                   then price_aud_mwh end), 2)                                 as battery_spread_aud_mwh,
    round(avg(demand_mw), 0)                                                   as avg_demand_mw,
    round(max(price_aud_mwh), 2)                                               as max_price_30min,
    round(max(max_price_5min), 2)                                              as max_price_5min,
    count(*)                                                                   as slots
from slots
group by region, month_start
