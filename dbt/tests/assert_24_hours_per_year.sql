-- The duck curve needs all 24 hours for every year.
select region, year, count(*) as hours_found
from {{ ref('gold_duck_curve') }}
group by region, year
having count(*) <> 24
