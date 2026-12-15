import asyncio
import logging
import time
from collections.abc import AsyncIterator, Generator
from contextlib import AsyncExitStack, closing, contextmanager
from itertools import chain
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Body, Depends
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response, StreamingResponse
from pydantic import TypeAdapter

from beatprints_api.api.dependencies import require_api_key
from beatprints_api.config import settings
from beatprints_api.exceptions import (
    AppError,
    IntegrationNotConfiguredError,
    InvalidInputError,
    UpstreamError,
    UpstreamServiceError,
)
from beatprints_api.integrations.region import use_region
from beatprints_api.logging import log_event
from beatprints_api.models import ApiResponse, AlbumPosterRequest, TrackPosterRequest
from beatprints_api.models.poster import PosterImage
from beatprints_api.services import posters as poster_service
from beatprints_api.services.rendering import PosterResult

router = APIRouter(
    prefix="/v1/posters",
    tags=["Posters"],
    dependencies=[Depends(require_api_key)],
)
logger = logging.getLogger(__name__)
poster_slots = asyncio.Semaphore(settings.max_concurrent_jobs)
STREAM_TYPE = "application/x-ndjson"
StreamLine = ApiResponse[PosterImage | dict[str, str]]
_stream_line = TypeAdapter(StreamLine)
ERROR_RESPONSES = {
    401: {"model": ApiResponse[object], "description": "API Key 缺失或错误。"},
    422: {"model": ApiResponse[object], "description": "请求参数或输入组合不合法。"},
    502: {"model": ApiResponse[object], "description": "上游数据或封面服务失败。"},
    503: {"model": ApiResponse[object], "description": "指定的音乐平台尚未配置。"},
    500: {"model": ApiResponse[object], "description": "服务内部错误。"},
}

TRACK_EXAMPLES = {
    "catalog_no_qr": {
        "summary": "使用已选歌曲生成，不显示平台二维码",
        "description": "未提供 qr_platform，因此左下角不显示任何平台标识或二维码。",
        "value": {
            "provider": "spotify",
            "catalog_id": "7lp5evZr7qEDwlv5PS8b6i",
            "source_region": "JP",
            "theme": "Light",
            "accent": True,
        },
    },
    "batch": {
        "summary": "批量生成指定主题，返回 Base64 PNG 数组",
        "value": {
            "provider": "spotify",
            "catalog_id": "7lp5evZr7qEDwlv5PS8b6i",
            "themes": ["Light", "Dark", "Nord"],
        },
    },
    "spotify_qr_auto": {
        "summary": "显示 Spotify 二维码，自动使用源链接",
        "description": (
            "元数据来源和二维码平台都是 Spotify，可以省略 platform_links.spotify。"
        ),
        "value": {
            "provider": "spotify",
            "catalog_id": "7lp5evZr7qEDwlv5PS8b6i",
            "qr_platform": "spotify",
            "theme": "Light",
            "accent": True,
        },
    },
    "apple_music_qr": {
        "summary": "用 Spotify 资料生成 Apple Music 版本",
        "description": (
            "来源地区和目标地区独立选择；链接应来自目标地区的匹配或解析结果。"
        ),
        "value": {
            "provider": "spotify",
            "catalog_id": "7lp5evZr7qEDwlv5PS8b6i",
            "source_region": "JP",
            "destination_region": "US",
            "platform_links": {
                "apple_music": (
                    "https://music.apple.com/us/album/summer-breeze/1790520587"
                ),
                "qq_music": "https://y.qq.com/n/ryqq/songDetail/001example",
                "netease_music": "https://music.163.com/song?id=123456",
            },
            "qr_platform": "apple_music",
            "theme": "Light",
            "accent": True,
        },
    },
    "qq_music_qr": {
        "summary": "用 Spotify 资料生成 QQ 音乐版本",
        "description": "QQ 音乐不是元数据源，因此需要显式提供对应歌曲链接。",
        "value": {
            "provider": "spotify",
            "catalog_id": "7lp5evZr7qEDwlv5PS8b6i",
            "platform_links": {
                "qq_music": "https://y.qq.com/n/ryqq/songDetail/001example",
            },
            "qr_platform": "qq_music",
            "theme": "Light",
            "accent": True,
        },
    },
    "custom": {
        "summary": "使用完全自定义资料",
        "value": {
            "metadata": {
                "title": "Summer Breeze",
                "artists": ["Piper"],
                "album": "Summer Breeze",
                "released": "1983",
                "duration": "03:23",
                "cover_url": "https://example.com/cover.jpg",
                "label": "Light In The Attic Records",
            },
            "lyrics": "First line\nSecond line\nThird line\nFourth line",
            "theme": "Light",
            "accent": True,
        },
    },
}

ALBUM_EXAMPLES = {
    "catalog_no_qr": {
        "summary": "使用已选专辑生成，不显示平台二维码",
        "description": "未提供 qr_platform，因此左下角不显示任何平台标识或二维码。",
        "value": {
            "provider": "spotify",
            "catalog_id": "614LGcMwiEpyQ5SVg6S5Im",
            "source_region": "JP",
            "theme": "Light",
            "accent": True,
            "indexing": True,
        },
    },
    "batch": {
        "summary": "批量生成全部主题，返回 Base64 PNG 数组",
        "value": {
            "provider": "spotify",
            "catalog_id": "614LGcMwiEpyQ5SVg6S5Im",
            "themes": "all",
            "concurrency": 2,
        },
    },
    "spotify_qr_auto": {
        "summary": "显示 Spotify 二维码，自动使用源链接",
        "description": (
            "明确选择 spotify 后，服务会使用 Spotify 专辑元数据中的跳转链接。"
        ),
        "value": {
            "provider": "spotify",
            "catalog_id": "614LGcMwiEpyQ5SVg6S5Im",
            "source_region": "JP",
            "destination_region": "US",
            "qr_platform": "spotify",
            "theme": "Light",
            "accent": True,
            "indexing": True,
            "shuffle": False,
        },
    },
    "netease_music_qr": {
        "summary": "用 Spotify 资料生成网易云音乐版本",
        "description": "网易云音乐不是元数据源，因此需要显式提供对应专辑链接。",
        "value": {
            "provider": "spotify",
            "catalog_id": "614LGcMwiEpyQ5SVg6S5Im",
            "platform_links": {
                "netease_music": "https://music.163.com/album?id=123456",
            },
            "qr_platform": "netease_music",
            "theme": "Light",
            "accent": True,
            "indexing": True,
            "shuffle": False,
        },
    },
    "custom": {
        "summary": "使用完全自定义资料",
        "value": {
            "metadata": {
                "title": "Summer Breeze",
                "artists": ["Piper"],
                "released": "1983",
                "tracks": [
                    "Shine On",
                    "Summer Breeze",
                    "Hot Sand",
                    "Gentle Shower",
                ],
                "cover_url": "https://example.com/cover.jpg",
                "label": "Light In The Attic Records",
            },
            "theme": "Light",
            "accent": True,
            "indexing": True,
            "shuffle": False,
        },
    },
}


for examples in (TRACK_EXAMPLES, ALBUM_EXAMPLES):
    examples["stream"] = {
        "summary": "按完成顺序逐张返回海报（NDJSON）",
        "value": {**examples["batch"]["value"], "stream": True},
    }

POSTER_RESPONSES = {
    200: {
        "description": (
            "单张返回 PNG。指定 themes 时默认返回 JSON，data 数组每项含 theme 和 base64。"
            "stream=true 时按完成顺序返回 NDJSON，每行是一个主题的结果。"
            "只有明确提供 qr_platform 时，图片左下角才包含对应平台的主题色二维码。"
        ),
        "model": ApiResponse[list[PosterImage]],
        "content": {
            "image/png": {},
            STREAM_TYPE: {
                "schema": {
                    "type": "string",
                    "description": "UTF-8，每行一个 JSON 对象。",
                },
                "example": (
                    '{"code":0,"data":{"theme":"Dark","base64":"iVBORw0KGgo..."},"message":"success"}\n'
                    '{"code":50200,"data":{"theme":"Light"},"message":"code unavailable"}\n'
                ),
            },
        },
    },
    **ERROR_RESPONSES,
}
BATCH_DESCRIPTION = (
    "\n\n单张使用 `theme`（默认 Light）。批量时改用 `themes`，传不重复的主题数组"
    '或 `"all"`，按指定顺序或 `GET /v1/themes` 顺序返回 Base64 PNG 数组。'
    "默认按服务启动时自动计算或手动配置的上限并发渲染。可用正整数 `concurrency` 降低批内并发。"
    "默认任一主题失败时整批返回 JSON 错误。"
    "\n\n搭配 `themes` 设置 `stream: true` 时，按完成顺序逐行读取 `application/x-ndjson`。"
    "每行包含 `code`、`data` 和 `message`。成功时 `code=0`，`data` 含 `theme` 和 `base64`。"
    "单个主题失败时 `code` 非零，`data` 只含 `theme`，后续主题继续返回。"
    "流开始前的公共准备错误仍返回相应 HTTP 状态和 JSON 错误体。"
)


def _poster_response(
    result: tuple[bytes, str] | PosterResult,
    queue_ms: float,
) -> Response:
    timings = {"queue": queue_ms}
    if isinstance(result, PosterResult):
        content = result.content
        filename = result.filename
        timings.update(result.timings_ms)
    else:
        content, filename = result

    server_timing = ", ".join(
        f"{name};dur={duration:.0f}" for name, duration in timings.items()
    )
    if filename is None:
        return Response(
            content=content,
            media_type="application/json",
            headers={"Server-Timing": server_timing},
        )

    safe_filename = (
        filename
        if filename.isascii() and all(character not in '"\\;' for character in filename)
        else "beatprints-poster.png"
    )
    content_disposition = (
        f"inline; filename=\"{safe_filename}\"; filename*=UTF-8''{quote(filename)}"
    )
    return Response(
        content=content,
        media_type="image/png",
        headers={
            "Content-Disposition": content_disposition,
            "Server-Timing": server_timing,
        },
    )


@contextmanager
def _poster_errors():
    try:
        yield
    except ValueError as exc:
        raise InvalidInputError(str(exc)) from exc
    except IntegrationNotConfiguredError as exc:
        raise UpstreamServiceError(str(exc), unavailable=True) from exc
    except UpstreamError as exc:
        raise UpstreamServiceError(str(exc)) from exc


async def _stream_scope() -> AsyncIterator[AsyncExitStack]:
    # Request-scoped dependencies close even when the client disconnects mid-send.
    async with AsyncExitStack() as stack:
        yield stack


def _stream_lines(request: TrackPosterRequest | AlbumPosterRequest) -> Generator[bytes]:
    with closing(poster_service.stream_batch(request)) as jobs:
        for theme, job in jobs:
            try:
                with _poster_errors():
                    image = job.result()
                line = StreamLine(code=0, data=image, message="success")
            except AppError as exc:
                line = StreamLine(
                    code=exc.code, data={"theme": theme}, message=exc.message
                )
            except Exception:
                logger.exception("Failed to generate poster for theme %s", theme)
                line = StreamLine(
                    code=50000, data={"theme": theme}, message="Internal server error"
                )
            yield _stream_line.dump_json(line) + b"\n"


async def _generate(
    generator,
    request: TrackPosterRequest | AlbumPosterRequest,
    scope: AsyncExitStack,
) -> Response:
    queue_started_at = time.perf_counter()
    with _poster_errors():
        if request.stream:
            await scope.enter_async_context(poster_slots)
            scope.enter_context(use_region(request.source_region))
            lines = _stream_lines(request)
            scope.push_async_callback(run_in_threadpool, lines.close)
            # Prime before sending HTTP 200 so shared input errors keep their status.
            first = await run_in_threadpool(next, lines)
            return StreamingResponse(
                chain((first,), lines),
                media_type=STREAM_TYPE,
                headers={
                    "X-Accel-Buffering": "no",
                    "Cache-Control": "no-store, no-transform",
                },
            )

        async with poster_slots:
            queue_ms = (time.perf_counter() - queue_started_at) * 1000
            with use_region(request.source_region):
                result = await run_in_threadpool(generator, request)

    timings = result.timings_ms if isinstance(result, PosterResult) else {}
    log_event(
        logger,
        logging.INFO,
        "poster_generated",
        "Poster generated",
        poster_type="track" if isinstance(request, TrackPosterRequest) else "album",
        provider=request.provider,
        theme=request.themes or request.theme,
        qr_platform=request.qr_platform or "none",
        response_bytes=(
            len(result.content) if isinstance(result, PosterResult) else len(result[0])
        ),
        queue_ms=round(queue_ms),
        timings_ms={name: round(duration) for name, duration in timings.items()},
    )
    return _poster_response(result, queue_ms)


@router.post(
    "/track",
    summary="生成歌曲海报",
    description=(
        "生成包含歌曲标题、歌手、时长、歌词、封面和调色板的 PNG。\n\n"
        "Apple Music 来源优先使用所选专辑的厂牌，缺失时使用录音版权持有人。"
        "信息不可用时仍可生成海报。\n\n"
        "`provider` 只控制元数据来源；`qr_platform` 单独控制"
        "左下角显示哪个音乐平台。未提供 `qr_platform` 时不显示平台标识或二维码。"
        "每张海报最多显示一个二维码，平台标记与二维码使用海报主题色。"
        + BATCH_DESCRIPTION
    ),
    responses=POSTER_RESPONSES,
    response_class=Response,
)
async def track_poster(
    request: Annotated[
        TrackPosterRequest,
        Body(
            description=(
                "`catalog_id`、`metadata` 必须且只能填写其中一个；"
                "`provider` 选择元数据来源；`qr_platform` 可选，并明确选择唯一的"
                "二维码平台。不填 `qr_platform` 就不显示。是否可复用来源链接由"
                "已选择的目的地 integration 决定；否则须在 `platform_links` 中提供链接。"
            ),
            openapi_examples=TRACK_EXAMPLES,
        ),
    ],
    scope: Annotated[AsyncExitStack, Depends(_stream_scope)],
) -> Response:
    return await _generate(poster_service.generate_track, request, scope)


@router.post(
    "/album",
    summary="生成专辑海报",
    description=(
        "生成包含专辑标题、歌手、曲目列表、封面和调色板的 PNG。\n\n"
        "Apple Music 来源优先使用所选专辑的厂牌，缺失时使用录音版权持有人。"
        "信息不可用时仍可生成海报。\n\n"
        "`provider` 只控制元数据来源；`qr_platform` 单独控制"
        "左下角显示哪个音乐平台。未提供 `qr_platform` 时不显示平台标识或二维码。"
        "每张海报最多显示一个二维码，平台标记与二维码使用海报主题色。"
        + BATCH_DESCRIPTION
    ),
    responses=POSTER_RESPONSES,
    response_class=Response,
)
async def album_poster(
    request: Annotated[
        AlbumPosterRequest,
        Body(
            description=(
                "`catalog_id`、`metadata` 必须且只能填写其中一个；"
                "`provider` 选择元数据来源；`qr_platform` 可选，并明确选择唯一的"
                "二维码平台。不填 `qr_platform` 就不显示。是否可复用来源链接由"
                "已选择的目的地 integration 决定；否则须在 `platform_links` 中提供链接。"
            ),
            openapi_examples=ALBUM_EXAMPLES,
        ),
    ],
    scope: Annotated[AsyncExitStack, Depends(_stream_scope)],
) -> Response:
    return await _generate(poster_service.generate_album, request, scope)
