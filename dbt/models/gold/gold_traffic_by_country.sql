-- Aggregate mart: air traffic by registration country (across all polls held).
select
    origin_country,
    count(distinct icao24)                                  as aircraft,
    count(*)                                                as state_reports,
    round(avg(case when is_airborne then speed_knots end), 0)   as avg_speed_knots,
    round(avg(case when is_airborne then altitude_ft  end), 0)  as avg_altitude_ft
from {{ ref('silver_aircraft_states') }}
group by origin_country
order by aircraft desc
