"""Application factory. ``create_app()`` wires settings, database and scenario library."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from railguard.api import API_VERSION
from railguard.api.core.config import Settings
from railguard.api.db.session import Database
from railguard.api.routes import equipment, incidents, simulator, system, track
from railguard.api.services.simulator import ScenarioLibrary

NOTICE_HEADER = "X-RailGuard-Notice"
NOTICE = "research prototype; not an operational railway system"


def create_app(settings: Settings | None = None, database: Database | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    database = database or Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database.create_all()
        yield
        database.engine.dispose()

    app = FastAPI(
        title="RailGuard AI API",
        version=API_VERSION,
        description=(
            "Research prototype API for equipment anomalies, track vibration anomalies, "
            "historical incident statistics and a synthetic collision-risk simulator. "
            "It is not connected to, and must not be used as, any railway control system."
        ),
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.database = database
    app.state.library = ScenarioLibrary.load(settings.scenarios_dir, settings.rules_config)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def notice(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers[NOTICE_HEADER] = NOTICE
        return response

    for module in (system, equipment, track, incidents, simulator):
        app.include_router(module.router, prefix="/api")
    return app
