<div align="center">

# BeatPrints Web

**Give your favorite music a physical form.**

Find the exact track or album from real music catalogs, pick lyric lines and platform destinations, and generate high-resolution PNG posters ready to download, collect, or print.

[BeatPrints Web](https://github.com/sdrpsps/beatprints-web) is built on top of
[BeatPrints by TrueMyst / elysianmyst](https://github.com/TrueMyst/BeatPrints):
the upstream project provides the core poster typography and rendering engine, while this project adds a modern web creation interface, an HTTP API, multi-platform music catalog integrations, and self-hosting capabilities.

[English](README.md) · [简体中文](docs/README.zh-CN.md) · [繁體中文](docs/README.zh-TW.md) · [日本語](docs/README.ja.md) · [한국어](docs/README.ko.md)

[Quick Start](#quick-start) · [Docker Deployment](#docker-deployment) · [API Documentation](apps/api/README.md) · [Frontend Guide](apps/web/README.md)

</div>

![BeatPrints Web Interface](https://i.imgur.com/N4vE3QJ.jpg)

## Relationship with Upstream BeatPrints

[BeatPrints](https://github.com/TrueMyst/BeatPrints) is a music poster generator created by TrueMyst (@elysianmyst), defining the poster layout, typography, themes, color palettes, and PNG rendering pipeline.
This project directly utilizes the upstream BeatPrints generator—it is neither an unrelated project with the same name nor a reimplementation of its core design.

BeatPrints Web extends the upstream generator by providing:

- A responsive React web interface to complete the entire poster creation flow in your browser;
- A FastAPI backend service for searching music catalogs, fetching lyrics, and rendering posters;
- Multi-source catalog integrations (QQ Music, NetEase Cloud Music, Spotify, Apple Music) and QR destination resolution;
- Production-ready Docker Compose configurations, unified multi-architecture container images, and automated release workflows.

If you only need the CLI generator or want to explore the underlying poster typography engine, please visit [TrueMyst/BeatPrints](https://github.com/TrueMyst/BeatPrints). If you want to use BeatPrints in a web browser or deploy it as an HTTP service, you can use this project directly.

## What is BeatPrints Web

BeatPrints Web is a self-hostable web application built on top of the original BeatPrints. Rather than generating fictitious content, it fetches authentic cover artwork and track metadata from QQ Music, NetEase Cloud Music, Spotify, or Apple Music, allowing you to select and confirm the exact release before invoking BeatPrints to render the final poster.

The creation flow for a track poster is straightforward:

```text
Search track → Select exact release → Optionally pick up to 4 lyric lines → Optionally choose a platform destination → Adjust styling → Download PNG
```

Album posters follow the same creation flow, with additional options for track indexing and tracklist shuffling. Generated posters are streamed directly to the browser; the server stores no poster images.

> [!IMPORTANT]
> **Metadata source** and **Poster platform destination** are two independent concepts: `provider` determines where catalog metadata is fetched from (QQ Music, NetEase Cloud Music, Spotify, or Apple Music), while `qr_platform` determines whether the poster includes a scannable code/link for Spotify, Apple Music, QQ Music, or NetEase Cloud Music. If no platform is selected, the poster will not display any platform mark or QR code.

## Features

- **Precise Release Selection**: Search for tracks or albums and verify the exact release with cover artwork, artist credits, release dates, and duration.
- **Lyric Selection & Editing**: Select 0 to 4 lyric lines for track posters, or input custom lyrics manually.
- **Scannable Platform Destinations**: Add an authentic Spotify Code, or a standard QR code or WeChat sunflower code for Apple Music, QQ Music, or NetEase Cloud Music.
- **Conservative Cross-Platform Matching**: Prioritizes stable identifiers (e.g., ISRC); falls back to ranked candidates or manual URL resolution when ambiguous—never silently chooses a weak match.
- **Customizable Appearance**: Choose from curated themes (Light, Dark, Catppuccin, Gruvbox, Nord, RosePine, Everforest) and optional cover-extracted accent colors.
- **Track & Album Modes**: Create posters for individual tracks or full albums, with album-specific options for track indexing and tracklist shuffling.
- **Multilingual Interface**: Full i18n support for English, Simplified Chinese, Traditional Chinese, Japanese, and Korean.
- **All-in-One Deployment**: A single unified container image serves both the React static frontend and the FastAPI backend.

## Quick Start

### Prerequisites

- Python 3.14
- [uv](https://docs.astral.sh/uv/)
- pnpm 11

### Local Development

```bash
git clone https://github.com/sdrpsps/beatprints-web.git
cd beatprints-web

cp .env.example .env
make setup
make dev
```

Once started, you can access:

- Web: <http://localhost:5173>
- API: <http://localhost:8000>
- OpenAPI Docs: <http://localhost:8000/docs>

Spotify search is optional. When needed, configure `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` in `.env`; without Spotify credentials, QQ Music, NetEase Cloud Music, and Apple Music search remain available.

WeChat sunflower codes require a QR service. Docker Compose starts it automatically; for local development, set `WECHAT_QR_BASE_URL` to the service address (for example, `http://127.0.0.1:8080`). The WeChat option is hidden when no address is configured. See the [API documentation](apps/api/README.md#本地启动) for deployment details. Standard QR codes do not require this service; Spotify always uses Spotify Code.

### Common Commands

```bash
make help         # View all available make targets
make dev          # Start both API and Web concurrently
make dev:api      # Start FastAPI backend only
make dev:web      # Start Vite frontend only
make test:api     # Run API tests
make lint:api     # Run Python code formatting and lint checks
make build        # Build both API and Web
```

Full frontend verification:

```bash
pnpm --filter @beatprints/web lint
pnpm --filter @beatprints/web build
```

## Docker Deployment

This project provides a single-container deployment where frontend static assets are bundled and served directly by FastAPI, exposing only port `8000`.

The English homepage at `/` is the only search-indexed page. The interface detects
browser language and also provides explicit `/en/`, `/zh-CN/`, `/zh-TW/`, `/ja/`, and `/ko/` URLs;
a selected URL takes precedence over the browser preference. Those localized URLs are
marked `noindex` and point to the English canonical URL. Canonical, sitemap, and sharing
URLs use `https://beatprints.bytespark.app` even on other hosts. A separate deployment
that should be indexed under its own domain must update `apps/web/index.html`,
`apps/web/public/robots.txt`, `apps/web/public/sitemap.xml`, and the domain expectations
in `apps/web/tests/seo-regressions.mjs` before building.

```bash
cp .env.example .env
docker compose up -d --build
docker compose ps
```

Check service health:

```bash
curl http://localhost:8000/health
```

Update and view logs:

```bash
git pull
docker compose up -d --build
docker compose logs -f beatprints-api
```

We recommend using Nginx, Caddy, or Traefik as a reverse proxy targeting container port `8000`.

At startup the API sizes each worker's render pool from CPU, memory and worker count,
including container limits. With one worker, one CPU and 1 GiB of memory, it allows two
concurrent renders. Remove any old `MAX_CONCURRENT_JOBS=1` override to enable automatic sizing.

### Authentication

When `API_KEY` is left blank, both the web interface and API endpoints are publicly accessible. When `API_KEY` is configured, protected `/v1` endpoints require a Bearer Token.

Do not embed a long-lived API key into a publicly accessible Vite frontend build. For production deployments requiring access control, add an authentication layer, reverse proxy, or API gateway in front of the application. If making the API public, ensure proper rate limiting and abuse prevention are configured.

## Configuration

Key environment variables are documented in [`.env.example`](.env.example):

| Variable | Description | Default |
| --- | --- | --- |
| `PORT` | API listen port | `8000` |
| `API_KEY` | Optional Bearer Token for `/v1` endpoints | Blank |
| `CORS_ORIGINS` | Allowed CORS origins, comma-separated | Blank |
| `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET` | Enable Spotify search and metadata | Blank |
| `METADATA_CACHE_TTL_SECONDS` | Metadata cache expiration time in seconds | `600` |
| `MAX_CONCURRENT_JOBS` | Maximum concurrent poster rendering jobs per worker | `auto` |

## Project Structure

```text
.
├── apps/
│   ├── api/          # FastAPI backend, music catalog integrations, and poster rendering
│   └── web/          # React, Vite, Tailwind CSS, and shadcn/ui frontend
├── docs/             # Product flows and architecture documentation
├── packages/         # Shared frontend packages
├── Makefile          # Unified development, testing, build, and deployment targets
├── pyproject.toml    # Python project configuration and dependencies
├── pnpm-workspace.yaml
└── docker-compose.yml
```

Dependency boundaries:

- Python dependencies are managed in the root `pyproject.toml` and locked via `uv.lock`.
- Web dependencies are managed via pnpm workspace and `pnpm-lock.yaml`.
- The `Makefile` orchestrates unified cross-package commands.

Further reading:

- [Frontend Development Guide](apps/web/README.md)
- [API Deployment & Examples](apps/api/README.md)
- [Frontend Product Journey & API Mapping](docs/frontend-product-brief.md)

## API Overview

All JSON responses use the same envelope.

```json
{
  "code": 0,
  "data": {},
  "message": "success"
}
```

Primary endpoints include:

```http
GET  /v1/search
GET  /v1/lyrics
GET  /v1/capabilities
GET  /v1/platform-links/{platform}/options
GET  /v1/platform-links/{platform}/resolve
POST /v1/posters/track
POST /v1/posters/album
```

Both poster endpoints return one PNG for `theme` (default `Light`). For a batch, replace
`theme` with `"themes": ["Light", "Nord"]` or `"themes": "all"`. The JSON `data` array
contains `theme` and the PNG's `base64` string for each result, in request or `GET /v1/themes`
order. Optional `concurrency` limits parallel renders within the batch to a positive integer,
capped by `MAX_CONCURRENT_JOBS` (default `auto`).

Add `"stream": true` alongside `themes` to receive `application/x-ndjson` in completion order.
Read one JSON object per line. On `code: 0`, display the PNG from `data.base64` for
`data.theme`. A nonzero code reports a failure for that theme and the stream continues.

For direct track poster requests, omitting both `lyrics` and `lyrics_range` selects the first four
non-empty lines from the default lyrics source for a non-instrumental track; fewer than four
available lines produce an upstream error. Explicit `lyrics` takes precedence, and `lyrics: ""`
omits lyrics. An explicit `lyrics_range` must select exactly four lines.

For region-aware integrations, discover supported source and destination regions through
`GET /v1/capabilities` and carry the chosen source region from search through poster generation.
The source and QR destination regions are independent and default to `US` when omitted. See the
[region workflow and examples](apps/api/README.md#音乐平台) for the parameters used at each step.

For complete request schemas, cross-platform matching logic, error handling, and `curl` examples, please refer to the [BeatPrints API Documentation](apps/api/README.md) or visit `/docs` after launching the server.

## Build & Release

GitHub Actions automatically builds multi-architecture container images containing both the Web UI and API:

```text
ghcr.io/sdrpsps/beatprints-web:latest
```

- Pull Requests build `linux/amd64` images for CI validation without pushing.
- `vX.Y.Z` tags publish both `linux/amd64` and `linux/arm64` images.
- Release Please maintains semantic versions, changelogs, and GitHub Releases based on Conventional Commits.

Versioning follows standard rules: `fix:` bumps patch, `feat:` bumps minor, and commits containing `!` or `BREAKING CHANGE:` bump major.

## Attribution & License

This project is built on top of [BeatPrints](https://github.com/TrueMyst/BeatPrints) created by TrueMyst / elysianmyst, with all original attribution preserved.

WeChat sunflower codes are generated using [AnglerS888/kuima-generator](https://github.com/AnglerS888/kuima-generator). Thanks to its author and contributors.

This project is licensed under [CC BY-NC-SA 4.0](LICENSE) for non-commercial use only. When using, distributing, or creating derivative works, please retain attribution and share under the same license; obtain commercial authorization from the original author prior to any commercial use.
