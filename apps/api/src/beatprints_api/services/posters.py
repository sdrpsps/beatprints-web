"""Poster-generation orchestration across catalog, lyrics, and rendering."""

import random
import time

from pydantic import TypeAdapter

from beatprints_api.models.poster import (
    AlbumPosterRequest,
    PosterImage,
    TrackPosterRequest,
)
from beatprints_api.models.response import ApiResponse
from beatprints_api.services import catalog, lyrics, rendering

_batch_response = TypeAdapter(ApiResponse[list[PosterImage]])


def _elapsed_ms(started_at: float) -> float:
    return (time.perf_counter() - started_at) * 1000


def _poster_result(
    result: rendering.PosterResult | list[PosterImage], timings: dict[str, float]
) -> rendering.PosterResult:
    if isinstance(result, list):
        # Encode the large response in the worker, outside the event loop.
        response = ApiResponse[list[PosterImage]](
            code=0, data=result, message="success"
        )
        return rendering.PosterResult(
            _batch_response.dump_json(response), None, timings
        )
    return rendering.PosterResult(result.content, result.filename, timings)


def _track_inputs(request: TrackPosterRequest, timings: dict[str, float]):
    started_at = time.perf_counter()
    metadata = catalog.track_metadata(request)
    timings["metadata"] = _elapsed_ms(started_at)
    started_at = time.perf_counter()
    selected_lyrics = lyrics.select(metadata, request)
    timings["lyrics"] = _elapsed_ms(started_at)
    return metadata, selected_lyrics


def _album_metadata(request: AlbumPosterRequest, timings: dict[str, float]):
    started_at = time.perf_counter()
    metadata = catalog.album_metadata(request)
    if request.metadata is not None and request.shuffle:
        random.shuffle(metadata.tracks)
    timings["metadata"] = _elapsed_ms(started_at)
    return metadata


def stream_batch(request: TrackPosterRequest | AlbumPosterRequest):
    if isinstance(request, TrackPosterRequest):
        metadata, selected_lyrics = _track_inputs(request, {})
        return rendering.render_batch(request, metadata, selected_lyrics)
    return rendering.render_batch(request, _album_metadata(request, {}))


def generate_track(request: TrackPosterRequest) -> rendering.PosterResult:
    timings: dict[str, float] = {}
    metadata, selected_lyrics = _track_inputs(request, timings)
    started_at = time.perf_counter()
    result = rendering.render_track(request, metadata, selected_lyrics)
    timings["render"] = _elapsed_ms(started_at)
    return _poster_result(result, timings)


def generate_album(request: AlbumPosterRequest) -> rendering.PosterResult:
    timings: dict[str, float] = {}
    metadata = _album_metadata(request, timings)
    started_at = time.perf_counter()
    result = rendering.render_album(request, metadata)
    timings["render"] = _elapsed_ms(started_at)
    return _poster_result(result, timings)
