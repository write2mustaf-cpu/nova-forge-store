from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.deps import DbDep, SettingsDep
from app.models import App, Category, Release, Review
from app.queries import list_apps
from app.storage import resolve_media

router = APIRouter(tags=["web"])
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))


def _filesize(value: int | None) -> str:
    if not value:
        return "—"
    return f"{value / (1024 * 1024):.1f} MB"


def _date(value) -> str:
    return value.strftime("%Y-%m-%d") if value else "—"


templates.env.filters["filesize"] = _filesize
templates.env.filters["date"] = _date


def _categories(db) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.sort_order, Category.name_ar)))


def _stats(db) -> dict:
    return {
        "apps": db.scalar(select(func.count(App.id)).where(App.is_published.is_(True))) or 0,
        "releases": db.scalar(select(func.count(Release.id))) or 0,
        "downloads": db.scalar(select(func.coalesce(func.sum(App.downloads), 0))) or 0,
    }


@router.get("/")
def index(
    request: Request,
    db: DbDep,
    settings: SettingsDep,
    q: str | None = Query(None, max_length=120),
    category: str | None = Query(None, max_length=80),
    open_source: bool | None = Query(None),
    sort: str = Query("newest"),
    page: int = Query(1, ge=1),
):
    selected = db.scalar(select(Category).where(Category.slug == category)) if category else None
    items, total, pages = list_apps(
        db,
        q=q,
        category=category,
        open_source=open_source,
        published_only=True,
        sort=sort,
        page=page,
        limit=24,
    )
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "settings": settings,
            "categories": _categories(db),
            "selected_category": selected,
            "apps": items,
            "total": total,
            "pages": pages,
            "page": page,
            "q": q or "",
            "open_source": open_source,
            "sort": sort,
            "stats": _stats(db),
        },
    )


@router.get("/app/{slug}")
def app_page(slug: str, request: Request, db: DbDep, settings: SettingsDep):
    app = db.scalar(
        select(App)
        .where(App.slug == slug, App.is_published.is_(True))
        .options(selectinload(App.category), selectinload(App.releases))
    )
    if app is None:
        raise HTTPException(status_code=404, detail="App not found")
    related = []
    if app.category_id:
        related = list(
            db.scalars(
                select(App)
                .where(
                    App.category_id == app.category_id,
                    App.id != app.id,
                    App.is_published.is_(True),
                )
                .order_by(App.downloads.desc())
                .limit(4)
            )
        )
    reviews = list(
        db.scalars(
            select(Review)
            .where(Review.app_id == app.id, Review.is_visible.is_(True))
            .order_by(Review.created_at.desc())
            .limit(20)
        )
    )
    return templates.TemplateResponse(
        request,
        "app_detail.html",
        {
            "settings": settings,
            "app": app,
            "release": app.current_release,
            "related": related,
            "reviews": reviews,
            "categories": _categories(db),
        },
    )


@router.get("/category/{slug}")
def category_page(slug: str):
    return RedirectResponse(url=f"/?category={slug}", status_code=307)


@router.get("/admin")
def admin_page(request: Request, db: DbDep, settings: SettingsDep):
    return templates.TemplateResponse(
        request,
        "admin.html",
        {
            "settings": settings,
            "categories": _categories(db),
        },
    )


@router.get("/media/{path:path}")
def media(path: str, settings: SettingsDep) -> FileResponse:
    try:
        file_path = resolve_media(settings, path)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Not found") from exc
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(file_path, headers={"Cache-Control": "public, max-age=86400"})


@router.get("/robots.txt", include_in_schema=False)
def robots() -> FileResponse:
    return FileResponse(Path(__file__).resolve().parent / "static" / "robots.txt")
