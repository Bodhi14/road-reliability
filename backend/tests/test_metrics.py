import pandas as pd
from roadrel import metrics

def test_episode_and_censoring():
    ts = pd.date_range("2026-01-05 09:00", periods=5, freq="10min", tz="Asia/Kolkata")
    df = pd.DataFrame({"ts": ts, "corridor": "a", "freeflow_s": 100,
                       "travel_s": [100, 200, 200, 100, 200]})
    e = metrics.episodes(df)
    assert e.minutes.tolist() == [20, 10]
    assert e.observed.tolist() == [True, False]
