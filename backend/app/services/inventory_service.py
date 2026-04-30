"""Inventory audit service — physical stock counts."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Asset, Employee
from app.models.inventory import InventoryAudit, InventoryAuditStatus, InventoryScan


class InventoryService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def start_audit(self, *, actor: Employee, name: str) -> InventoryAudit:
        """Start a new inventory audit. Raises ValueError if one is already open."""
        existing = await self.get_active_audit()
        if existing is not None:
            raise ValueError("another audit is already open")

        audit = InventoryAudit(
            name=name,
            status=InventoryAuditStatus.OPEN,
            started_by_id=actor.id,
        )
        self.db.add(audit)
        await self.db.flush()
        return audit

    async def close_audit(self, *, actor: Employee, audit_id: int) -> InventoryAudit:
        """Close an open inventory audit."""
        result = await self.db.execute(
            select(InventoryAudit).where(InventoryAudit.id == audit_id)
        )
        audit = result.scalar_one_or_none()
        if audit is None:
            raise ValueError(f"audit #{audit_id} not found")
        if audit.status != InventoryAuditStatus.OPEN:
            raise ValueError("audit is not open")

        audit.status = InventoryAuditStatus.CLOSED
        audit.ended_by_id = actor.id
        audit.ended_at = datetime.now(tz=timezone.utc)
        await self.db.flush()
        return audit

    async def get_active_audit(self) -> InventoryAudit | None:
        """Return the currently open audit, or None."""
        result = await self.db.execute(
            select(InventoryAudit)
            .where(InventoryAudit.status == InventoryAuditStatus.OPEN)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_audits(self) -> list[InventoryAudit]:
        """Return all audits, newest first."""
        result = await self.db.execute(
            select(InventoryAudit).order_by(InventoryAudit.id.desc())
        )
        return list(result.scalars().all())

    async def get_audit(self, audit_id: int) -> InventoryAudit | None:
        """Fetch a single audit by ID."""
        result = await self.db.execute(
            select(InventoryAudit).where(InventoryAudit.id == audit_id)
        )
        return result.scalar_one_or_none()

    async def maybe_record_scan(self, *, asset_id: int, scanned_by: Employee) -> bool:
        """Record that an asset was scanned during the active audit.

        Uses INSERT ON CONFLICT DO NOTHING so duplicate scans are silently ignored.
        Returns True if a new scan row was inserted, False if no active audit or duplicate.
        """
        audit = await self.get_active_audit()
        if audit is None:
            return False

        stmt = (
            pg_insert(InventoryScan)
            .values(
                audit_id=audit.id,
                asset_id=asset_id,
                scanned_by_id=scanned_by.id,
            )
            .on_conflict_do_nothing(constraint="uq_inventory_scan")
        )
        result = await self.db.execute(stmt)
        await self.db.flush()
        return result.rowcount > 0

    async def get_report(self, audit_id: int) -> dict:
        """Return audit summary: scanned count and list of unscanned assets."""
        audit = await self.get_audit(audit_id)
        if audit is None:
            raise ValueError(f"audit #{audit_id} not found")

        # Get scanned asset IDs for this audit
        scan_result = await self.db.execute(
            select(InventoryScan.asset_id).where(InventoryScan.audit_id == audit_id)
        )
        scanned_ids = {row[0] for row in scan_result.all()}

        # Get all assets not in scanned set
        all_assets_result = await self.db.execute(select(Asset))
        all_assets = list(all_assets_result.scalars().all())

        unscanned = [a for a in all_assets if a.id not in scanned_ids]

        return {
            "audit": audit,
            "scanned_count": len(scanned_ids),
            "unscanned": unscanned,
        }
