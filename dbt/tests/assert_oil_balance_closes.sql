-- Oil pressed = oil bottled + oil lost + oil still in the tanks.
with movements as (select * from {{ ref('stg_production__tank_movements') }})

select *
from (
    select
        (select sum(oil_litres) from {{ ref('fct_batches') }}) as pressed,
        (select sum(litres) from {{ ref('stg_production__lots') }}) as bottled,
        (select -sum(litres) from movements where kind = 'Loss') as lost,
        (select sum(litres) from movements) as still_in_tanks
)
where abs(pressed - bottled - lost - still_in_tanks) > 0.5
