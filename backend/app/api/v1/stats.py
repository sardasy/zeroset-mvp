"""Dashboard statistics."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import require_admin
from app.database import get_db
from app.models import Asset, AssetCategory, AssetStatus, Employee

router = APIRouter()


@router.get("/dashboard")
async def dashboard(
    _: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, int | dict[str, int]]:
    total_q = select(func.count()).select_from(Asset)
    by_status_q = select(Asset.status, func.count()).group_by(Asset.status)
    by_category_q = select(Asset.category, func.count()).group_by(Asset.category)

    total = (await db.execute(total_q)).scalar_one()
    status_rows = (await db.execute(by_status_q)).all()
    category_rows = (await db.execute(by_category_q)).all()

    return {
        "total": total,
        "by_status": {AssetStatus(s).value: c for s, c in status_rows},
        "by_category": {AssetCategory(c).value: n for c, n in category_rows},
    }
