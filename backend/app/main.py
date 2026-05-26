from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import activity_router, auth_router, customers_router, health_router, masters_router, master_telegram_router, reports_router, tasks_router, vehicles_router
from app.api.routes.shared import require_admin
from app.core.config import get_settings
from app.db.migrations import upgrade_async
from app.db.session import get_engine
from app.services.master_task_store import MasterTaskStore, get_store


@asynccontextmanager
async def lifespan(_: FastAPI):
    engine = get_engine()
    await upgrade_async()
    try:
        yield
    finally:
        await engine.dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(activity_router)
    app.include_router(masters_router)
    app.include_router(tasks_router)
    app.include_router(reports_router)
    app.include_router(customers_router)
    app.include_router(vehicles_router)
    app.include_router(master_telegram_router)

    @app.get(f"{settings.api_prefix}/dashboard/summary", tags=["dashboard"])
    async def dashboard_summary(
        work_date: str | None = None,
        _: dict = Depends(require_admin),
        store: MasterTaskStore = Depends(get_store),
    ) -> dict:
        return (await store.dashboard_summary(work_date=work_date)).model_dump()

    return app


app = create_app()
