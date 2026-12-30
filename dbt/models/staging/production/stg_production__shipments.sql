select
    shipment_no,
    invoice_no,
    customer_code,
    cast(shipped_on as date) as shipped_on,
    sku,
    lot_code,
    cast(units as integer) as units
from {{ source('production', 'shipments') }}
