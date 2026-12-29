import numpy as np
import pandas as pd

from road_reliability import (
    aggregate_reliability,
    prepare_data,
    run_analysis,
    summarize_data_span,
)


def _snapshots():
    return pd.DataFrame(
        [
            {
                "ts": "2026-12-01T02:30:00+00:00",
                "route_id": "route_a",
                "leg_id": "leg_1",
                "live_s": 200,
                "free_s": 100,
            },
            {
                "ts": "2026-12-01T02:40:00+00:00",
                "route_id": "route_a",
                "leg_id": "leg_1",
                "live_s": 100,
                "free_s": 100,
            },
            {
                "ts": "2026-12-01T02:50:00+00:00",
                "route_id": "route_a",
                "leg_id": "leg_1",
                "live_s": 100,
                "free_s": 0,
            },
            {
                "ts": None,
                "route_id": "route_a",
                "leg_id": "leg_1",
                "live_s": 100,
                "free_s": 100,
            },
        ]
    )


def test_prepare_data_converts_timezone_and_filters_invalid_rows():
    prepared = prepare_data(_snapshots())

    assert len(prepared) == 2
    assert prepared["ts"].dt.tz is not None
    assert prepared.iloc[0]["ts"].hour == 8
    assert prepared.iloc[0]["hour"] == 8
    assert prepared.iloc[0]["day_of_week"] == 1
    assert prepared.iloc[0]["hour_of_week"] == 32
    assert prepared["tti"].tolist() == [2.0, 1.0]


def test_aggregate_reliability_computes_metrics_and_bootstrap_intervals():
    prepared = prepare_data(_snapshots())
    table = aggregate_reliability(prepared, n_boot=50)
    row = table.iloc[0]

    assert row["route_id"] == "route_a"
    assert row["hour"] == 8
    assert row["n"] == 2
    assert np.isclose(row["mean_tti"], 1.5)
    assert np.isclose(row["median_tti"], 1.5)
    assert np.isclose(row["tti_95"], 1.95)
    assert np.isclose(row["buffer_index"], 0.3)
    assert row["tti_95_ci_lower"] <= row["tti_95_ci_upper"]
    assert row["buffer_index_ci_lower"] <= row["buffer_index_ci_upper"]


def test_run_analysis_writes_hourly_csv_and_route_plot(tmp_path):
    table, summary = run_analysis(_snapshots(), output_dir=tmp_path, n_boot=20)

    assert summary["exploratory"] is True
    assert "56 days" in summary["warning"]
    assert (tmp_path / "reliability_by_route_hour.csv").is_file()
    assert (tmp_path / "reliability_route_a.png").is_file()
    assert len(table) == 1


def test_summarize_data_span_marks_eight_weeks_as_non_exploratory():
    data = prepare_data(_snapshots())
    data.loc[1, "ts"] = data["ts"].min() + pd.Timedelta(days=56)

    summary = summarize_data_span(data)

    assert summary["days_covered"] == 56
    assert summary["exploratory"] is False
    assert summary["warning"] is None
