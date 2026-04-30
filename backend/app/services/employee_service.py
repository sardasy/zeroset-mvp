"""Employee business logic: NW Directory sync + asset queries."""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.naver_works import NaverWorksClient
from app.models import Asset, Assignment, AssignmentAction, AuditLog, Employee

logger = logging.getLogger(__name__)


class EmployeeService:
    def __init__(self, db: AsyncSession, nw: NaverWorksClient | None = None) -> None:
        self.db = db
        self.nw = nw

    async def sync_from_naver_works(
        self,
        *,
        actor_id: int | None = None,
        actor_email: str = "system",
    ) -> dict[str, int]:
        """Batch-upsert employees from NW Directory and deactivate absent users.

        Passes actor_id=None / actor_email="system" when called from the scheduler.
        """
        if self.nw is None:
            raise RuntimeError("NaverWorksClient is required for sync")

        nw_users = await self.nw.list_users()
        now = datetime.now(UTC)
        seen_ids: set[str] = {u.user_id for u in nw_users}

        result = await self.db.execute(select(Employee))
        by_nw_id: dict[str, Employee] = {
            e.nw_user_id: e for e in result.scalars().all()
        }

        created = updated = deactivated = 0

        for nu in nw_users:
            emp = by_nw_id.get(nu.user_id)
            if emp is None:
                self.db.add(
                    Employee(
                        nw_user_id=nu.user_id,
                        email=nu.email,
                        name=nu.name,
                        department=nu.department,
                        role="user",
                        is_active=True,
                        last_synced_at=now,
                    )
                )
                created += 1
            else:
                emp.email = nu.email
                emp.name = nu.name
                emp.department = nu.department
                emp.is_active = True
                emp.last_synced_at = now
                updated += 1

        for nw_id, emp in by_nw_id.items():
            if nw_id not in seen_ids and emp.is_active:
                emp.is_active = False
                deactivated += 1

        await self.db.flush()
        self.db.add(
            AuditLog(
                actor_id=actor_id,
                actor_email=actor_email,
                event_type="employee.sync",
                target_type="employee",
                payload={"created": created, "updated": updated, "deactivated": deactivated},
            )
        )
        return {"created": created, "updated": updated, "deactivated": deactivated}

    async def get_current_assets(self, employee_id: int) -> list[Asset]:
        """Return all assets currently held by this employee."""
        latest_id_subq = (
            select(func.max(Assignment.id).label("max_id"))
            .group_by(Assignment.asset_id)
            .subquery()
        )
        stmt = (
            select(Asset)
            .join(Assignment, Assignment.asset_id == Asset.id)
            .join(latest_id_subq, Assignment.id == latest_id_subq.c.max_id)
            .where(
                Assignment.action != AssignmentAction.RETURNED,
                Assignment.employee_id == employee_id,
            )
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())
