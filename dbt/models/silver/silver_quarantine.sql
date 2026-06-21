-- Silver quarantine: rows that failed technical or functional validation are KEPT here
-- (not dropped) with the reason — auditable, never silently lost. Sourced from the shared
-- silver_validated stage (single validation definition).
select
    * exclude (dq_reason),
    dq_reason as quarantine_reason
from {{ ref('silver_validated') }}
where dq_reason <> ''
