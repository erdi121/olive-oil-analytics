-- Two systems, one truth: accounting may only invoice what the warehouse shipped.
select sales.invoice_no, sales.sku, sales.units, shipped.units_shipped
from {{ ref('fct_sales') }} as sales
left join {{ ref('int_sales_lines__shipped') }} as shipped using (invoice_no, sku)
where
    sales.document_type = 'Invoice'
    and sales.units != coalesce(shipped.units_shipped, 0)
