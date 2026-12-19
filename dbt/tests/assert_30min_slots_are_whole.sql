-- Every 30-minute slot must be built from either one 30-minute row or six 5-minute rows.
-- Anything else means intervals are missing or duplicated upstream.
select region, slot_start, source_intervals, minutes_covered
from {{ ref('int_price_demand_30min') }}
where minutes_covered <> 30
   or source_intervals not in (1, 6)
