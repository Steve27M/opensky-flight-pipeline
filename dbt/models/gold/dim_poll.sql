-- Conformed poll (time) dimension — one row per snapshot. Each poll is a point in time;
-- the fact is a periodic snapshot against it.
select
    {{ dbt_utils.generate_surrogate_key(['poll_id']) }} as poll_key,
    poll_id,
    snapshot_time,
    to_timestamp(snapshot_time)  as snapshot_ts,
    max(fetched_at)              as fetched_at,
    count(*)                     as aircraft_count
from {{ ref('silver_aircraft_states') }}
group by poll_id, snapshot_time
