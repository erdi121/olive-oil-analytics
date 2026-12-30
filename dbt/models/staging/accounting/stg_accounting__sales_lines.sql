-- One row per invoice line, from both layouts of the accounting export.
with exported as (
    select * from {{ ref('base_accounting__sales_until_june_2025') }}
    union all
    select * from {{ ref('base_accounting__sales_from_july_2025') }}
),

-- Some files repeat the last days of the month before. The newest file wins.
without_repeats as (
    select *
    from exported
    qualify row_number() over (
        partition by invoice_no, line_no
        order by _source_file desc
    ) = 1
)

select
    lines.invoice_no || '-' || lines.line_no as sales_line_id,
    lines.invoice_no,
    lines.line_no,
    if(lines.invoice_no like 'KN-%', 'Credit note', 'Invoice') as document_type,
    lines.invoice_date,
    lines.customer_code,
    countries.country_code,
    {{ clean_product_code('lines.product_text') }} as sku,
    lines.units_ordered,
    lines.units,
    lines.unit_price,
    lines.discount_pct,
    lines.net_amount,
    lines.currency,
    lines.country_text,
    lines.product_text,
    lines._source_file
from without_repeats as lines
left join {{ ref('country_spellings') }} as countries
    on lower(trim(lines.country_text)) = countries.spelling
where lines.customer_code != 'TEST'
