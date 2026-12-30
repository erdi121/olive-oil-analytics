-- Net sales in the mart, turned back into invoice currency, must equal the exported amounts.
with mart as (
    select
        date_trunc('month', sales.invoice_date) as month_start,
        sum(sales.net_sales_eur * fx.units_per_eur) as amount
    from {{ ref('fct_sales') }} as sales
    inner join {{ ref('stg_accounting__sales_lines') }} as lines using (sales_line_id)
    inner join {{ ref('stg_reference__fx_rates') }} as fx
        on
            lines.currency = fx.currency
            and date_trunc('month', sales.invoice_date) = fx.month_start
    group by 1
),

exports as (
    select date_trunc('month', invoice_date) as month_start, sum(net_amount) as amount
    from (
        select distinct invoice_no, line_no, invoice_date, customer_code, net_amount
        from {{ ref('base_accounting__sales_until_june_2025') }}
        union
        select distinct invoice_no, line_no, invoice_date, customer_code, net_amount
        from {{ ref('base_accounting__sales_from_july_2025') }}
    )
    where customer_code != 'TEST'
    group by 1
)

select *
from mart
full outer join exports using (month_start)
where abs(coalesce(mart.amount, 0) - coalesce(exports.amount, 0)) > 0.0005 * abs(exports.amount)
