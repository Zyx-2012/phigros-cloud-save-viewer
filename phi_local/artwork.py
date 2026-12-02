"""Artwork stays local. Downloads only occur on an explicit cache request."""

import hashlib
import io
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image

ART_REV = "5112c09b586ef12ca11dc756198c0dde092c2256"
ART_URL = f"https://raw.githubusercontent.com/Catrong/phi-plugin-ill/{ART_REV}/illLow/"


def fetch_image(url):
    with requests.get(url, timeout=(8, 20), stream=True, allow_redirects=False) as response:
        response.raise_for_status()
        if response.is_redirect:
            raise ValueError("非预期重定向")
        output = bytearray()
        for chunk in response.iter_content(65536):
            output.extend(chunk)
            if len(output) > 2 * 1024 * 1024:
                raise ValueError("曲绘过大")
        return bytes(output)


class ArtworkCache:
    def __init__(self, root: Path, song_ids, fetcher=None):
        self.root = Path(root)
        self.song_ids = set(song_ids)
        self.fetcher = fetcher or fetch_image

    def path(self, song_id):
        # Never use user-controlled file names as filesystem paths.
        return self.root / (hashlib.sha256(song_id.encode()).hexdigest() + ".png")

    def prefetch(self, song_ids):
        ids = list(dict.fromkeys(song_ids))
        if len(ids) > 40 or any(song_id not in self.song_ids for song_id in ids):
            raise ValueError("不支持的曲目 ID 或数量过多")
        self.root.mkdir(parents=True, exist_ok=True)

        def download(song_id):
            path = self.path(song_id)
            if path.exists():
                return "cached"
            temporary = path.with_suffix("." + secrets.token_hex(5) + ".tmp")
            try:
                raw = self.fetcher(ART_URL + quote(song_id, safe="") + ".png")
                with Image.open(io.BytesIO(raw)) as image:
                    if image.width * image.height > 4_000_000:
                        raise ValueError("曲绘尺寸过大")
                    image.convert("RGB").save(temporary, format="PNG")
                os.replace(temporary, path)
                return "downloaded"
            except (requests.RequestException, OSError, ValueError):
                return "failed"
            finally:
                temporary.unlink(missing_ok=True)

        counts = {"downloaded": 0, "cached": 0, "failed": 0}
        with ThreadPoolExecutor(max_workers=4) as executor:
            for status in executor.map(download, ids):
                counts[status] += 1
        return counts
