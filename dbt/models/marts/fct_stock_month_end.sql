-- Periodic snapshot: what was counted at month end next to what the books say.
-- Stock may be added up over tanks and products, but never over months.
with counts as (
    select * from {{ ref('stg_production__stock_counts') }}
),

tanks as (
    select
        counts.counted_on,
        'Tank' as stock_type,
        counts.item as tank_code,
        null as sku,
        tanks.oil_type,
        counts.quantity as counted_litres,
        coalesce(sum(movements.litres), 0) as book_litres
    from counts
    inner join {{ ref('stg_production__tanks') }} as tanks on counts.item = tanks.tank_code
    left join {{ ref('stg_production__tank_movements') }} as movements
        on
            counts.item = movements.tank_code
            and movements.moved_at < counts.counted_on + interval 1 day
    where counts.stock_type = 'Tank'
    group by all
),

bottled as (
    select sku, bottled_at::date as moved_on, units from {{ ref('stg_production__lots') }}
    union all
    select sku, shipped_on, -units from {{ ref('stg_production__shipments') }}
),

products as (
    select
        counts.counted_on,
        'Bottled' as stock_type,
        null as tank_code,
        counts.item as sku,
        products.oil_type,
        counts.quantity * products.litres_per_unit as counted_litres,
        coalesce(sum(bottled.units * products.litres_per_unit), 0) as book_litres
    from counts
    inner join {{ ref('stg_production__products') }} as products on counts.item = products.sku
    left join bottled
        on
            counts.item = bottled.sku
            and bottled.moved_on <= counts.counted_on
    where counts.stock_type = 'Bottled'
    group by all
)

select * from tanks
union all
select * from products
