"""Integration tests for assignment undo and void."""

from __future__ import annotations

import uuid

import pytest

pytestmark = pytest.mark.asyncio

_ASSET_BASE = {"category": "notebook", "model": "Undo Test Laptop"}


@pytest.fixture
async def asset(client, admin_token):
    """Create a fresh asset for each test."""
    resp = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET_BASE, "asset_no": f"UNDO-{uuid.uuid4().hex[:8]}"},
    )
    assert resp.status_code == 201
    return resp.json()


# ─── undo ────────────────────────────────────────────────────────────────────

async def test_undo_last_assignment_within_window(client, admin_token, user_token, asset, nw_mock):
    """Assign then immediately undo → asset becomes available."""
    # Assign
    assign_resp = await client.post(
        "/api/v1/assignments/assign",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"qr_token": asset["qr_token"]},
    )
    assert assign_resp.status_code == 201

    # Undo
    undo_resp = await client.post(
        "/api/v1/assignments/undo-last",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert undo_resp.status_code == 200
    assert undo_resp.json()["status"] == "ok"

    # Verify asset is available
    detail = await client.get(
        f"/api/v1/assets/{asset['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert detail.json()["status"] == "available"
    assert detail.json()["current_holder"] is None


async def test_undo_fails_after_5_minutes(client, user_token, asset, nw_mock, monkeypatch):
    """Undo should fail if the assignment is older than 300 seconds."""
    import time

    # Assign first
    assign_resp = await client.post(
        "/api/v1/assignments/assign",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"qr_token": asset["qr_token"]},
    )
    assert assign_resp.status_code == 201

    # Monkeypatch time.time to return a value 301 seconds in the future
    real_time = time.time()

    def fake_time():
        return real_time + 301

    import app.services.assignment_service as svc_module
    monkeypatch.setattr(svc_module.time, "time", fake_time)

    undo_resp = await client.post(
        "/api/v1/assignments/undo-last",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert undo_resp.status_code == 400
    assert "expired" in undo_resp.json()["detail"]


async def test_undo_fails_if_no_recent_assignment(client, user_token, nw_mock):
    """Undo with no previous assignment → 400."""
    resp = await client.post(
        "/api/v1/assignments/undo-last",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 400
    assert "no recent assignment" in resp.json()["detail"]


# ─── void ────────────────────────────────────────────────────────────────────

async def test_admin_void_assignment(client, admin_token, user_token, asset, nw_mock):
    """Admin can void the most recent assignment."""
    # Assign as user
    await client.post(
        "/api/v1/assignments/assign",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"qr_token": asset["qr_token"]},
    )

    # Get assignment id from history
    history_resp = await client.get(
        f"/api/v1/assets/{asset['id']}/history",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assignments = history_resp.json()
    assignment_id = assignments[0]["id"]

    # Void as admin
    void_resp = await client.post(
        f"/api/v1/assignments/{assignment_id}/void",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert void_resp.status_code == 200
    assert void_resp.json()["status"] == "ok"

    # Verify asset is available
    detail = await client.get(
        f"/api/v1/assets/{asset['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert detail.json()["status"] == "available"


async def test_user_cannot_void(client, admin_token, user_token, asset, nw_mock):
    """Regular user cannot void assignments — should get 403."""
    # Assign as user
    await client.post(
        "/api/v1/assignments/assign",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"qr_token": asset["qr_token"]},
    )

    # Get assignment id
    history_resp = await client.get(
        f"/api/v1/assets/{asset['id']}/history",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assignment_id = history_resp.json()[0]["id"]

    # Attempt void as user
    resp = await client.post(
        f"/api/v1/assignments/{assignment_id}/void",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 403
