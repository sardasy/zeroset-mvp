"""Audit log API — read-only access for compliance review."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any

from app.core.deps import require_admin
from app.database import get_db
from app.models import AuditLog, Employee

router = APIRouter()


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None
    actor_email: str | None
    event_type: str
    target_type: str | None
    target_id: int | None
    payload: dict[str, Any] | None
    ip: str | None
    occurred_at: datetime


@router.get("", response_model=list[AuditLogResponse])
async def list_audit_logs(
    actor_id: int | None = Query(default=None, description="filter by actor employee ID"),
    event_type: str | None = Query(default=None, description="filter by event type prefix, e.g. 'assignment'"),
    since: datetime | None = Query(default=None, description="ISO 8601 lower bound for occurred_at"),
    until: datetime | None = Query(default=None, description="ISO 8601 upper bound for occurred_at"),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=500),
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    response: Response = None,
) -> list[AuditLog]:
    stmt = select(AuditLog).order_by(AuditLog.occurred_at.desc())

    if actor_id is not None:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if event_type is not None:
        stmt = stmt.where(AuditLog.event_type.startswith(event_type))
    if since is not None:
        stmt = stmt.where(AuditLog.occurred_at >= since)
    if until is not None:
        stmt = stmt.where(AuditLog.occurred_at <= until)

    from sqlalchemy import func as sqlfunc, select as sselect
    count_stmt = sselect(sqlfunc.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar_one()

    result = await db.execute(stmt.limit(per_page).offset((page - 1) * per_page))
    logs = list(result.scalars().all())

    if response is not None:
        import math
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Total-Pages"] = str(max(1, math.ceil(total / per_page)))

    return logs
