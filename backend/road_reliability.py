"""Analyze route travel-time reliability from a DataFrame or MongoDB snapshots."""

from __future__ import annotations

import os
import re
import warnings
from pathlib import Path
from typing import Literal, Mapping

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

TIMEZONE = "Asia/Kolkata"
MIN_STABILITY_DAYS = 56
N_BOOT = 1000
OUTPUT_DIR = Path("outputs")

# Change these values to match the field names in reports/field_list.csv.
COLUMN_MAP = {
    "ts": "ts",
    "route_id": "route_id",
    "leg_id": "leg_id",
    "live_s": "live_s",
    "free_s": "free_s",
}

SUMMARY_COLUMNS = [
    "route_id",
    "hour",
    "n",
    "mean_tti",
    "median_tti",
    "tti_95",
    "tti_95_ci_lower",
    "tti_95_ci_upper",
    "buffer_index",
    "buffer_index_ci_lower",
    "buffer_index_ci_upper",
]


def prepare_data(
    data: pd.DataFrame,
    column_map: Mapping[str, str] = COLUMN_MAP,
) -> pd.DataFrame:
    """Normalize mapped input columns, calculate TTI, and derive local-time fields.

    Rows with missing timestamps or route IDs, nonnumeric or non-finite metrics,
    a negative live time, or a nonpositive free-flow time are excluded.
    """
    required = ("ts", "route_id", "live_s", "free_s")
    missing_mappings = [key for key in required if key not in column_map]
    if missing_mappings:
        raise ValueError(f"Missing column mappings: {', '.join(missing_mappings)}")

    missing_columns = [
        column_map[key] for key in required if column_map[key] not in data.columns
    ]
    if missing_columns:
        raise ValueError(f"Input is missing required columns: {', '.join(missing_columns)}")

    normalized = pd.DataFrame(index=data.index)
    for key in required:
        normalized[key] = data[column_map[key]]
    leg_column = column_map.get("leg_id")
    normalized["leg_id"] = (
        data[leg_column] if leg_column and leg_column in data.columns else pd.NA
    )

    normalized["ts"] = pd.to_datetime(
        normalized["ts"], errors="coerce", utc=True
    ).dt.tz_convert(TIMEZONE)
    normalized["live_s"] = pd.to_numeric(
        normalized["live_s"], errors="coerce"
    ).astype("float64")
    normalized["free_s"] = pd.to_numeric(
        normalized["free_s"], errors="coerce"
    ).astype("float64")

    valid = (
        normalized["ts"].notna()
        & normalized["route_id"].notna()
        & np.isfinite(normalized["live_s"])
        & np.isfinite(normalized["free_s"])
        & (normalized["live_s"] >= 0)
        & (normalized["free_s"] > 0)
    )
    normalized = normalized.loc[valid].copy()
    normalized["tti"] = normalized["live_s"] / normalized["free_s"]
    normalized["hour"] = normalized["ts"].dt.hour
    normalized["day_of_week"] = normalized["ts"].dt.dayofweek
    normalized["hour_of_week"] = (
        normalized["day_of_week"] * 24 + normalized["hour"]
    )
    return normalized.reset_index(drop=True)


def load_from_mongo(
    uri: str,
    db_name: str,
    collection_name: str = "route_snapshots",
    column_map: Mapping[str, str] = COLUMN_MAP,
) -> pd.DataFrame:
    """Load only the mapped snapshot fields from a MongoDB collection."""
    from pymongo import MongoClient

    fields = {
        column_map[key]
        for key in ("ts", "route_id", "leg_id", "live_s", "free_s")
        if key in column_map
    }
    projection = {field: 1 for field in fields}
    projection["_id"] = 0

    with MongoClient(uri) as client:
        documents = list(
            client[db_name][collection_name].find({}, projection)
        )
    return pd.DataFrame(documents)


def _bootstrap_intervals(
    values: np.ndarray,
    n_boot: int,
    rng: np.random.Generator,
) -> tuple[float, float, float, float]:
    """Return percentile-bootstrap CIs for TTI p95 and its buffer index."""
    if n_boot < 1:
        raise ValueError("n_boot must be at least 1")

    boot_tti_95 = np.empty(n_boot, dtype=float)
    boot_buffer = np.full(n_boot, np.nan, dtype=float)
    for index in range(n_boot):
        sample = rng.choice(values, size=len(values), replace=True)
        sample_mean = float(np.mean(sample))
        sample_p95 = float(np.quantile(sample, 0.95))
        boot_tti_95[index] = sample_p95
        if sample_mean != 0:
            boot_buffer[index] = (sample_p95 - sample_mean) / sample_mean

    tti_low, tti_high = np.quantile(boot_tti_95, [0.025, 0.975])
    finite_buffer = boot_buffer[np.isfinite(boot_buffer)]
    if finite_buffer.size:
        buffer_low, buffer_high = np.quantile(finite_buffer, [0.025, 0.975])
    else:
        buffer_low = buffer_high = np.nan
    return float(tti_low), float(tti_high), float(buffer_low), float(buffer_high)


def aggregate_reliability(
    prepared: pd.DataFrame,
    n_boot: int = N_BOOT,
    group_by: Literal["hour", "hour_of_week"] = "hour",
    random_state: int = 42,
) -> pd.DataFrame:
    """Aggregate TTI metrics and bootstrap 95% CIs by route and time bucket."""
    if group_by not in ("hour", "hour_of_week"):
        raise ValueError("group_by must be 'hour' or 'hour_of_week'")
    if n_boot < 1:
        raise ValueError("n_boot must be at least 1")

    time_column = group_by
    rows = []
    rng = np.random.default_rng(random_state)
    for (route_id, time_value), group in prepared.groupby(
        ["route_id", time_column], sort=True, dropna=True
    ):
        values = group["tti"].to_numpy(dtype=float)
        mean_tti = float(np.mean(values))
        tti_95 = float(np.quantile(values, 0.95))
        intervals = _bootstrap_intervals(values, n_boot, rng)
        buffer_index = (
            (tti_95 - mean_tti) / mean_tti if mean_tti != 0 else np.nan
        )
        rows.append(
            {
                "route_id": route_id,
                time_column: int(time_value),
                "n": int(len(values)),
                "mean_tti": mean_tti,
                "median_tti": float(np.median(values)),
                "tti_95": tti_95,
                "tti_95_ci_lower": intervals[0],
                "tti_95_ci_upper": intervals[1],
                "buffer_index": float(buffer_index),
                "buffer_index_ci_lower": intervals[2],
                "buffer_index_ci_upper": intervals[3],
            }
        )

    columns = SUMMARY_COLUMNS if group_by == "hour" else [
        "route_id",
        "hour_of_week",
        *SUMMARY_COLUMNS[2:],
    ]
    return pd.DataFrame(rows, columns=columns).sort_values(
        ["route_id", time_column], ignore_index=True
    )


def summarize_data_span(prepared: pd.DataFrame) -> dict[str, float | bool | str | None]:
    """Report the timestamp span and whether results are still exploratory."""
    if prepared.empty:
        raise ValueError("No valid route snapshots remain after input validation")
    days_covered = float(
        (prepared["ts"].max() - prepared["ts"].min()).total_seconds() / 86400
    )
    exploratory = days_covered < MIN_STABILITY_DAYS
    warning = (
        "Fewer than 56 days of data; treat these results as exploratory "
        "(full stability typically requires 8 to 12 weeks)."
        if exploratory
        else None
    )
    return {
        "days_covered": days_covered,
        "exploratory": exploratory,
        "warning": warning,
    }


def _safe_filename(value: object) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value)).strip("._")
    return name or "route"


def plot_reliability(
    table: pd.DataFrame,
    days_covered: float,
    output_dir: str | Path = OUTPUT_DIR,
) -> list[Path]:
    """Save an hourly mean/p95 TTI plot for each route and return its paths."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    exploratory = days_covered < MIN_STABILITY_DAYS
    subtitle = f"Data span: {days_covered:.1f} days"
    if exploratory:
        subtitle += " (Exploratory)"

    saved = []
    for route_id, group in table.groupby("route_id", sort=True):
        group = group.sort_values("hour")
        fig, ax = plt.subplots(figsize=(9, 5))
        ax.plot(group["hour"], group["mean_tti"], label="Mean TTI", linewidth=2)
        ax.plot(group["hour"], group["tti_95"], label="TTI 95th percentile", linewidth=2)
        ax.fill_between(
            group["hour"].to_numpy(),
            group["mean_tti"].to_numpy(),
            group["tti_95"].to_numpy(),
            alpha=0.16,
            label="Reliability gap",
        )
        ax.set(
            title=f"Travel-time reliability: {route_id}\n{subtitle}",
            xlabel="Hour of day (Asia/Kolkata)",
            ylabel="Travel Time Index (TTI)",
            xlim=(0, 23),
            xticks=range(24),
        )
        ax.grid(True, alpha=0.25)
        ax.legend()
        fig.tight_layout()
        filename = output_path / f"reliability_{_safe_filename(route_id)}.png"
        fig.savefig(filename, dpi=150)
        plt.close(fig)
        saved.append(filename)
    return saved


def run_analysis(
    data: pd.DataFrame,
    output_dir: str | Path = OUTPUT_DIR,
    n_boot: int = N_BOOT,
    column_map: Mapping[str, str] = COLUMN_MAP,
    random_state: int = 42,
) -> tuple[pd.DataFrame, dict[str, float | bool | str | None]]:
    """Prepare data, write the hourly CSV and route plots, and return results."""
    prepared = prepare_data(data, column_map)
    summary = summarize_data_span(prepared)
    if summary["warning"]:
        warnings.warn(str(summary["warning"]), UserWarning, stacklevel=2)

    table = aggregate_reliability(
        prepared, n_boot=n_boot, group_by="hour", random_state=random_state
    )
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_path / "reliability_by_route_hour.csv", index=False)
    plot_reliability(table, float(summary["days_covered"]), output_path)
    return table, summary


def _synthetic_data() -> pd.DataFrame:
    """Build a small multi-week dataset for exercising the CLI without MongoDB."""
    rng = np.random.default_rng(7)
    timestamps = pd.date_range(
        end=pd.Timestamp.now(tz="UTC").floor("h"),
        periods=24 * 14,
        freq="h",
    )
    rows = []
    for route_id, base_tti in (("sample_route_1", 1.15), ("sample_route_2", 1.3)):
        for leg_id in ("leg_1", "leg_2"):
            for ts in timestamps:
                rush_factor = 0.25 if ts.tz_convert(TIMEZONE).hour in (8, 9, 17, 18) else 0
                free_s = 300 if leg_id == "leg_1" else 420
                tti = max(0.7, rng.normal(base_tti + rush_factor, 0.12))
                rows.append(
                    {
                        "ts": ts,
                        "route_id": route_id,
                        "leg_id": leg_id,
                        "live_s": tti * free_s,
                        "free_s": free_s,
                    }
                )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    mongo_uri = os.getenv("MONGO_URI")
    if mongo_uri:
        snapshots = load_from_mongo(
            mongo_uri,
            db_name=os.getenv("MONGO_DB_NAME", "roadrel"),
            collection_name=os.getenv("MONGO_COLLECTION", "route_snapshots"),
        )
    else:
        snapshots = _synthetic_data()

    reliability, data_summary = run_analysis(snapshots)
    print(f"Data span: {data_summary['days_covered']:.1f} days")
    if data_summary["warning"]:
        print(data_summary["warning"])
    print(f"Wrote {len(reliability)} hourly route summaries to {OUTPUT_DIR}")
