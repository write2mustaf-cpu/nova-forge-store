from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app import __version__
from app.deps import DbDep, SettingsDep
from app.models import App, Category, Release, Review
from app.queries import list_apps
from app.schemas import (
    AppDetail,
    AppList,
    CategoryOut,
    ReleaseOut,
    ReviewCreate,
    ReviewOut,
    StatsOut,
)
from app.storage import resolve_media

router = APIRouter(prefix="/api/v1", tags=["store"])


@router.get("/health")
def health(request: Request) -> dict:
    return {
        "status": "ok",
        "app": request.app.state.settings.app_name,
        "version": __version__,
    }


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: DbDep) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.sort_order, Category.name_ar)))


@router.get("/apps", response_model=AppList)
def apps(
    db: DbDep,
    q: str | None = Query(None, max_length=120),
    category: str | None = Query(None, max_length=80),
    tag: str | None = Query(None, max_length=80),
    open_source: bool | None = Query(None),
    sort: Literal["newest", "downloads", "name"] = "newest",
    page: int = Query(1, ge=1),
    limit: int = Query(24, ge=1, le=100),
) -> AppList:
    items, total, pages = list_apps(
        db,
        q=q,
        category=category,
        tag=tag,
        open_source=open_source,
        published_only=True,
        sort=sort,
        page=page,
        limit=limit,
    )
    return AppList(items=items, total=total, page=page, limit=limit, pages=pages)


@router.get("/apps/{slug}", response_model=AppDetail)
def app_detail(slug: str, db: DbDep) -> App:
    app = db.scalar(
        select(App)
        .where(App.slug == slug, App.is_published.is_(True))
        .options(selectinload(App.category), selectinload(App.releases))
    )
    if app is None:
        raise HTTPException(status_code=404, detail="App not found")
    return app


@router.get("/apps/{slug}/versions", response_model=list[ReleaseOut])
def app_versions(slug: str, db: DbDep) -> list[Release]:
    app = db.scalar(select(App).where(App.slug == slug, App.is_published.is_(True)))
    if app is None:
        raise HTTPException(status_code=404, detail="App not found")
    return list(
        db.scalars(
            select(Release)
            .where(Release.app_id == app.id)
            .order_by(Release.version_code.desc())
        )
    )


def _recalc_rating(db: DbDep, app: App) -> None:
    average, count = db.execute(
        select(func.avg(Review.rating), func.count(Review.id)).where(
            Review.app_id == app.id, Review.is_visible.is_(True)
        )
    ).one()
    app.rating_avg = round(float(average or 0), 2)
    app.rating_count = int(count or 0)


@router.get("/apps/{slug}/reviews", response_model=list[ReviewOut])
def app_reviews(slug: str, db: DbDep) -> list[Review]:
    app = db.scalar(select(App).where(App.slug == slug, App.is_published.is_(True)))
    if app is None:
        raise HTTPException(status_code=404, detail="App not found")
    return list(
        db.scalars(
            select(Review)
            .where(Review.app_id == app.id, Review.is_visible.is_(True))
            .order_by(Review.created_at.desc())
            .limit(50)
        )
    )


@router.post("/apps/{slug}/reviews", response_model=ReviewOut, status_code=201)
def create_review(slug: str, payload: ReviewCreate, db: DbDep) -> Review:
    app = db.scalar(select(App).where(App.slug == slug, App.is_published.is_(True)))
    if app is None:
        raise HTTPException(status_code=404, detail="App not found")
    review = Review(
        app_id=app.id,
        author=payload.author.strip() or "زائر",
        rating=payload.rating,
        comment=payload.comment.strip(),
    )
    db.add(review)
    db.flush()
    _recalc_rating(db, app)
    db.commit()
    db.refresh(review)
    return review


@router.get("/apps/{slug}/download")
def download_app(
    slug: str,
    db: DbDep,
    settings: SettingsDep,
    version: str | None = Query(None, max_length=80),
) -> FileResponse:
    app = db.scalar(select(App).where(App.slug == slug, App.is_published.is_(True)))
    if app is None:
        raise HTTPException(status_code=404, detail="App not found")
    stmt = select(Release).where(Release.app_id == app.id)
    if version:
        stmt = stmt.where(Release.version_name == version)
    else:
        stmt = stmt.where(Release.is_current.is_(True))
    release = db.scalar(stmt.order_by(Release.version_code.desc()))
    if release is None:
        raise HTTPException(status_code=404, detail="Release not found")
    path = resolve_media(settings, release.apk_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="APK file is missing")
    app.downloads += 1
    release.downloads += 1
    db.commit()
    return FileResponse(
        path,
        media_type="application/vnd.android.package-archive",
        filename=release.apk_filename,
        headers={
            "X-Checksum-SHA256": release.sha256,
            "Cache-Control": "public, max-age=3600",
        },
    )


@router.get("/stats", response_model=StatsOut)
def stats(db: DbDep) -> StatsOut:
    return StatsOut(
        apps=db.scalar(select(func.count(App.id))) or 0,
        published_apps=db.scalar(
            select(func.count(App.id)).where(App.is_published.is_(True))
        )
        or 0,
        categories=db.scalar(select(func.count(Category.id))) or 0,
        releases=db.scalar(select(func.count(Release.id))) or 0,
        downloads=db.scalar(select(func.coalesce(func.sum(App.downloads), 0))) or 0,
    )
