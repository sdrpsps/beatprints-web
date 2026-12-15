from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Barrier, Lock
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
def test_batch_json_shares_inputs(monkeypatch, artwork, kind, themes):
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
        json=payload(kind, themes=themes, source_region="JP", **options),
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert "content-disposition" not in response.headers
    assert "render;dur=" in response.headers["server-timing"]
    assert artwork == ["https://example.com/cover.png"]
    assert len(requests) == 1
    assert sorted(seen) == sorted(expected)
    body = response.json()
    assert body["code"] == 0 and body["message"] == "success"
    assert [item["theme"] for item in body["data"]] == expected
    for item in body["data"]:
        with Image.open(BytesIO(b64decode(item["base64"], validate=True))) as image:
            assert image.format == "PNG"
            image.verify()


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
        {"themes": "all", "concurrency": 0},
        {"themes": "all", "concurrency": True},
        {"themes": "all", "concurrency": 1.5},
    ],
)
def test_invalid_batch_options(kind, fields):
    response = client.post(f"/v1/posters/{kind}", json=payload(kind, **fields))
    assert response.status_code == 422
    assert response.json()["code"] == 42200
