"""ZeroSet backend application entry point."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1 import (
    assets,
    assignments,
    audit_logs,
    auth,
    bot_callback,
    employees,
    inventory,
    stats,
)
from app.config import settings
from app.core import scheduler
from app.core.metrics import metrics_response, prometheus_middleware
from app.core.ratelimit import limiter
from app.database import close_db, get_db, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown hooks."""
    await init_db()
    scheduler.start()
    yield
    await scheduler.stop()
    await close_db()


app = FastAPI(
    title="ZeroSet API",
    description="IT 자산 관리 시스템 — QR + 네이버웍스",
    version="0.1.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.middleware("http")(prometheus_middleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.admin_base_url, settings.pwa_base_url],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count", "X-Page", "X-Per-Page", "X-Total-Pages"],
)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(assets.router, prefix="/api/v1/assets", tags=["assets"])
app.include_router(assignments.router, prefix="/api/v1/assignments", tags=["assignments"])
app.include_router(employees.router, prefix="/api/v1/employees", tags=["employees"])
app.include_router(stats.router, prefix="/api/v1/stats", tags=["stats"])
app.include_router(inventory.router, prefix="/api/v1/inventory", tags=["inventory"])
app.include_router(audit_logs.router, prefix="/api/v1/audit-logs", tags=["audit-logs"])
app.include_router(bot_callback.router, prefix="/api/v1/bot", tags=["bot"])


@app.get("/metrics", include_in_schema=False)
async def metrics(_request: Request):
    return metrics_response()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/deep")
async def health_deep(db: AsyncSession = Depends(get_db)) -> dict:
    checks: dict[str, str] = {}
    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc!r}"
    ok = all(v == "ok" for v in checks.values())
    return {"status": "ok" if ok else "degraded", "checks": checks}
