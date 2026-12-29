"""One collection pass. Run on a schedule (Kubernetes CronJob)."""
from datetime import datetime, timezone
import sys
import requests
from . import config, storage

URL = "https://api.tomtom.com/routing/1/calculateRoute/{}:{}/json"

def fetch(name, start, end, ts):
    res = requests.get(URL.format(start, end), timeout=20, params={
        "key": config.TOMTOM_KEY, "traffic": "true", "computeTravelTimeFor": "all"})
    if not res.ok:
        raise RuntimeError(f"HTTP {res.status_code}")
    s = res.json()["routes"][0]["summary"]
    return {"ts": ts, "corridor": name, "travel_s": s["travelTimeInSeconds"],
            "freeflow_s": s["noTrafficTravelTimeInSeconds"]}

def main():
    if not config.TOMTOM_KEY:
        sys.exit("Set TOMTOM_KEY")
    ts = datetime.now(timezone.utc).replace(second=0, microsecond=0).isoformat()
    rows = []
    for name, (start, end) in config.CORRIDORS.items():
        try:
            rows.append(fetch(name, start, end, ts))
        except Exception as exc:
            print(f"{name}: {type(exc).__name__}", file=sys.stderr)
    if not rows:
        sys.exit("All requests failed")
    storage.save(rows)
    print(f"saved {len(rows)} readings")

if __name__ == "__main__":
    main()
