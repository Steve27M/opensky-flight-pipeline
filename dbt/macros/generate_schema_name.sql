{# Use the model's +schema verbatim (bronze/staging/silver/gold) instead of
   prefixing it with the target schema. Keeps the medallion layers as clean schemas. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
