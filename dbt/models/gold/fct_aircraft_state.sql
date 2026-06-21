-- Atomic fact (star-schema core): a periodic-snapshot fact, one row per aircraft per poll.
-- Surrogate FKs to the conformed dims; callsign/squawk are degenerate dimensions.
-- Position/altitude/velocity are point measurements (non-additive) — counts & averages are
-- derived in the aggregate marts.
select
    {{ dbt_utils.generate_surrogate_key(['poll_id']) }} as poll_key,
    {{ dbt_utils.generate_surrogate_key(['icao24']) }}  as aircraft_key,
    -- degenerate dimensions
    callsign,
    squawk,
    -- measurements
    latitude,
    longitude,
    baro_altitude_m,
    altitude_ft,
    geo_altitude_m,
    altitude_band,
    on_ground,
    is_airborne,
    velocity_ms,
    speed_knots,
    true_track,
    vertical_rate_ms,
    vertical_state,
    snapshot_ts
from {{ ref('silver_aircraft_states') }}
