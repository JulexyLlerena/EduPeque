from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routers import auth, dece, docente, docente_admin, familia, health, infantil
from app.core.config import FRONTEND_DIR, Settings, get_settings
from app.core.database import close_pool, open_pool
from app.core.exceptions import register_exception_handlers
from app.core.security import SecurityAndCsrfMiddleware


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        await open_pool(settings)
        try:
            yield
        finally:
            await close_pool()

    app = FastAPI(
        title="EduPeque API",
        version="2.0.0",
        docs_url=None if settings.is_production else "/api/docs",
        redoc_url=None,
        openapi_url=None if settings.is_production else "/api/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(SecurityAndCsrfMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token", "X-Requested-With"],
    )

    register_exception_handlers(app)

    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(docente.router, prefix="/api")
    app.include_router(docente_admin.router, prefix="/api")
    app.include_router(dece.router, prefix="/api")
    app.include_router(familia.router, prefix="/api")
    app.include_router(infantil.router, prefix="/api")

    if FRONTEND_DIR.exists():
        app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

    return app


app = create_app()
