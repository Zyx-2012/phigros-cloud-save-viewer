"""Refresh the public chart-confirmation collection; no player data is sent."""

import json
import re
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
MID = 521730845
SEASON = 4741934
URL = "https://api.bilibili.com/x/polymer/web-space/seasons_archives_list"


def fetch_collection():
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com/"})
    videos = []
    page = 1
    total = None
    while total is None or len(videos) < total:
        # Fixed query ordering matters to this public endpoint's upstream protection.
        url = f"{URL}?mid={MID}&season_id={SEASON}&page_num={page}&page_size=30"
        response = session.get(url, timeout=(8, 30), allow_redirects=False)
        response.raise_for_status()
        if response.is_redirect:
            raise ValueError("unexpected redirect")
        body = response.json()
        if body.get("code") != 0:
            raise ValueError("collection API rejected request")
        data = body["data"]
        if data["meta"]["mid"] != MID or data["meta"]["season_id"] != SEASON:
            raise ValueError("unexpected collection owner")
        count = data["page"]["total"]
        if total is not None and count != total:
            raise ValueError("collection changed during fetch; retry")
        total = count
        batch = data["archives"]
        if not batch or page > 100:
            raise ValueError("incomplete collection")
        videos.extend({"title": item["title"], "bvid": item["bvid"]} for item in batch)
        page += 1
        time.sleep(0.25)
    if len(videos) != total or len({v["bvid"] for v in videos}) != total:
        raise ValueError("duplicate or incomplete results")
    if any(not re.fullmatch(r"BV[0-9A-Za-z]{10}", v["bvid"]) for v in videos):
        raise ValueError("invalid video ID")
    return {"mid": MID, "season": SEASON, "total": total, "videos": videos}


if __name__ == "__main__":
    collection = fetch_collection()
    output = ROOT / "data/chart_videos.json"
    output.write_text(json.dumps(collection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {collection['total']} public collection entries to {output}")
