{{ config(severity = 'warn') }}
-- A count that is more than 1% away from the books needs a second look.
select *
from {{ ref('fct_stock_month_end') }}
where book_litres > 100 and abs(counted_litres - book_litres) > 0.01 * book_litres
