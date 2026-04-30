"""Inventory audit API.

POST   /api/v1/inventory/audits                  start (admin)
GET    /api/v1/inventory/audits                  list (admin)
GET    /api/v1/inventory/audits/active           get active (admin)
GET    /api/v1/inventory/audits/{id}             get by id (admin)
POST   /api/v1/inventory/audits/{id}/close       close (admin)
GET    /api/v1/inventory/audits/{id}/report      unscanned assets (admin)
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_admin
from app.database import get_db
from app.models import Employee
from app.schemas import (
    AssetResponse,
    InventoryAuditResponse,
    InventoryReportResponse,
    InventoryStartRequest,
)
from app.services.inventory_service import InventoryService

router = APIRouter()


@router.post("/audits", response_model=InventoryAuditResponse, status_code=status.HTTP_201_CREATED)
async def start_audit(
    payload: InventoryStartRequest,
    actor: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> InventoryAuditResponse:
    service = InventoryService(db)
    try:
        audit = await service.start_audit(actor=actor, name=payload.name)
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return InventoryAuditResponse.model_validate(audit)


@router.get("/audits", response_model=list[InventoryAuditResponse])
async def list_audits(
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[InventoryAuditResponse]:
    service = InventoryService(db)
    audits = await service.list_audits()
    return [InventoryAuditResponse.model_validate(a) for a in audits]


@router.get("/audits/active", response_model=InventoryAuditResponse | None)
async def get_active_audit(
    _: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InventoryAuditResponse | None:
    service = InventoryService(db)
    audit = await service.get_active_audit()
    if audit is None:
        return None
    return InventoryAuditResponse.model_validate(audit)


@router.get("/audits/{audit_id}", response_model=InventoryAuditResponse)
async def get_audit(
    audit_id: int,
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> InventoryAuditResponse:
    service = InventoryService(db)
    audit = await service.get_audit(audit_id)
    if audit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "audit not found")
    return InventoryAuditResponse.model_validate(audit)


@router.post("/audits/{audit_id}/close", response_model=InventoryAuditResponse)
async def close_audit(
    audit_id: int,
    actor: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> InventoryAuditResponse:
    service = InventoryService(db)
    try:
        audit = await service.close_audit(actor=actor, audit_id=audit_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return InventoryAuditResponse.model_validate(audit)


@router.get("/audits/{audit_id}/report", response_model=InventoryReportResponse)
async def get_audit_report(
    audit_id: int,
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> InventoryReportResponse:
    service = InventoryService(db)
    try:
        report = await service.get_report(audit_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return InventoryReportResponse(
        audit=InventoryAuditResponse.model_validate(report["audit"]),
        scanned_count=report["scanned_count"],
        unscanned=[AssetResponse.model_validate(a) for a in report["unscanned"]],
    )
