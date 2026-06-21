"""
Bronze layer = raw, append-only landing zone for OpenSky snapshots (DuckDB).

Every state vector lands exactly as pulled (all columns as text), plus lineage:
  * poll_id        — the ingest run that fetched this row (row-level lineage)
  * snapshot_time  — OpenSky's reported time for the snapshot (the event time)
  * fetched_at     — when we pulled it (the ingest time)

Bronze is immutable/append-only: each poll appends a new snapshot, so the table is a
time series of where every aircraft was at each poll. dbt builds typed silver + gold on
top. A retention helper prunes old snapshots to keep storage bounded.
"""
from __future__ import annotations
import duckdb, os, datetime as dt
from opensky import STATE_FIELDS

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB = os.path.join(REPO_ROOT, "data", "flights.duckdb")

# raw columns in API order, ALL stored as VARCHAR (mimics raw landing; dbt types them)
RAW_COLS = list(STATE_FIELDS)

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.aircraft_states_raw (
    {', '.join(c + ' VARCHAR' for c in RAW_COLS)},
    poll_id VARCHAR, snapshot_time VARCHAR, fetched_at TIMESTAMP
);
CREATE TABLE IF NOT EXISTS bronze.ingest_log (
    poll_id VARCHAR, snapshot_time VARCHAR, rows_landed INTEGER,
    bbox VARCHAR, status VARCHAR, fetched_at TIMESTAMP
);
"""


def connect(db_path: str = DEFAULT_DB) -> "duckdb.DuckDBPyConnection":
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    con = duckdb.connect(db_path)
    con.execute(DDL)
    return con


def land(con, rows: list[dict], poll_id: str, snapshot_time) -> int:
    """Append raw rows to bronze (immutable landing). Values coerced to str as-is."""
    now = dt.datetime.now()
    st = str(snapshot_time) if snapshot_time is not None else None
    payload = [
        tuple([str(r.get(c)) if r.get(c) is not None else None for c in RAW_COLS]
              + [poll_id, st, now])
        for r in rows
    ]
    con.executemany(
        f"INSERT INTO bronze.aircraft_states_raw ({','.join(RAW_COLS)},poll_id,snapshot_time,fetched_at) "
        f"VALUES ({','.join(['?'] * (len(RAW_COLS) + 3))})", payload)
    return len(payload)


def prune(con, keep_days: int = 7) -> int:
    """Retention: drop snapshots older than keep_days (keeps the warehouse small)."""
    cur = con.execute(
        "DELETE FROM bronze.aircraft_states_raw WHERE fetched_at < now() - INTERVAL (?) DAY",
        [keep_days])
    return cur.fetchall() and 0 or 0
