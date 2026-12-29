"""Fake data for development. Never report results from it."""
import numpy as np
import pandas as pd
from . import config, storage

def make(days=42, seed=1):
    rng = np.random.default_rng(seed)
    ts = pd.date_range("2026-01-05", periods=days * 144, freq="10min", tz=config.TZ)
    hour = ts.hour + ts.minute / 60
    peak = np.exp(-((hour - 9.5) ** 2) / 3) + np.exp(-((hour - 18.5) ** 2) / 4)
    rows = []
    for i, name in enumerate(config.CORRIDORS):
        noise = np.zeros(len(ts))
        for t in range(1, len(ts)):
            noise[t] = 0.85 * noise[t - 1] + rng.normal(0, 0.08)
        ratio = np.maximum(1, 1.05 + (0.35 + 0.1 * i) * np.asarray(peak) + noise)
        rows += [{"ts": t.isoformat(), "corridor": name, "travel_s": round(600 * r),
                  "freeflow_s": 600} for t, r in zip(ts, ratio)]
    return rows

if __name__ == "__main__":
    from pathlib import Path
    if config.MONGO_URI or Path(config.DATA_PATH).exists():
        raise SystemExit("Refusing to mix fake data with existing data")
    storage.save(make())
