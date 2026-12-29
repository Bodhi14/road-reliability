import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_fscore_support
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from . import config, storage

FEATURES = ["ratio", "lag10", "lag20", "hour", "dow", "corridor_id"]

def features(df):
    d = df.copy()
    d["ratio"] = d.travel_s / d.freeflow_s
    base = d[["corridor", "ts", "ratio"]]
    def shifted(col, minutes):
        o = base.rename(columns={"ratio": col})
        return o.assign(ts=o.ts - pd.Timedelta(minutes=minutes))
    for col, m in [("lag10", -10), ("lag20", -20), ("future", config.HORIZON_MIN),
                   ("last_week", config.HORIZON_MIN - 7 * 24 * 60)]:
        d = d.merge(shifted(col, m), on=["corridor", "ts"], how="left")
    d["hour"] = d.ts.dt.hour + d.ts.dt.minute / 60
    d["dow"] = d.ts.dt.dayofweek
    d["corridor_id"] = d.corridor.map({c: i for i, c in enumerate(config.CORRIDORS)})
    return d

def fit(train):
    return HistGradientBoostingClassifier(random_state=0).fit(
        train[FEATURES], train.future > config.THRESHOLD)

def evaluate(df):
    d = features(df).dropna(subset=["future", "last_week"])
    if d.empty:
        raise LookupError("Need more than a week of readings")
    cut = d.ts.quantile(0.8)
    train = d[d.ts < cut - pd.Timedelta(minutes=config.HORIZON_MIN)]
    test = d[d.ts >= cut]
    y = test.future > config.THRESHOLD
    logistic = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    logistic.fit(train[FEATURES].fillna(1), train.future > config.THRESHOLD)
    preds = {"same_time_last_week": test.last_week > config.THRESHOLD,
             "logistic": logistic.predict(test[FEATURES].fillna(1)),
             "boosting": fit(train).predict(test[FEATURES])}
    out = {}
    for name, p in preds.items():
        pr, rc, f1, _ = precision_recall_fscore_support(y, p, average="binary", zero_division=0)
        out[name] = {"precision": round(float(pr), 3), "recall": round(float(rc), 3),
                     "f1": round(float(f1), 3)}
    return out

def predict_latest(df):
    d = features(df)
    model = fit(d.dropna(subset=["future"]))
    last = d.sort_values("ts").groupby("corridor").tail(1)
    probs = model.predict_proba(last[FEATURES])[:, 1]
    return [{"corridor": c, "as_of": t.isoformat(), "p_congested_in_30_min": round(float(p), 3)}
            for c, t, p in zip(last.corridor, last.ts, probs)]

if __name__ == "__main__":
    print(evaluate(storage.load()))
