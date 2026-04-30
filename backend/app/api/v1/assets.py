"""Assets API.

GET    /api/v1/assets                        list (admin, filterable, paginated)
POST   /api/v1/assets                        create (admin)
POST   /api/v1/assets/import                 CSV bulk import (admin)
GET    /api/v1/assets/by-token/{token}/public  public metadata (no auth)
GET    /api/v1/assets/by-token/{token}       QR scan (any authenticated)
POST   /api/v1/assets/qr-batch.pdf           multi-label PDF (admin)
GET    /api/v1/assets/{id}/history           assignment timeline (admin)
GET    /api/v1/assets/{id}/qr.pdf            single QR label PDF (admin)
GET    /api/v1/assets/{id}                   detail (admin)
PATCH  /api/v1/assets/{id}                   update metadata / status (admin)
POST   /api/v1/assets/{id}/qr-token/rotate   re-issue QR token (admin)
"""

from __future__ import annotations

import csv
import io
import math
from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, require_admin
from app.database import get_db
from app.models import Asset, AssetCategory, AssetStatus, Assignment, AssignmentAction, Employee
from app.schemas import (
    AssetCreateRequest,
    AssetImportResult,
    AssetUpdateRequest,
    AssignmentHistoryItem,
    AssetResponse,
    AssetWithHolderResponse,
    HolderInfo,
    QRBatchRequest,
)
from app.services.asset_service import AssetNotFoundError, AssetService
from app.services.inventory_service import InventoryService
from app.services.qr_service import QRLabel, render_label_pdf

router = APIRouter()


@router.post("", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
async def create_asset(
    payload: AssetCreateRequest,
    actor: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Asset:
    service = AssetService(db)
    try:
        return await service.create_asset(
            actor=actor,
            asset_no=payload.asset_no,
            category=payload.category,
            model=payload.model,
            serial=payload.serial,
            purchased_at=payload.purchased_at,
            notes=payload.notes,
            photo_url=payload.photo_url,
        )
    except IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "asset_no already exists")


@router.get("", response_model=list[AssetWithHolderResponse])
async def list_assets(
    q: str | None = Query(default=None, description="asset_no, model, or serial 검색"),
    category: AssetCategory | None = Query(default=None),
    asset_status: AssetStatus | None = Query(default=None, alias="status"),
    employee_id: int | None = Query(default=None, description="filter by current holder employee_id"),
    include_holder: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    response: Response = None,
) -> list[AssetWithHolderResponse]:
    # Build base filter
    filters = []
    if category is not None:
        filters.append(Asset.category == category)
    if asset_status is not None:
        filters.append(Asset.status == asset_status)
    if q:
        filters.append(
            or_(
                Asset.asset_no.ilike(f"%{q}%"),
                Asset.model.ilike(f"%{q}%"),
                Asset.serial.ilike(f"%{q}%"),
            )
        )

    # employee_id filter: assets whose latest non-returned assignment has employee_id
    if employee_id is not None:
        # Subquery: latest assignment id per asset
        latest_subq = (
            select(func.max(Assignment.id).label("max_id"))
            .group_by(Assignment.asset_id)
            .subquery()
        )
        # Get asset_ids held by this employee
        holder_subq = (
            select(Assignment.asset_id)
            .join(latest_subq, Assignment.id == latest_subq.c.max_id)
            .where(
                Assignment.employee_id == employee_id,
                Assignment.action != AssignmentAction.RETURNED,
            )
            .subquery()
        )
        filters.append(Asset.id.in_(select(holder_subq)))

    # Count total matching rows
    count_stmt = select(func.count()).select_from(Asset)
    for f in filters:
        count_stmt = count_stmt.where(f)
    total_count = (await db.execute(count_stmt)).scalar_one()

    # Paginated query
    stmt = select(Asset).order_by(Asset.created_at.desc())
    for f in filters:
        stmt = stmt.where(f)
    stmt = stmt.limit(per_page).offset((page - 1) * per_page)
    result = await db.execute(stmt)
    assets = list(result.scalars().all())

    # Set pagination headers
    total_pages = max(1, math.ceil(total_count / per_page))
    if response is not None:
        response.headers["X-Total-Count"] = str(total_count)
        response.headers["X-Page"] = str(page)
        response.headers["X-Per-Page"] = str(per_page)
        response.headers["X-Total-Pages"] = str(total_pages)

    # Batch-load holders if requested
    holder_map: dict[int, Employee] = {}
    if include_holder and assets:
        asset_ids = [a.id for a in assets]
        latest_subq2 = (
            select(func.max(Assignment.id).label("max_id"))
            .where(Assignment.asset_id.in_(asset_ids))
            .group_by(Assignment.asset_id)
            .subquery()
        )
        holder_rows = await db.execute(
            select(Assignment, Employee)
            .join(latest_subq2, Assignment.id == latest_subq2.c.max_id)
            .join(Employee, Employee.id == Assignment.employee_id)
            .where(Assignment.action != AssignmentAction.RETURNED)
        )
        holder_map = {a.asset_id: e for a, e in holder_rows.all()}

    return [
        AssetWithHolderResponse(
            **AssetResponse.model_validate(a).model_dump(),
            current_holder=HolderInfo.model_validate(holder_map[a.id]) if a.id in holder_map else None,
        )
        for a in assets
    ]


# NOTE: literal-path routes (/import, /by-token/*, /qr-batch.pdf) must be
# declared before /{asset_id} to prevent FastAPI from treating the literal
# segment as the int path parameter.

@router.post("/import", response_model=AssetImportResult, status_code=status.HTTP_200_OK)
async def import_assets_csv(
    file: UploadFile = File(..., description="CSV: asset_no,category,model,serial,purchased_at,notes"),
    actor: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> AssetImportResult:
    """Bulk-create assets from a CSV file.

    Required columns: asset_no, category, model
    Optional columns: serial, purchased_at (YYYY-MM-DD), notes
    """
    content = await file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "CSV must be UTF-8 encoded")

    reader = csv.DictReader(io.StringIO(text))
    required = {"asset_no", "category", "model"}
    if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"CSV must have columns: {', '.join(sorted(required))}",
        )

    rows: list[dict] = []
    for row in reader:
        raw_date = row.get("purchased_at", "").strip()
        parsed_date: date | None = None
        if raw_date:
            try:
                parsed_date = date.fromisoformat(raw_date)
            except ValueError:
                pass
        rows.append({
            "asset_no": row["asset_no"].strip(),
            "category": row["category"].strip().lower(),
            "model": row["model"].strip(),
            "serial": row.get("serial", "").strip() or None,
            "purchased_at": parsed_date,
            "notes": row.get("notes", "").strip() or None,
        })

    if not rows:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "CSV has no data rows")

    service = AssetService(db)
    created, failed = await service.bulk_import(actor=actor, rows=rows)
    return AssetImportResult(created=len(created), failed=failed)


@router.get("/by-token/{qr_token}/public")
async def get_asset_public(
    qr_token: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Public metadata endpoint — no authentication required."""
    result = await db.execute(select(Asset).where(Asset.qr_token == qr_token))
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found")
    return {
        "asset_no": asset.asset_no,
        "category": asset.category.value,
        "model": asset.model,
        "status": asset.status.value,
    }


@router.get("/by-token/{qr_token}", response_model=AssetWithHolderResponse)
async def get_asset_by_token(
    qr_token: str,
    actor: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AssetWithHolderResponse:
    service = AssetService(db)
    try:
        asset = await service.get_by_token(qr_token)
    except AssetNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found") from exc

    # Record scan in active inventory audit (best-effort)
    try:
        await InventoryService(db).maybe_record_scan(asset_id=asset.id, scanned_by=actor)
    except Exception:
        pass

    holder = await service.current_holder(asset.id)
    return AssetWithHolderResponse(
        **AssetResponse.model_validate(asset).model_dump(),
        current_holder=HolderInfo.model_validate(holder) if holder else None,
    )


@router.post("/qr-batch.pdf")
async def qr_batch_pdf(
    payload: QRBatchRequest,
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    result = await db.execute(select(Asset).where(Asset.id.in_(payload.asset_ids)))
    assets = result.scalars().all()
    if not assets:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no assets found")
    labels = [QRLabel(asset_no=a.asset_no, qr_token=a.qr_token) for a in assets]
    pdf_bytes = render_label_pdf(labels)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="qr-labels.pdf"'},
    )


@router.get("/{asset_id}/history", response_model=list[AssignmentHistoryItem])
async def get_asset_history(
    asset_id: int,
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    if result.scalar_one_or_none() is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found")
    return await AssetService(db).get_history(asset_id)


@router.get("/{asset_id}/qr.pdf")
async def get_asset_qr_pdf(
    asset_id: int,
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found")
    labels = [QRLabel(asset_no=asset.asset_no, qr_token=asset.qr_token)]
    pdf_bytes = render_label_pdf(labels)
    safe_no = asset.asset_no.replace("/", "-")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_no}.pdf"'},
    )


@router.get("/{asset_id}", response_model=AssetWithHolderResponse)
async def get_asset(
    asset_id: int,
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> AssetWithHolderResponse:
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found")

    service = AssetService(db)
    holder = await service.current_holder(asset.id)
    return AssetWithHolderResponse(
        **AssetResponse.model_validate(asset).model_dump(),
        current_holder=HolderInfo.model_validate(holder) if holder else None,
    )


@router.patch("/{asset_id}", response_model=AssetResponse)
async def update_asset(
    asset_id: int,
    payload: AssetUpdateRequest,
    actor: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Asset:
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found")
    return await AssetService(db).update_asset(
        actor=actor,
        asset=asset,
        category=payload.category,
        model=payload.model,
        serial=payload.serial,
        status=payload.status,
        location=payload.location,
        purchased_at=payload.purchased_at,
        notes=payload.notes,
        photo_url=payload.photo_url,
    )


@router.post("/{asset_id}/qr-token/rotate", response_model=AssetResponse)
async def rotate_qr_token(
    asset_id: int,
    actor: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Asset:
    result = await db.execute(select(Asset).where(Asset.id == asset_id))
    asset = result.scalar_one_or_none()
    if asset is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found")
    return await AssetService(db).rotate_qr_token(actor=actor, asset=asset)
