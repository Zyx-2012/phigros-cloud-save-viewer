"""Explicit PhiHub analysis: send score records only, never account credentials."""

import requests

API_URL = "https://phib19.top:8080/chartsTag/get/b30Analysis"
LEVELS = ("EZ", "HD", "IN", "AT")


def records_payload(records):
    result = {}
    for record in records:
        if record["level"] not in LEVELS:
            continue
        song_id = record["id"]
        if not song_id.endswith(".0"):
            song_id += ".0"
        scores = result.setdefault(song_id, [None] * 4)
        scores[LEVELS.index(record["level"])] = {key: record[key] for key in ("score", "acc", "fc")}
    if len(result) > 1000:
        raise ValueError("谱面数量超过服务限制")
    return result


def fetch_analysis(records):
    response = requests.post(API_URL, json={"gameRecord": records}, timeout=(8, 40), allow_redirects=False)
    response.raise_for_status()
    if 300 <= response.status_code < 400:
        raise ValueError("非预期重定向")
    data = response.json()["data"]
    if not isinstance(data, dict) or not isinstance(data.get("radar"), dict):
        raise TypeError("分析结果格式无效")
    return data
