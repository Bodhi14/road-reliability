import numpy as np
import pandas as pd

from roadrel import config, simulator


def test_history_rows_are_recent_and_cover_every_corridor():
    now = pd.Timestamp("2026-12-31T00:46:00+05:30")

    rows = simulator.history_rows(now)
    timestamps = pd.to_datetime([row["ts"] for row in rows], utc=True)
    latest = timestamps.max().tz_convert(config.TZ)

    assert len(rows) == 14 * 144 * len(config.CORRIDORS)
    assert latest == now.floor(f"{config.INTERVAL_MIN}min")
    assert set(row["corridor"] for row in rows) == set(config.CORRIDORS)


def test_current_rows_have_one_valid_reading_per_corridor():
    now = pd.Timestamp("2026-12-31T00:46:00+05:30")

    rows = simulator.current_rows(now, rng=np.random.default_rng(1))

    assert len(rows) == len(config.CORRIDORS)
    assert set(row["corridor"] for row in rows) == set(config.CORRIDORS)
    assert all(row["freeflow_s"] > 0 and row["travel_s"] >= row["freeflow_s"] for row in rows)
