-- Conformed aircraft dimension — one row per ICAO 24-bit transponder address (the
-- hardware id / natural key). Registration country is constant per aircraft; callsign
-- varies by flight, so we keep the most recently seen one.
with latest as (
    select icao24, origin_country, callsign,
           row_number() over (partition by icao24 order by snapshot_time desc) as rn
    from {{ ref('silver_aircraft_states') }}
)
select
    {{ dbt_utils.generate_surrogate_key(['icao24']) }} as aircraft_key,
    icao24,
    origin_country,
    callsign as last_callsign
from latest
where rn = 1
