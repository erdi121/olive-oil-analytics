-- The joins to prices, currencies and customer versions must keep exactly one row per line.
select lines.sales_line_id, count(sales.sales_line_id) as rows_in_mart
from {{ ref('stg_accounting__sales_lines') }} as lines
left join {{ ref('fct_sales') }} as sales using (sales_line_id)
group by lines.sales_line_id
having count(sales.sales_line_id) != 1
