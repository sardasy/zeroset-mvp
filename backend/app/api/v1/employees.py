"""Employees API."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_naver_works, require_admin
from app.database import get_db
from app.integrations.naver_works import NaverWorksClient
from app.models import AuditLog, Employee
from app.schemas import AssetResponse, EmployeeResponse
from app.services.employee_service import EmployeeService

router = APIRouter()


@router.get("", response_model=list[EmployeeResponse])
async def list_employees(
    q: str | None = None,
    department: str | None = None,
    is_active: bool | None = None,
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list[Employee]:
    stmt = select(Employee).order_by(Employee.name)
    if q:
        stmt = stmt.where(Employee.name.ilike(f"%{q}%") | Employee.email.ilike(f"%{q}%"))
    if department is not None:
        stmt = stmt.where(Employee.department == department)
    if is_active is not None:
        stmt = stmt.where(Employee.is_active == is_active)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/sync/status")
async def sync_status(
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Return the timestamp and result counts of the most recent NW Directory sync."""
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.event_type == "employee.sync")
        .order_by(AuditLog.occurred_at.desc())
        .limit(1)
    )
    log = result.scalar_one_or_none()
    if log is None:
        return {"last_synced_at": None, "last_result": None}
    return {
        "last_synced_at": log.occurred_at.isoformat(),
        "last_result": log.payload,
    }


@router.post("/sync", status_code=status.HTTP_202_ACCEPTED)
async def sync_employees(
    actor: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
    nw: NaverWorksClient = Depends(get_naver_works),
) -> dict[str, int]:
    svc = EmployeeService(db, nw)
    return await svc.sync_from_naver_works(actor_id=actor.id, actor_email=actor.email)


@router.get("/me/assets", response_model=list[AssetResponse])
async def get_my_assets(
    actor: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list:
    svc = EmployeeService(db)
    return await svc.get_current_assets(actor.id)


@router.get("/{employee_id}/assets", response_model=list[AssetResponse])
async def get_employee_assets(
    employee_id: int,
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> list:
    svc = EmployeeService(db)
    return await svc.get_current_assets(employee_id)


@router.get("/{employee_id}", response_model=EmployeeResponse)
async def get_employee(
    employee_id: int,
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Employee:
    result = await db.execute(select(Employee).where(Employee.id == employee_id))
    emp = result.scalar_one_or_none()
    if emp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "employee not found")
    return emp
