"""Generate fresh synthetic readings for the local Compose demo."""
import time

import numpy as np
import pandas as pd

from . import config, storage, synthetic


def history_rows(now=None):
    rows = synthetic.make(days=14)
    latest = max(pd.Timestamp(row["ts"]) for row in rows)
    current = pd.Timestamp.now(tz=config.TZ) if now is None else pd.Timestamp(now)
    current = current.tz_convert(config.TZ).floor(f"{config.INTERVAL_MIN}min")
    offset = current - latest
    for row in rows:
        row["ts"] = (pd.Timestamp(row["ts"]) + offset).isoformat()
    return rows


def current_rows(now=None, rng=None):
    current = pd.Timestamp.now(tz=config.TZ) if now is None else pd.Timestamp(now)
    current = current.tz_convert("UTC").isoformat()
    local_hour = pd.Timestamp(current).tz_convert(config.TZ)
    hour = local_hour.hour + local_hour.minute / 60
    peak = np.exp(-((hour - 9.5) ** 2) / 3) + np.exp(-((hour - 18.5) ** 2) / 4)
    rng = np.random.default_rng() if rng is None else rng

    return [
        {
            "ts": current,
            "corridor": name,
            "travel_s": round(600 * max(1, 1.05 + (0.35 + 0.1 * i) * peak + rng.normal(0, 0.08))),
            "freeflow_s": 600,
        }
        for i, name in enumerate(config.CORRIDORS)
    ]


def main():
    try:
        storage.load()
    except LookupError:
        rows = history_rows()
        storage.save(rows)
        print(f"seeded {len(rows)} synthetic readings", flush=True)

    while True:
        rows = current_rows()
        storage.save(rows)
        print(f"saved {len(rows)} fresh synthetic readings", flush=True)
        time.sleep(config.INTERVAL_MIN * 60)


if __name__ == "__main__":
    main()
