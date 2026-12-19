-- Staging: a thin, renamed view over silver. Every other model reads from here,
-- so if silver changes we only fix one place.
select
    region,
    interval_start,
    interval_end,
    interval_minutes,
    trading_date,
    year(trading_date)                       as year,
    cast(date_trunc('month', trading_date) as date) as month_start,
    hour_of_day,
    demand_mw,
    energy_mwh,
    price_aud_mwh,
    price_aud_mwh <= {{ var('free_price_threshold') }} as is_zero_or_negative_price,
    price_aud_mwh < 0                        as is_negative_price
from {{ source('solar_paradox', 'silver_price_demand') }}
