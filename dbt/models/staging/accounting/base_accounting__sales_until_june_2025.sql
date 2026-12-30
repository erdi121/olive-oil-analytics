-- First layout: Albanian headers, decimal commas, dates as day.month.year.
select
    "Nr. fature" as invoice_no,
    cast("Rreshti" as integer) as line_no,
    strptime("Data", '%d.%m.%Y')::date as invoice_date,
    "Kodi i klientit" as customer_code,
    "Shteti" as country_text,
    "Kodi i artikullit" as product_text,
    cast("Sasia e porositur" as integer) as units_ordered,
    cast("Sasia" as integer) as units,
    {{ albanian_number('"Çmimi"') }} as unit_price,
    coalesce({{ albanian_number('"Zbritja %"') }}, 0) as discount_pct,
    {{ albanian_number('"Vlera pa TVSH"') }} as net_amount,
    "Monedha" as currency,
    _source_file
from {{ source('accounting', 'sales_until_june_2025') }}
