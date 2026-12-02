import json
from urllib.parse import parse_qs, urlsplit

import pytest


def test_cloud_query_is_owner_scoped_and_cdns_never_receive_session_token(monkeypatch):
    from PhigrosScoreLibrary import Summary
    from PhigrosScoreLibrary.save import write_summary

    from phi_local import cloud

    seen = []

    def get_json(self, relative, token):
        seen.append((relative, token))
        if relative == "users/me":
            return {"objectId": "owner-id", "nickname": "Fixture cloud account"}
        query = parse_qs(urlsplit(relative).query)
        assert json.loads(query["where"][0])["user"]["objectId"] == "owner-id"
        assert query["order"] == ["-updatedAt"]
        return {
            "results": [
                {
                    "user": {"objectId": "owner-id"},
                    "summary": write_summary(Summary()),
                    "gameFile": {"url": "https://files.tapfiles.cn/test"},
                }
            ]
        }

    monkeypatch.setattr(cloud.LeanCloudClient, "_get_json", get_json)
    monkeypatch.setattr(cloud, "download_save", lambda url: b'{"gameRecord":{}}')
    result = cloud.fetch_cloud("a" * 25, "cn")
    assert result["save"]["gameRecord"] == {}
    assert len(seen) == 2


@pytest.mark.parametrize(
    "url",
    [
        "http://files.tapfiles.cn/test",
        "https://127.0.0.1/test",
        "https://evil.example/test",
        "https://tapfiles.cn.evil.example/test",
        "https://secret@files.tapfiles.cn/test",
    ],
)
def test_cloud_download_rejects_untrusted_urls_without_network(url):
    from phi_local.cloud import download_save

    with pytest.raises(ValueError):
        download_save(url)


def test_failed_sync_keeps_previous_report_and_never_echoes_secret(tmp_path):
    from fastapi.testclient import TestClient

    from phi_local.app import create_app
    from phi_local.storage import LocalStore

    old = {"records": [], "rks": 12.5}
    LocalStore(tmp_path).save({"token": "a" * 25, "report": old})

    def broken(token, region):
        raise ValueError("sensitive upstream response " + token)

    with TestClient(create_app(tmp_path, gateway=broken)) as client:
        h = {"X-Phi-Local": client.get("/api/session").json()["csrf"]}
        response = client.post("/api/sync", headers=h)
        assert response.status_code == 502 and "a" * 25 not in response.text
        assert client.get("/api/dashboard").json()["report"] == old
        assert client.post("/api/sync", headers=h).status_code == 429
