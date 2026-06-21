# Live Flight Telemetry → Warehouse — Medallion Pipeline

> An ELT pipeline that ingests **real, live aircraft telemetry** from the **OpenSky Network** API
> into a tested **bronze / silver / gold** medallion with a **Kimball star schema** (DuckDB + dbt),
> and visualizes live air traffic. It demonstrates production-grade **API ingestion** —
> incremental polling, rate-limit & retry handling, immutable landing with row-level lineage —
> on a real, moving source, then the same medallion/dimensional-modeling/testing rigor as a
> warehouse build.

## ⚠️ Data source & terms (please read)

- **Source:** [The OpenSky Network](https://opensky-network.org) — a **non-profit**, community-run
  ADS-B sensor network. This project reads real aircraft transponder state vectors from the public
  REST API (`/states/all`).
- **Use:** a **personal, non-commercial, educational** portfolio project, under OpenSky's free
  license for **non-profit research and education**.
- **Attribution (required):** Data © **The OpenSky Network** (https://opensky-network.org). Citation:
  *M. Schäfer, M. Strohmeier, V. Lenders, I. Martinovic, M. Wilhelm. "Bringing Up OpenSky: A
  Large-scale ADS-B Sensor Network for Research." ACM/IEEE IPSN, 2014, pp. 83–94.*
- **To respect their terms, this repo deliberately:**
  - **Does not redistribute OpenSky data** — the warehouse (`data/*.duckdb`) and raw snapshots are
    **gitignored**; the repo ships **code + README (+ a few attributed dashboard screenshots)**, not data.
  - Runs as a **bounded, on-demand collector** for development/evaluation — **not** a perpetual
    automated/operational poller (OpenSky reserves automated/operational use for licensed users).
  - Uses **anonymous** access within the free rate limit (~100 calls/day) and a **small bounding box**.
- Terms: https://opensky-network.org/about/terms-of-use · FAQ: https://opensky-network.org/about/faq

> For an *always-on / scheduled* "living pipeline," use a **public-domain** feed (e.g. USGS, NWS,
> data.gov) instead — see the portfolio roadmap's API pre-flight checklist.

## Architecture

```mermaid
flowchart LR
    API["OpenSky API<br/>/states/all (live ADS-B)"] -->|poll · requests · retry/backoff · 429-aware| B[("Bronze<br/>raw snapshots<br/>append-only + lineage")]
    B -->|dbt: cast & validate| S[("Silver<br/>typed · clean · de-duped")]
    B -.bad rows.-> Q[("Silver<br/>quarantine")]
    S -->|dbt: star + tests| G[("Gold<br/>fct_aircraft_state + dims + marts")]
    G --> D["Live air-traffic dashboard"]
```

- **Extract + Load:** `src/opensky.py` pulls one snapshot of every aircraft in a bounding box
  (retries with backoff, 429 rate-limit handling, optional OAuth); `src/bronze.py` appends the raw
  state vectors to **bronze** with lineage (`poll_id`, `snapshot_time`, `fetched_at`) + an ingest log
  + a retention `prune()`. Poll repeatedly → the snapshots become a **time series**.
- **Transform (dbt):** bronze → staging (typed) → **silver** (validated, de-duped per aircraft×poll,
  with derived altitude band / knots / vertical state; bad rows → `silver_quarantine`) → **gold**
  Kimball star (`dim_aircraft`, `dim_poll`, `fct_aircraft_state`) + aggregate marts
  (traffic-by-country, altitude distribution, activity-over-time), with **tests**.
- **Serve:** a live air-traffic dashboard (Plotly).

## Quickstart

```bash
python -m venv .venv && .venv\Scripts\activate           # Windows
pip install -r requirements.txt

python src/ingest.py                     # poll once -> bronze (repeat a few times to build a window)
python src/ingest.py --bbox 38,-78,43,-70   # custom lat/lon box (lamin,lomin,lamax,lomax)
cd dbt && dbt deps && dbt build --profiles-dir . && cd ..   # build silver + gold star, run tests
python src/dashboard.py                  # build dashboard/index.html (local only — embeds data, gitignored)
```

## Dashboard

![Live air-traffic dashboard](docs/dashboard.png)

*Live aircraft over the US Northeast corridor (coloured by altitude), with traffic-by-country,
altitude distribution, activity-over-time, and pipeline health (dbt tests + medallion row counts).
Generated locally from a bounded sample; the HTML embeds coordinates so it is **not** committed —
this screenshot is the published, attributed view. Aircraft data © The OpenSky Network.*

## Medallion layers

| Layer | Object | Grain | Notes |
|---|---|---|---|
| Bronze | `bronze.aircraft_states_raw` | aircraft × poll (raw text) | append-only landing + lineage |
| Silver | `silver.silver_aircraft_states` | aircraft × poll | typed, de-duped, derived (altitude band, knots, vertical state) |
| Silver | `silver.silver_quarantine` | failed rows | bad coords/altitude/velocity kept with a reason |
| Gold ★ | `gold.fct_aircraft_state` | aircraft × poll | periodic-snapshot fact + surrogate FKs |
| Gold ★ | `gold.dim_aircraft` / `gold.dim_poll` | aircraft / poll | conformed dimensions |
| Gold | `gold.gold_*` | rollups | traffic-by-country · altitude distribution · activity-over-time |

`relationships`, coordinate-range (dbt_expectations), grain-uniqueness, source-freshness, and a
no-rows-dropped reconciliation test all run in `dbt build`.

## Design decisions

- **Why a public API, not synthetic data** — proves real ingestion: incremental polling, pagination/
  rate limits, retries, schema handling, freshness. The data is live and changing.
- **Append-only bronze** — each poll is an immutable snapshot with a `poll_id`; silver keeps the
  latest per aircraft×poll. The bronze table *is* the time series.
- **Bounded collection, not a perpetual poller** — a deliberate choice to respect a non-profit's
  free service and terms (see above), while still demonstrating the scheduled-poller design.

## Project structure

```
src/   opensky.py · bronze.py · ingest.py        (API client · landing · EL run)
dbt/   models/{staging,silver,gold} · tests/ · macros/ · packages.yml · profiles.yml
data/  flights.duckdb                            (generated; gitignored)
```
