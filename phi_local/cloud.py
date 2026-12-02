"""Read-only LeanCloud gateway; explicit owner query fixes ambiguous cloud saves."""

import hashlib
import io
import json
from urllib.parse import urlencode, urlsplit

import requests
from PhigrosScoreLibrary import LeanCloudClient, TapTapRegion
from PhigrosScoreLibrary.accounts import LeanCloudApp
from PhigrosScoreLibrary.save import parse_summary

from .data import MAX_SAVE, decode_save


def download_save(url: str) -> bytes:
    parts = urlsplit(url)
    host = parts.hostname or ""
    allowed = (
        "tapfiles.cn",
        "tapfiles.com",
        "tapapis.cn",
        "tapapis.com",
        "leancloud.cn",
        "lcfile.com",
        "clouddn.com",
        "cloudfront.net",
    )
    if (
        parts.scheme != "https"
        or parts.username
        or parts.password
        or parts.port not in (None, 443)
        or not any(host == suffix or host.endswith("." + suffix) for suffix in allowed)
    ):
        raise ValueError("云存档下载地址不在受信任的 HTTPS CDN 中")
    with requests.get(url, timeout=(10, 30), stream=True, allow_redirects=False) as response:
        response.raise_for_status()
        if response.is_redirect:
            raise ValueError("拒绝云存档的非预期重定向")
        output = io.BytesIO()
        for chunk in response.iter_content(65536):
            output.write(chunk)
            if output.tell() > MAX_SAVE:
                raise ValueError("云存档超过大小限制")
        return output.getvalue()


def fetch_cloud(token: str, region: str) -> dict:
    app = LeanCloudApp.for_region(TapTapRegion.GLOBAL if region == "global" else TapTapRegion.CHINA)
    api = LeanCloudClient(app=app, timeout=25, minimum_request_interval=0.5)
    user = api._get_json("users/me", token)
    owner = user.get("objectId")
    if not owner:
        raise ValueError("登录身份无效")
    query = urlencode(
        {
            "where": json.dumps(
                {"user": {"__type": "Pointer", "className": "_User", "objectId": owner}},
                separators=(",", ":"),
            ),
            "order": "-updatedAt",
            "limit": 1,
            "include": "gameFile",
        }
    )
    payload = api._get_json("classes/_GameSave?" + query, token)
    results = payload.get("results", [])
    if not results:
        raise ValueError("账号没有云存档，请先在游戏中上传云存档")
    record = results[0]
    if record.get("user", {}).get("objectId") != owner:
        raise ValueError("云存档归属不一致，已拒绝读取")
    file = record["gameFile"]
    raw = download_save(file["url"])
    checksum = file.get("metaData", {}).get("_checksum")
    if checksum and hashlib.md5(raw).hexdigest() != checksum:
        raise ValueError("云存档完整性校验失败")
    summary = parse_summary(record["summary"]).to_dict()
    summary["updatedAt"] = record.get("updatedAt")
    return {
        "nickname": user.get("nickname") or "Phigros Player",
        "summary": summary,
        "save": decode_save(raw),
    }
