from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import engine

router = APIRouter()


@router.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok", "service": "rag-workspace-api"}


@router.get("/readyz")
async def readyz() -> dict:
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ready"}


@router.get("/metrics")
async def metrics() -> Response:
    settings = get_settings()
    if not settings.prometheus_enabled:
        return Response(status_code=404, content="metrics disabled")
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
