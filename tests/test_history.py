import json

from fastapi.testclient import TestClient


def test_history_records_only_local_observations_and_forget_clears_all(tmp_path):
    from phi_local.app import create_app

    with TestClient(create_app(tmp_path)) as client:
        index = client.get("/").text
        for view in ("b50", "pgr", "info", "history"):
            assert f'data-view="{view}"' in index
        headers = {"X-Phi-Local": client.get("/api/session").json()["csrf"]}
        assert client.get("/api/history").json()["snapshots"] == []

        def load(score, acc):
            payload = {"gameRecord": {"Credits.Frums": {"IN": {"score": score, "acc": acc}}}}
            return client.post(
                "/api/import", headers=headers, files={"file": ("test.json", json.dumps(payload))}
            )

        assert load(900000, 95).status_code == 200
        assert load(900000, 95).status_code == 200
        assert len(client.get("/api/history").json()["snapshots"]) == 1
        assert load(1000000, 100).status_code == 200
        history = client.get("/api/history").json()
        assert len(history["snapshots"]) == 2
        assert history["changes"][0]["after"]["score"] == 1000000
        assert history["changes"][0]["before"]["score"] == 900000
        assert history["snapshots"][-1]["rks"] > history["snapshots"][0]["rks"]
        assert b"Credits.Frums" not in (tmp_path / "state.enc").read_bytes()
        assert client.get("/api/reports/pgr").status_code == 200
        assert client.get("/api/reports/b50").status_code == 200
        assert client.get("/api/reports/bad").status_code == 404
        assert client.get("/report-assets/../model/api/phiApiClient.js").status_code == 404
        assert client.post("/api/forget", headers=headers).status_code == 200
        assert client.get("/api/history").json()["snapshots"] == []
        assert client.get("/api/reports/pgr").status_code == 409


def test_old_encrypted_cached_report_is_recomputed_without_cloud_access(tmp_path):
    from phi_local.app import create_app
    from phi_local.data import Catalog
    from phi_local.storage import LocalStore

    report = Catalog().report({"gameRecord": {"Credits.Frums": {"IN": {"score": 999999, "acc": 99.99}}}})
    report["suggestions"] = []
    report.pop("version", None)
    LocalStore(tmp_path).save({"report": report, "source": "import"})
    with TestClient(create_app(tmp_path)) as client:
        data = client.get("/api/dashboard").json()
        assert data["report"]["version"] == 2
        assert data["report"]["suggestions"]
        assert client.get("/api/history").json()["snapshots"] == []
