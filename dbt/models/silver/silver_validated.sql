{{ config(materialized='view') }}
-- Silver cleanse/validate sub-stage: technical (identity/position) + functional
-- (range/constraint) checks, stamped as a single dq_reason. Downstream splits the valid
-- fact from the quarantine off this one definition (DRY). Nullable telemetry (altitude,
-- velocity, heading) is allowed — only genuinely bad data is flagged, never dropped.
with staged as (
    select * from {{ ref('stg_aircraft_states') }}
)
select
    *,
    case
        -- technical: must be identifiable and placeable
        when icao24 is null                               then 'missing_icao24'
        when latitude is null or longitude is null        then 'missing_position'
        -- functional: ranges / constraints
        when latitude not between -90 and 90
          or longitude not between -180 and 180           then 'bad_coordinates'
        when baro_altitude_m is not null
          and (baro_altitude_m < -2000 or baro_altitude_m > 30000) then 'implausible_altitude'
        when velocity_ms is not null
          and (velocity_ms < 0 or velocity_ms > 500)      then 'implausible_velocity'
        when true_track is not null
          and (true_track < 0 or true_track > 360)        then 'bad_heading'
        else ''
    end as dq_reason
from staged
