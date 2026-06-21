-- Aggregate mart: traffic over time — one row per poll snapshot (the headline time series
-- as polls accumulate).
select
    snapshot_ts,
    count(*)                                              as aircraft,
    sum(case when is_airborne then 1 else 0 end)          as airborne,
    sum(case when on_ground  then 1 else 0 end)           as on_ground,
    round(avg(case when is_airborne then altitude_ft end), 0)  as avg_altitude_ft,
    round(avg(case when is_airborne then speed_knots end), 0)  as avg_speed_knots
from {{ ref('silver_aircraft_states') }}
group by snapshot_ts
order by snapshot_ts
