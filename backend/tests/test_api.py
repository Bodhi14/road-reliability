from roadrel import api


def test_health_reports_configured_data_mode(monkeypatch):
    monkeypatch.setenv("DATA_MODE", "synthetic")

    assert api.health() == {"status": "ok", "data_mode": "synthetic"}
