"""Local adapter for the pinned phi-plugin HTML/CSS report. No public score API."""

import json
import mimetypes
import os
import re
import shutil
import subprocess
import threading
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .data import ROOT

ASSETS = ROOT / "vendor/phi-plugin/resources"
RENDER_GUARD = threading.Lock()


def asset(path: str) -> tuple[bytes, str]:
    """Serve only report images/fonts/CSS, never vendor code or user state."""
    target = (ASSETS / path).resolve()
    if not target.is_relative_to((ASSETS / "html").resolve()) or target.suffix.lower() not in {
        ".png",
        ".jpg",
        ".jpeg",
        ".svg",
        ".ttf",
        ".css",
    }:
        raise FileNotFoundError(path)
    content = target.read_bytes()
    if path == "html/common/common.css":
        text = content.decode("utf-8")
        text = re.sub(r"@import[^;]+;", "", text)
        # Keep the supplied PHI font; use installed CJK fonts instead of downloading ~100MB.
        text = re.sub(r"@font-face\s*\{[^}]+\}", lambda m: m[0] if '"PHI"' in m[0] else "", text)
        content = text.encode()
    return content, mimetypes.guess_type(target)[0] or "application/octet-stream"


def render_html(state: dict, mode: str = "b30") -> str:
    if mode not in {"b30", "b50", "pgr"}:
        raise ValueError("不支持的报告类型")
    report = state["report"]
    suggestions = {(r["id"], r["level"]): r for r in report["suggestions"]}

    def card(record, number=0):
        suggestion = suggestions.get((record["id"], record["level"]))
        return {
            **record,
            "num": number,
            "rank": record["level"],
            "song": record["title"],
            "illustration": "/api/art/" + record["id"],
            "Rating": "phi" if record["grade"] == "φ" else record["grade"],
            "suggestType": "ap" if suggestion and suggestion.get("requires_ap") else "normal",
            "suggest": ("AP" if suggestion["requires_ap"] else f"{suggestion['target_acc']:.2f}%")
            if suggestion
            else "无法推分",
            "accAvg": None,
            "cpToOld": None,
        }

    records = [r for r in report["records"] if r["difficulty"] is not None]
    phi = [card(r) for r in report["phi"]]
    progress = state.get("progress") or {}
    rank = int(progress.get("challengeModeRank", 0))
    requested_avatar = (state.get("user") or {}).get("avatar") or (state.get("summary") or {}).get("avatar")
    if not isinstance(requested_avatar, str):
        requested_avatar = ""
    available_avatars = {p.stem for p in (ASSETS / "html/avatar").glob("*.png")}
    aliases = {"Cipher : /2&//<|0": "Cipher1", "Oblivion: PHIN": "OblivionPHIN"}
    requested_avatar = aliases.get(requested_avatar, requested_avatar)
    if requested_avatar not in available_avatars:
        requested_avatar = next(
            (r["title"] for r in report["records"] if r["id"] == requested_avatar.removesuffix(".0")),
            requested_avatar.removesuffix(".0"),
        )
    avatar = requested_avatar if requested_avatar in available_avatars else "Introduction"
    payload = {
        "testonly": "TEST ONLY"
        in (state.get("nickname", "") + str((state.get("user") or {}).get("selfIntro", ""))),
        "mode": mode,
        "source": state.get("source"),
        "tagAnalysis": state.get("tag_analysis"),
        "gameuser": {
            "PlayerId": state.get("nickname", "Player"),
            "rks": report["rks"],
            "avatar": avatar,
            "ChallengeMode": min(5, max(0, rank // 100)),
            "ChallengeModeRank": rank % 100,
            "data": " / ".join(map(str, progress.get("money", []))) or "—",
        },
        "Date": state.get("synced_at", ""),
        "phi": phi + [None] * (3 - len(phi)),
        "stats": [{"title": k, **v} for k, v in report["stats"].items()],
        "b19_list": [card(r, i + 1) for i, r in enumerate(records[: 47 if mode == "b50" else 33])],
        "background": "/api/art/" + records[0]["id"]
        if records
        else "/report-assets/html/otherimg/phigros.png",
        "spInfo": [
            "B50 · P3 + 47 条扩展成绩" if mode == "b50" else mode.upper(),
            "本地定数快照" if avatar == requested_avatar else "头像未匹配 · 显示默认头像",
        ],
    }
    if state.get("synced_at"):
        payload["Date"] = (
            datetime.fromisoformat(state["synced_at"]).astimezone().strftime("%Y/%m/%d %H:%M:%S")
        )
    node = shutil.which("node")
    if not node:
        raise RuntimeError("报告需要 Node.js；模板编译器已随项目保存，无需 npm 安装")
    result = subprocess.run(
        [node, str(ROOT / "scripts/render_report.cjs")],
        check=False,
        input=json.dumps(payload, ensure_ascii=False),
        capture_output=True,
        encoding="utf-8",
        timeout=25,
        cwd=ROOT,
    )
    if result.returncode:
        raise RuntimeError("模板渲染失败，请检查随项目保存的模板与 third_party/art-template")
    return result.stdout


def browser_launch_options() -> dict:
    if os.environ.get("PHI_BROWSER_CHANNEL") == "chromium":
        return {"headless": True}
    return {"channel": "msedge", "headless": True}


def render_png(state: dict, artwork: Path, mode="b30") -> bytes:
    """Render in a disposable browser. Route every request locally; never use the network."""
    from playwright.sync_api import sync_playwright

    html = render_html(state, mode)
    with RENDER_GUARD, sync_playwright() as playwright:
        browser = playwright.chromium.launch(**browser_launch_options())
        try:
            page = browser.new_page(viewport={"width": 1200, "height": 900}, device_scale_factor=1)

            def fulfill(route):
                parts = urlsplit(route.request.url)
                if parts.netloc != "phi-report.invalid":
                    route.abort()
                    return
                path = unquote(parts.path)
                try:
                    if path == "/report":
                        body, kind = html.encode(), "text/html; charset=utf-8"
                    elif path.startswith("/report-assets/"):
                        body, kind = asset(path.removeprefix("/report-assets/"))
                    elif path == "/static/report-local.css":
                        body, kind = (ROOT / "web/report-local.css").read_bytes(), "text/css"
                    elif path.startswith("/api/art/"):
                        from .artwork import ArtworkCache

                        song = path.removeprefix("/api/art/")
                        if song not in {r["id"] for r in state["report"]["records"]}:
                            raise FileNotFoundError(song)
                        cache = ArtworkCache(artwork, {})
                        cached = cache.path(song)
                        if cached.exists():
                            body, kind = cached.read_bytes(), "image/png"
                        else:
                            body = b'<svg xmlns="http://www.w3.org/2000/svg" width="480" height="270"><rect width="480" height="270" fill="#253c4c"/><text x="120" y="140" fill="white">NO ARTWORK</text></svg>'
                            kind = "image/svg+xml"
                    else:
                        raise FileNotFoundError(path)
                    route.fulfill(status=200, content_type=kind, body=body)
                except (OSError, ValueError):
                    route.fulfill(status=404, body="not found")

            page.route("**/*", fulfill)
            page.goto("http://phi-report.invalid/report", wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            return page.screenshot(full_page=True)
        finally:
            browser.close()
