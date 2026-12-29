import numpy as np
import pandas as pd
from lifelines import KaplanMeierFitter
from . import config

GAP = pd.Timedelta(minutes=2 * config.INTERVAL_MIN)

def episodes(g):
    """Congestion episodes for one corridor. observed=False means censored."""
    out, start, last = [], None, None
    def close(end, observed):
        out.append({"start": start, "end": end, "observed": observed,
                    "minutes": (end - start).total_seconds() / 60})
    for r in g.sort_values("ts").itertuples():
        bad = r.travel_s > config.THRESHOLD * r.freeflow_s
        if start is not None and r.ts - last > GAP:
            close(last + pd.Timedelta(minutes=config.INTERVAL_MIN), False)
            start = None
        if bad and start is None:
            start = r.ts
        elif not bad and start is not None:
            close(r.ts, True)
            start = None
        last = r.ts
    if start is not None:
        close(last + pd.Timedelta(minutes=config.INTERVAL_MIN), False)
    return pd.DataFrame(out, columns=["start", "end", "observed", "minutes"])

def summary(df):
    rows = []
    for name, g in df.groupby("corridor"):
        e = episodes(g)
        mean, p95, free = g.travel_s.mean(), g.travel_s.quantile(0.95), g.freeflow_s.median()
        bad = g.travel_s > config.THRESHOLD * g.freeflow_s
        median = None
        if len(e):
            m = KaplanMeierFitter().fit(e.minutes, e.observed).median_survival_time_
            median = float(m) if np.isfinite(m) else None
        up_hours = (~bad).sum() * config.INTERVAL_MIN / 60
        rows.append({"corridor": name,
                     "buffer_time_index": round(float((p95 - mean) / mean), 3),
                     "planning_time_index": round(float(p95 / free), 3),
                     "congested_share": round(float(bad.mean()), 3),
                     "episodes": len(e),
                     "mean_hours_between_failures": round(float(up_hours / len(e)), 2) if len(e) else None,
                     "median_recovery_min": median})
    return sorted(rows, key=lambda r: r["planning_time_index"], reverse=True)

def anomalies(df, z=3.5):
    """Robust control limit per corridor and hour of week."""
    d = df.copy()
    keys = [d.corridor, d.ts.dt.dayofweek, d.ts.dt.hour]
    med = d.groupby(keys).travel_s.transform("median")
    mad = (d.travel_s - med).abs().groupby(keys).transform("median")
    d["z"] = 0.6745 * (d.travel_s - med) / mad.where(mad > 0)
    return d[d.z > z]
