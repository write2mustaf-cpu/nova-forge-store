from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import __version__
from app.config import Settings
from app.db import Database
from app.routers import admin, public
from app.seed import seed_categories
from app.web import router as web_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    settings.ensure_dirs()
    database = Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        database.create_all()
        seed_categories(database)
        yield

    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Open-source Android app store API and catalog.",
        lifespan=lifespan,
    )
    application.state.settings = settings
    application.state.db = database
    application.mount(
        "/static",
        StaticFiles(directory=str(Path(__file__).resolve().parent / "static")),
        name="static",
    )
    application.include_router(public.router)
    application.include_router(admin.router)
    application.include_router(web_router)
    return application


app = create_app()
