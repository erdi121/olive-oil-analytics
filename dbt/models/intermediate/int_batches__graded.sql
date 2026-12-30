-- One row per pressing batch with its olives, waiting time, lab result and grade.
with olives as (
    select
        pressed.batch_no,
        min(groves.variety) as variety,
        count(distinct groves.variety) as varieties,
        sum(pressed.net_kg) as olives_kg,
        -- Heavier deliveries count more. Deliveries without a usable picking time are left out.
        sum(pressed.net_kg * pressed.hours_to_press)
            / sum(pressed.net_kg) filter (where pressed.hours_to_press is not null) as hours_to_press
    from {{ ref('int_deliveries__pressed') }} as pressed
    inner join {{ ref('stg_production__groves') }} as groves using (grove_code)
    where pressed.batch_no is not null
    group by pressed.batch_no
)

select
    batches.batch_no,
    batches.started_at,
    batches.finished_at,
    {{ crop_year('batches.started_at') }} as crop_year,
    olives.variety,
    olives.varieties,
    olives.olives_kg,
    round(olives.hours_to_press, 1) as hours_to_press,
    batches.malaxing_temp_c,
    batches.malaxing_minutes,
    batches.oil_litres,
    round(batches.oil_litres * 0.916, 1) as oil_kg,
    lab.acidity_pct,
    lab.peroxide_meq,
    lab.polyphenols_mg_kg,
    {{ oil_grade('lab.acidity_pct', 'lab.peroxide_meq') }} as oil_grade,
    coalesce(lab.had_decimal_slip, false) as had_decimal_slip
from {{ ref('stg_production__batches') }} as batches
inner join olives using (batch_no)
left join {{ ref('stg_production__lab_results') }} as lab using (batch_no)
