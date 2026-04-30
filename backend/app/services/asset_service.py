"""Asset business logic.

Routers must call services (not ORM directly).
Services own:
  - QR token generation
  - audit log creation
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import desc, select
from sqlalchemy.orm import aliased
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Asset,
    AssetCategory,
    AssetStatus,
    Assignment,
    AssignmentAction,
    AuditLog,
    Employee,
)
from app.services.qr_service import generate_qr_token


class AssetNotFoundError(Exception):
    pass


class AssetImportError(Exception):
    pass


class AssetService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_asset(
        self,
        *,
        actor: Employee,
        asset_no: str,
        category: AssetCategory,
        model: str,
        serial: str | None = None,
        purchased_at: date | None = None,
        notes: str | None = None,
        photo_url: str | None = None,
    ) -> Asset:
        asset = Asset(
            asset_no=asset_no,
            qr_token=generate_qr_token(),
            category=category,
            model=model,
            serial=serial,
            purchased_at=purchased_at,
            status=AssetStatus.AVAILABLE,
            notes=notes,
            photo_url=photo_url,
        )
        self.db.add(asset)
        await self.db.flush()

        self.db.add(
            AuditLog(
                actor_id=actor.id,
                actor_email=actor.email,
                event_type="asset.created",
                target_type="asset",
                target_id=asset.id,
                payload={"asset_no": asset_no, "model": model, "category": category.value},
            )
        )

        return asset

    async def update_asset(
        self,
        *,
        actor: Employee,
        asset: Asset,
        category: AssetCategory | None = None,
        model: str | None = None,
        serial: str | None = None,
        status: AssetStatus | None = None,
        location: str | None = None,
        purchased_at: date | None = None,
        notes: str | None = None,
        photo_url: str | None = None,
    ) -> Asset:
        changes: dict = {}
        for field, value in {
            "category": category,
            "model": model,
            "serial": serial,
            "status": status,
            "location": location,
            "purchased_at": purchased_at,
            "notes": notes,
            "photo_url": photo_url,
        }.items():
            if value is not None:
                setattr(asset, field, value)
                changes[field] = value.value if hasattr(value, "value") else value

        self.db.add(
            AuditLog(
                actor_id=actor.id,
                actor_email=actor.email,
                event_type="asset.updated",
                target_type="asset",
                target_id=asset.id,
                payload={"asset_no": asset.asset_no, "changes": changes},
            )
        )
        await self.db.flush()
        return asset

    async def rotate_qr_token(self, *, actor: Employee, asset: Asset) -> Asset:
        old_token = asset.qr_token
        asset.qr_token = generate_qr_token()

        self.db.add(
            AuditLog(
                actor_id=actor.id,
                actor_email=actor.email,
                event_type="asset.qr_rotated",
                target_type="asset",
                target_id=asset.id,
                payload={"asset_no": asset.asset_no, "old_token_prefix": old_token[:6]},
            )
        )
        await self.db.flush()
        return asset

    async def bulk_import(
        self,
        *,
        actor: Employee,
        rows: list[dict],
    ) -> tuple[list[Asset], list[dict]]:
        """Attempt to create multiple assets using per-row savepoints.

        Returns (created, failed). Each failed row rolls back only its savepoint
        so previously succeeded rows are preserved.
        """
        created: list[Asset] = []
        failed: list[dict] = []

        for idx, row in enumerate(rows, start=2):
            try:
                async with self.db.begin_nested():
                    asset = Asset(
                        asset_no=row["asset_no"],
                        qr_token=generate_qr_token(),
                        category=AssetCategory(row["category"]),
                        model=row["model"],
                        serial=row.get("serial") or None,
                        purchased_at=row.get("purchased_at") or None,
                        notes=row.get("notes") or None,
                        status=AssetStatus.AVAILABLE,
                    )
                    self.db.add(asset)
                    await self.db.flush()
                created.append(asset)
            except Exception as exc:
                failed.append({"row": idx, "asset_no": row.get("asset_no", ""), "error": str(exc)})

        if created:
            self.db.add(
                AuditLog(
                    actor_id=actor.id,
                    actor_email=actor.email,
                    event_type="asset.bulk_imported",
                    target_type="asset",
                    payload={"created": len(created), "failed": len(failed)},
                )
            )
            await self.db.flush()

        return created, failed

    async def get_by_token(self, qr_token: str) -> Asset:
        result = await self.db.execute(select(Asset).where(Asset.qr_token == qr_token))
        asset = result.scalar_one_or_none()
        if asset is None:
            raise AssetNotFoundError(qr_token)
        return asset

    async def current_holder(self, asset_id: int) -> Employee | None:
        """Return the employee currently holding the asset, or None if available."""
        stmt = (
            select(Assignment)
            .where(Assignment.asset_id == asset_id)
            .order_by(desc(Assignment.occurred_at), desc(Assignment.id))
            .limit(1)
        )
        result = await self.db.execute(stmt)
        latest = result.scalar_one_or_none()
        if latest is None or latest.action == AssignmentAction.RETURNED:
            return None
        if latest.employee_id is None:
            return None

        emp_result = await self.db.execute(
            select(Employee).where(Employee.id == latest.employee_id)
        )
        return emp_result.scalar_one_or_none()

    async def get_history(self, asset_id: int) -> list[dict]:
        """Return assignment history for an asset, newest first."""
        ActorEmp = aliased(Employee, name="actor_emp")
        HolderEmp = aliased(Employee, name="holder_emp")

        stmt = (
            select(Assignment, ActorEmp, HolderEmp)
            .outerjoin(ActorEmp, Assignment.actor_id == ActorEmp.id)
            .outerjoin(HolderEmp, Assignment.employee_id == HolderEmp.id)
            .where(Assignment.asset_id == asset_id)
            .order_by(desc(Assignment.occurred_at), desc(Assignment.id))
            .limit(200)
        )
        rows = (await self.db.execute(stmt)).all()

        def _emp_ref(e: Employee | None) -> dict | None:
            if e is None:
                return None
            return {"id": e.id, "name": e.name, "email": e.email, "department": e.department}

        return [
            {
                "id": a.id,
                "action": a.action.value,
                "location": a.location,
                "note": a.note,
                "occurred_at": a.occurred_at,
                "actor": _emp_ref(actor),
                "employee": _emp_ref(holder),
            }
            for a, actor, holder in rows
        ]
