{# '1.234,50' becomes 1234.50. An empty cell stays empty. #}
{% macro albanian_number(column) -%}
    cast(replace(replace({{ column }}, '.', ''), ',', '.') as decimal(18, 2))
{%- endmacro %}


{# ' ev 500 ' becomes 'EV-500'. #}
{% macro clean_product_code(column) -%}
    upper(replace(trim({{ column }}), ' ', '-'))
{%- endmacro %}


{# The olive crop year runs from October to September: 15 November 2025 is in '2025/26'. #}
{% macro crop_year(day) -%}
    (
        year({{ day }} - interval 9 month)::varchar
        || '/'
        || lpad(((year({{ day }} - interval 9 month) + 1) % 100)::varchar, 2, '0')
    )
{%- endmacro %}


{# Grades follow the chemical limits of the EU olive oil rules. The taste panel is not modelled. #}
{% macro oil_grade(acidity_pct, peroxide_meq) -%}
    case
        when {{ acidity_pct }} is null then 'Not tested'
        when {{ acidity_pct }} <= 0.8 and {{ peroxide_meq }} <= 20 then 'Extra virgin'
        when {{ acidity_pct }} <= 2.0 and {{ peroxide_meq }} <= 20 then 'Virgin'
        else 'Lampante'
    end
{%- endmacro %}
