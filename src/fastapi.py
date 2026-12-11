from contextlib import asynccontextmanager
from typing import AsyncIterator

import httpx
from fastapi import FastAPI
from fastapi.responses import Response

from src.infrastructure.http.auth_client import AuthServiceUserProfileService
from src.infrastructure.persistence.database import (
    create_engine,
    create_session_factory,
)
from src.metrics import metrics
from src.presentation.api.dependencies import setup
from src.presentation.api.routes.internal import router as internal_router
from src.presentation.api.routes.public import router as public_router
from src.settings import Settings
from src.tracing import TraceIdMiddleware


def create_app() -> FastAPI:
    settings = Settings()

    engine = create_engine(settings)
    session_factory = create_session_factory(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(timeout=5.0) as client:
            user_profile = AuthServiceUserProfileService(
                client,
                settings.auth_service_url,
            )
            setup(settings, session_factory, user_profile)
            yield

    app = FastAPI(title="Ad Service", lifespan=lifespan)
    app.add_middleware(TraceIdMiddleware)

    @app.get("/metrics", include_in_schema=False)
    async def prometheus_metrics() -> Response:
        return Response(
            content=metrics.registry.render(),
            media_type="text/plain; version=0.0.4",
        )

    app.include_router(public_router)
    app.include_router(internal_router)
    return app
