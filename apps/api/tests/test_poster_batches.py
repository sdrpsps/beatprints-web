import asyncio
import json
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Barrier, Event, Lock
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from beatprints_api.exceptions import UpstreamError
from beatprints_api.integrations.region import current_region
from beatprints_api.main import app
from beatprints_api.services import posters, rendering

client = TestClient(app)


@pytest.fixture
def artwork(monkeypatch):
    downloads = []

    def download(url, path):
        downloads.append(url)
        Image.new("RGB", (32, 32), "red").save(path, "PNG")

    monkeypatch.setattr(rendering, "download_cover", download)
    monkeypatch.setattr(
        rendering.beatprints_image,
        "cover",
        lambda _, path: Image.open(path).convert("RGB"),
    )
    return downloads


def payload(kind, **options):
    metadata = {
        "title": "Summer Breeze",
        "artists": ["Piper"],
        "released": "1983",
        "cover_url": "https://example.com/cover.png",
        "label": "Label",
    }
    if kind == "album":
        metadata["tracks"] = ["One", "Two", "Three"]
    else:
        metadata.update(album="Album", duration="03:23")
    return {"metadata": metadata, **options}


@pytest.mark.parametrize("kind", ["track", "album"])
@pytest.mark.parametrize("themes", [["Nord"], ["Dark", "Light"], "all"])
@pytest.mark.parametrize("stream", [False, True])
def test_batch_shares_inputs(monkeypatch, artwork, kind, themes, stream):
    expected = (
        client.get("/v1/themes").json()["data"]["themes"] if themes == "all" else themes
    )
    requests = []
    seen = []

    def lyrics(metadata, request):
        requests.append(metadata.title)
        return "Selected lyrics"

    def shuffle(tracks):
        requests.append(tuple(tracks))
        tracks.reverse()

    def render(output, metadata, *, theme, cover, scannable, **options):
        assert current_region() == "JP"
        assert scannable.getbbox() is None
        if kind == "album":
            assert options["indexing"]
            assert metadata.tracks == ["Three", "Two", "One"]
        else:
            assert options["lyrics"] == "Selected lyrics"
        seen.append(theme)
        cover.copy().save(output)

    monkeypatch.setattr(posters.lyrics, "select", lyrics)
    monkeypatch.setattr(posters.random, "shuffle", shuffle)
    monkeypatch.setattr(rendering, f"_render_{kind}_poster", render)
    options = {"shuffle": True, "indexing": True} if kind == "album" else {}
    response = client.post(
        f"/v1/posters/{kind}",
        json=payload(kind, themes=themes, source_region="JP", stream=stream, **options),
    )
    assert response.status_code == 200
    assert "content-disposition" not in response.headers
    assert artwork == ["https://example.com/cover.png"]
    assert len(requests) == 1
    assert sorted(seen) == sorted(expected)
    if stream:
        assert response.headers["content-type"] == "application/x-ndjson"
        assert response.headers["x-accel-buffering"] == "no"
        assert response.content.endswith(b"\n")
        lines = [json.loads(line) for line in response.iter_lines()]
        assert all(line["code"] == 0 and line["message"] == "success" for line in lines)
        items = [line["data"] for line in lines]
        assert sorted(item["theme"] for item in items) == sorted(expected)
    else:
        assert response.headers["content-type"] == "application/json"
        assert "render;dur=" in response.headers["server-timing"]
        body = response.json()
        assert body["code"] == 0 and body["message"] == "success"
        items = body["data"]
        assert [item["theme"] for item in items] == expected
    for item in items:
        with Image.open(BytesIO(b64decode(item["base64"], validate=True))) as image:
            assert image.format == "PNG"
            image.verify()


def test_stream_sends_completed_themes_while_first_is_blocked(monkeypatch, artwork):
    # TestClient buffers the entire body. Observe ASGI sends before releasing Light.
    release = Event()
    received = []
    outputs = []

    def render(output, metadata, *, theme, cover, **kwargs):
        outputs.append(output)
        assert current_region() == "JP"
        if theme == "Light":
            assert release.wait(5)
        cover.copy().save(output)

    async def send(message):
        if message.get("body"):
            line = json.loads(message["body"])
            assert line["code"] == 0
            received.append(line["data"]["theme"])
            if received == ["Dark", "Nord"]:
                release.set()

    async def receive():
        if not body:
            await asyncio.Event().wait()
        return {"type": "http.request", "body": body.pop()}

    request = payload(
        "album",
        themes=["Light", "Dark", "Nord"],
        stream=True,
        concurrency=2,
        source_region="JP",
    )
    body = [json.dumps(request).encode()]
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/v1/posters/album",
        "headers": [(b"content-type", b"application/json")],
        "query_string": b"",
    }
    monkeypatch.setattr(rendering, "_render_album_poster", render)
    monkeypatch.setattr(rendering, "settings", SimpleNamespace(max_concurrent_jobs=2))
    with ThreadPoolExecutor(max_workers=2) as pool:
        monkeypatch.setattr(rendering, "_render_pool", pool)
        asyncio.run(app(scope, receive, send))
    assert received == ["Dark", "Nord", "Light"]
    assert all(not output.parent.exists() for output in outputs)


@pytest.mark.parametrize("kind", ["track", "album"])
def test_stream_isolates_theme_errors(monkeypatch, artwork, kind):
    def render(output, metadata, *, theme, cover, **kwargs):
        if theme == "Dark":
            raise UpstreamError("code unavailable")
        if theme == "Nord":
            raise RuntimeError("private details")
        cover.save(output)

    monkeypatch.setattr(rendering, f"_render_{kind}_poster", render)
    options = {"lyrics": ""} if kind == "track" else {}
    response = client.post(
        f"/v1/posters/{kind}",
        json=payload(
            kind,
            themes=["Dark", "Light", "Nord", "Gruvbox"],
            stream=True,
            concurrency=1,
            **options,
        ),
    )
    assert response.status_code == 200
    first, second, third, fourth = map(json.loads, response.iter_lines())
    assert first == {
        "code": 50200,
        "data": {"theme": "Dark"},
        "message": "code unavailable",
    }
    assert second["code"] == 0 and second["data"]["theme"] == "Light"
    assert third == {
        "code": 50000,
        "data": {"theme": "Nord"},
        "message": "Internal server error",
    }
    assert fourth["code"] == 0 and fourth["data"]["theme"] == "Gruvbox"


def test_stream_shared_error_keeps_http_status(monkeypatch):
    def fail(*args):
        raise UpstreamError("cover unavailable")

    monkeypatch.setattr(rendering, "download_cover", fail)
    response = client.post(
        "/v1/posters/album", json=payload("album", themes="all", stream=True)
    )
    assert response.status_code == 502
    assert response.headers["content-type"] == "application/json"
    assert response.json()["message"] == "cover unavailable"


@pytest.mark.parametrize("kind", ["track", "album"])
def test_batch_matches_individual_theme_pngs(artwork, kind):
    options = {"lyrics": "One line"} if kind == "track" else {}
    endpoint = f"/v1/posters/{kind}"
    themes = ["Dark", "Light"]
    response = client.post(endpoint, json=payload(kind, themes=themes, **options))
    assert response.status_code == 200
    items = response.json()["data"]
    assert [item["theme"] for item in items] == themes
    assert items[0]["base64"] != items[1]["base64"]
    stream = client.post(
        endpoint, json=payload(kind, themes=themes, stream=True, **options)
    )
    streamed = [json.loads(line)["data"] for line in stream.iter_lines()]
    assert sorted(streamed, key=lambda item: themes.index(item["theme"])) == items
    for item in items:
        single = client.post(
            endpoint, json=payload(kind, theme=item["theme"], **options)
        )
        assert single.headers["content-type"] == "image/png"
        assert single.content == b64decode(item["base64"], validate=True)


@pytest.mark.parametrize("server_limit,requested", [(2, 5), (4, 2)])
def test_concurrency_is_bounded_by_request_and_server(
    monkeypatch, artwork, server_limit, requested
):
    barrier = Barrier(2, timeout=5)
    lock = Lock()
    active = peak = 0

    def render(output, metadata, *, cover, **kwargs):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(active, peak)
        barrier.wait()
        cover.copy().save(output)
        with lock:
            active -= 1

    monkeypatch.setattr(rendering, "_render_album_poster", render)
    monkeypatch.setattr(
        rendering, "settings", SimpleNamespace(max_concurrent_jobs=server_limit)
    )
    with ThreadPoolExecutor(max_workers=server_limit) as pool:
        monkeypatch.setattr(rendering, "_render_pool", pool)
        response = client.post(
            "/v1/posters/album",
            json=payload(
                "album",
                themes=["Light", "Dark", "Nord", "Gruvbox"],
                concurrency=requested,
            ),
        )
    assert response.status_code == 200
    assert peak == 2


def test_batch_failure_returns_json_and_cleans_up(monkeypatch, artwork):
    outputs = []

    def render(output, metadata, *, cover, theme, **kwargs):
        outputs.append(output)
        if theme == "Nord":
            raise UpstreamError("code unavailable")
        cover.save(output)

    monkeypatch.setattr(rendering, "_render_album_poster", render)
    response = client.post(
        "/v1/posters/album",
        json=payload("album", themes=["Dark", "Nord"], concurrency=1),
    )
    assert response.status_code == 502
    assert response.json()["message"] == "code unavailable"
    assert len(outputs) == 2
    assert all(not path.parent.exists() for path in outputs)


@pytest.mark.parametrize("kind", ["track", "album"])
@pytest.mark.parametrize(
    "fields",
    [
        {"themes": []},
        {"themes": ["Light", "Light"]},
        {"themes": ["unknown"]},
        {"themes": "Light"},
        {"theme": "Light", "themes": "all"},
        {"concurrency": 2},
        {"stream": True},
        {"theme": "Dark", "stream": True},
        {"themes": "all", "stream": "true"},
        {"themes": "all", "stream": 1},
        {"themes": "all", "concurrency": 0},
        {"themes": "all", "concurrency": True},
        {"themes": "all", "concurrency": 1.5},
    ],
)
def test_invalid_batch_options(kind, fields):
    response = client.post(f"/v1/posters/{kind}", json=payload(kind, **fields))
    assert response.status_code == 422
    assert response.json()["code"] == 42200
