select
    batch_no,
    started_at::date as pressed_date,
    crop_year,
    variety,
    olives_kg,
    oil_litres,
    oil_kg,
    round(100 * oil_kg / olives_kg, 2) as oil_yield_pct,
    hours_to_press,
    case
        when hours_to_press < 12 then 'Under 12 h'
        when hours_to_press < 24 then '12 to 24 h'
        when hours_to_press < 36 then '24 to 36 h'
        when hours_to_press < 48 then '36 to 48 h'
        when hours_to_press >= 48 then 'Over 48 h'
    end as waiting_time,
    least(floor(hours_to_press / 12), 4)::integer + 1 as waiting_time_order,
    malaxing_temp_c,
    malaxing_minutes,
    acidity_pct,
    peroxide_meq,
    polyphenols_mg_kg,
    oil_grade
from {{ ref('int_batches__graded') }}
