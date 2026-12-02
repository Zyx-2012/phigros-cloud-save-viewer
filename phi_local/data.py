"""Catalog and bounded, read-only save decoding via PhiCloudAction 1.5.1."""

import csv
import io
import json
import logging
import re
import zipfile
from pathlib import Path

from PhiCloudAction import logger as upstream_logger
from PhiCloudAction import parseSaveDict
from PhigrosScoreLibrary import DifficultyTable
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .scores import LEVELS, analyze

ROOT = Path(__file__).resolve().parents[1]
MAX_SAVE = 8 * 1024 * 1024
VIDEO_TITLE = re.compile(
    r"^\[Phigros/[^]]*谱面确认\]\s*(.*?)\s*\[((?:EZ|HD|IN|AT|SP|LY)(?:/(?:EZ|HD|IN|AT|SP|LY))*)\]$"
)
upstream_logger.setLevel(logging.CRITICAL + 1)  # Upstream debug logs can contain credentials.


class Record(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, strict=True)
    score: int = Field(ge=0, le=1_000_000)
    acc: float = Field(ge=0, le=100)
    fc: bool | int = False


class SaveSchema(BaseModel):
    gameRecord: dict[str, dict[str, Record]]
    user: dict = Field(default_factory=dict)
    gameProgress: dict = Field(default_factory=dict)
    settings: dict = Field(default_factory=dict)


def decode_save(payload: bytes) -> dict:
    if len(payload) > MAX_SAVE:
        raise ValueError("存档超过 8 MiB 限制")
    try:
        if payload.lstrip().startswith(b"{"):
            raw = json.loads(payload)
        else:
            with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                entries = archive.infolist()
                allowed = {"gameRecord", "gameProgress", "gameKey", "user", "settings"}
                if (
                    not entries
                    or len(entries) > 5
                    or len({e.filename for e in entries}) != len(entries)
                    or any(e.filename not in allowed for e in entries)
                    or sum(e.file_size for e in entries) > MAX_SAVE
                ):
                    raise ValueError("存档 ZIP 结构异常或解压后过大")
            raw = parseSaveDict(payload)
        parsed = SaveSchema.model_validate(raw).model_dump()
        if any(level not in LEVELS for levels in parsed["gameRecord"].values() for level in levels):
            raise ValueError("不支持的谱面难度")
        if len(parsed["gameRecord"]) > 10000:
            raise ValueError("存档记录过多")
        return parsed
    except (ValidationError, Exception) as exc:
        raise ValueError(
            "无法解析存档：请使用游戏云存档 ZIP/.save 或 PhiCloudAction 格式 JSON；不支持抓包文本"
        ) from exc


class Catalog:
    def __init__(self):
        self.constants = DifficultyTable.load(str(ROOT / "data/difficulty.tsv")).songs
        self.metadata = {}
        with (ROOT / "data/songs.tsv").open(encoding="utf-8-sig", newline="") as source:
            for row in csv.DictReader(source, delimiter="\t"):
                self.metadata[row["id"]] = {
                    "id": row["id"],
                    "title": row["song"],
                    "composer": row["composer"],
                    "illustrator": row["illustrator"],
                    "charters": {level: row[level + "C"] for level in LEVELS},
                }
        with (ROOT / "data/chart_videos.json").open(encoding="utf-8") as source:
            video_data = json.load(source)
        video_pages_path = ROOT / "data/chart_video_pages.json"
        video_pages = (
            json.loads(video_pages_path.read_text(encoding="utf-8")) if video_pages_path.exists() else {}
        )
        matches = {}
        for video in video_data["videos"]:
            match = VIDEO_TITLE.fullmatch(video["title"])
            if match and re.fullmatch(r"BV[0-9A-Za-z]{10}", video["bvid"]):
                matches.setdefault(match[1].strip().casefold(), []).append(
                    (video["bvid"], match[2].split("/"))
                )
        self.songs = [
            {
                **self.metadata.get(song_id, {"id": song_id, "title": song_id}),
                "difficulties": dict(zip(LEVELS, values)),
            }
            for song_id, values in self.constants.items()
        ]
        title_counts = {}
        for song in self.songs:
            key = song["title"].strip().casefold()
            title_counts[key] = title_counts.get(key, 0) + 1
        for song in self.songs:
            key = song["title"].strip().casefold()
            candidates = matches.get(key, [])
            song["videos"] = {}
            if title_counts[key] == 1:
                for rank in ("EZ", "HD", "IN", "AT", "SP", "LY"):
                    rank_videos = [bvid for bvid, ranks in candidates if rank in ranks]
                    if len(rank_videos) != 1:
                        continue
                    bvid = rank_videos[0]
                    page = video_pages.get(bvid, {}).get(rank)
                    suffix = f"?p={page}" if type(page) is int and page > 0 else ""
                    song["videos"][rank] = f"https://www.bilibili.com/video/{bvid}{suffix}"

    def report(self, save: dict) -> dict:
        return analyze(save, self.constants, self.metadata)
