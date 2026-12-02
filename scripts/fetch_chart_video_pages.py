"""Fetch public video chapter names for exact difficulty links; never sends player data."""

import json
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from phi_local.data import Catalog


def main():
    ids = sorted(
        {urlsplit(url).path.rsplit("/", 1)[-1] for song in Catalog().songs for url in song["videos"].values()}
    )
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0", "Referer": "https://www.bilibili.com/"})
    result = {}
    failed = []
    consecutive = 0
    for video_id in ids:
        try:
            r = session.get(
                "https://api.bilibili.com/x/web-interface/view",
                params={"bvid": video_id},
                timeout=(8, 20),
                allow_redirects=False,
            )
            r.raise_for_status()
            if r.is_redirect:
                raise ValueError("unexpected redirect")
            data = r.json()["data"]
            if data["owner"]["mid"] != 521730845 or data["bvid"] != video_id:
                raise ValueError("unexpected video owner")
            pages = {}
            for item in data["pages"]:
                part = item["part"].strip().upper()
                if part in {"EZ", "HD", "IN", "AT", "SP", "LY"} and part not in pages:
                    pages[part] = item["page"]
            result[video_id] = pages
            consecutive = 0
        except (requests.RequestException, ValueError, KeyError, TypeError):
            failed.append(video_id)
            consecutive += 1
            if consecutive >= 5:
                print("Stopped after five consecutive API failures")
                break
        time.sleep(0.3)
    if failed or len(result) != len(ids):
        raise RuntimeError(f"Incomplete refresh: {len(result)}/{len(ids)}; existing index preserved")
    (ROOT / "data/chart_video_pages.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Videos {len(ids)}; fetched {len(result)}; failed {len(failed)}; not attempted {len(ids) - len(result) - len(failed)}"
    )


if __name__ == "__main__":
    main()
