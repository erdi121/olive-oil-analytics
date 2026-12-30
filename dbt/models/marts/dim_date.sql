with days as (
    select unnest(generate_series(date '2023-01-01', date '2027-12-31', interval 1 day))::date as date_day
)

select
    date_day,
    year(date_day) as year,
    quarter(date_day) as quarter,
    month(date_day) as month_number,
    strftime(date_day, '%b') as month_name,
    date_trunc('month', date_day)::date as month_start,
    strftime(date_day, '%Y-%m') as year_month,
    isodow(date_day) as weekday_number,
    {{ crop_year('date_day') }} as crop_year,
    -- October is the first month of the crop year.
    (month(date_day) + 2) % 12 + 1 as crop_month_number
from days
