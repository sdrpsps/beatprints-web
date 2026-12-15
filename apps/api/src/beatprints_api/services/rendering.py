"""Poster rendering, artwork safety checks, and destination-code composition."""

import atexit
import ipaddress
import socket
import tempfile
import threading
from base64 import b64encode
from collections.abc import Callable, Generator
from concurrent.futures import Future, ThreadPoolExecutor, wait
from contextlib import closing, contextmanager
from contextvars import copy_context
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from queue import SimpleQueue
from urllib.parse import urljoin, urlparse

import httpcore
import httpx
from PIL import Image, ImageDraw

from BeatPrints import image as beatprints_image, poster, write
from BeatPrints.utils import filename as poster_filename
from beatprints_api.config import settings
from beatprints_api.exceptions import UpstreamError
from beatprints_api.integrations.catalog import get_catalog_adapter
from beatprints_api.integrations.destinations import (
    DestinationAdapter,
    get_destination_adapter,
)
from beatprints_api.integrations.destinations.base import Scannable
from beatprints_api.integrations.destinations.scannable import (
    empty_scannable,
    fallback_scannable,
)
from beatprints_api.integrations.region import use_region
from beatprints_api.models.poster import (
    THEMES,
    AlbumPosterRequest,
    PosterImage,
    PosterPlatformLinks,
    Theme,
    TrackPosterRequest,
)
from beatprints_api.palette import extract_palette

beatprints_image.get_palette = extract_palette

MAX_COVER_BYTES = 15 * 1024 * 1024
ALLOWED_COVER_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}


def _public_cover_addresses(host: str, port: int) -> tuple[str, ...]:
    try:
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UpstreamError(f"Could not resolve cover host: {host}") from exc
    # Connect only to validated addresses; a private DNS answer must never be
    # passed to the network backend, even when public answers are also present.
    ips = tuple(
        dict.fromkeys(
            address[4][0]
            for address in addresses
            if ipaddress.ip_address(address[4][0]).is_global
        )
    )
    if not ips:
        raise ValueError("cover_url must resolve only to public Internet addresses")
    return ips


class _PublicCoverBackend(httpcore.SyncBackend):
    def connect_tcp(self, host: str, port: int, **kwargs):
        # Pin each connection to a validated numeric address. TLS and Host still
        # use the original hostname in HTTP Core's connection pool.
        addresses = _public_cover_addresses(host, port)
        for address in addresses:
            try:
                return super().connect_tcp(address, port, **kwargs)
            except (httpcore.ConnectError, httpcore.ConnectTimeout) as exc:
                last_error = exc
        raise last_error


class _PublicCoverTransport(httpx.HTTPTransport):
    def __init__(self):
        super().__init__(
            trust_env=False,
            limits=httpx.Limits(
                max_connections=20, max_keepalive_connections=10, keepalive_expiry=30.0
            ),
        )
        # HTTPX 0.28.1 has no public network_backend parameter. Keep this single
        # hook covered by a transport regression test when updating HTTPX.
        self._pool._network_backend = _PublicCoverBackend()


cover_client = httpx.Client(
    transport=_PublicCoverTransport(),
    trust_env=False,
    follow_redirects=False,
    timeout=httpx.Timeout(15.0, connect=5.0),
    headers={"User-Agent": "BeatPrints-API/0.1"},
)
atexit.register(cover_client.close)

# Single PNGs and every theme in every batch share the same per-process budget.
_render_pool = ThreadPoolExecutor(max_workers=settings.max_concurrent_jobs)


@dataclass(frozen=True)
class PosterResult:
    content: bytes
    filename: str | None
    timings_ms: dict[str, float]


_uncached_font = write.font
_uncached_check_glyph = write._check_glyph
_fonts = threading.local()


def _cached_font(weight: str):
    # Font objects can lazily load glyphs. Keep each worker's instances private.
    if not hasattr(_fonts, "by_weight"):
        _fonts.by_weight = {}
    if weight not in _fonts.by_weight:
        _fonts.by_weight[weight] = _uncached_font(weight)
    return _fonts.by_weight[weight]


@lru_cache(maxsize=4096)
def _cached_check_glyph(font, glyph: str) -> bool:
    return _uncached_check_glyph(font, glyph)


write.font = _cached_font
write._check_glyph = _cached_check_glyph


def _validate_cover_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("cover_url must be an HTTP(S) URL")
    if parsed.username or parsed.password:
        raise ValueError("cover_url must not contain credentials")


def download_cover(url: str, destination: Path) -> None:
    try:
        current_url = url
        for _ in range(6):
            _validate_cover_url(current_url)
            with cover_client.stream("GET", current_url) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise UpstreamError("Cover provider returned an empty redirect")
                    current_url = urljoin(current_url, location)
                    continue
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").split(";")[0]
                if content_type not in ALLOWED_COVER_TYPES:
                    raise ValueError("cover_url must return a JPEG, PNG, or WebP image")
                size = 0
                with destination.open("wb") as output:
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > MAX_COVER_BYTES:
                            raise ValueError("Cover image exceeds the 15 MB limit")
                        output.write(chunk)
                return
        raise UpstreamError("Cover provider returned too many redirects")
    except httpx.HTTPError as exc:
        raise UpstreamError(f"Could not download cover image: {exc}") from exc


def selected_platform_link(
    links: PosterPlatformLinks | None,
    selected_platform: str | None,
    provider: str | None,
    source_link: str | None,
    destination_region: str | None = None,
    catalog_id: int | str | None = None,
    item_type: str | None = None,
) -> tuple[DestinationAdapter, str] | None:
    if selected_platform is None:
        return None
    adapter = get_destination_adapter(selected_platform)
    values = links.root if links is not None else {}
    link = values.get(selected_platform)
    if (
        link is None
        and destination_region
        and provider
        and catalog_id is not None
        and item_type
        and adapter.resolve_source
    ):
        with use_region(destination_region):
            resolved = adapter.resolve_source(provider, catalog_id, item_type)
        if resolved is not None:
            link = resolved.url
        else:
            raise ValueError(
                "The destination could not be resolved in the selected region"
            )
    if (
        link is None
        and source_link
        and provider
        and adapter.reuses_source_link(provider)
    ):
        link = source_link
    if link is None:
        raise ValueError(
            f"platform_links.{selected_platform} is required for qr_platform={selected_platform}"
        )
    return adapter, str(link)


def scannable_renderer(
    platform_link: tuple[DestinationAdapter, str] | None,
    qr_format: str = "standard",
) -> Scannable:
    if platform_link is None:
        return empty_scannable
    adapter, link = platform_link
    render_code = (
        adapter.standard_scannable
        if qr_format == "standard" and adapter.standard_scannable
        else adapter.scannable
    )
    return render_code(link) or fallback_scannable(adapter.label, link)


def _renderable_lyrics(value: str) -> str:
    return value or " "


def _prepare_metadata_for_rendering(metadata):
    """Keep optional catalog fields renderable by BeatPrints' text helper."""

    metadata.artists = metadata.artists or [" "]
    metadata.released = str(metadata.released or "").strip() or " "
    metadata.label = str(metadata.label or "").strip() or " "
    return metadata


def _write_right_aligned_text(
    draw,
    position: tuple[int, int],
    value: str,
    color: tuple[int, int, int],
    fonts,
    size: int,
    spacing: int = 0,
) -> None:
    """Right-align mixed-font lines by their total rendered width."""

    x, y = position
    line_height = size + int(round((size * 6) / 42, 1)) + spacing
    for index, line in enumerate(value.split("\n")):
        write.text(
            draw,
            (x - write.text_width(line, fonts, size), y + index * line_height),
            line,
            color,
            fonts,
            size,
            anchor="lt",
        )


def _fitted_text_size(value: str, fonts, size: int, max_width: int) -> int:
    while size > 24 and write.text_width(value, fonts, size) > max_width:
        size -= 1
    return size


def _draw_release_and_label(draw, metadata, color, position) -> None:
    label_fonts = write.font("Regular")
    _write_right_aligned_text(
        draw,
        position,
        metadata.released,
        color,
        label_fonts,
        poster.s.LABEL,
    )
    line_height = poster.s.LABEL + int(round((poster.s.LABEL * 6) / 42, 1))
    _write_right_aligned_text(
        draw,
        (position[0], position[1] + line_height),
        metadata.label,
        color,
        label_fonts,
        _fitted_text_size(metadata.label, label_fonts, poster.s.LABEL, 1400),
    )


def _paste_scannable(poster_image, scannable, metadata) -> None:
    """Align codes with the actual visible release/label text bounds."""
    box = scannable.info.get("square_code_box")
    if metadata.released.strip() and metadata.label.strip():
        # Measure with the same mixed-font renderer and positioning as the poster.
        mask = Image.new(
            "RGB", (1500, poster_image.height - poster.p.LABEL[1]), (0, 0, 0)
        )
        _draw_release_and_label(
            ImageDraw.Draw(mask), metadata, (255, 255, 255), (1450, 0)
        )
        bounds = mask.getbbox()
        if bounds and box:
            top, bottom = bounds[1], bounds[3]
            size = min(
                bottom - top,
                poster.s.SCANCODE[0],
                poster_image.height - poster.p.LABEL[1] - top,
            )
            if size > 0:
                code = scannable.crop(box).resize(
                    (size, size), Image.Resampling.LANCZOS
                )
                poster_image.paste(
                    code, (poster.p.SCANCODE[0], poster.p.LABEL[1] + top), code
                )
                return
        if bounds:
            content = scannable.getbbox()
            if content:
                center = poster.p.LABEL[1] + (bounds[1] + bounds[3]) / 2
                y = round(center - (content[1] + content[3]) / 2)
                poster_image.paste(scannable, (poster.p.SCANCODE[0], y), scannable)
                return
    poster_image.paste(scannable, poster.p.SCANCODE, scannable)


def _draw_poster_template(draw, metadata, color: tuple[int, int, int]) -> None:
    """Draw common metadata without the upstream mixed-font anchor defect."""

    write.heading(
        draw,
        poster.p.HEADING,
        poster.s.HEADING_WIDTH,
        metadata.title.upper(),
        color,
        write.font("Bold"),
        poster.s.HEADING,
    )
    write.text(
        draw,
        poster.p.ARTIST,
        ", ".join(metadata.artists),
        color,
        write.font("Regular"),
        poster.s.ARTIST,
        anchor="ls",
    )
    _draw_release_and_label(draw, metadata, color, poster.p.LABEL)


@dataclass(frozen=True)
class AlbumTrackLayout:
    columns: tuple[tuple[str, ...], ...]
    widths: tuple[int, ...]
    font_size: int
    gap: int


def _album_track_layout(tracks: list[str], indexing: bool) -> AlbumTrackLayout:
    """Fit every album track into the shared BeatPrints tracklist area."""

    display_tracks = tuple(
        f"{number}. {track}" if indexing else str(track)
        for number, track in enumerate(tracks, start=1)
    )
    max_rows = poster.s.MAX_ROWS
    columns = tuple(
        display_tracks[index : index + max_rows]
        for index in range(0, len(display_tracks), max_rows)
    )
    font = write.font("Light")

    for font_size in range(poster.s.TRACKS, 9, -1):
        widths = tuple(
            max(write.text_width(track, font, font_size) for track in column)
            for column in columns
        )
        gap = min(poster.s.SPACING, max(8, round(font_size * 0.8)))
        if sum(widths) + gap * (len(widths) - 1) <= poster.s.MAX_WIDTH:
            return AlbumTrackLayout(columns, widths, font_size, gap)

    # The API accepts arbitrary catalog titles. Keep every item even for an
    # unusually dense list; this is preferable to silently changing the album.
    font_size = 9
    widths = tuple(
        max(write.text_width(track, font, font_size) for track in column)
        for column in columns
    )
    return AlbumTrackLayout(columns, widths, font_size, 8)


def _render_album_poster(
    output: Path,
    metadata,
    *,
    indexing: bool,
    accent: bool,
    theme: str,
    cover: Image.Image,
    scannable: Image.Image,
) -> None:
    """Render albums without BeatPrints' destructive track-list organizer."""

    color, template = beatprints_image.get_theme(theme)
    track_layout = _album_track_layout(metadata.tracks, indexing)

    with Image.open(template) as poster_image:
        poster_image = poster_image.convert("RGB")
        draw = ImageDraw.Draw(poster_image)
        poster_image.paste(cover, poster.p.COVER)
        _paste_scannable(poster_image, scannable, metadata)
        beatprints_image.draw_palette(draw, cover, accent)
        _draw_poster_template(draw, metadata, color)

        x, y = poster.p.TRACKS
        for column, width in zip(track_layout.columns, track_layout.widths):
            write.text(
                draw,
                (x, y),
                "\n".join(column),
                color,
                write.font("Light"),
                track_layout.font_size,
                anchor="lt",
                spacing=2,
            )
            x += width + track_layout.gap

        poster_image.save(output)


def _render_track_poster(
    output: Path,
    metadata,
    *,
    lyrics: str,
    accent: bool,
    theme: str,
    cover: Image.Image,
    scannable: Image.Image,
) -> None:
    """Render tracks with the same reliable metadata template as albums."""

    color, template = beatprints_image.get_theme(theme)

    with Image.open(template) as poster_image:
        poster_image = poster_image.convert("RGB")
        draw = ImageDraw.Draw(poster_image)
        poster_image.paste(cover, poster.p.COVER)
        _paste_scannable(poster_image, scannable, metadata)
        beatprints_image.draw_palette(draw, cover, accent)
        _draw_poster_template(draw, metadata, color)
        write.text(
            draw,
            poster.p.DURATION,
            metadata.duration,
            color,
            write.font("Regular"),
            poster.s.DURATION,
            anchor="rs",
        )
        write.text(
            draw,
            poster.p.LYRICS,
            lyrics,
            color,
            write.font("Light"),
            poster.s.LYRICS,
            anchor="lt",
        )
        poster_image.save(output)


@contextmanager
def _renderer(
    request: TrackPosterRequest | AlbumPosterRequest,
    metadata,
    selected_lyrics: str = "",
) -> Generator[Callable[[str], Path]]:
    metadata = _prepare_metadata_for_rendering(metadata)
    provider = request.provider if request.metadata is None else None
    platform_link = selected_platform_link(
        request.platform_links,
        request.qr_platform,
        provider,
        getattr(metadata, "link", None),
        request.destination_region,
        request.catalog_id,
        "track" if isinstance(request, TrackPosterRequest) else "album",
    )
    cover_renderer = get_catalog_adapter(provider).cover_renderer if provider else None
    with tempfile.TemporaryDirectory(prefix="beatprints-") as temp:
        directory = Path(temp)
        cover_path = directory / "cover"
        download_cover(metadata.cover, cover_path)
        cover = (cover_renderer or beatprints_image.cover)(
            metadata.cover, str(cover_path)
        )
        render_code = scannable_renderer(platform_link, request.qr_format)

        def render_one(theme: str) -> Path:
            output = directory / f"{theme}.png"
            code = render_code(theme)
            if isinstance(request, TrackPosterRequest):
                _render_track_poster(
                    output,
                    metadata,
                    lyrics=_renderable_lyrics(selected_lyrics),
                    accent=request.accent,
                    theme=theme,
                    cover=cover,
                    scannable=code,
                )
            else:
                _render_album_poster(
                    output,
                    metadata,
                    indexing=request.indexing,
                    accent=request.accent,
                    theme=theme,
                    cover=cover,
                    scannable=code,
                )
            return output

        yield render_one


def render_batch(
    request: TrackPosterRequest | AlbumPosterRequest,
    metadata,
    selected_lyrics: str = "",
) -> Generator[tuple[Theme, Future[PosterImage]]]:
    """Yield completed jobs in finish order, keeping at most limit jobs in flight."""
    assert request.themes is not None
    themes = THEMES if request.themes == "all" else request.themes
    remaining = iter(themes)
    limit = min(
        request.concurrency or len(themes), len(themes), settings.max_concurrent_jobs
    )
    completed = SimpleQueue[Theme]()
    pending: dict[Theme, Future[PosterImage]] = {}

    with _renderer(request, metadata, selected_lyrics) as render_one:

        def render_image(theme: Theme) -> PosterImage:
            path = render_one(theme)
            return PosterImage(
                theme=theme, base64=b64encode(path.read_bytes()).decode("ascii")
            )

        def submit(theme: Theme) -> None:
            job = _render_pool.submit(copy_context().run, render_image, theme)
            pending[theme] = job
            job.add_done_callback(lambda _: completed.put(theme))

        try:
            for _ in range(limit):
                submit(next(remaining))
            while pending:
                theme = completed.get()
                job = pending.pop(theme)
                if not request.stream and job.exception() is not None:
                    job.result()
                if following := next(remaining, None):
                    submit(following)
                yield theme, job
        finally:
            # A disconnected stream may still have workers writing into this directory.
            running = []
            for job in pending.values():
                if not job.cancel():
                    running.append(job)
            wait(running)


def _render(
    request: TrackPosterRequest | AlbumPosterRequest,
    metadata,
    selected_lyrics: str = "",
) -> PosterResult | list[PosterImage]:
    if request.themes is None:
        with _renderer(request, metadata, selected_lyrics) as render_one:
            path = _render_pool.submit(
                copy_context().run, render_one, request.theme
            ).result()
            filename = Path(poster_filename(metadata.title, metadata.artists[0])).name
            return PosterResult(path.read_bytes(), filename, {})

    themes = THEMES if request.themes == "all" else request.themes
    with closing(render_batch(request, metadata, selected_lyrics)) as jobs:
        images = {theme: job.result() for theme, job in jobs}
    return [images[theme] for theme in themes]


def render_track(
    request: TrackPosterRequest, metadata, selected_lyrics: str
) -> PosterResult | list[PosterImage]:
    return _render(request, metadata, selected_lyrics)


def render_album(
    request: AlbumPosterRequest, metadata
) -> PosterResult | list[PosterImage]:
    return _render(request, metadata)
