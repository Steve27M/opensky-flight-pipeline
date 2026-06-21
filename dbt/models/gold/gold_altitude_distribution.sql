-- Aggregate mart: distribution of state reports across altitude bands.
select
    altitude_band,
    count(*)                as state_reports,
    count(distinct icao24)  as aircraft
from {{ ref('silver_aircraft_states') }}
group by altitude_band
