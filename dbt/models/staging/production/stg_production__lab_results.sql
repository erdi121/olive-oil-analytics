-- Olive oil never reaches 10% acidity, so 38 means that 0.38 was typed without the point.
with source as (
    select
        batch_no,
        cast(tested_on as date) as tested_on,
        cast(acidity_pct as double) as acidity_pct,
        cast(peroxide_meq as double) as peroxide_meq,
        cast(polyphenols_mg_kg as integer) as polyphenols_mg_kg
    from {{ source('production', 'lab_results') }}
)

select
    batch_no,
    tested_on,
    round(if(acidity_pct > 10, acidity_pct / 100, acidity_pct), 2) as acidity_pct,
    peroxide_meq,
    polyphenols_mg_kg,
    acidity_pct > 10 as had_decimal_slip
from source
