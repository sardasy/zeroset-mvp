"""Asset model — IT assets (PC/notebook/monitor/printer).

ZeroSet system is the single Source of Truth for assets.
"""

import enum
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AssetCategory(str, enum.Enum):
    PC = "pc"
    NOTEBOOK = "notebook"
    MONITOR = "monitor"
    PRINTER = "printer"


class AssetStatus(str, enum.Enum):
    AVAILABLE = "available"
    ASSIGNED = "assigned"
    MAINTENANCE = "maintenance"
    RETIRED = "retired"


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(primary_key=True)

    asset_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    qr_token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)

    category: Mapped[AssetCategory] = mapped_column(
        Enum(
            AssetCategory,
            name="asset_category",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        index=True,
    )
    model: Mapped[str] = mapped_column(String(200), nullable=False)
    serial: Mapped[str | None] = mapped_column(String(100))

    status: Mapped[AssetStatus] = mapped_column(
        Enum(
            AssetStatus,
            name="asset_status",
            values_callable=lambda x: [e.value for e in x],
        ),
        default=AssetStatus.AVAILABLE,
        nullable=False,
        index=True,
    )
    location: Mapped[str | None] = mapped_column(String(200))
    purchased_at: Mapped[date | None] = mapped_column(Date)

    notes: Mapped[str | None] = mapped_column(Text)
    photo_url: Mapped[str | None] = mapped_column(String(500))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
