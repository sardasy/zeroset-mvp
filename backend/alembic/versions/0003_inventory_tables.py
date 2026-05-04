"""Add inventory_audits and inventory_scans tables

Revision ID: 0003
Revises: 0002
Create Date: 2026-04-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Create enum type (idempotent)
    inventory_audit_status = postgresql.ENUM(
        "open", "closed", name="inventory_audit_status", create_type=True
    )
    inventory_audit_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "inventory_audits",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM("open", "closed", name="inventory_audit_status", create_type=False),
            nullable=False,
            server_default="open",
        ),
        sa.Column(
            "started_by_id",
            sa.BigInteger(),
            sa.ForeignKey("employees.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "ended_by_id",
            sa.BigInteger(),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "inventory_scans",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "audit_id",
            sa.BigInteger(),
            sa.ForeignKey("inventory_audits.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "asset_id",
            sa.BigInteger(),
            sa.ForeignKey("assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "scanned_by_id",
            sa.BigInteger(),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "scanned_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("audit_id", "asset_id", name="uq_inventory_scan"),
    )

    op.create_index("idx_inventory_scans_audit_id", "inventory_scans", ["audit_id"])


def downgrade() -> None:
    op.drop_index("idx_inventory_scans_audit_id", table_name="inventory_scans")
    op.drop_table("inventory_scans")
    op.drop_table("inventory_audits")
    postgresql.ENUM(name="inventory_audit_status").drop(op.get_bind(), checkfirst=True)
