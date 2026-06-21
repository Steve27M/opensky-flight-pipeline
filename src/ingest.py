"""
Ingest one OpenSky snapshot into bronze (the EL step).

  1. EXTRACT  one snapshot of aircraft state vectors via the OpenSky API  [opensky.py]
  2. LOAD     append the raw rows to bronze, with lineage + an ingest-log row [bronze.py]
  3. PRUNE    drop snapshots older than the retention window (storage stays small)

Run it on a schedule (GitHub Actions cron / Dagster / Task Scheduler) and the snapshots
accumulate into a time series. Idempotent enough for a poller: each run is a new poll_id.

    python src/ingest.py
    python src/ingest.py --bbox 36,-124,42,-114   # lat/lon box (lamin,lomin,lamax,lomax)
"""
from __future__ import annotations
import argparse, datetime as dt, uuid
import opensky as osky
import bronze as bz


def run_once(bbox: dict | None = None, keep_days: int = 7) -> dict:
    poll_id = uuid.uuid4().hex[:12]
    con = bz.connect()
    try:
        snap = osky.fetch_states(bbox)
        landed = bz.land(con, snap["rows"], poll_id, snap["snapshot_time"])
        status = "success"
    except Exception as e:                     # log the failed poll, then re-raise
        con.execute("INSERT INTO bronze.ingest_log VALUES (?,?,?,?,?,?)",
                    (poll_id, None, 0, str(bbox or osky.DEFAULT_BBOX), f"error: {e}", dt.datetime.now()))
        con.commit(); con.close()
        raise
    bz.prune(con, keep_days)
    con.execute("INSERT INTO bronze.ingest_log VALUES (?,?,?,?,?,?)",
                (poll_id, str(snap["snapshot_time"]), landed,
                 str(bbox or osky.DEFAULT_BBOX), status, dt.datetime.now()))
    con.commit()
    total = con.execute("SELECT COUNT(*) FROM bronze.aircraft_states_raw").fetchone()[0]
    con.close()
    return {"poll_id": poll_id, "landed": landed, "snapshot_time": snap["snapshot_time"], "bronze_total": total}


def _parse_bbox(s: str) -> dict:
    a, b, c, d = (float(x) for x in s.split(","))
    return {"lamin": a, "lomin": b, "lamax": c, "lomax": d}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", help="lamin,lomin,lamax,lomax")
    ap.add_argument("--keep-days", type=int, default=7)
    a = ap.parse_args()
    res = run_once(_parse_bbox(a.bbox) if a.bbox else None, a.keep_days)
    print(f"[poll {res['poll_id']}] landed {res['landed']:,} aircraft "
          f"(snapshot {res['snapshot_time']}) -> bronze now {res['bronze_total']:,} rows")


if __name__ == "__main__":
    main()
