-- Silver "conform" sub-stage: the clean, de-duplicated state fact (one row per aircraft
-- per poll), with derived/standardized fields (imperial conversions, altitude band,
-- vertical state). Failed rows are in silver_quarantine.
with valid as (
    select * from {{ ref('silver_validated') }} where dq_reason = ''
),
ranked as (
    select *,
           row_number() over (partition by poll_id, icao24
                              order by last_contact desc nulls last) as rn
    from valid
)
select
    poll_id,
    icao24,
    callsign,
    origin_country,
    longitude,
    latitude,
    baro_altitude_m,
    round(baro_altitude_m * 3.28084)            as altitude_ft,
    geo_altitude_m,
    on_ground,
    not on_ground                               as is_airborne,
    velocity_ms,
    round(velocity_ms * 1.94384, 1)             as speed_knots,
    true_track,
    vertical_rate_ms,
    case
        when on_ground then 'ground'
        when baro_altitude_m is null then 'unknown'
        when baro_altitude_m * 3.28084 < 10000 then '0-10k ft'
        when baro_altitude_m * 3.28084 < 20000 then '10-20k ft'
        when baro_altitude_m * 3.28084 < 30000 then '20-30k ft'
        when baro_altitude_m * 3.28084 < 40000 then '30-40k ft'
        else '40k+ ft'
    end as altitude_band,
    case
        when vertical_rate_ms is null then 'unknown'
        when vertical_rate_ms >  1 then 'climbing'
        when vertical_rate_ms < -1 then 'descending'
        else 'level'
    end as vertical_state,
    squawk,
    spi,
    position_source,
    snapshot_time,
    to_timestamp(snapshot_time)                 as snapshot_ts,
    fetched_at
from ranked
where rn = 1
