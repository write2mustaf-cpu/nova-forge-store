from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name_ar: str
    name_en: str = ""
    icon: str = "CT"
    sort_order: int = 0


class ReleaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version_name: str
    version_code: int
    min_sdk: int | None = None
    size_bytes: int
    sha256: str
    apk_filename: str
    changelog: str = ""
    is_current: bool
    downloads: int
    created_at: datetime


class AppSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    package_name: str
    developer: str = ""
    short_description: str = ""
    icon_path: str | None = None
    is_open_source: bool
    is_published: bool
    downloads: int
    rating_avg: float
    rating_count: int
    tags: list[str] = Field(default_factory=list)
    category: CategoryOut | None = None
    current_release: ReleaseOut | None = None
    updated_at: datetime


class AppDetail(AppSummary):
    description: str = ""
    source_url: str = ""
    license: str = ""
    screenshots: list[str] = Field(default_factory=list)
    releases: list[ReleaseOut] = Field(default_factory=list)
    created_at: datetime


class AppList(BaseModel):
    items: list[AppSummary]
    total: int
    page: int
    limit: int
    pages: int


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    author: str
    rating: int
    comment: str
    created_at: datetime


class ReviewCreate(BaseModel):
    author: str = Field(default="زائر", max_length=100)
    rating: int = Field(ge=1, le=5)
    comment: str = Field(default="", max_length=2000)


class StatsOut(BaseModel):
    apps: int
    published_apps: int
    categories: int
    releases: int
    downloads: int


class AdminAppUpdate(BaseModel):
    name: str | None = None
    developer: str | None = None
    short_description: str | None = None
    description: str | None = None
    category_slug: str | None = None
    source_url: str | None = None
    license: str | None = None
    tags: str | None = None
    is_open_source: bool | None = None
    is_published: bool | None = None


class CategoryCreate(BaseModel):
    slug: str
    name_ar: str
    name_en: str = ""
    icon: str = "CT"
    sort_order: int = 0
