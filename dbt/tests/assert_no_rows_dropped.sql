-- Data-quality invariant: rejected rows are QUARANTINED, never silently dropped.
-- Validation happens once in silver_validated, then splits into the valid fact and the
-- quarantine. Checks: staging loses no rows in validation, and the split is exhaustive.
-- (silver_aircraft_states may be smaller than `valid` because it de-dupes per (poll,icao24)
--  — intentional, not "dropping".)
with staged as (select count(*) n from {{ ref('stg_aircraft_states') }}),
     validated as (select count(*) n from {{ ref('silver_validated') }}),
     valid as (select count(*) n from {{ ref('silver_validated') }} where dq_reason = ''),
     quar as (select count(*) n from {{ ref('silver_quarantine') }})
select staged.n as staged, validated.n as validated, valid.n + quar.n as accounted
from staged, validated, valid, quar
where staged.n <> validated.n
   or validated.n <> valid.n + quar.n
