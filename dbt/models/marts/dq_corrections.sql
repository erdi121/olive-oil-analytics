-- What the pipeline corrected or excluded, and by which rule. Shown on the dashboard.
with exported as (
    select invoice_no, line_no, customer_code
    from {{ ref('base_accounting__sales_until_june_2025') }}
    union all
    select invoice_no, line_no, customer_code
    from {{ ref('base_accounting__sales_from_july_2025') }}
)

select
    'sales_lines_exported_twice' as check_name,
    'Sales lines exported twice' as problem,
    'Keep the line from the newest file' as rule,
    count(*) - count(distinct (invoice_no, line_no)) as rows_affected
from exported
union all
select
    'test_invoice_lines',
    'Test invoices',
    'Leave out customer TEST',
    count(*) filter (where customer_code = 'TEST')
from exported
union all
select
    'product_codes_corrected',
    'Product codes typed differently',
    'Trim, upper case, hyphen instead of space',
    count(*) filter (where product_text != sku)
from {{ ref('stg_accounting__sales_lines') }}
union all
select
    'country_spellings_corrected',
    'Countries in other spellings',
    'Look the spelling up in a mapping table',
    count(*) filter (
        where country_text not in (
            'Shqipëri', 'Kosovë', 'Maqedonia e Veriut', 'Itali', 'Gjermani', 'Austri', 'Zvicër',
            'Mbretëria e Bashkuar', 'SHBA', 'Japoni', 'Albania', 'Kosovo', 'North Macedonia',
            'Italy', 'Germany', 'Austria', 'Switzerland', 'United Kingdom', 'United States', 'Japan'
        )
    )
from {{ ref('stg_accounting__sales_lines') }}
union all
select
    'deliveries_weighed_in_tonnes',
    'Deliveries weighed in tonnes',
    'Below 20, multiply by 1,000',
    count(*) filter (where was_weighed_in_tonnes)
from {{ ref('stg_production__deliveries') }}
union all
select
    'deliveries_with_impossible_harvest_time',
    'Olives picked after they arrived',
    'Do not use the picking time',
    count(*) filter (where had_impossible_harvest_time)
from {{ ref('stg_production__deliveries') }}
union all
select
    'lab_acidity_decimal_slips',
    'Acidity typed without the decimal point',
    'Above 10%, divide by 100',
    count(*) filter (where had_decimal_slip)
from {{ ref('stg_production__lab_results') }}
union all
select
    'lab_results_missing',
    'Batches without a lab result',
    'Grade shown as Not tested',
    count(*) filter (where oil_grade = 'Not tested')
from {{ ref('fct_batches') }}
