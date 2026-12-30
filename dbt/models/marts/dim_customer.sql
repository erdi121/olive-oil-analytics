-- Slowly changing dimension, type 2: a customer gets a new row when the discount tier changes,
-- so old sales keep the tier that applied on the invoice date.
with versions as (
    select
        customer_code,
        tier,
        valid_from,
        coalesce(
            lead(valid_from) over (partition by customer_code order by valid_from) - 1,
            date '9999-12-31'
        ) as valid_to
    from {{ ref('stg_reference__customer_tiers') }}
)

select
    versions.customer_code || '-' || strftime(versions.valid_from, '%Y%m%d') as customer_key,
    customers.customer_code,
    customers.customer_name,
    customers.segment,
    customers.channel,
    customers.country_code,
    countries.country_name,
    countries.region,
    -- Freight to these countries has a high minimum charge.
    customers.country_code in ('CH', 'GB', 'US', 'JP') as is_far_market,
    customers.customer_since,
    versions.tier,
    versions.valid_from,
    versions.valid_to,
    versions.valid_to = date '9999-12-31' as is_current
from versions
inner join {{ ref('stg_reference__customers') }} as customers using (customer_code)
inner join {{ ref('countries') }} as countries using (country_code)
