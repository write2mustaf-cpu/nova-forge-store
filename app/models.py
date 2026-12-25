from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    name_ar: Mapped[str] = mapped_column(String(120))
    name_en: Mapped[str] = mapped_column(String(120), default="")
    icon: Mapped[str] = mapped_column(String(16), default="CT")
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    apps: Mapped[list["App"]] = relationship(back_populates="category")


class App(Base):
    __tablename__ = "apps"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    package_name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    developer: Mapped[str] = mapped_column(String(200), default="")
    short_description: Mapped[str] = mapped_column(String(300), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    source_url: Mapped[str] = mapped_column(String(500), default="")
    license: Mapped[str] = mapped_column(String(80), default="")
    icon_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    screenshots: Mapped[list] = mapped_column(JSON, default=list)
    tags_text: Mapped[str] = mapped_column(String(500), default="")
    is_open_source: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    downloads: Mapped[int] = mapped_column(Integer, default=0)
    rating_avg: Mapped[float] = mapped_column(Float, default=0.0)
    rating_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    category: Mapped[Category | None] = relationship(back_populates="apps")
    releases: Mapped[list["Release"]] = relationship(
        back_populates="app",
        cascade="all, delete-orphan",
        order_by="Release.version_code.desc()",
    )
    reviews: Mapped[list["Review"]] = relationship(
        back_populates="app",
        cascade="all, delete-orphan",
        order_by="Review.created_at.desc()",
    )

    @property
    def tags(self) -> list[str]:
        return [item.strip() for item in self.tags_text.split(",") if item.strip()]

    @property
    def current_release(self) -> "Release | None":
        for release in self.releases:
            if release.is_current:
                return release
        return self.releases[0] if self.releases else None


class Release(Base):
    __tablename__ = "releases"

    id: Mapped[int] = mapped_column(primary_key=True)
    app_id: Mapped[int] = mapped_column(ForeignKey("apps.id", ondelete="CASCADE"), index=True)
    version_name: Mapped[str] = mapped_column(String(80))
    version_code: Mapped[int] = mapped_column(Integer, index=True)
    min_sdk: Mapped[int | None] = mapped_column(Integer, nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    apk_path: Mapped[str] = mapped_column(String(500))
    apk_filename: Mapped[str] = mapped_column(String(300))
    permissions: Mapped[list] = mapped_column(JSON, default=list)
    changelog: Mapped[str] = mapped_column(Text, default="")
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    downloads: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    app: Mapped[App] = relationship(back_populates="releases")


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    app_id: Mapped[int] = mapped_column(ForeignKey("apps.id", ondelete="CASCADE"), index=True)
    author: Mapped[str] = mapped_column(String(100), default="زائر")
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str] = mapped_column(Text, default="")
    is_visible: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    app: Mapped[App] = relationship(back_populates="reviews")
