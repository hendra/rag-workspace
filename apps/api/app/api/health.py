import logging

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import engine
from app.core.redis import get_redis

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/healthz")
async def healthz() -> dict:
    return {"status": "ok", "service": "rag-workspace-api"}


@router.get("/readyz")
async def readyz() -> Response:
    checks: dict[str, str] = {}
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["postgres"] = "ok"
    except Exception:
        checks["postgres"] = "error"
    try:
        redis = get_redis()
        try:
            pong = await redis.ping()
            checks["redis"] = "ok" if pong else "error"
        finally:
            await redis.close()
    except Exception:
        checks["redis"] = "error"

    payload = {
        "status": "ready" if all(v == "ok" for v in checks.values()) else "not_ready",
        "checks": checks,
    }
    status = 200 if payload["status"] == "ready" else 503
    return Response(
        content=__import__("json").dumps(payload), media_type="application/json", status_code=status
    )


@router.get("/metrics")
async def metrics() -> Response:
    settings = get_settings()
    if not settings.prometheus_enabled:
        return Response(status_code=404, content="metrics disabled")
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
