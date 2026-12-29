from pathlib import Path
import pandas as pd
from . import config

def _collection():
    from pymongo import MongoClient
    return MongoClient(config.MONGO_URI).roadrel.readings

def save(rows):
    if config.MONGO_URI:
        _collection().insert_many([dict(r) for r in rows])
        return
    path = Path(config.DATA_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path, mode="a", header=not path.exists(), index=False)

def load():
    if config.MONGO_URI:
        df = pd.DataFrame(list(_collection().find({}, {"_id": 0})))
    elif Path(config.DATA_PATH).exists():
        df = pd.read_csv(config.DATA_PATH)
    else:
        df = pd.DataFrame()
    if df.empty:
        raise LookupError("No readings yet")
    df["ts"] = pd.to_datetime(df["ts"], utc=True, format="ISO8601").dt.tz_convert(config.TZ)
    return df.drop_duplicates(["corridor", "ts"]).sort_values(["corridor", "ts"])
