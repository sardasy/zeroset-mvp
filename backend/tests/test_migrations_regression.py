"""Regression tests for PR #1 (enum mapping + alembic migration bugs).

Why these tests live in their own module instead of using ``conftest.db_session``:

The shared ``db_session`` fixture builds the schema with
``Base.metadata.create_all``, which derives PostgreSQL ``ENUM`` types from the
SQLAlchemy model definitions. Without ``values_callable=...`` on the column,
``create_all`` writes the **Python enum NAMES** (uppercase: ``'NOTEBOOK'``) into
the ENUM. Production, however, uses ``alembic upgrade head`` which writes the
**Python enum VALUES** (lowercase: ``'notebook'``).

That mismatch hid five separate bugs (PR #1) — every existing test passed
because models and DB both used uppercase under ``create_all``, but the
production migration produced lowercase ENUMs and the models without
``values_callable`` sent uppercase, so:

- ``INSERT INTO assets (..., category) VALUES (..., 'NOTEBOOK')`` → 500
- ``SELECT ... WHERE inventory_audits.status = 'OPEN'`` → trans abort cascade
- ``alembic upgrade head`` itself failed on a fresh DB (CREATE TYPE conflicts).

These tests build the schema **via alembic** the way production does, so the
five bug classes are caught here even if the same regression slips back into
the model layer.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from testcontainers.postgres import PostgresContainer

from app.models import (
    Asset,
    AssetCategory,
    AssetStatus,
    Assignment,
    AssignmentAction,
    Employee,
)
from app.models.inventory import InventoryAudit, InventoryAuditStatus
from app.services.inventory_service import InventoryService

pytestmark = pytest.mark.asyncio

REPO_ROOT = Path(__file__).resolve().parent.parent  # = backend/


# ─── module-scoped postgres + alembic upgrade ────────────────────────────────


@pytest.fixture(scope="module")
def alembic_postgres_url() -> str:
    """Spin up a Postgres container, run ``alembic upgrade head`` against it.

    Module-scoped so the (~5s) alembic upgrade runs once per test file.
    Each test then truncates user tables to start fresh.
    """
    with PostgresContainer("postgres:16-alpine") as pg:
        sync_url = pg.get_connection_url()  # postgresql+psycopg2://...
        async_url = sync_url.replace("psycopg2", "asyncpg")

        env = os.environ.copy()
        env["DATABASE_URL"] = async_url

        # Use ``python -m alembic`` instead of relying on ``alembic`` in PATH.
        # env.py uses asyncio.run(), so we cannot call command.upgrade() inline
        # from inside an event loop — subprocess is the cleanest workaround.
        proc = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if proc.returncode != 0:
            pytest.fail(
                f"alembic upgrade head failed (exit {proc.returncode}).\n"
                f"--- stdout ---\n{proc.stdout}\n"
                f"--- stderr ---\n{proc.stderr}"
            )

        yield async_url


@pytest_asyncio.fixture
async def alembic_session(alembic_postgres_url):
    """Per-test async session against the alembic-migrated schema."""
    engine = create_async_engine(alembic_postgres_url, echo=False)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async with Session() as session:
        yield session

    # Truncate user data so the next test starts clean. Order doesn't matter
    # with CASCADE; RESTART IDENTITY resets sequences for predictable IDs.
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE assignments, inventory_scans, inventory_audits, "
                "audit_logs, refresh_tokens, notifications_outbox, "
                "assets, employees RESTART IDENTITY CASCADE"
            )
        )
    await engine.dispose()


# ─── Migration sanity ────────────────────────────────────────────────────────


async def test_alembic_upgrade_completes_to_a_head_revision(alembic_postgres_url):
    """alembic_version row exists and is non-empty after upgrade head."""
    engine = create_async_engine(alembic_postgres_url, echo=False)
    async with engine.connect() as conn:
        result = await conn.execute(text("SELECT version_num FROM alembic_version"))
        version = result.scalar()
    await engine.dispose()
    assert version is not None
    assert version >= "0001"


@pytest.mark.parametrize(
    ("enum_name", "expected_values"),
    [
        ("asset_category", {"pc", "notebook", "monitor", "printer"}),
        ("asset_status", {"available", "assigned", "maintenance", "retired"}),
        ("assignment_action", {"assigned", "returned", "moved"}),
        ("inventory_audit_status", {"open", "closed"}),
    ],
)
async def test_pg_enum_values_match_python_lowercase(
    alembic_postgres_url, enum_name, expected_values
):
    """The Postgres ENUM values built by alembic must equal the Python enum VALUES.

    A regression here means either:
      a) a migration uses uppercase / wrong literals, or
      b) a Python enum's ``.value``s diverged from the migration without an
         accompanying ALTER TYPE.

    Production code binds ``Enum.value`` thanks to ``values_callable``; if that
    set diverges from the DB enum, every INSERT / WHERE on that column 500s.
    """
    engine = create_async_engine(alembic_postgres_url, echo=False)
    async with engine.connect() as conn:
        result = await conn.execute(
            text(
                "SELECT enumlabel "
                "FROM pg_enum e "
                "JOIN pg_type t ON e.enumtypid = t.oid "
                "WHERE t.typname = :name"
            ),
            {"name": enum_name},
        )
        actual = {row[0] for row in result.all()}
    await engine.dispose()

    assert actual == expected_values, (
        f"ENUM {enum_name!r} in DB has labels {actual}, expected {expected_values}. "
        "Either a migration uses wrong literals or the Python enum drifted."
    )


# ─── Model ↔ DB enum binding ─────────────────────────────────────────────────


async def test_asset_insert_writes_lowercase_category(alembic_session):
    """ORM INSERT with ``AssetCategory.NOTEBOOK`` must store ``'notebook'``.

    Original failure: missing ``values_callable`` made SQLAlchemy bind
    ``'NOTEBOOK'`` (the Python NAME). Caught here by reading the raw text
    representation, which bypasses the ORM round-trip and exposes the wire value.
    """
    alembic_session.add(
        Asset(
            asset_no="REG-CAT-001",
            qr_token="reg-cat-001",
            category=AssetCategory.NOTEBOOK,
            model="Regression Notebook",
        )
    )
    await alembic_session.flush()

    raw = (
        await alembic_session.execute(
            text("SELECT category::text FROM assets WHERE asset_no = 'REG-CAT-001'")
        )
    ).scalar_one()
    assert raw == "notebook"


async def test_asset_status_default_writes_lowercase_available(alembic_session):
    """Asset created without explicit status defaults to AVAILABLE → ``'available'``."""
    alembic_session.add(
        Asset(
            asset_no="REG-STA-001",
            qr_token="reg-sta-001",
            category=AssetCategory.PC,
            model="Regression PC",
        )
    )
    await alembic_session.flush()

    raw = (
        await alembic_session.execute(
            text("SELECT status::text FROM assets WHERE asset_no = 'REG-STA-001'")
        )
    ).scalar_one()
    assert raw == "available"


async def test_asset_status_update_to_assigned_writes_lowercase(alembic_session):
    asset = Asset(
        asset_no="REG-STA-002",
        qr_token="reg-sta-002",
        category=AssetCategory.MONITOR,
        model="Regression Monitor",
    )
    alembic_session.add(asset)
    await alembic_session.flush()

    asset.status = AssetStatus.ASSIGNED
    await alembic_session.flush()

    raw = (
        await alembic_session.execute(
            text("SELECT status::text FROM assets WHERE asset_no = 'REG-STA-002'")
        )
    ).scalar_one()
    assert raw == "assigned"


async def test_assignment_action_writes_lowercase(alembic_session):
    """assignments.action must be persisted as lowercase ``'assigned'`` etc."""
    actor = Employee(
        nw_user_id="reg_actor",
        email="actor@reg.local",
        name="Reg Actor",
        role="admin",
    )
    alembic_session.add(actor)
    await alembic_session.flush()

    asset = Asset(
        asset_no="REG-ACT-001",
        qr_token="reg-act-001",
        category=AssetCategory.PRINTER,
        model="Regression Printer",
    )
    alembic_session.add(asset)
    await alembic_session.flush()

    assignment = Assignment(
        asset_id=asset.id,
        employee_id=actor.id,
        actor_id=actor.id,
        action=AssignmentAction.ASSIGNED,
    )
    alembic_session.add(assignment)
    await alembic_session.flush()

    raw = (
        await alembic_session.execute(
            text("SELECT action::text FROM assignments WHERE id = :id"),
            {"id": assignment.id},
        )
    ).scalar_one()
    assert raw == "assigned"


# ─── The bug that cascaded into every read endpoint ──────────────────────────


async def test_inventory_get_active_audit_filters_with_lowercase_open(alembic_session):
    """SELECT WHERE inventory_audits.status = OPEN must bind ``'open'``.

    The original bug: missing ``values_callable`` on InventoryAudit.status made
    SQLAlchemy bind ``'OPEN'`` to the prepared statement, which is not a valid
    label of the lowercase PG ``inventory_audit_status`` ENUM. Postgres aborted
    the surrounding transaction; *every* subsequent query on that connection
    failed with InFailedSQLTransactionError, so the
    ``GET /api/v1/assets/by-token/{token}`` endpoint (which calls
    ``InventoryService.get_active_audit`` as part of its scan-recording flow)
    returned 500 for *all* assets, regardless of whether an audit existed.

    This test exercises the exact ``WHERE status = InventoryAuditStatus.OPEN``
    path that was broken.
    """
    actor = Employee(
        nw_user_id="reg_inv",
        email="inv@reg.local",
        name="Reg Inv Admin",
        role="admin",
    )
    alembic_session.add(actor)
    await alembic_session.flush()

    open_audit = InventoryAudit(
        name="Regression Audit",
        status=InventoryAuditStatus.OPEN,
        started_by_id=actor.id,
    )
    alembic_session.add(open_audit)
    await alembic_session.flush()

    service = InventoryService(alembic_session)
    active = await service.get_active_audit()

    assert active is not None
    assert active.id == open_audit.id
    assert active.status == InventoryAuditStatus.OPEN


async def test_inventory_get_active_audit_returns_none_when_only_closed(alembic_session):
    """The same WHERE-with-enum path must also work for the empty result case."""
    actor = Employee(
        nw_user_id="reg_inv2",
        email="inv2@reg.local",
        name="Reg Inv Admin 2",
        role="admin",
    )
    alembic_session.add(actor)
    await alembic_session.flush()

    closed = InventoryAudit(
        name="Closed Audit",
        status=InventoryAuditStatus.CLOSED,
        started_by_id=actor.id,
    )
    alembic_session.add(closed)
    await alembic_session.flush()

    service = InventoryService(alembic_session)
    active = await service.get_active_audit()
    assert active is None
