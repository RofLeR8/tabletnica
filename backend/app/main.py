from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.auth import router as auth_router
from app.api.medicines import router as medicines_router
from app.api.pharmcontrol import router as pharmcontrol_router
from app.api.intakes import router as intakes_router
from app.api.push import router as push_router
from app.config import get_settings
from app.db import engine

settings = get_settings()


@asynccontextmanager
async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
    async with httpx.AsyncClient(
        base_url=settings.pharmcontrol_api_url.rstrip("/"),
        timeout=httpx.Timeout(8.0, connect=3.0),
    ) as client:
        app_instance.state.pharmcontrol_client = client
        yield
    await engine.dispose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(medicines_router, prefix="/api/v1")
app.include_router(pharmcontrol_router, prefix="/api/v1")
app.include_router(intakes_router, prefix="/api/v1")
app.include_router(push_router, prefix="/api/v1")
