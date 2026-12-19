-- Harmonised grain: every interval rolled up to a 30-minute slot.
--
-- Why: before Oct 2021 AEMO published one price per 30 minutes (the average of six
-- 5-minute prices). After, it publishes every 5 minutes. A 5-minute price can spike far
-- higher than a 30-minute average, so comparing max prices across years is unfair.
-- Averaging the six 5-minute prices back into a 30-minute slot puts every year on the
-- same footing. Old rows are already 30 minutes, so they pass through unchanged.
with intervals as (
    select
        *,
        -- Round interval_start down to the half hour (1800 seconds).
        timestamp_seconds(floor(unix_timestamp(interval_start) / 1800) * 1800) as slot_start
    from {{ ref('stg_price_demand') }}
)

select
    region,
    slot_start,
    slot_start + interval 30 minutes        as slot_end,
    min(trading_date)                       as trading_date,
    min(year)                               as year,
    min(month_start)                        as month_start,
    min(hour_of_day)                        as hour_of_day,
    -- Within one slot all intervals have the same length, so a plain average is time-weighted.
    avg(price_aud_mwh)                      as price_aud_mwh,
    -- Highest 5-minute price inside the slot (null for old 30-minute rows).
    max(case when interval_minutes = 5 then price_aud_mwh end) as max_price_5min,
    avg(demand_mw)                          as demand_mw,
    sum(energy_mwh)                         as energy_mwh,
    sum(interval_minutes)                   as minutes_covered,
    -- Free/negative time is counted on the ORIGINAL intervals, before averaging.
    -- Averaging first would hide a 5-minute dip to -$50 inside a +$80 half hour.
    sum(case when is_zero_or_negative_price then interval_minutes else 0 end) as minutes_zero_or_negative,
    sum(case when is_negative_price then interval_minutes else 0 end)         as minutes_negative,
    count(*)                                as source_intervals
from intervals
group by region, slot_start
