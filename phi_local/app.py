"""Local HTTP API. No cloud credentials are ever sent to the frontend."""

import base64
import copy
import io
import secrets
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

import qrcode
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PhigrosScoreLibrary import PhigrosLogin, TapTapRegion
from PhigrosScoreLibrary.login import TokenPollStatus
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .cloud import fetch_cloud
from .data import MAX_SAVE, ROOT, Catalog, decode_save
from .history import append_snapshot, public_history
from .storage import LocalStore


def now():
    return datetime.now(UTC).isoformat()


class RegionBody(BaseModel):
    region: str = "cn"


class PollBody(BaseModel):
    id: str


def create_app(data_dir: Path | None = None, gateway=None, login_factory=None):
    app = FastAPI(title="Phi Local", docs_url=None, redoc_url=None, openapi_url=None)
    store = LocalStore(data_dir or ROOT / ".local")
    catalog = Catalog()
    state = store.load()  # Fail closed on corrupt ciphertext, never silently erase a user's account.
    if (
        state.get("report")
        and state["report"].get("version") != 2
        and {"records", "best", "phi", "stats", "suggestions"} <= state["report"].keys()
    ):
        records = {}
        for record in state["report"]["records"]:
            records.setdefault(record["id"], {})[record["level"]] = {
                key: record[key] for key in ("score", "acc", "fc")
            }
        # In-memory migration only: no network, no invented historical snapshot or extra credential copy.
        state["report"] = catalog.report({"gameRecord": records})
    guard = threading.RLock()
    csrf = secrets.token_urlsafe(32)
    pending = {}
    analysis_cache = {}
    last_login = [0.0]
    gateway = gateway or fetch_cloud
    login_factory = login_factory or PhigrosLogin
    app.state.store, app.state.catalog = store, catalog

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]", "testserver"])

    @app.middleware("http")
    async def local_security(request: Request, call_next):
        client_host = request.client.host if request.client else ""
        if client_host not in ("127.0.0.1", "::1", "localhost", "testclient"):
            return JSONResponse({"detail": "仅允许本机访问"}, status_code=403)
        if request.url.path.startswith("/api/") and request.method != "GET":
            origin = request.headers.get("origin")
            origin_ok = origin is None or origin == str(request.base_url).rstrip("/")
            if not origin_ok or not secrets.compare_digest(request.headers.get("x-phi-local", ""), csrf):
                return JSONResponse({"detail": "本地会话校验失败，请刷新页面"}, status_code=403)
            length = request.headers.get("content-length", "0")
            if not length.isascii() or not length.isdecimal() or len(length) > 12:
                return JSONResponse({"detail": "请求长度无效"}, status_code=400)
            if int(length) > MAX_SAVE + 65536:
                return JSONResponse({"detail": "请求过大"}, status_code=413)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
            "connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        if request.url.path.startswith("/api/reports/"):
            response.headers["X-Frame-Options"] = "SAMEORIGIN"
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'none'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data:; font-src 'self'; frame-ancestors 'self'; object-src 'none'; base-uri 'none'"
            )
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Pydantic's default error response can echo submitted sensitive input.
        return JSONResponse({"detail": "请求格式错误"}, status_code=422)

    @app.get("/")
    def index():
        return FileResponse(ROOT / "web/index.html")

    @app.get("/api/session")
    def session():
        return {"csrf": csrf}

    @app.get("/api/dashboard")
    def dashboard():
        with guard:
            return {
                "bound": bool(state.get("token")),
                "nickname": state.get("nickname", "未绑定账号"),
                "region": state.get("region", "cn"),
                "source": state.get("source"),
                "synced_at": state.get("synced_at"),
                "summary": state.get("summary"),
                "report": state.get("report"),
                "analysis_status": "not_calculated"
                if not analysis_cache
                else "insufficient"
                if analysis_cache.get("insufficient", True)
                else "ready",
                "user": state.get("user"),
                "progress": state.get("progress"),
                "settings": state.get("settings"),
                "catalog_count": len(catalog.songs),
            }

    @app.get("/api/catalog")
    def songs():
        return {"songs": catalog.songs}

    def update_report(save, source, nickname=None, summary=None):
        analysis_cache.clear()
        report = catalog.report(save)
        replacement = {
            **state,
            "report": report,
            "source": source,
            "summary": summary,
            "synced_at": now(),
            "user": save.get("user", {}),
            "progress": save.get("gameProgress", {}),
            "settings": save.get("settings", {}),
        }
        if nickname is not None:
            replacement["nickname"] = nickname
        replacement["history"] = append_snapshot(
            state.get("history"), report, replacement["synced_at"], source
        )
        store.save(replacement)
        state.clear()
        state.update(replacement)
        return {"ok": True, "warnings": report["warnings"]}

    @app.get("/api/history")
    def history():
        with guard:
            return public_history(state.get("history"))

    @app.post("/api/import")
    def import_save(file: Annotated[UploadFile, File()]):
        with guard:
            payload = file.file.read(MAX_SAVE + 1)
            try:
                save = decode_save(payload)
                return update_report(save, "import", "本地导入存档")
            except ValueError as exc:
                raise HTTPException(422, "存档格式无效或超过限制；请选择 .save/ZIP 或解析后的 JSON") from exc

    @app.post("/api/sync")
    def sync():
        with guard:
            if not state.get("token"):
                raise HTTPException(409, "请先扫码绑定 TapTap")
            elapsed = time.time() - state.get("last_cloud_request", 0)
            if elapsed < 30:
                raise HTTPException(429, f"请在 {int(30 - elapsed) + 1} 秒后再同步")
            state["last_cloud_request"] = time.time()
            try:
                fetched = gateway(state["token"], state.get("region", "cn"))
                return update_report(fetched["save"], "cloud", fetched["nickname"], fetched.get("summary"))
            except Exception as exc:
                # Do not return upstream errors: some include request/credential payloads.
                raise HTTPException(
                    502, "云存档同步失败：请检查网络、区服与游戏内云存档；凭据失效时重新扫码。原缓存保留。"
                ) from exc

    @app.post("/api/forget")
    def forget():
        with guard:
            pending.clear()
            analysis_cache.clear()
            store.clear()
            state.clear()
        return {"ok": True}

    @app.post("/api/auth/start")
    def auth_start(body: RegionBody):
        if body.region not in ("cn", "global"):
            raise HTTPException(422, "不支持的区服")
        with guard:
            if time.monotonic() - last_login[0] < 3:
                raise HTTPException(429, "请稍后再申请二维码")
            last_login[0] = time.monotonic()
            pending.clear()
            try:
                login = login_factory(
                    region=TapTapRegion.GLOBAL if body.region == "global" else TapTapRegion.CHINA, timeout=20
                )
                data = login.request_qr_code()
                parts = urlsplit(data.url)
                if parts.scheme != "https" or not (parts.hostname or "").endswith(
                    (".taptap.cn", ".taptap.com", ".tapapis.cn", ".tapapis.com")
                ):
                    raise ValueError("非预期的二维码地址")
                buffer = io.BytesIO()
                qrcode.make(data.url).save(buffer, format="PNG")
                identifier = secrets.token_urlsafe(24)
                pending[identifier] = {
                    "login": login,
                    "data": data,
                    "region": body.region,
                    "next_poll": 0,
                    "interval": max(data.interval_seconds, 2),
                }
                return {
                    "id": identifier,
                    "url": data.url,
                    "expires_at": data.expires_at().isoformat(),
                    "interval": max(data.interval_seconds, 2),
                    "qr_image": "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode(),
                }
            except Exception as exc:
                raise HTTPException(502, "无法向 TapTap 申请二维码，请检查网络后重试") from exc

    @app.post("/api/auth/cancel")
    def auth_cancel():
        with guard:
            pending.clear()
        return {"ok": True}

    @app.post("/api/auth/poll")
    def auth_poll(body: PollBody):
        with guard:
            item = pending.get(body.id)
            if not item:
                raise HTTPException(410, "登录已取消或完成，请重新申请二维码")
            if item["data"].is_expired(datetime.now(UTC)):
                pending.clear()
                raise HTTPException(410, "二维码已过期")
            if time.monotonic() < item["next_poll"]:
                return {"status": "pending", "interval": item["interval"]}
            item["next_poll"] = time.monotonic() + item["interval"]
            try:
                result = item["login"].tap_tap.poll_token(item["data"])
                if result.status is TokenPollStatus.SLOW_DOWN:
                    item["interval"] += 2
                if result.token is None:
                    return {"status": "pending", "interval": item["interval"]}
                account = item["login"].complete(result.token)
                replacement = {
                    "token": account.session_token,
                    "region": item["region"],
                    "nickname": account.nickname or "Phigros Player",
                }
                store.save(replacement)
                state.clear()
                state.update(replacement)
                pending.clear()
                return {"status": "bound"}
            except Exception as exc:
                pending.clear()
                raise HTTPException(502, "TapTap 授权未完成或被拒绝，请重新扫码") from exc

    from .artwork import ArtworkCache
    from .reports import asset, render_html, render_png

    artwork = ArtworkCache(ROOT / "data/artwork", catalog.constants)

    @app.post("/api/chart-analysis")
    def chart_analysis():
        from . import chart_analysis as analysis

        with guard:
            if not state.get("report"):
                raise HTTPException(409, "请先同步或导入存档")
            report = state["report"]
            records = analysis.records_payload(report["records"])
        try:
            result = analysis.fetch_analysis(records)
        except Exception as exc:
            raise HTTPException(502, "谱面分析服务不可用，请稍后重试") from exc
        with guard:
            if report is not state.get("report"):
                raise HTTPException(409, "存档已变化，请重新计算谱面分析")
            analysis_cache.clear()
            analysis_cache.update(result)
        return {"ok": True, "insufficient": result.get("insufficient", True)}

    @app.get("/api/art/{song_id:path}")
    def get_art(song_id: str):
        if song_id not in catalog.constants:
            raise HTTPException(404, "曲目不存在")
        path = artwork.path(song_id)
        if path.exists():
            return FileResponse(path, media_type="image/png")
        return Response(
            '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="270">'
            '<rect width="480" height="270" fill="#253c4c"/>'
            '<text x="240" y="142" text-anchor="middle" fill="#9ab2c1" '
            'font-size="20" font-family="sans-serif">NO ARTWORK</text></svg>',
            media_type="image/svg+xml",
        )

    @app.post("/api/artwork/cache")
    def cache_artwork():
        with guard:
            if not state.get("report"):
                raise HTTPException(409, "请先同步或导入存档")
            report = state["report"]
            ids = [record["id"] for record in report["phi"] + report["records"][:47]]
        return artwork.prefetch(ids)

    @app.get("/api/b30.png")
    def b30_png():
        return report_png("b30")

    @app.get("/report-assets/{path:path}")
    def report_asset(path: str):
        try:
            content, kind = asset(path)
            return Response(content, media_type=kind)
        except (OSError, ValueError):
            raise HTTPException(404, "资源不存在") from None

    @app.get("/api/reports/{mode}")
    def report_html(mode: str):
        if mode not in {"b30", "b50", "pgr"}:
            raise HTTPException(404, "报告不存在")
        with guard:
            if not state.get("report"):
                raise HTTPException(409, "请先同步或导入存档")
            snapshot = copy.deepcopy(state)
            snapshot["tag_analysis"] = copy.deepcopy(analysis_cache) or None
        try:
            return HTMLResponse(render_html(snapshot, mode))
        except Exception as exc:
            raise HTTPException(503, "报告渲染不可用，请检查 Node.js 与本地模板资源") from exc

    @app.get("/api/report-images/{mode}.png")
    def report_png(mode: str):
        if mode not in {"b30", "b50", "pgr"}:
            raise HTTPException(404, "报告不存在")
        with guard:
            if not state.get("report"):
                raise HTTPException(409, "请先同步或导入存档")
            snapshot = copy.deepcopy(state)
            snapshot["tag_analysis"] = copy.deepcopy(analysis_cache) or None
        try:
            return Response(
                render_png(snapshot, artwork.root, mode),
                media_type="image/png",
                headers={"Content-Disposition": f'attachment; filename="Phigros-{mode.upper()}.png"'},
            )
        except Exception as exc:
            raise HTTPException(503, "图片渲染不可用，请检查 Edge、Playwright 和本地模板资源") from exc

    app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")
    return app
