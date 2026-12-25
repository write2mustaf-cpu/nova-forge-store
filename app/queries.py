import math

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import App, Category


def list_apps(
    db: Session,
    *,
    q: str | None = None,
    category: str | None = None,
    tag: str | None = None,
    open_source: bool | None = None,
    published_only: bool = True,
    sort: str = "newest",
    page: int = 1,
    limit: int = 24,
) -> tuple[list[App], int, int]:
    page = max(page, 1)
    limit = min(max(limit, 1), 100)
    stmt = select(App)
    if published_only:
        stmt = stmt.where(App.is_published.is_(True))
    if q:
        needle = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                App.name.ilike(needle),
                App.package_name.ilike(needle),
                App.short_description.ilike(needle),
                App.description.ilike(needle),
                App.tags_text.ilike(needle),
            )
        )
    if category:
        stmt = stmt.where(App.category.has(Category.slug == category))
    if tag:
        stmt = stmt.where(App.tags_text.ilike(f"%{tag.strip()}%"))
    if open_source is not None:
        stmt = stmt.where(App.is_open_source.is_(open_source))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    if sort == "downloads":
        stmt = stmt.order_by(App.downloads.desc(), App.updated_at.desc())
    elif sort == "name":
        stmt = stmt.order_by(App.name.asc())
    else:
        stmt = stmt.order_by(App.updated_at.desc(), App.id.desc())
    stmt = (
        stmt.options(selectinload(App.category), selectinload(App.releases))
        .offset((page - 1) * limit)
        .limit(limit)
    )
    items = list(db.scalars(stmt).unique().all())
    pages = math.ceil(total / limit) if total else 0
    return items, total, pages
