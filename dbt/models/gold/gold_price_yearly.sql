-- One row per region and year: the headline numbers of the project.
--
-- The fix for 2021: silver mixes 30-minute rows (Jan-Sep) and 5-minute rows (Oct-Dec).
-- A plain avg() counts rows, so Oct-Dec weighed twice as much as the nine months before.
-- Here every average is weighted by interval_minutes, so it counts time, not rows.
-- row_avg_price_naive is kept on purpose, to show the size of the correction.
with intervals as (
    select * from {{ ref('stg_price_demand') }}
),

time_weighted as (
    select
        region,
        year,
        sum(interval_minutes) / 60.0                                              as hours_covered,
        sum(price_aud_mwh * interval_minutes) / sum(interval_minutes)             as time_weighted_avg_price,
        -- What a buyer of all the energy actually paid on average (more weight when demand is high).
        sum(price_aud_mwh * energy_mwh) / sum(energy_mwh)                         as demand_weighted_avg_price,
        avg(price_aud_mwh)                                                        as row_avg_price_naive,
        100 * sum(case when is_zero_or_negative_price then interval_minutes else 0 end)
            / sum(interval_minutes)                                               as pct_time_zero_or_negative,
        100 * sum(case when is_negative_price then interval_minutes else 0 end)
            / sum(interval_minutes)                                               as pct_time_negative,
        sum(case when is_zero_or_negative_price then interval_minutes else 0 end) / 60.0
                                                                                  as hours_zero_or_negative,
        sum(energy_mwh)                                                           as energy_mwh,
        -- Real 5-minute extremes, as AEMO publishes them today. Null before Oct 2021.
        min(case when interval_minutes = 5 then price_aud_mwh end)                as min_price_5min,
        max(case when interval_minutes = 5 then price_aud_mwh end)                as max_price_5min
    from intervals
    group by region, year
),

harmonised_extremes as (
    -- Extremes on the common 30-minute grain: comparable across every year.
    select
        region,
        year,
        min(price_aud_mwh) as min_price_30min,
        max(price_aud_mwh) as max_price_30min
    from {{ ref('int_price_demand_30min') }}
    group by region, year
)

select
    t.region,
    t.year,
    round(t.hours_covered, 1)               as hours_covered,
    round(t.time_weighted_avg_price, 2)     as time_weighted_avg_price,
    round(t.demand_weighted_avg_price, 2)   as demand_weighted_avg_price,
    round(t.row_avg_price_naive, 2)         as row_avg_price_naive,
    round(t.pct_time_zero_or_negative, 2)   as pct_time_zero_or_negative,
    round(t.pct_time_negative, 2)           as pct_time_negative,
    round(t.hours_zero_or_negative, 1)      as hours_zero_or_negative,
    round(t.energy_mwh, 0)                  as energy_mwh,
    -- Extremes on the 30-minute grain: only for comparing across all years since 2019.
    round(h.min_price_30min, 2)             as min_price_30min,
    round(h.max_price_30min, 2)             as max_price_30min,
    round(t.min_price_5min, 2)              as min_price_5min,
    round(t.max_price_5min, 2)              as max_price_5min
from time_weighted t
join harmonised_extremes h
    on t.region = h.region and t.year = h.year
