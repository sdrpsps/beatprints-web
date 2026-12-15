from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from beatprints_api.api import dependencies
from beatprints_api.api import middleware as api_middleware
from beatprints_api.api.routes import catalog, posters
from beatprints_api.config import settings
from beatprints_api.exceptions import (
    LyricsNotFoundError,
    UnsupportedLyricsSourceError,
    UpstreamError,
)
from beatprints_api.integrations.clients.spotify import SpotifyNotConfiguredError
from beatprints_api.main import app, create_app
from beatprints_api.models import PlatformLinkMatchData, PlatformMatchOptionsData

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "code": 0,
        "data": {
            "status": "ok",
            "version": settings.build_version,
            "git_sha": settings.build_git_sha,
        },
        "message": "success",
    }
    assert response.headers["x-request-id"]
    process_time = response.headers["x-process-time"]
    assert process_time.isdigit()


def test_api_access_log_is_structured_and_private(monkeypatch) -> None:
    events: list[tuple[str, dict[str, object]]] = []

    def capture_event(_logger, _level, event, _message, **fields) -> None:
        events.append((event, fields))

    monkeypatch.setattr(api_middleware, "log_event", capture_event)

    response = client.get("/v1/themes")

    assert response.status_code == 200
    assert events == [
        (
            "http_request",
            {
                "method": "GET",
                "route": "/v1/themes",
                "status": 200,
                "duration_ms": events[0][1]["duration_ms"],
                "response_bytes": events[0][1]["response_bytes"],
                "version": settings.build_version,
                "git_sha": settings.build_git_sha,
            },
        )
    ]


def test_health_check_does_not_emit_access_log(monkeypatch) -> None:
    events: list[str] = []

    def capture_event(_logger, _level, event, _message, **_fields) -> None:
        events.append(event)

    monkeypatch.setattr(api_middleware, "log_event", capture_event)

    assert client.get("/health").status_code == 200
    assert events == []


def test_invalid_request_id_is_replaced() -> None:
    response = client.get("/health", headers={"X-Request-ID": "not valid"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] != "not valid"


def test_web_app_is_served_without_shadowing_api(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<h1>BeatPrints</h1>")
    (tmp_path / "favicon.svg").write_text("<svg></svg>")
    (tmp_path / "en").mkdir()
    (tmp_path / "en" / "index.html").write_text("<h1>English</h1>")
    (tmp_path / "zh-CN").mkdir()
    (tmp_path / "zh-CN" / "index.html").write_text("<h1>简体中文</h1>")
    (tmp_path / "zh-TW").mkdir()
    (tmp_path / "zh-TW" / "index.html").write_text("<h1>繁體中文</h1>")
    (tmp_path / "ja").mkdir()
    (tmp_path / "ja" / "index.html").write_text("<h1>日本語</h1>")
    (tmp_path / "ko").mkdir()
    (tmp_path / "ko" / "index.html").write_text("<h1>한국어</h1>")
    web_client = TestClient(create_app(web_root=tmp_path))

    assert web_client.get("/").text == "<h1>BeatPrints</h1>"
    assert web_client.get("/en/").text == "<h1>English</h1>"
    assert web_client.head("/en").status_code == 200
    assert web_client.get("/zh-CN/").text == "<h1>简体中文</h1>"
    assert web_client.get("/zh-TW/").text == "<h1>繁體中文</h1>"
    assert web_client.get("/ja/").text == "<h1>日本語</h1>"
    assert web_client.head("/ja").status_code == 200
    assert web_client.get("/ko/").text == "<h1>한국어</h1>"
    assert web_client.head("/ko").status_code == 200
    for path in ("/studio", "/not-a-page", "/assets/missing.js", "/en/missing"):
        assert web_client.get(path).status_code == 404
        assert web_client.head(path).status_code == 404
    assert web_client.get("/favicon.svg").text == "<svg></svg>"
    assert web_client.head("/favicon.svg").status_code == 200
    assert web_client.get("/health").json()["data"]["status"] == "ok"
    assert web_client.get("/v1/capabilities").headers["cache-control"] == "no-store"
    assert web_client.get("/v1/nonexistent").status_code == 404
    assert web_client.get("/v1/nonexistent").json()["message"] == "Not Found"


def test_agent_document_is_discoverable_and_served_as_public_text(
    tmp_path: Path, monkeypatch
) -> None:
    web_root = Path(__file__).resolve().parents[2] / "web"
    index = (web_root / "index.html").read_text()
    document = (web_root / "public" / "llms.txt").read_text()
    (tmp_path / "index.html").write_text(index)
    (tmp_path / "llms.txt").write_text(document)
    monkeypatch.setattr(
        dependencies, "settings", SimpleNamespace(api_key="correct-secret")
    )
    web_client = TestClient(create_app(web_root=tmp_path))

    assert '<link rel="describedby" type="text/plain" href="/llms.txt" />' in (
        web_client.get("/").text
    )
    response = web_client.get("/llms.txt")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert response.text == document
    assert response.text.startswith("# BeatPrints\n")
    assert "https://beatprints.bytespark.app/openapi.json" in response.text
    assert web_client.head("/llms.txt").status_code == 200
    assert web_client.get("/openapi.json").json()["openapi"].startswith("3.")
    assert web_client.get("/v1/themes").status_code == 401


def test_track_requires_exactly_one_source() -> None:
    response = client.post(
        "/v1/posters/track",
        json={
            "provider": "deezer",
            "catalog_id": 123,
            "metadata": {
                "title": "Track",
                "artists": ["Artist"],
                "album": "Album",
                "released": "2026",
                "duration": "03:15",
                "cover_url": "https://example.com/cover.jpg",
                "label": "Independent",
            },
        },
    )
    assert response.status_code == 422
    assert response.json()["code"] == 42200
    assert response.json()["data"]["errors"]
    assert "Exactly one" in response.text
    assert response.headers["x-process-time"]


def test_track_rejects_the_removed_query_source() -> None:
    response = client.post(
        "/v1/posters/track",
        json={"provider": "spotify", "query": "Apples - Rocco"},
    )

    assert response.status_code == 422
    assert "Extra inputs are not permitted" in response.text


def test_album_metadata_is_validated() -> None:
    response = client.post(
        "/v1/posters/album",
        json={
            "metadata": {
                "title": "Album",
                "artists": ["Artist"],
                "released": "2026",
                "tracks": [],
                "cover_url": "https://example.com/cover.jpg",
                "label": "Independent",
            }
        },
    )
    assert response.status_code == 422
    assert set(response.json()) == {"code", "data", "message"}


def test_track_returns_png(monkeypatch) -> None:
    monkeypatch.setattr(
        posters.poster_service,
        "generate_track",
        lambda request: posters.PosterResult(
            b"\x89PNG\r\n\x1a\n",
            "poster.png",
            {"metadata": 12.6, "render": 34.6},
        ),
    )
    response = client.post(
        "/v1/posters/track",
        json={
            "provider": "spotify",
            "catalog_id": "spotify-track-id",
            "lyrics": "one\ntwo\nthree\nfour",
        },
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert 'filename="poster.png"' in response.headers["content-disposition"]
    assert "queue;dur=" in response.headers["server-timing"]
    assert "metadata;dur=13" in response.headers["server-timing"]
    assert "render;dur=35" in response.headers["server-timing"]
    assert response.headers["x-process-time"]


@pytest.mark.parametrize(("count", "status"), [(3, 502), (4, 200), (6, 200)])
def test_track_default_lyrics_use_first_four_from_qq_music(
    monkeypatch, count, status
) -> None:
    from BeatPrints.deez import TrackMetadata
    from beatprints_api.integrations.clients.qq_music import qq_music_client
    from beatprints_api.services import catalog as catalog_service
    from beatprints_api.services import rendering

    metadata = TrackMetadata(
        title="Example Song",
        artists=["Example Artist"],
        album="Example Album",
        released="2020-01-01",
        duration="03:15",
        cover="https://example.com/cover.jpg",
        label="",
    )
    monkeypatch.setattr(catalog_service, "track_metadata", lambda _request: metadata)
    monkeypatch.setattr(
        qq_music_client,
        "search",
        lambda *_args: {
            "data": {
                "song": {
                    "list": [
                        {
                            "songmid": "example",
                            "songname": "Example Song",
                            "singer": [{"name": "Example Artist"}],
                            "albumname": "Example Album",
                            "interval": 195,
                        }
                    ]
                }
            }
        },
    )
    monkeypatch.setattr(
        qq_music_client,
        "lyrics",
        lambda _id: {
            "lyric": "\n".join(
                f"[00:{index:02d}.00]Line {index}" for index in range(1, count + 1)
            )
        },
    )
    rendered = []

    def render(_request, _metadata, selected_lyrics):
        rendered.append(selected_lyrics)
        return rendering.PosterResult(b"\x89PNG\r\n\x1a\n", "poster.png", {})

    monkeypatch.setattr(rendering, "render_track", render)
    response = client.post(
        "/v1/posters/track",
        json={"provider": "spotify", "catalog_id": "exact-track-id"},
    )

    assert response.status_code == status
    if status == 200:
        assert response.headers["content-type"] == "image/png"
        assert rendered == ["Line 1\nLine 2\nLine 3\nLine 4"]
    else:
        assert "Fewer than four" in response.json()["message"]
        assert rendered == []


def test_track_endpoint_accepts_empty_lyrics(monkeypatch) -> None:
    captured: dict[str, str | None] = {}

    def generate(request):
        captured["lyrics"] = request.lyrics
        return posters.PosterResult(
            b"\x89PNG\r\n\x1a\n",
            "poster.png",
            {},
        )

    monkeypatch.setattr(posters.poster_service, "generate_track", generate)

    response = client.post(
        "/v1/posters/track",
        json={
            "provider": "deezer",
            "catalog_id": 5416564,
            "lyrics": "",
        },
    )

    assert response.status_code == 200
    assert captured["lyrics"] == ""


def test_poster_response_supports_unicode_filenames(monkeypatch) -> None:
    monkeypatch.setattr(
        posters.poster_service,
        "generate_album",
        lambda request: posters.PosterResult(
            b"\x89PNG\r\n\x1a\n",
            "我在切爾諾貝爾　等你 - Juno Mak.png",
            {},
        ),
    )
    response = client.post(
        "/v1/posters/album",
        json={"catalog_id": "spotify-album-id", "provider": "spotify"},
    )

    assert response.status_code == 200
    assert 'filename="beatprints-poster.png"' in response.headers["content-disposition"]
    assert "filename*=UTF-8''%E6%88%91" in response.headers["content-disposition"]


def test_platform_links_require_at_least_one_url() -> None:
    response = client.post(
        "/v1/posters/track",
        json={
            "catalog_id": "spotify-track-id",
            "platform_links": {},
            "lyrics": "one\ntwo\nthree\nfour",
        },
    )

    assert response.status_code == 422
    assert "at least one platform URL" in response.text


def test_selected_qr_platform_requires_its_link() -> None:
    response = client.post(
        "/v1/posters/track",
        json={
            "catalog_id": "spotify-track-id",
            "qr_platform": "apple_music",
            "platform_links": {
                "spotify": "https://open.spotify.com/track/spotify-track-id"
            },
            "lyrics": "one\ntwo\nthree\nfour",
        },
    )

    assert response.status_code == 422
    assert "platform_links.apple_music is required" in response.text


@pytest.mark.parametrize(
    ("provider", "platform", "catalog_id"),
    [
        ("spotify", "spotify", "spotify-track-id"),
        ("qq_music", "qq_music", "qq-track-id"),
        ("netease_music", "netease_music", "netease-track-id"),
    ],
)
def test_same_source_qr_platform_does_not_require_a_platform_link(
    monkeypatch, provider: str, platform: str, catalog_id: str
) -> None:
    monkeypatch.setattr(
        posters.poster_service,
        "generate_track",
        lambda _request: posters.PosterResult(b"\x89PNG\r\n\x1a\n", "poster.png", {}),
    )

    response = client.post(
        "/v1/posters/track",
        json={
            "provider": provider,
            "catalog_id": catalog_id,
            "qr_platform": platform,
            "lyrics": "",
        },
    )

    assert response.status_code == 200


def test_search_returns_rich_frontend_data(monkeypatch) -> None:
    monkeypatch.setattr(
        catalog.catalog_service,
        "search_catalog",
        lambda query, search_type, limit, provider: [
            {
                "id": 5416564,
                "provider": "deezer",
                "type": "track",
                "title": "Summer Breeze",
                "artists": ["Seals and Crofts"],
                "cover_url": "https://example.com/cover.jpg",
                "link": "https://www.deezer.com/track/5416564",
                "release_date": "1977-10-11",
                "release_year": 1977,
                "album": {
                    "id": 496095,
                    "title": "Seals & Crofts' Greatest Hits",
                },
                "duration_seconds": 205,
                "duration": "03:25",
                "explicit": False,
                "isrc": "USWB19901645",
            }
        ],
    )
    response = client.get(
        "/v1/search",
        params={
            "query": "Summer Breeze",
            "type": "track",
            "provider": "all",
        },
    )
    body = response.json()
    result = body["data"][0]
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["message"] == "success"
    assert result["cover_url"] == "https://example.com/cover.jpg"
    assert result["provider"] == "deezer"
    assert result["album"]["id"] == 496095
    assert result["duration"] == "03:25"
    assert result["release_date"] == "1977-10-11"
    assert result["release_year"] == 1977
    assert "track_count" not in result


def test_lyrics_preview_preserves_catalog_reference(monkeypatch) -> None:
    monkeypatch.setattr(
        catalog.matching_service,
        "preview_lyrics",
        lambda provider, catalog_id, source=None: {
            "provider": provider,
            "catalog_id": catalog_id,
            "source": source or "lrclib",
            "instrumental": False,
            "lines": [
                {"index": 1, "text": "First line"},
                {"index": 2, "text": "Second line"},
                {"index": 3, "text": "Third line"},
                {"index": 4, "text": "Fourth line"},
            ],
        },
    )

    response = client.get(
        "/v1/lyrics",
        params={
            "provider": "deezer",
            "catalog_id": "5416564",
            "source": "lrclib",
        },
    )

    assert response.status_code == 200
    assert response.json()["data"] == {
        "provider": "deezer",
        "catalog_id": "5416564",
        "source": "lrclib",
        "instrumental": False,
        "lines": [
            {"index": 1, "text": "First line"},
            {"index": 2, "text": "Second line"},
            {"index": 3, "text": "Third line"},
            {"index": 4, "text": "Fourth line"},
        ],
    }


@pytest.mark.parametrize("path", ["/v1/integrations", "/v1/lyrics/sources"])
def test_frontend_registry_discovery_routes_do_not_exist(path: str) -> None:
    assert client.get(path).status_code == 404


def test_lyrics_no_match_is_not_reported_as_upstream_failure(monkeypatch) -> None:
    def no_match(*_args, **_kwargs):
        raise LyricsNotFoundError("No confident lyrics match was found")

    monkeypatch.setattr(catalog.matching_service, "preview_lyrics", no_match)

    response = client.get(
        "/v1/lyrics",
        params={
            "provider": "deezer",
            "catalog_id": "5416564",
            "source": "netease",
        },
    )

    assert response.status_code == 404
    assert response.json()["message"] == "No confident lyrics match was found"


@pytest.mark.parametrize(
    ("error", "expected_status"),
    [
        (UnsupportedLyricsSourceError("Unknown lyrics source"), 404),
        (UpstreamError("Lyrics source unavailable"), 502),
    ],
)
def test_lyrics_source_errors_keep_distinct_statuses(
    monkeypatch, error: Exception, expected_status: int
) -> None:
    def fail(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(catalog.matching_service, "preview_lyrics", fail)

    response = client.get(
        "/v1/lyrics",
        params={
            "provider": "deezer",
            "catalog_id": "5416564",
            "source": "unknown",
        },
    )

    assert response.status_code == expected_status


@pytest.mark.parametrize(
    ("platform", "item_type"),
    [
        ("spotify", "track"),
        ("spotify", "album"),
        ("apple_music", "track"),
        ("apple_music", "album"),
        ("qq_music", "track"),
        ("qq_music", "album"),
        ("netease_music", "track"),
        ("netease_music", "album"),
    ],
)
def test_every_platform_automatically_matches_the_selected_catalog_reference(
    monkeypatch, platform: str, item_type: str
) -> None:
    seen: dict[str, str] = {}

    def match(
        provider: str,
        catalog_id: str,
        matched_type: str,
        matched_platform: str,
        limit: int,
    ) -> dict:
        seen.update(
            provider=provider,
            catalog_id=catalog_id,
            item_type=matched_type,
            platform=matched_platform,
        )
        candidate = PlatformLinkMatchData(
            url=f"https://example.com/{matched_platform}/{matched_type}",
            title="Example",
            artists=["Artist"],
            type=matched_type,
        )
        return PlatformMatchOptionsData(match=candidate, candidates=[candidate])

    monkeypatch.setattr(catalog.matching_service, "platform_match_options", match)

    response = client.get(
        f"/v1/platform-links/{platform}/options",
        params={"provider": "deezer", "catalog_id": "source-id", "type": item_type},
    )

    assert response.status_code == 200
    assert seen == {
        "provider": "deezer",
        "catalog_id": "source-id",
        "item_type": item_type,
        "platform": platform,
    }
    assert response.json()["data"]["match"]["type"] == item_type


@pytest.mark.parametrize(
    ("platform", "item_type"),
    [
        ("spotify", "track"),
        ("spotify", "album"),
        ("apple_music", "track"),
        ("apple_music", "album"),
        ("qq_music", "track"),
        ("qq_music", "album"),
        ("netease_music", "track"),
        ("netease_music", "album"),
    ],
)
def test_every_platform_exposes_ranked_candidates(
    monkeypatch,
    platform: str,
    item_type: str,
) -> None:
    seen: dict[str, object] = {}

    def candidates(
        provider: str,
        catalog_id: str,
        candidate_type: str,
        candidate_platform: str,
        limit: int,
    ) -> PlatformMatchOptionsData:
        seen.update(
            provider=provider,
            catalog_id=catalog_id,
            item_type=candidate_type,
            platform=candidate_platform,
            limit=limit,
        )
        candidate = PlatformLinkMatchData(
            url=f"https://example.com/{platform}/{item_type}/1",
            title="Candidate",
            artists=["Artist"],
            type=item_type,
            album="Candidate Album" if item_type == "track" else None,
            release_year=2020,
            duration_seconds=195 if item_type == "track" else None,
            track_count=10 if item_type == "album" else None,
        )
        return PlatformMatchOptionsData(candidates=[candidate])

    monkeypatch.setattr(catalog.matching_service, "platform_match_options", candidates)

    response = client.get(
        f"/v1/platform-links/{platform}/options",
        params={
            "provider": "deezer",
            "catalog_id": "source-id",
            "type": item_type,
            "limit": 6,
        },
    )

    assert response.status_code == 200
    assert seen == {
        "provider": "deezer",
        "catalog_id": "source-id",
        "item_type": item_type,
        "platform": platform,
        "limit": 6,
    }
    assert response.json()["data"]["candidates"][0]["type"] == item_type


@pytest.mark.parametrize(
    "platform",
    ["spotify", "apple_music", "qq_music", "netease_music"],
)
@pytest.mark.parametrize("item_type", ["track", "album"])
def test_candidate_selection_resolves_current_platform_metadata(
    monkeypatch,
    platform: str,
    item_type: str,
) -> None:
    seen: dict[str, str] = {}

    def resolve(candidate_platform: str, url: str) -> dict:
        seen.update(platform=candidate_platform, url=url)
        result = {
            "url": url,
            "title": "Current title",
            "artists": ["Current artist"],
            "release_year": 2024,
            "type": item_type,
        }
        if item_type == "track":
            result.update(album="Current album", duration_seconds=201)
        else:
            result["track_count"] = 11
        return result

    monkeypatch.setattr(catalog.matching_service, "resolve_platform_url", resolve)
    url = f"https://example.com/{platform}/{item_type}/1"

    response = client.get(
        f"/v1/platform-links/{platform}/resolve",
        params={"url": url},
    )

    assert response.status_code == 200
    assert seen == {"platform": platform, "url": url}
    expected = {
        "url": url,
        "title": "Current title",
        "artists": ["Current artist"],
        "release_year": 2024,
        "type": item_type,
    }
    if item_type == "track":
        expected.update(album="Current album", duration_seconds=201)
    else:
        expected["track_count"] = 11
    assert response.json()["data"] == expected


def test_track_allows_empty_instrumental_text() -> None:
    from beatprints_api.models import TrackPosterRequest

    request = TrackPosterRequest(
        provider="deezer",
        catalog_id=5416564,
        instrumental_text="",
    )

    assert request.instrumental_text == ""


def test_track_allows_empty_explicit_lyrics() -> None:
    from beatprints_api.models import TrackPosterRequest
    from beatprints_api.services.lyrics import select

    request = TrackPosterRequest(
        provider="deezer",
        catalog_id=5416564,
        lyrics="",
    )

    assert request.lyrics == ""
    assert select(SimpleNamespace(), request) == ""


def test_empty_instrumental_text_is_safe_for_upstream_renderer() -> None:
    from beatprints_api.services.rendering import _renderable_lyrics

    assert _renderable_lyrics("") == " "
    assert _renderable_lyrics("visible") == "visible"


def test_track_rejects_more_than_four_poster_text_lines() -> None:
    from beatprints_api.models import TrackPosterRequest

    with pytest.raises(ValueError, match="at most four lines"):
        TrackPosterRequest(
            provider="deezer",
            catalog_id=1,
            lyrics="one\ntwo\nthree\nfour\nfive",
        )

    with pytest.raises(ValueError, match="at most four lines"):
        TrackPosterRequest(
            provider="deezer",
            catalog_id=1,
            instrumental_text="one\ntwo\nthree\nfour\nfive",
        )


def test_explicit_spotify_search_reports_missing_configuration(monkeypatch) -> None:
    def not_configured(*args) -> list[dict]:
        raise SpotifyNotConfiguredError("Spotify search is not configured")

    monkeypatch.setattr(catalog.catalog_service, "search_catalog", not_configured)

    response = client.get(
        "/v1/search",
        params={
            "query": "Summer Breeze",
            "type": "track",
            "provider": "spotify",
        },
    )

    assert response.status_code == 503
    assert response.json() == {
        "code": 50300,
        "data": None,
        "message": "Spotify search is not configured",
    }


def test_search_requires_an_explicit_registered_source() -> None:
    response = client.get(
        "/v1/search",
        params={"query": "Summer Breeze", "type": "track"},
    )

    assert response.status_code == 422
    assert response.headers["x-process-time"]


def test_api_key_can_protect_v1_routes(monkeypatch) -> None:
    monkeypatch.setattr(
        dependencies,
        "settings",
        SimpleNamespace(api_key="correct-secret"),
    )
    missing = client.get("/v1/themes")
    accepted = client.get(
        "/v1/themes",
        headers={"Authorization": "Bearer correct-secret"},
    )
    assert missing.status_code == 401
    assert missing.json()["code"] == 40100
    assert accepted.status_code == 200


def test_unhandled_error_uses_unified_response(monkeypatch) -> None:
    def fail(_request) -> tuple[bytes, str]:
        raise RuntimeError("sensitive implementation detail")

    monkeypatch.setattr(posters.poster_service, "generate_track", fail)
    response = client.post(
        "/v1/posters/track",
        json={
            "provider": "spotify",
            "catalog_id": "spotify-track-id",
            "lyrics": "one\ntwo\nthree\nfour",
        },
    )

    assert response.status_code == 500
    assert response.json() == {
        "code": 50000,
        "data": None,
        "message": "Internal server error",
    }
    assert response.headers["x-process-time"]


def test_not_found_uses_unified_response() -> None:
    response = client.get("/not-found")

    assert response.status_code == 404
    assert response.json() == {
        "code": 40400,
        "data": None,
        "message": "Not Found",
    }
    assert response.headers["x-process-time"]


def test_openapi_includes_descriptions_and_request_examples() -> None:
    schema = app.openapi()
    search = schema["paths"]["/v1/search"]["get"]
    lyrics = schema["paths"]["/v1/lyrics"]["get"]
    track = schema["paths"]["/v1/posters/track"]["post"]
    album = schema["paths"]["/v1/posters/album"]["post"]

    assert all(parameter.get("description") for parameter in search["parameters"])
    provider = next(
        parameter
        for parameter in search["parameters"]
        if parameter["name"] == "provider"
    )
    assert provider["schema"]["type"] == "string"
    assert "503" in search["responses"]
    assert lyrics["responses"]["200"]["content"]["application/json"]["schema"]
    assert track["requestBody"]["content"]["application/json"]["schema"].get(
        "description"
    )
    assert album["requestBody"]["content"]["application/json"]["schema"].get(
        "description"
    )
    assert set(track["requestBody"]["content"]["application/json"]["examples"]) == {
        "catalog_no_qr",
        "batch",
        "stream",
        "spotify_qr_auto",
        "apple_music_qr",
        "qq_music_qr",
        "custom",
    }
    assert set(album["requestBody"]["content"]["application/json"]["examples"]) == {
        "catalog_no_qr",
        "batch",
        "stream",
        "spotify_qr_auto",
        "netease_music_qr",
        "custom",
    }
    for operation in (track, album):
        assert set(operation["responses"]["200"]["content"]) == {
            "image/png",
            "application/json",
            "application/x-ndjson",
        }
        examples = operation["requestBody"]["content"]["application/json"]["examples"]
        assert examples["batch"]["value"]["themes"]
        assert examples["stream"]["value"] == {
            **examples["batch"]["value"],
            "stream": True,
        }
    assert "未提供 `qr_platform` 时不显示" in track["description"]
    assert "未提供 `qr_platform` 时不显示" in album["description"]
    assert "主题色二维码" in track["responses"]["200"]["description"]
    assert "主题色二维码" in album["responses"]["200"]["description"]
    track_examples = track["requestBody"]["content"]["application/json"]["examples"]
    assert "qr_platform" not in track_examples["catalog_no_qr"]["value"]
    assert track_examples["spotify_qr_auto"]["value"]["qr_platform"] == "spotify"
    assert track_examples["apple_music_qr"]["value"]["qr_platform"] == "apple_music"
    assert track_examples["qq_music_qr"]["value"]["qr_platform"] == "qq_music"
    album_examples = album["requestBody"]["content"]["application/json"]["examples"]
    assert "qr_platform" not in album_examples["catalog_no_qr"]["value"]
    assert album_examples["spotify_qr_auto"]["value"]["qr_platform"] == "spotify"
    assert album_examples["netease_music_qr"]["value"]["qr_platform"] == "netease_music"
    platform_links = schema["components"]["schemas"]["PosterPlatformLinks"]
    assert platform_links["additionalProperties"]["format"] == "uri"
    qr_platform_schema = schema["components"]["schemas"]["TrackPosterRequest"][
        "properties"
    ]["qr_platform"]
    assert qr_platform_schema["anyOf"][0]["type"] == "string"
    track_schema = schema["components"]["schemas"]["TrackPosterRequest"]
    album_schema = schema["components"]["schemas"]["AlbumPosterRequest"]
    assert (
        "默认选取前四行非空歌词"
        in track_schema["properties"]["lyrics_range"]["description"]
    )
    assert track_schema["example"]["catalog_id"] == "7lp5evZr7qEDwlv5PS8b6i"
    assert album_schema["example"]["catalog_id"] == "614LGcMwiEpyQ5SVg6S5Im"
    assert schema["components"]["schemas"]["TrackMetadataInput"]["properties"][
        "artists"
    ]["examples"] == [["Piper"]]
    assert schema["components"]["schemas"]["TrackMetadataInput"]["properties"][
        "duration"
    ]["examples"] == ["03:23"]


def test_capabilities_follow_registries_and_configuration(monkeypatch) -> None:
    from beatprints_api.integrations.catalog import registry as catalogs
    from beatprints_api.integrations.destinations import registry as destinations
    from beatprints_api.integrations.lyrics import registry as lyrics

    response = client.get("/v1/capabilities")
    assert response.status_code == 200
    data = response.json()["data"]
    assert {item["key"] for item in data["catalogs"]} == set(catalogs._adapters)
    assert {item["key"] for item in data["destinations"]} == set(destinations._adapters)
    assert {item["key"] for item in data["lyrics"]} == set(lyrics._adapters)
    expected_order = ["apple_music", "spotify", "qq_music", "netease_music"]
    assert [item["key"] for item in data["catalogs"]] == expected_order
    assert [item["key"] for item in data["destinations"]] == expected_order
    for item in data["destinations"]:
        adapter = destinations.get_destination_adapter(item["key"])
        assert set(item["reuses_source_links"]) == {
            source.key
            for source in catalogs.catalog_adapters()
            if adapter.reuses_source_link(source.key)
        }

    # A removed role must not remove the same key from another role.
    monkeypatch.setattr(
        catalogs,
        "_adapters",
        {k: v for k, v in catalogs._adapters.items() if k != "spotify"},
    )
    monkeypatch.setattr(
        lyrics,
        "_adapters",
        {k: v for k, v in lyrics._adapters.items() if k != "lrclib"},
    )
    data = client.get("/v1/capabilities").json()["data"]
    assert "spotify" not in {item["key"] for item in data["catalogs"]}
    assert "spotify" in {item["key"] for item in data["destinations"]}
    assert "lrclib" not in {item["key"] for item in data["lyrics"]}
    assert [item["key"] for item in data["catalogs"]] == [
        "apple_music",
        "qq_music",
        "netease_music",
    ]


def test_capabilities_reports_unconfigured_catalog(monkeypatch) -> None:
    from dataclasses import replace
    from beatprints_api.integrations.catalog import registry

    original = registry._adapters["spotify"]
    monkeypatch.setitem(
        registry._adapters, "spotify", replace(original, configured=lambda: False)
    )
    catalogs = client.get("/v1/capabilities").json()["data"]["catalogs"]
    spotify = next(item for item in catalogs if item["key"] == "spotify")
    assert spotify["available"] is False
    assert spotify["reason"] == "not_configured"


@pytest.mark.parametrize("key", ["spotify", "apple_music", "qq_music", "netease_music"])
@pytest.mark.parametrize("item_type", ["track", "album"])
def test_disabled_destination_rejected_by_matching_and_resolution(
    monkeypatch, key, item_type
) -> None:
    from beatprints_api.integrations.destinations import registry

    monkeypatch.setattr(
        registry, "_adapters", {k: v for k, v in registry._adapters.items() if k != key}
    )
    data = client.get("/v1/capabilities").json()["data"]
    assert key not in {item["key"] for item in data["destinations"]}
    assert (
        client.get(
            f"/v1/platform-links/{key}/options",
            params={
                "provider": "qq_music",
                "catalog_id": "1",
                "type": item_type,
            },
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/v1/platform-links/{key}/resolve",
            params={"url": "https://example.com/item"},
        ).status_code
        == 404
    )


@pytest.mark.parametrize("key", ["spotify", "apple_music", "qq_music", "netease_music"])
@pytest.mark.parametrize("item_type", ["track", "album"])
def test_disabled_catalog_cannot_use_direct_destination_match(
    monkeypatch, key, item_type
) -> None:
    from beatprints_api.integrations.catalog import registry

    monkeypatch.setattr(
        registry, "_adapters", {k: v for k, v in registry._adapters.items() if k != key}
    )
    data = client.get("/v1/capabilities").json()["data"]
    assert key not in {item["key"] for item in data["catalogs"]}
    assert key in {item["key"] for item in data["destinations"]}
    assert (
        client.get(
            "/v1/search",
            params={"query": "example", "type": item_type, "provider": key},
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/v1/platform-links/{key}/options",
            params={
                "provider": key,
                "catalog_id": "1",
                "type": item_type,
            },
        ).status_code
        == 404
    )


@pytest.mark.parametrize("key", ["qq_music", "netease", "lrclib"])
def test_disabled_lyrics_rejected_before_fetching_metadata(monkeypatch, key) -> None:
    from beatprints_api.integrations.lyrics import registry

    monkeypatch.setattr(
        registry, "_adapters", {k: v for k, v in registry._adapters.items() if k != key}
    )
    response = client.get(
        "/v1/lyrics", params={"provider": "qq_music", "catalog_id": "1", "source": key}
    )
    assert response.status_code == 404


def test_capabilities_is_only_exposed_under_v1() -> None:
    assert client.get("/v1/capabilities").status_code == 200
    assert not any(
        getattr(route, "path", None) == "/capabilities" for route in app.routes
    )
    schema = client.get("/openapi.json").json()["paths"]
    assert "/v1/capabilities" in schema
    assert "/capabilities" not in schema


@pytest.mark.parametrize("item_type", ["track", "album"])
def test_cached_metadata_does_not_bypass_disabled_catalog(
    monkeypatch, item_type
) -> None:
    from beatprints_api.integrations.catalog import registry
    from beatprints_api.services import catalog as catalog_service
    from beatprints_api.models.poster import TrackPosterRequest, AlbumPosterRequest
    from beatprints_api.exceptions import UnsupportedCatalogSourceError

    cache_fn = (
        "_cached_track_metadata" if item_type == "track" else "_cached_album_metadata"
    )
    monkeypatch.setattr(catalog_service, cache_fn, lambda *_args: object())
    monkeypatch.setattr(
        registry,
        "_adapters",
        {k: v for k, v in registry._adapters.items() if k != "qq_music"},
    )
    request_type = TrackPosterRequest if item_type == "track" else AlbumPosterRequest
    load = (
        catalog_service.track_metadata
        if item_type == "track"
        else catalog_service.album_metadata
    )
    with pytest.raises(UnsupportedCatalogSourceError):
        load(request_type(provider="qq_music", catalog_id="123"))
