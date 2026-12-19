-- The duck curve: average price for each hour of the day, one curve per year.
-- Plot hour_of_day on the x axis, time_weighted_avg_price on the y axis, one line per year,
-- and you can watch the midday "belly" sink as rooftop solar grows.
--
-- Built on the 30-minute grain, so every slot weighs the same in every year.
select
    region,
    year,
    hour_of_day,
    count(*)                                                     as slots,
    round(avg(price_aud_mwh), 2)                                 as time_weighted_avg_price,
    round(percentile_approx(price_aud_mwh, 0.5), 2)              as median_price,
    round(100 * sum(minutes_zero_or_negative) / sum(minutes_covered), 2)
                                                                 as pct_time_zero_or_negative,
    round(avg(demand_mw), 0)                                     as avg_demand_mw
from {{ ref('int_price_demand_30min') }}
group by region, year, hour_of_day
