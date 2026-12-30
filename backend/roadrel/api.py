import os
import time
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from . import config, metrics, model, storage

app = FastAPI(title="Road Reliability API")
cors_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["GET"],
    allow_headers=["*"],
)
_cache = {"at": 0, "value": None}

def data():
    try:
        return storage.load()
    except LookupError as exc:
        raise HTTPException(503, str(exc))

@app.get("/health")
def health():
    return {"status": "ok", "data_mode": os.getenv("DATA_MODE", "unknown")}

@app.get("/freshness")
def freshness():
    age = (pd.Timestamp.now(tz=config.TZ) - data().ts.max()).total_seconds() / 60
    if age > 3 * config.INTERVAL_MIN:
        raise HTTPException(503, f"Collection stopped: last reading {age:.0f} min ago")
    return {"age_min": round(age, 1)}

@app.get("/reliability")
def reliability():
    return metrics.summary(data())

@app.get("/predict")
def predict():
    if time.time() - _cache["at"] > 600:
        _cache.update(value=model.predict_latest(data()), at=time.time())
    return _cache["value"]
