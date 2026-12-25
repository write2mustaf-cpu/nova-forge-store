import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.apk import APKMetadata, APKParseError, extract_apk_metadata, extract_icon
from app.config import Settings
from app.deps import get_db, get_settings
from app.models import App, Category, Release
from app.queries import list_apps
from app.schemas import AdminAppUpdate, AppDetail, AppList, CategoryCreate, CategoryOut
from app.security import require_admin
from app.storage import UploadTooLarge, delete_tree, relative_path, save_upload
from app.telegram import publish_app

router = APIRouter(prefix="/api/v1/admin", tags=["admin"], dependencies=[Depends(require_admin)])

Db = Annotated[Session, Depends(get_db)]
Cfg = Annotated[Settings, Depends(get_settings)]


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^\w\u0600-\u06FF-]+", "-", value, flags=re.UNICODE)
    return value.strip("-_")[:150] or "app"


def unique_slug(db: Session, value: str) -> str:
    base = slugify(value)
    candidate = base
    counter = 2
    while db.scalar(select(App.id).where(App.slug == candidate)):
        candidate = f"{base}-{counter}"
        counter += 1
    return candidate


def get_app_or_404(db: Session, slug: str) -> App:
    app = db.scalar(
        select(App)
        .where(App.slug == slug)
        .options(selectinload(App.category), selectinload(App.releases))
    )
    if app is None:
        raise HTTPException(status_code=404, detail="App not found")
    return app


def get_category(db: Session, slug: str | None) -> Category | None:
    if not slug:
        return None
    category = db.scalar(select(Category).where(Category.slug == slug))
    if category is None:
        raise HTTPException(status_code=400, detail=f"Unknown category: {slug}")
    return category


def make_release(
    *,
    db: Session,
    settings: Settings,
    app: App,
    apk: UploadFile,
    changelog: str,
) -> tuple[Release, APKMetadata]:
    try:
        stored = save_upload(
            apk,
            settings.storage_dir / "apks" / app.slug,
            settings.max_apk_bytes,
            storage_root=settings.storage_dir,
        )
    except UploadTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        metadata = extract_apk_metadata(stored.path)
    except APKParseError as exc:
        stored.path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not app.package_name.startswith("pending-") and metadata.package != app.package_name:
        stored.path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=f"APK package {metadata.package} does not match {app.package_name}",
        )
    if db.scalar(
        select(Release.id).where(
            Release.app_id == app.id,
            Release.version_code == metadata.version_code,
        )
    ):
        stored.path.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail="This version code already exists")

    for previous in app.releases:
        previous.is_current = False
    release = Release(
        app=app,
        version_name=metadata.version_name,
        version_code=metadata.version_code,
        min_sdk=metadata.min_sdk,
        size_bytes=stored.size,
        sha256=stored.sha256,
        apk_path=stored.relative,
        apk_filename=stored.filename,
        permissions=metadata.permissions,
        changelog=changelog,
        is_current=True,
    )
    db.add(release)
    app.updated_at = datetime.now(timezone.utc)
    return release, metadata


@router.get("/apps", response_model=AppList)
def admin_apps(
    db: Db,
    q: str | None = None,
    category: str | None = None,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
) -> AppList:
    items, total, pages = list_apps(
        db,
        q=q,
        category=category,
        published_only=False,
        page=page,
        limit=limit,
    )
    return AppList(items=items, total=total, page=page, limit=limit, pages=pages)


@router.post("/apps", response_model=AppDetail, status_code=status.HTTP_201_CREATED)
def create_app(
    db: Db,
    settings: Cfg,
    background_tasks: BackgroundTasks,
    name: str = Form(...),
    apk: UploadFile = File(...),
    slug: str | None = Form(None),
    description: str = Form(""),
    short_description: str = Form(""),
    developer: str = Form(""),
    category_slug: str = Form("tools"),
    source_url: str = Form(""),
    license: str = Form(""),
    tags: str = Form(""),
    is_open_source: bool = Form(True),
    publish: bool = Form(False),
    icon: UploadFile | None = File(None),
    screenshots: list[UploadFile] = File(default=[]),
) -> App:
    if not name.strip():
        raise HTTPException(status_code=400, detail="Name is required")
    category = get_category(db, category_slug)
    app_slug = unique_slug(db, slug or name)
    app = App(
        slug=app_slug,
        name=name.strip(),
        package_name=f"pending-{app_slug}",
        developer=developer.strip(),
        short_description=short_description.strip(),
        description=description.strip(),
        category=category,
        source_url=source_url.strip(),
        license=license.strip(),
        tags_text=tags.strip(),
        is_open_source=is_open_source,
        is_published=False,
    )
    db.add(app)
    try:
        db.flush()
        release, metadata = make_release(
            db=db,
            settings=settings,
            app=app,
            apk=apk,
            changelog="الإصدار الأول",
        )
        duplicate = db.scalar(
            select(App.id).where(
                App.package_name == metadata.package,
                App.id != app.id,
            )
        )
        if duplicate:
            raise HTTPException(status_code=409, detail="An app with this package already exists")
        app.package_name = metadata.package

        if icon and icon.filename:
            icon_stored = save_upload(
                icon,
                settings.storage_dir / "icons" / app.slug,
                settings.max_apk_bytes,
                storage_root=settings.storage_dir,
            )
            app.icon_path = icon_stored.relative
        else:
            icon_path = settings.storage_dir / "icons" / app.slug / f"{app.slug}.png"
            extracted = extract_icon(
                Path(settings.storage_dir / release.apk_path),
                metadata.icon_entry,
                icon_path,
            )
            if extracted:
                app.icon_path = relative_path(extracted, settings.storage_dir)

        for shot in screenshots:
            if not shot or not shot.filename:
                continue
            stored_shot = save_upload(
                shot,
                settings.storage_dir / "screenshots" / app.slug,
                settings.max_apk_bytes,
                storage_root=settings.storage_dir,
            )
            app.screenshots = [*app.screenshots, stored_shot.relative]

        app.is_published = publish
        db.commit()
        db.refresh(app)
        if publish:
            background_tasks.add_task(publish_app, settings, app, release)
        return app
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


@router.post("/apps/{slug}/releases", response_model=AppDetail, status_code=status.HTTP_201_CREATED)
def add_release(
    slug: str,
    db: Db,
    settings: Cfg,
    background_tasks: BackgroundTasks,
    apk: UploadFile = File(...),
    changelog: str = Form(""),
    publish: bool = Form(False),
) -> App:
    app = get_app_or_404(db, slug)
    try:
        release, _metadata = make_release(
            db=db,
            settings=settings,
            app=app,
            apk=apk,
            changelog=changelog.strip(),
        )
        if publish:
            app.is_published = True
        db.commit()
        db.refresh(app)
        if publish:
            background_tasks.add_task(publish_app, settings, app, release)
        return app
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


@router.patch("/apps/{slug}", response_model=AppDetail)
def update_app(
    slug: str,
    payload: AdminAppUpdate,
    db: Db,
    background_tasks: BackgroundTasks,
    settings: Cfg,
) -> App:
    app = get_app_or_404(db, slug)
    was_published = app.is_published
    data = payload.model_dump(exclude_unset=True)
    if "category_slug" in data:
        app.category = get_category(db, data.pop("category_slug"))
    for key, value in data.items():
        if key == "tags":
            app.tags_text = value or ""
        else:
            setattr(app, key, value)
    if app.is_published and app.current_release is None:
        raise HTTPException(status_code=400, detail="Cannot publish an app without a release")
    db.commit()
    db.refresh(app)
    if app.is_published and not was_published and app.current_release:
        background_tasks.add_task(publish_app, settings, app, app.current_release)
    return app


@router.post("/apps/{slug}/publish", response_model=AppDetail)
def publish(
    slug: str,
    db: Db,
    settings: Cfg,
    background_tasks: BackgroundTasks,
) -> App:
    app = get_app_or_404(db, slug)
    if app.current_release is None:
        raise HTTPException(status_code=400, detail="Cannot publish an app without a release")
    app.is_published = True
    db.commit()
    db.refresh(app)
    background_tasks.add_task(publish_app, settings, app, app.current_release)
    return app


@router.post("/apps/{slug}/unpublish", response_model=AppDetail)
def unpublish(slug: str, db: Db) -> App:
    app = get_app_or_404(db, slug)
    app.is_published = False
    db.commit()
    db.refresh(app)
    return app


@router.delete("/apps/{slug}", status_code=status.HTTP_204_NO_CONTENT)
def delete_app(slug: str, db: Db, settings: Cfg) -> None:
    app = get_app_or_404(db, slug)
    db.delete(app)
    db.commit()
    for child in ("apks", "icons", "screenshots"):
        delete_tree(settings.storage_dir / child / slug)


@router.post("/categories", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryCreate, db: Db) -> Category:
    if db.scalar(select(Category.id).where(Category.slug == payload.slug)):
        raise HTTPException(status_code=409, detail="Category already exists")
    category = Category(**payload.model_dump())
    db.add(category)
    db.commit()
    db.refresh(category)
    return category
