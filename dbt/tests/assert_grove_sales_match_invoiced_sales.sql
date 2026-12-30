-- Following the bottles back to the groves must not create or lose money.
select *
from (
    select
        (select sum(net_sales_eur) from {{ ref('fct_grove_sales') }}) as by_grove,
        (
            select sum(net_sales_eur) from {{ ref('fct_sales') }}
            where document_type = 'Invoice'
        ) as invoiced
)
where abs(by_grove - invoiced) > 0.0002 * invoiced
