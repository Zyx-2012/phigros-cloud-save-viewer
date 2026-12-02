import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path):
    from phi_local.app import create_app

    with TestClient(create_app(tmp_path)) as client:
        yield client


def headers(client):
    return {"X-Phi-Local": client.get("/api/session").json()["csrf"]}


def test_unbound_real_http_flow_import_b30_and_forget(client):
    assert client.get("/").status_code == 200
    assert client.get("/api/dashboard").json()["report"] is None
    h = headers(client)
    raw = {"gameRecord": {"Credits.Frums": {"IN": {"score": 1000000, "acc": 100, "fc": True}}}}
    response = client.post(
        "/api/import", headers=h, files={"file": ("offline.json", json.dumps(raw), "application/json")}
    )
    assert response.status_code == 200, response.text
    data = client.get("/api/dashboard").json()
    assert data["source"] == "import"
    assert data["report"]["phi"][0]["title"] == "Credits"
    assert "token" not in data
    assert client.post("/api/forget", headers=h).status_code == 200
    assert client.get("/api/dashboard").json()["report"] is None


def test_csrf_origin_host_and_csp(client):
    assert client.post("/api/forget").status_code == 403
    assert (
        client.post("/api/forget", headers={**headers(client), "Origin": "https://evil.example"}).status_code
        == 403
    )
    assert client.get("/api/dashboard", headers={"Host": "evil.example"}).status_code == 400
    assert "default-src 'self'" in client.get("/").headers["Content-Security-Policy"]
    assert client.get("/api/dashboard").headers["cache-control"] == "no-store"
    assert client.post("/api/sync", headers=headers(client)).status_code == 409
    assert (
        client.post(
            "/api/import", headers=headers(client), files={"file": ("bad", b"not a save")}
        ).status_code
        == 422
    )


def test_qr_flow_pending_success_credentials_never_returned(tmp_path):
    from PhigrosScoreLibrary.login import QrCodeData, TokenPollResult, TokenPollStatus

    from phi_local.app import create_app

    class Login:
        def __init__(self, **kwargs):
            self.tap_tap = self

        def request_qr_code(self):
            return QrCodeData(
                "secret-device",
                "device",
                "https://accounts.taptap.cn/device?test=1",
                300,
                1,
                datetime.now(UTC),
            )

        def poll_token(self, data):
            return TokenPollResult(TokenPollStatus.SUCCEEDED, SimpleNamespace())

        def complete(self, token):
            return SimpleNamespace(session_token="a" * 25, nickname="Test player")

    with TestClient(create_app(tmp_path, login_factory=Login)) as client:
        h = headers(client)
        start = client.post("/api/auth/start", headers=h, json={"region": "cn"}).json()
        assert start["qr_image"].startswith("data:image/png;base64,")
        assert "secret-device" not in json.dumps(start)
        done = client.post("/api/auth/poll", headers=h, json={"id": start["id"]})
        assert done.json()["status"] == "bound"
        text = client.get("/api/dashboard").text
        assert '"bound":true' in text and "a" * 25 not in text
        assert b"a" * 25 not in (tmp_path / "state.enc").read_bytes()
        assert client.post("/api/auth/poll", headers=h, json={"id": start["id"]}).status_code == 410


def test_cloud_sync_persists_and_reuses_cache_without_network(tmp_path):
    from phi_local.app import create_app
    from phi_local.storage import LocalStore

    LocalStore(tmp_path).save({"token": "a" * 25, "region": "cn", "nickname": "test"})
    calls = []

    def gateway(token, region):
        calls.append(region)
        return {
            "nickname": "Cloud player",
            "summary": {"rankingScore": 15.2},
            "save": {"gameRecord": {"Credits.Frums": {"IN": {"score": 1000000, "acc": 100}}}},
        }

    with TestClient(create_app(tmp_path, gateway=gateway)) as client:
        assert client.post("/api/sync", headers=headers(client)).status_code == 200
        assert client.get("/api/dashboard").json()["source"] == "cloud"
        assert len(client.get("/api/catalog").json()["songs"]) > 300
    with TestClient(create_app(tmp_path, gateway=gateway)) as client:
        assert client.get("/api/dashboard").json()["nickname"] == "Cloud player"
    assert calls == ["cn"]


@pytest.mark.parametrize("length", ["invalid", "-1"])
def test_invalid_content_length_is_rejected_without_crashing(client, length):
    response = client.post("/api/forget", headers={**headers(client), "Content-Length": length})
    assert response.status_code == 400
