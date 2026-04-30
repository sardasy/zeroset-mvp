"""Add updated_at auto-update triggers for employees and assets

Revision ID: 0002
Revises: 0001
Create Date: 2026-04-30
"""
from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CREATE_TRIGGER_FUNC = """
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
"""

_DROP_TRIGGER_FUNC = "DROP FUNCTION IF EXISTS set_updated_at()"


def _add_trigger(table: str) -> None:
    op.execute(f"""
        CREATE TRIGGER trg_{table}_updated_at
        BEFORE UPDATE ON {table}
        FOR EACH ROW EXECUTE FUNCTION set_updated_at()
    """)


def _drop_trigger(table: str) -> None:
    op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_updated_at ON {table}")


def upgrade() -> None:
    op.execute(_CREATE_TRIGGER_FUNC)
    for table in ("employees", "assets"):
        _add_trigger(table)


def downgrade() -> None:
    for table in ("employees", "assets"):
        _drop_trigger(table)
    op.execute(_DROP_TRIGGER_FUNC)
