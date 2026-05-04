"""Assignment model — append-only history of asset events.

To find current holder of an asset:
    latest_assignment = (
        SELECT * FROM assignments
        WHERE asset_id = :id
        ORDER BY occurred_at DESC LIMIT 1
    )
    if latest.action == 'returned': asset is unassigned
    else: latest.employee_id is current holder
"""

import enum
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AssignmentAction(str, enum.Enum):
    ASSIGNED = "assigned"
    RETURNED = "returned"
    MOVED = "moved"


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(primary_key=True)

    asset_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("assets.id", ondelete="CASCADE"), nullable=False
    )
    employee_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("employees.id", ondelete="SET NULL")
    )
    actor_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("employees.id", ondelete="RESTRICT"), nullable=False
    )

    action: Mapped[AssignmentAction] = mapped_column(
        Enum(
            AssignmentAction,
            name="assignment_action",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
    )
    location: Mapped[str | None] = mapped_column(String(200))
    note: Mapped[str | None] = mapped_column(Text)

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("idx_assignments_asset_time", "asset_id", "occurred_at"),
        Index("idx_assignments_employee_time", "employee_id", "occurred_at"),
    )
