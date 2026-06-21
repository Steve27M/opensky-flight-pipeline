"""
OpenSky Network API client — pulls live aircraft state vectors (real ADS-B telemetry).

Handles the realities of ingesting from a public API:
  * a bounding box to bound the result size (and stay within free rate limits)
  * retries with exponential backoff on transient errors
  * explicit 429 rate-limit handling (honours Retry-After when present)
  * works ANONYMOUSLY; if OPENSKY_CLIENT_ID / OPENSKY_CLIENT_SECRET are set, it uses
    OAuth2 client-credentials for a higher rate limit.

Each call returns one *snapshot* of every aircraft currently in the box — poll on a
schedule and the snapshots become a time series.

API docs: https://openskynetwork.github.io/opensky-api/rest.html
"""
from __future__ import annotations
import os, time, requests

STATES_URL = "https://opensky-network.org/api/states/all"
TOKEN_URL = "https://auth.opensky-network.org/auth/realms/opensky-network/protocol/openid-connect/token"

# the 17 fields OpenSky returns per state vector, in order (index 0..16)
STATE_FIELDS = [
    "icao24", "callsign", "origin_country", "time_position", "last_contact",
    "longitude", "latitude", "baro_altitude", "on_ground", "velocity",
    "true_track", "vertical_rate", "sensors", "geo_altitude", "squawk",
    "spi", "position_source",
]

# Default coverage: the US Northeast corridor (DC–NYC–Boston) — a busy region that's small
# enough to be light on OpenSky's free non-profit service (a few hundred aircraft vs ~7k for
# the whole US). Widen with --bbox only as needed. Be a good citizen: bounded, anonymous,
# well under the ~100 calls/day anonymous limit. See README "Data source & terms".
DEFAULT_BBOX = {"lamin": 38.0, "lomin": -78.0, "lamax": 43.0, "lomax": -70.0}


def _bearer_token():
    """Optional OAuth2 — returns a token if client creds are configured, else None."""
    cid, secret = os.getenv("OPENSKY_CLIENT_ID"), os.getenv("OPENSKY_CLIENT_SECRET")
    if not (cid and secret):
        return None
    r = requests.post(TOKEN_URL, data={
        "grant_type": "client_credentials", "client_id": cid, "client_secret": secret,
    }, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def fetch_states(bbox: dict | None = None, retries: int = 4, timeout: int = 30) -> dict:
    """Fetch one snapshot of aircraft in the bounding box.

    Returns {"snapshot_time": <unix>, "rows": [ {field: value, ...}, ... ]}.
    Raises RuntimeError if all retries are exhausted.
    """
    params = dict(bbox or DEFAULT_BBOX)
    token = _bearer_token()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    last = None
    for attempt in range(retries):
        try:
            r = requests.get(STATES_URL, params=params, headers=headers, timeout=timeout)
            if r.status_code == 429:  # rate limited — back off and retry
                wait = int(r.headers.get("X-Rate-Limit-Retry-After-Seconds", 2 ** attempt))
                time.sleep(min(wait, 60))
                continue
            r.raise_for_status()
            data = r.json()
            states = data.get("states") or []
            rows = [dict(zip(STATE_FIELDS, s)) for s in states]
            return {"snapshot_time": data.get("time"), "rows": rows}
        except requests.RequestException as e:
            last = e
            time.sleep(2 ** attempt)  # backoff: 1, 2, 4, 8s
    raise RuntimeError(f"OpenSky fetch failed after {retries} attempts: {last}")


if __name__ == "__main__":
    import json
    snap = fetch_states()
    print(f"snapshot_time={snap['snapshot_time']}  aircraft={len(snap['rows'])}")
    if snap["rows"]:
        print("first:", json.dumps(snap["rows"][0], indent=2))
