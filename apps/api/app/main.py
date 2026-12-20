import logging
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.rag import router as rag_router
from app.api.v1 import router as v1_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.otel import setup_otel

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger.info("application_startup", extra={"request_id": "-"})
    yield
    logger.info("application_shutdown", extra={"request_id": "-"})


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0-rc.1", lifespan=lifespan)
    setup_otel(app, settings)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    _rate: dict[str, deque[float]] = defaultdict(deque)

    @app.middleware("http")
    async def request_id_and_rate_limit(request: Request, call_next):
        request_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.request_id = request_id
        # basic body size guard (Content-Length) for non-health endpoints
        cl = request.headers.get("content-length")
        if cl and cl.isdigit():
            max_bytes = settings.max_request_body_mb * 1024 * 1024
            if int(cl) > max_bytes:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request body too large", "request_id": request_id},
                )
        # basic brute-force/rate limit for auth endpoints
        path = request.url.path
        if path.startswith("/api/v1/auth/login") or path.startswith("/api/v1/auth/setup"):
            ip = request.client.host if request.client else "unknown"
            key = f"{ip}:{path}"
            now = time.time()
            q = _rate[key]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= 20:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Rate limit exceeded", "request_id": request_id},
                )
            q.append(now)
        response = await call_next(request)
        response.headers["x-request-id"] = request_id
        return response

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(v1_router)
    app.include_router(auth_router)
    app.include_router(rag_router)
    app.include_router(admin_router)
    return app


app = create_app()
