import json

from fastapi.testclient import TestClient


def test_analysis_requires_explicit_action_and_sends_only_scores(tmp_path, monkeypatch):
    from phi_local import chart_analysis
    from phi_local.app import create_app

    calls = []

    def fake_analyze(records):
        calls.append(records)
        return {
            "threshold": 10.0,
            "recordCount": 1,
            "totalVotes": 40,
            "insufficient": False,
            "radar": {"grids": [], "axes": [], "points": "", "categories": []},
            "strong": [{"name": "快交互", "rks": 12.3}],
            "weak": [],
        }

    monkeypatch.setattr(chart_analysis, "fetch_analysis", fake_analyze)
    with TestClient(create_app(tmp_path)) as client:
        h = {"X-Phi-Local": client.get("/api/session").json()["csrf"]}
        save = {
            "user": {"avatar": "Credits"},
            "gameRecord": {"Credits.Frums": {"IN": {"score": 999000, "acc": 99.5, "fc": True}}},
        }
        assert (
            client.post("/api/import", headers=h, files={"file": ("x.json", json.dumps(save))}).status_code
            == 200
        )
        assert calls == []
        assert client.get("/api/dashboard").json()["analysis_status"] == "not_calculated"
        assert client.post("/api/chart-analysis", headers=h).status_code == 200
        assert client.get("/api/dashboard").json()["analysis_status"] == "ready"
        assert calls == [{"Credits.Frums.0": [None, None, {"score": 999000, "acc": 99.5, "fc": True}, None]}]
        html = client.get("/api/reports/pgr").text
        assert "快交互" in html and "12.30" in html
        assert client.post("/api/forget", headers=h).status_code == 200
        assert client.get("/api/reports/pgr").status_code == 409


def test_stale_analysis_rejected_even_if_import_timestamp_is_identical(tmp_path, monkeypatch):
    from phi_local import app, chart_analysis

    monkeypatch.setattr(app, "now", lambda: "2026-10-31T00:00:00+00:00")
    save = {"gameRecord": {"Credits.Frums": {"IN": {"score": 999000, "acc": 99.5, "fc": True}}}}
    with TestClient(app.create_app(tmp_path)) as client:
        h = {"X-Phi-Local": client.get("/api/session").json()["csrf"]}

        def import_save():
            return client.post("/api/import", headers=h, files={"file": ("x.json", json.dumps(save))})

        assert import_save().status_code == 200

        def racing_analysis(records):
            assert import_save().status_code == 200
            return {"radar": {}, "insufficient": False}

        monkeypatch.setattr(chart_analysis, "fetch_analysis", racing_analysis)
        assert client.post("/api/chart-analysis", headers=h).status_code == 409
