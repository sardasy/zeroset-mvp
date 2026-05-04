"""Initial schema: employees, assets, assignments, audit_logs

Revision ID: 0001
Revises:
Create Date: 2026-04-30
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # --- Enum types ---
    asset_category = postgresql.ENUM(
        "pc", "notebook", "monitor", "printer",
        name="asset_category",
        create_type=True,
    )
    asset_status = postgresql.ENUM(
        "available", "assigned", "maintenance", "retired",
        name="asset_status",
        create_type=True,
    )
    assignment_action = postgresql.ENUM(
        "assigned", "returned", "moved",
        name="assignment_action",
        create_type=True,
    )
    asset_category.create(op.get_bind(), checkfirst=True)
    asset_status.create(op.get_bind(), checkfirst=True)
    assignment_action.create(op.get_bind(), checkfirst=True)

    # --- employees ---
    op.create_table(
        "employees",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nw_user_id", sa.String(64), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("department", sa.String(100), nullable=True),
        sa.Column("role", sa.String(20), nullable=False, server_default="user"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "last_synced_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_employees_nw_user_id", "employees", ["nw_user_id"], unique=True)
    op.create_index("ix_employees_email", "employees", ["email"])

    # --- assets ---
    op.create_table(
        "assets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("asset_no", sa.String(32), nullable=False),
        sa.Column("qr_token", sa.String(64), nullable=False),
        sa.Column("category", postgresql.ENUM("pc", "notebook", "monitor", "printer", name="asset_category", create_type=False), nullable=False),
        sa.Column("model", sa.String(200), nullable=False),
        sa.Column("serial", sa.String(100), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM("available", "assigned", "maintenance", "retired", name="asset_status", create_type=False),
            nullable=False,
            server_default="available",
        ),
        sa.Column("location", sa.String(200), nullable=True),
        sa.Column("purchased_at", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_assets_asset_no", "assets", ["asset_no"], unique=True)
    op.create_index("ix_assets_qr_token", "assets", ["qr_token"], unique=True)
    op.create_index("ix_assets_category", "assets", ["category"])
    op.create_index("ix_assets_status", "assets", ["status"])

    # --- assignments ---
    op.create_table(
        "assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "asset_id",
            sa.BigInteger(),
            sa.ForeignKey("assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "employee_id",
            sa.BigInteger(),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "actor_id",
            sa.BigInteger(),
            sa.ForeignKey("employees.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "action",
            postgresql.ENUM("assigned", "returned", "moved", name="assignment_action", create_type=False),
            nullable=False,
        ),
        sa.Column("location", sa.String(200), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index(
        "idx_assignments_asset_time", "assignments", ["asset_id", "occurred_at"]
    )
    op.create_index(
        "idx_assignments_employee_time", "assignments", ["employee_id", "occurred_at"]
    )

    # --- audit_logs ---
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "actor_id",
            sa.BigInteger(),
            sa.ForeignKey("employees.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_email", sa.String(255), nullable=True),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("target_type", sa.String(50), nullable=True),
        sa.Column("target_id", sa.BigInteger(), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=True),
        sa.Column("ip", postgresql.INET(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("idx_audit_actor_time", "audit_logs", ["actor_id", "occurred_at"])
    op.create_index("idx_audit_target", "audit_logs", ["target_type", "target_id"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("assignments")
    op.drop_table("assets")
    op.drop_table("employees")

    op.execute("DROP TYPE IF EXISTS assignment_action")
    op.execute("DROP TYPE IF EXISTS asset_status")
    op.execute("DROP TYPE IF EXISTS asset_category")
