from typing import Annotated, Literal, get_args

from pydantic import (
    AnyUrl,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    RootModel,
    model_validator,
)

Theme = Literal[
    "Light",
    "Dark",
    "Catppuccin",
    "Gruvbox",
    "Nord",
    "RosePine",
    "Everforest",
]
THEMES = get_args(Theme)

# Source catalogs are runtime-registered integrations.  Keeping these values as
# strings lets a newly enabled adapter use the unchanged public request schema.
CatalogProvider = str
SearchProvider = str
PosterPlatform = str


class PosterImage(BaseModel):
    theme: Theme = Field(description="此张海报的主题名称。")
    base64: str = Field(
        description="PNG 文件的标准 Base64 编码，不含 data URL 前缀。",
        json_schema_extra={
            "contentEncoding": "base64",
            "contentMediaType": "image/png",
        },
    )


class PosterPlatformLinks(RootModel[dict[str, AnyUrl]]):
    """Destination-keyed public links for the one QR code on a poster."""

    @model_validator(mode="after")
    def require_at_least_one_link(self) -> "PosterPlatformLinks":
        if not self.root:
            raise ValueError("platform_links must contain at least one platform URL")
        return self


class TrackMetadataInput(BaseModel):
    """调用方完全自定义的歌曲资料。"""

    title: Annotated[
        str,
        Field(
            min_length=1,
            max_length=300,
            description="歌曲标题。",
            examples=["Summer Breeze"],
        ),
    ]
    artists: Annotated[
        list[str],
        Field(
            min_length=1,
            max_length=20,
            description="参与歌曲的歌手名称列表。",
            examples=[["Piper"]],
        ),
    ]
    album: Annotated[
        str,
        Field(
            min_length=1,
            max_length=300,
            description="歌曲所属专辑。",
            examples=["Summer Breeze"],
        ),
    ]
    released: Annotated[
        str,
        Field(
            min_length=1,
            max_length=100,
            description="显示在海报上的发行日期，可以使用任意可读格式。",
            examples=["May 1, 1983"],
        ),
    ]
    duration: Annotated[
        str,
        Field(
            pattern=r"^\d{1,3}:\d{2}$",
            description="歌曲时长，格式为 分钟:秒。",
            examples=["03:23"],
        ),
    ]
    cover_url: Annotated[
        HttpUrl,
        Field(
            description="公网封面地址，仅支持 JPEG、PNG、WebP，最大 15 MB。",
            examples=["https://example.com/summer-breeze.jpg"],
        ),
    ]
    label: Annotated[
        str,
        Field(
            min_length=1,
            max_length=300,
            description="唱片公司或发行厂牌。",
            examples=["Light In The Attic Records"],
        ),
    ]


class AlbumMetadataInput(BaseModel):
    """调用方完全自定义的专辑资料。"""

    title: Annotated[
        str,
        Field(
            min_length=1,
            max_length=300,
            description="专辑标题。",
            examples=["Summer Breeze"],
        ),
    ]
    artists: Annotated[
        list[str],
        Field(
            min_length=1,
            max_length=20,
            description="专辑歌手名称列表。",
            examples=[["Piper"]],
        ),
    ]
    released: Annotated[
        str,
        Field(
            min_length=1,
            max_length=100,
            description="显示在海报上的发行日期。",
            examples=["May 1, 1983"],
        ),
    ]
    tracks: Annotated[
        list[str],
        Field(
            min_length=1,
            max_length=100,
            description="按展示顺序排列的专辑曲目名称。",
            examples=[["Shine On", "Summer Breeze", "Hot Sand", "Gentle Shower"]],
        ),
    ]
    cover_url: Annotated[
        HttpUrl,
        Field(
            description="公网封面地址，仅支持 JPEG、PNG、WebP，最大 15 MB。",
            examples=["https://example.com/summer-breeze-album.jpg"],
        ),
    ]
    label: Annotated[
        str,
        Field(
            min_length=1,
            max_length=300,
            description="唱片公司或发行厂牌。",
            examples=["Light In The Attic Records"],
        ),
    ]


class PosterSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: Theme = Field(
        default="Light", description="单张 PNG 的配色主题。与 themes 互斥。"
    )
    themes: (
        Annotated[
            list[Theme],
            Field(
                min_length=1,
                max_length=len(THEMES),
                json_schema_extra={"uniqueItems": True},
            ),
        ]
        | Literal["all"]
        | None
    ) = Field(
        default=None,
        description=(
            "批量生成指定主题，或传 all 使用 /v1/themes 的全部主题。默认按指定顺序返回 "
            "Base64 PNG 数组，即使只有一个主题。不能同时指定 theme。"
        ),
        examples=[["Light", "Nord"], "all"],
    )
    stream: bool = Field(
        default=False,
        strict=True,
        description=(
            "与 themes 一起使用。设为 true 时按完成顺序逐行返回 NDJSON，"
            "每个主题一行，单个主题失败后继续生成其他主题。"
        ),
    )
    concurrency: int | None = Field(
        default=None,
        strict=True,
        ge=1,
        description=(
            "仅用于 themes，限制本次同时渲染的主题数。默认使用服务端自动计算或手动设置的"
            "上限，实际并发不超过该上限和主题数。"
        ),
        examples=[2],
    )

    provider: Annotated[
        CatalogProvider | None,
        Field(
            description=(
                "catalog_id 使用的音乐平台。以后新增平台时沿用此字段，"
                "无需改变生成接口结构。"
            ),
            examples=["spotify"],
        ),
    ] = None
    catalog_id: Annotated[
        int | str | None,
        Field(
            description=(
                "由 /v1/search 返回的平台歌曲或专辑 ID，必须和 provider 配套使用；"
                "不能与 metadata 同时提供。"
            ),
            examples=[
                "7lp5evZr7qEDwlv5PS8b6i",
                "614LGcMwiEpyQ5SVg6S5Im",
            ],
        ),
    ] = None
    source_region: Annotated[
        str | None,
        Field(
            pattern=r"^[A-Z]{2}$",
            examples=["JP"],
            description="读取来源目录元数据的地区，应与所选搜索结果使用的地区一致；省略时使用 US。",
        ),
    ] = None
    destination_region: Annotated[
        str | None,
        Field(
            pattern=r"^[A-Z]{2}$",
            examples=["US"],
            description="目标平台地区。未提供可复用的来源平台链接时用于解析该来源直链；已提供的 platform_links 原样使用，不会按此地区重新解析。省略时使用 US。",
        ),
    ] = None
    platform_links: Annotated[
        PosterPlatformLinks | None,
        Field(
            description=(
                "各音乐平台的歌曲或专辑直达链接。只有同时通过 qr_platform "
                "明确选择一个平台时才会在海报上渲染二维码；未选中的链接只保存"
                "在请求中，不会同时渲染。"
            )
        ),
    ] = None
    qr_platform: Annotated[
        PosterPlatform | None,
        Field(
            description=(
                "明确选择要在海报左下角显示二维码的平台；不提供时不显示任何"
                "平台标识或二维码。若所选目的地声明可复用来源链接，可省略对应"
                "platform_links。每张海报只显示一个平台，"
                "二维码和平台标记使用海报主题色。"
            ),
            examples=["spotify"],
        ),
    ] = None

    qr_format: Literal["standard", "wechat"] = Field(
        default="standard",
        description="标准二维码或仅支持微信扫描的微信二维码；Spotify 使用专有码。",
    )

    @model_validator(mode="after")
    def validate_batch(self) -> "PosterSource":
        if self.themes is None:
            if self.stream:
                raise ValueError("stream requires themes")
            if self.concurrency is not None:
                raise ValueError("concurrency requires themes")
        elif "theme" in self.model_fields_set:
            raise ValueError("theme and themes are mutually exclusive")
        elif isinstance(self.themes, list) and len(set(self.themes)) != len(
            self.themes
        ):
            raise ValueError("themes must not contain duplicates")
        return self

    @model_validator(mode="after")
    def validate_qr_platform_link(self) -> "PosterSource":
        if self.qr_platform is None:
            return self
        values = self.platform_links.root if self.platform_links is not None else {}
        from beatprints_api.integrations.destinations.registry import (
            get_destination_adapter,
        )

        source_link_may_be_reused = getattr(
            self, "metadata", None
        ) is None and get_destination_adapter(self.qr_platform).reuses_source_link(
            self.provider
        )
        if self.qr_platform not in values and not source_link_may_be_reused:
            raise ValueError(
                f"platform_links.{self.qr_platform} is required for "
                f"qr_platform={self.qr_platform}"
            )
        return self

    def validate_source(self, metadata: object | None) -> None:
        supplied = sum(value is not None for value in (self.catalog_id, metadata))
        if supplied != 1:
            raise ValueError("Exactly one of catalog_id or metadata must be supplied")
        if metadata is None and not self.provider:
            raise ValueError("provider is required when catalog_id is supplied")


class TrackPosterRequest(PosterSource):
    """歌曲海报请求。catalog_id、metadata 二选一。"""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "provider": "spotify",
                "catalog_id": "7lp5evZr7qEDwlv5PS8b6i",
                "platform_links": {
                    "apple_music": (
                        "https://music.apple.com/us/album/summer-breeze/1790520587"
                    ),
                    "qq_music": "https://y.qq.com/n/ryqq/songDetail/001example",
                },
                "qr_platform": "apple_music",
                "theme": "Light",
                "accent": True,
            }
        }
    )

    metadata: Annotated[
        TrackMetadataInput | None,
        Field(
            description=(
                "完全自定义歌曲资料；提供后不会访问音乐平台，"
                "且不能与 catalog_id 同时提供。"
            )
        ),
    ] = None
    lyrics: Annotated[
        str | None,
        Field(
            max_length=2000,
            description=(
                "直接显示在海报上的可选歌词。提供后不会查询歌词来源，"
                "并优先于 lyrics_range。空字符串表示不显示歌词，最多四行。"
            ),
            examples=["", "First line\nSecond line\nThird line\nFourth line"],
        ),
    ] = None
    lyrics_range: Annotated[
        str | None,
        Field(
            pattern=r"^[1-9]\d*-[1-9]\d*$",
            description=(
                "未提供 lyrics 时，从默认歌词来源中选取的行号范围；"
                "范围内必须恰好有四行非空歌词。两者均未提供时，"
                "默认选取前四行非空歌词。"
            ),
            examples=["11-14"],
        ),
    ] = None
    instrumental_text: Annotated[
        str,
        Field(
            max_length=200,
            description=(
                "检测到纯音乐时显示的可选短句。空字符串表示不显示歌词区域文字。"
            ),
            examples=["", "献给没有歌词的夜晚"],
        ),
    ] = ""
    accent: Annotated[
        bool,
        Field(
            description="是否在海报底部增加从封面提取的强调色。",
            examples=[True],
        ),
    ] = False

    @model_validator(mode="after")
    def check_source(self) -> "TrackPosterRequest":
        self.validate_source(self.metadata)
        if self.lyrics is not None and len(self.lyrics.splitlines()) > 4:
            raise ValueError("lyrics must contain at most four lines")
        if len(self.instrumental_text.splitlines()) > 4:
            raise ValueError("instrumental_text must contain at most four lines")
        return self


class AlbumPosterRequest(PosterSource):
    """专辑海报请求。catalog_id、metadata 二选一。"""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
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
            }
        }
    )

    metadata: Annotated[
        AlbumMetadataInput | None,
        Field(
            description=(
                "完全自定义专辑资料；提供后不会访问音乐平台，"
                "且不能与 catalog_id 同时提供。"
            )
        ),
    ] = None
    indexing: Annotated[
        bool,
        Field(
            description="是否在曲目名称前显示 1.、2. 等序号。",
            examples=[True],
        ),
    ] = False
    shuffle: Annotated[
        bool,
        Field(
            description="是否在生成前随机打乱曲目顺序。",
            examples=[False],
        ),
    ] = False
    accent: Annotated[
        bool,
        Field(
            description="是否在海报底部增加从封面提取的强调色。",
            examples=[True],
        ),
    ] = False

    @model_validator(mode="after")
    def check_source(self) -> "AlbumPosterRequest":
        self.validate_source(self.metadata)
        return self
