with running as (
    select
        tank_code,
        moved_at,
        sum(litres) over (
            partition by tank_code order by moved_at, movement_id
        ) as litres_in_tank
    from {{ ref('stg_production__tank_movements') }}
)

select running.*, tanks.capacity_litres
from running
inner join {{ ref('stg_production__tanks') }} as tanks using (tank_code)
where running.litres_in_tank < -0.01 or running.litres_in_tank > tanks.capacity_litres + 0.01
