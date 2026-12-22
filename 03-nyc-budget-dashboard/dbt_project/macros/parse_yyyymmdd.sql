{# Date parsing is the one place DuckDB and Databricks SQL differ in this project. #}
{% macro parse_yyyymmdd(column) -%}
    {{ return(adapter.dispatch('parse_yyyymmdd')(column)) }}
{%- endmacro %}

{% macro default__parse_yyyymmdd(column) -%}
    to_date({{ column }}, 'yyyyMMdd')
{%- endmacro %}

{% macro duckdb__parse_yyyymmdd(column) -%}
    CAST(strptime({{ column }}, '%Y%m%d') AS DATE)
{%- endmacro %}
