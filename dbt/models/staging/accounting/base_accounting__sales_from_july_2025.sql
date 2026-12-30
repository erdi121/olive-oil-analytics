-- Second layout, after the upgrade: English headers, decimal points, ISO dates.
select
    invoice_no,
    cast(line_no as integer) as line_no,
    cast(invoice_date as date) as invoice_date,
    customer_code,
    country as country_text,
    item_code as product_text,
    cast(qty_ordered as integer) as units_ordered,
    cast(qty as integer) as units,
    cast(unit_price as decimal(18, 2)) as unit_price,
    coalesce(cast(discount_pct as decimal(18, 2)), 0) as discount_pct,
    cast(net_amount as decimal(18, 2)) as net_amount,
    currency,
    _source_file
from {{ source('accounting', 'sales_from_july_2025') }}
