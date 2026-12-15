<div align="center">

# BeatPrints Web

**把喜欢的音乐，留下纸面的形状。**

从真实音乐目录中找到准确的歌曲或专辑，挑选歌词与平台入口，生成一张可以下载、收藏或打印的 PNG 高清海报。

[BeatPrints Web](https://github.com/sdrpsps/beatprints-web) 基于
[TrueMyst / elysianmyst 创作的 BeatPrints](https://github.com/TrueMyst/BeatPrints) 构建：
原项目负责音乐海报的核心排版与渲染，本项目为它补充了 Web 创作界面、HTTP API、音乐目录集成和自部署能力。

[English](../README.md) · [简体中文](README.zh-CN.md) · [繁體中文](README.zh-TW.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

[快速开始](#快速开始) · [Docker 部署](#docker-部署) · [API 文档](../apps/api/README.md) · [前端开发](../apps/web/README.md)

</div>

![BeatPrints Web 产品界面](https://i.imgur.com/N4vE3QJ.jpg)

## 与原始 BeatPrints 的关系

[BeatPrints](https://github.com/TrueMyst/BeatPrints) 是由 TrueMyst (@elysianmyst)
创作的音乐海报生成器，定义了海报的版式、主题、字体、调色板与最终 PNG 渲染方式。
本项目直接使用 BeatPrints 生成器，不是一个无关的同名项目，也没有重新实现它的核心设计。

BeatPrints Web 在原生成器之外补充了：

- 可以在浏览器中完成整个创作流程的 React 界面；
- 用于搜索音乐、读取歌词和生成海报的 FastAPI 服务；
- QQ 音乐、网易云音乐、Spotify、Apple Music 与多个二维码目标平台的目录集成；
- Docker Compose、统一生产镜像和自动发布工具。

如果你只需要原始生成器，或想了解海报排版能力本身，请访问
[TrueMyst/BeatPrints](https://github.com/TrueMyst/BeatPrints)。如果你希望通过浏览器使用
BeatPrints，或者把它作为 HTTP 服务部署，则可以直接使用本项目。

## BeatPrints Web 是什么

BeatPrints Web 是基于原始 BeatPrints 构建的可自部署 Web 创作应用。它不生成虚构的音乐内容，
而是从 QQ 音乐、网易云音乐、Spotify 或 Apple Music 获取真实的封面与曲目信息，让你确认准确版本后，再调用
BeatPrints 完成海报渲染。

单曲海报的创作流程非常简单：

```text
搜索歌曲 → 选择准确版本 → 可选最多四行歌词 → 可选一个平台入口 → 调整外观 → 下载 PNG
```

专辑海报沿用相同的创作方式，并提供曲目编号与随机排序选项。生成的海报图片由浏览器直接接收，
服务端不会保存你的任何海报。

> [!IMPORTANT]
> **元数据来源**与**海报平台入口**是两个独立的概念：`provider` 决定从 QQ 音乐、网易云音乐、Spotify 或 Apple Music
> 获取元数据；`qr_platform` 决定海报是否附带 Spotify、Apple Music、QQ 音乐或
> 网易云音乐的跳转入口。未选择平台入口时，海报不会显示任何平台标识或二维码。

## 功能特性

- **精确选择音乐版本**：搜索歌曲或专辑，通过封面、艺人、发行信息与时长确认准确版本。
- **挑选与编辑歌词**：单曲海报支持挑选 0 至 4 行歌词，也支持手动填写。
- **添加平台直达入口**：可选 Spotify Code，或为 Apple Music、QQ 音乐、网易云音乐选择标准二维码或微信葵花码。
- **跨平台严谨匹配**：优先使用 ISRC 等稳定标识；无法确认时展示候选列表或支持手动输入链接，绝不静默关联错误版本。
- **定制海报外观**：内置 Light、Dark、Catppuccin、Gruvbox、Nord、RosePine 与 Everforest 主题，支持封面强调色。
- **单曲与专辑双模式**：专辑海报额外支持曲目编号与随机曲序。
- **多语言界面**：支持简体中文、繁體中文、English、日本語和 한국어。
- **Web 与 API 一体部署**：单一生产镜像同时提供前端静态页面与 FastAPI 后端服务。

## 快速开始

### 环境要求

- Python 3.14
- [uv](https://docs.astral.sh/uv/)
- pnpm 11

### 本地开发

```bash
git clone https://github.com/sdrpsps/beatprints-web.git
cd beatprints-web

cp .env.example .env
make setup
make dev
```

启动后可以访问：

- Web：<http://localhost:5173>
- API：<http://localhost:8000>
- OpenAPI 文档：<http://localhost:8000/docs>

Spotify 搜索是可选能力。需要时，在 `.env` 中配置
`SPOTIFY_CLIENT_ID` 和 `SPOTIFY_CLIENT_SECRET`；未配置时仍可使用 QQ 音乐、网易云音乐或 Apple Music。

微信葵花码需要二维码服务。Docker Compose 会自动启动该服务；本地开发时可通过
`WECHAT_QR_BASE_URL` 指定服务地址（例如 `http://127.0.0.1:8080`）；未配置时隐藏微信葵花码选项。标准二维码不需要
该服务，Spotify 始终使用 Spotify Code。部署和调用详情请参阅 [API 文档](../apps/api/README.md#本地启动)。

### 常用命令

```bash
make help         # 查看全部命令
make dev          # 同时启动 API 与 Web
make dev:api      # 只启动 FastAPI
make dev:web      # 只启动 Vite
make test:api     # 运行 API 测试
make lint:api     # 检查 Python 代码风格
make build        # 构建 API 与 Web
```

前端的完整质量检查：

```bash
pnpm --filter @beatprints/web lint
pnpm --filter @beatprints/web build
```

## Docker 部署

项目提供单容器部署方案：前端构建产物由 FastAPI 一并托管提供，对外只需暴露 `8000` 端口。

英文首页 `/` 是唯一提交搜索收录的页面。界面会检测浏览器语言，也可以使用
`/en/`、`/zh-CN/`、`/zh-TW/`、`/ja/` 和 `/ko/` 指定语言；明确的语言地址优先于浏览器设置。
这些语言地址标记为 `noindex`，规范链接指向英文首页。规范链接、站点地图和分享地址
固定使用 `https://beatprints.bytespark.app`，在其他域名访问时也不会改变。
如果独立部署需要以自己的域名被搜索引擎收录，请在构建前同步修改 `apps/web/index.html`、
`apps/web/public/robots.txt`、`apps/web/public/sitemap.xml` 和
`apps/web/tests/seo-regressions.mjs` 中的域名。

```bash
cp .env.example .env
docker compose up -d --build
docker compose ps
```

检查服务健康状态：

```bash
curl http://localhost:8000/health
```

更新与查看日志：

```bash
git pull
docker compose up -d --build
docker compose logs -f beatprints-api
```

建议使用 Nginx、Caddy 或 Traefik 反向代理到容器的 `8000` 端口。

启动时，API 根据 CPU、内存和进程数自动计算每进程的渲染并发上限，并考虑容器资源限制。
单进程、单核、1 GiB 内存时最多同时渲染两张。旧部署删除 `MAX_CONCURRENT_JOBS=1` 即可启用自动模式。

### 鉴权说明

`API_KEY` 留空时，Web 界面与 API 均可公开访问。设置 `API_KEY` 后，受保护的 `/v1`
接口需要携带 Bearer Token。

请勿将长期有效的 API Key 硬编码到公开的 Vite 前端中。对于需要鉴权的线上部署，应在应用前端增加统一登录层、
后端代理或其他访问控制；若直接向公网开放 API，建议配置充分的速率限制（Rate Limiting）与防滥用策略。

## 配置

主要环境变量记录在 [`.env.example`](../.env.example)：

| 变量 | 用途 | 默认值 |
| --- | --- | --- |
| `PORT` | API 监听端口 | `8000` |
| `API_KEY` | `/v1` 接口的可选 Bearer Token | 留空 |
| `CORS_ORIGINS` | 允许访问 API 的前端来源，多个值用逗号分隔 | 留空 |
| `SPOTIFY_CLIENT_ID` / `SPOTIFY_CLIENT_SECRET` | 启用 Spotify 搜索与资料获取 | 留空 |
| `METADATA_CACHE_TTL_SECONDS` | 元数据缓存时间（秒） | `600` |
| `MAX_CONCURRENT_JOBS` | 单进程同时生成海报的最大并发数 | `auto` |

## 项目结构

```text
.
├── apps/
│   ├── api/          # FastAPI、音乐目录集成与海报生成
│   └── web/          # React、Vite、Tailwind CSS 与 shadcn/ui
├── docs/             # 产品流程与集成说明
├── packages/         # 前端共享包
├── Makefile          # 开发、测试、构建与部署入口
├── pyproject.toml    # Python 项目与依赖
├── pnpm-workspace.yaml
└── docker-compose.yml
```

依赖边界：

- Python 依赖由根目录 `pyproject.toml` 与 `uv.lock` 管理。
- Web 依赖由 pnpm workspace 与 `pnpm-lock.yaml` 管理。
- Makefile 负责编排跨应用统一命令。

进一步阅读：

- [前端开发指南](../apps/web/README.md)
- [API 部署与调用示例](../apps/api/README.md)
- [前端产品流程与 API 映射](frontend-product-brief.md)

## API 概览

所有 JSON 响应统一采用以下结构。

```json
{
  "code": 0,
  "data": {},
  "message": "success"
}
```

主要接口包括：

```http
GET  /v1/search
GET  /v1/lyrics
GET  /v1/capabilities
GET  /v1/platform-links/{platform}/options
GET  /v1/platform-links/{platform}/resolve
POST /v1/posters/track
POST /v1/posters/album
```

歌曲和专辑接口使用 `theme` 时返回单张 PNG，默认主题为 `Light`。批量生成时，将 `theme` 换成
`"themes": ["Light", "Nord"]` 或 `"themes": "all"`。JSON 的 `data` 数组按请求或
`GET /v1/themes` 的顺序返回，每项包含 `theme` 和 PNG 的 `base64` 字符串。
可用正整数 `concurrency` 限制批内并发，最高为每进程的 `MAX_CONCURRENT_JOBS`（默认 `auto`）。

搭配 `themes` 传入 `"stream": true` 可按完成顺序逐行接收 `application/x-ndjson`。
每行对应一个主题，`code` 为 0 时即可解码 `data.base64` 并显示 `data.theme` 对应的 PNG。
非零码表示该主题失败，其他主题继续返回。

直接请求单曲海报时，如果既未提供 `lyrics` 也未提供 `lyrics_range`，非纯音乐会从默认歌词来源
选取前四行非空歌词；可用歌词不足四行时返回上游错误。显式 `lyrics` 优先，`lyrics: ""` 表示不显示
歌词；显式 `lyrics_range` 必须选出恰好四行。

支持地区的集成通过 `GET /v1/capabilities` 返回来源和目标各自的地区列表。调用方应保留
搜索时选择的来源地区，直至生成海报；来源地区和二维码目标地区独立选择，省略时默认为 `US`。
各步骤的参数和示例见 [地区工作流](../apps/api/README.md#音乐平台)。

完整的请求字段、跨平台匹配方式、错误结构与 `curl` 示例请参阅
[BeatPrints API 文档](../apps/api/README.md)，或在服务启动后打开 `/docs`。

## 构建与发布

GitHub Actions 会自动构建同时包含 Web 与 API 的多架构镜像：

```text
ghcr.io/sdrpsps/beatprints-web:latest
```

- Pull Request 会构建 `linux/amd64` 镜像进行验证，但不会推送。
- `vX.Y.Z` 标签会发布 `linux/amd64` 与 `linux/arm64` 镜像。
- Release Please 根据 Conventional Commits 维护版本、变更日志与 GitHub Release。

版本递增规则为：`fix:` 递增 patch，`feat:` 递增 minor，带 `!` 或
`BREAKING CHANGE:` 的提交递增 major。

## 致谢与许可

本项目基于 TrueMyst / elysianmyst 创作的
[BeatPrints](https://github.com/TrueMyst/BeatPrints) 构建，并保留对原项目的署名。

微信葵花码生成功能使用 [AnglerS888/葵码生成器](https://github.com/AnglerS888/kuima-generator)，
感谢其作者与贡献者。

项目采用 [CC BY-NC-SA 4.0](../LICENSE) 许可，仅供非商业使用。使用、分发或创建衍生作品时，
请保留署名并以相同许可共享；商业使用前请先取得原作者授权。
