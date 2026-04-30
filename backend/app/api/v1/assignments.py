"""Assignment API: assign / return / move / undo / void."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_naver_works, require_admin
from app.database import get_db
from app.integrations.naver_works import NaverWorksClient
from app.models import Employee
from app.schemas import AssignmentMoveRequest, AssignmentRequest, ReturnRequest
from app.services.asset_service import AssetNotFoundError, AssetService
from app.services.assignment_service import AssignmentRuleError, AssignmentService

router = APIRouter()


@router.post("/assign", status_code=status.HTTP_201_CREATED)
async def assign(
    payload: AssignmentRequest,
    actor: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    nw: NaverWorksClient = Depends(get_naver_works),
) -> dict[str, str]:
    asset_svc = AssetService(db)
    try:
        asset = await asset_svc.get_by_token(payload.qr_token)
    except AssetNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found") from exc

    service = AssignmentService(db, nw)
    try:
        await service.assign(asset=asset, actor=actor, location=payload.location, note=payload.note)
    except AssignmentRuleError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "ok"}


@router.post("/return", status_code=status.HTTP_201_CREATED)
async def return_asset(
    payload: ReturnRequest,  # no location field — silently dropping it caused confusion
    actor: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    nw: NaverWorksClient = Depends(get_naver_works),
) -> dict[str, str]:
    asset_svc = AssetService(db)
    try:
        asset = await asset_svc.get_by_token(payload.qr_token)
    except AssetNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found") from exc

    service = AssignmentService(db, nw)
    try:
        await service.return_(asset=asset, actor=actor, note=payload.note)
    except AssignmentRuleError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "ok"}


@router.post("/move", status_code=status.HTTP_201_CREATED)
async def move(
    payload: AssignmentMoveRequest,
    actor: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    nw: NaverWorksClient = Depends(get_naver_works),
) -> dict[str, str]:
    asset_svc = AssetService(db)
    try:
        asset = await asset_svc.get_by_token(payload.qr_token)
    except AssetNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "asset not found") from exc

    service = AssignmentService(db, nw)
    try:
        await service.move(asset=asset, actor=actor, location=payload.location, note=payload.note)
    except AssignmentRuleError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "ok"}


@router.post("/undo-last", status_code=status.HTTP_200_OK)
async def undo_last(
    actor: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    nw: NaverWorksClient = Depends(get_naver_works),
) -> dict[str, str]:
    service = AssignmentService(db, nw)
    try:
        await service.undo_last(actor=actor)
    except AssignmentRuleError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "ok"}


@router.post("/{assignment_id}/void", status_code=status.HTTP_200_OK)
async def void_assignment(
    assignment_id: int,
    actor: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    nw: NaverWorksClient = Depends(get_naver_works),
) -> dict[str, str]:
    service = AssignmentService(db, nw)
    try:
        await service.void_assignment(actor=actor, assignment_id=assignment_id)
    except AssignmentRuleError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    return {"status": "ok"}
