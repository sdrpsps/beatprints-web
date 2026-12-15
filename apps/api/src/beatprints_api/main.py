import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from beatprints_api.api.errors import register_exception_handlers
from beatprints_api.api.middleware import request_context_middleware
from beatprints_api.api.routes import catalog_router, posters_router, system_router
from beatprints_api.config import settings
from beatprints_api.logging import configure_logging

configure_logging()


def create_app(web_root: Path | None = None) -> FastAPI:
    app = FastAPI(
        title="BeatPrints API",
        version=settings.build_version,
        description=(
            "通过可切换的音乐平台和歌词来源自动补全资料，或使用调用方提供的完整资料，"
            "生成 BeatPrints 风格的歌曲与专辑 PNG 海报。\n\n"
            "单张返回 PNG，指定 themes 时默认返回 Base64 PNG 数组。搭配 stream=true 可按完成顺序逐张接收 NDJSON。"
            "JSON 响应和 NDJSON 的每一行统一使用 code、data、message 结构。"
        ),
        openapi_tags=[
            {"name": "System", "description": "服务状态检查。"},
            {"name": "Catalog", "description": "搜索音乐资料和查询可用主题。"},
            {"name": "Posters", "description": "生成歌曲或专辑 PNG 海报。"},
        ],
    )

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_credentials=False,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
            expose_headers=["X-Request-ID", "X-Process-Time", "Server-Timing"],
        )

    register_exception_handlers(app)
    app.middleware("http")(request_context_middleware)

    app.include_router(system_router)
    app.include_router(catalog_router)
    app.include_router(posters_router)

    resolved_web_root = web_root or Path(os.getenv("WEB_DIST_DIR", "/app/web"))
    index_file = resolved_web_root / "index.html"
    if index_file.is_file():
        resolved_web_root = resolved_web_root.resolve()
        index_file = resolved_web_root / "index.html"

        @app.api_route(
            "/{path:path}",
            methods=["GET", "HEAD"],
            include_in_schema=False,
        )
        def serve_web_app(path: str) -> FileResponse:
            if path == "v1" or path.startswith("v1/"):
                raise HTTPException(status_code=404, detail="Not Found")
            # Only published homepage routes may resolve to an HTML document.
            # All other missing files and paths must remain genuine 404s.
            pages = {
                "": "index.html",
                "en": "en/index.html",
                "zh-CN": "zh-CN/index.html",
                "zh-TW": "zh-TW/index.html",
                "ja": "ja/index.html",
                "ko": "ko/index.html",
            }
            page = pages.get(path.rstrip("/"))
            requested_file = (
                resolved_web_root / (page if page is not None else path)
            ).resolve()
            if (
                requested_file.is_relative_to(resolved_web_root)
                and requested_file.is_file()
            ):
                return FileResponse(requested_file)
            raise HTTPException(status_code=404, detail="Not Found")

    return app


app = create_app()
