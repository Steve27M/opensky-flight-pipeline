-- Staging: type-cast the raw text from bronze. try_cast turns malformed values into NULL
-- so silver can route them to quarantine. Units kept explicit (_m = metres, _ms = m/s).
with raw as (
    select * from {{ source('bronze', 'aircraft_states_raw') }}
)
select
    icao24,
    nullif(trim(callsign), '')                  as callsign,
    origin_country,
    try_cast(time_position as bigint)           as time_position,
    try_cast(last_contact  as bigint)           as last_contact,
    try_cast(longitude as double)               as longitude,
    try_cast(latitude  as double)               as latitude,
    try_cast(baro_altitude as double)           as baro_altitude_m,
    case when lower(on_ground) = 'true' then true
         when lower(on_ground) = 'false' then false end as on_ground,
    try_cast(velocity as double)                as velocity_ms,
    try_cast(true_track as double)              as true_track,
    try_cast(vertical_rate as double)           as vertical_rate_ms,
    try_cast(geo_altitude as double)            as geo_altitude_m,
    squawk,
    case when lower(spi) = 'true' then true
         when lower(spi) = 'false' then false end as spi,
    try_cast(position_source as integer)        as position_source,
    poll_id,
    try_cast(snapshot_time as bigint)           as snapshot_time,
    fetched_at
from raw
