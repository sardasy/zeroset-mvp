"""Inventory audit models — periodic physical inventory counts."""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class InventoryAuditStatus(str, enum.Enum):
    OPEN = "open"
    CLOSED = "closed"


class InventoryAudit(Base):
    __tablename__ = "inventory_audits"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[InventoryAuditStatus] = mapped_column(
        Enum(
            InventoryAuditStatus,
            name="inventory_audit_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=InventoryAuditStatus.OPEN,
        nullable=False,
    )
    started_by_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    ended_by_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class InventoryScan(Base):
    __tablename__ = "inventory_scans"

    id: Mapped[int] = mapped_column(primary_key=True)
    audit_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("inventory_audits.id", ondelete="CASCADE"), nullable=False
    )
    asset_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False
    )
    scanned_by_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True
    )
    scanned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("audit_id", "asset_id", name="uq_inventory_scan"),
        Index("idx_inventory_scans_audit_id", "audit_id"),
    )
