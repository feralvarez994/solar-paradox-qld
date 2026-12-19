-- A singular test: dbt runs this query and fails if it returns any rows.
-- Each region and year must appear exactly once in the yearly table.
select region, year, count(*) as rows_found
from {{ ref('gold_price_yearly') }}
group by region, year
having count(*) > 1
