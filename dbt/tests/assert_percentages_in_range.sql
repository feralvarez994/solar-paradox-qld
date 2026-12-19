-- Percentages must be between 0 and 100.
select region, year, pct_time_zero_or_negative
from {{ ref('gold_price_yearly') }}
where pct_time_zero_or_negative < 0 or pct_time_zero_or_negative > 100
