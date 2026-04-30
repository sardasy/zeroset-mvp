"""Integration tests for the audit log listing endpoint."""

from __future__ import annotations

import uuid

import pytest

pytestmark = pytest.mark.asyncio

_ASSET = {"category": "notebook", "model": "Test Laptop"}


async def _create_asset(client, admin_token, suffix: str = "") -> dict:
    resp = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET, "asset_no": f"AL-{suffix or uuid.uuid4().hex[:8]}"},
    )
    assert resp.status_code == 201
    return resp.json()


# ─── auth ────────────────────────────────────────────────────────────────────

async def test_list_audit_logs_requires_admin(client, user_token):
    resp = await client.get(
        "/api/v1/audit-logs",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 403


async def test_list_audit_logs_requires_auth(client):
    resp = await client.get("/api/v1/audit-logs")
    assert resp.status_code == 401


# ─── basic listing ───────────────────────────────────────────────────────────

async def test_list_audit_logs_returns_list(client, admin_token):
    await _create_asset(client, admin_token)
    resp = await client.get(
        "/api/v1/audit-logs",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
    assert len(body) >= 1
    log = body[0]
    assert "id" in log
    assert "event_type" in log
    assert "occurred_at" in log


async def test_list_audit_logs_newest_first(client, admin_token):
    """Results must be ordered descending by occurred_at."""
    for _ in range(3):
        await _create_asset(client, admin_token)
    resp = await client.get(
        "/api/v1/audit-logs",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    logs = resp.json()
    timestamps = [log["occurred_at"] for log in logs]
    assert timestamps == sorted(timestamps, reverse=True)


# ─── filtering ───────────────────────────────────────────────────────────────

async def test_filter_by_event_type_prefix(client, admin_token):
    await _create_asset(client, admin_token)
    resp = await client.get(
        "/api/v1/audit-logs?event_type=asset",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    for log in resp.json():
        assert log["event_type"].startswith("asset")


async def test_filter_by_exact_event_type(client, admin_token):
    await _create_asset(client, admin_token)
    resp = await client.get(
        "/api/v1/audit-logs?event_type=asset.created",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert all(log["event_type"] == "asset.created" for log in resp.json())


async def test_filter_by_actor_id_returns_only_that_actor(
    client, admin_token, admin_employee
):
    await _create_asset(client, admin_token)
    resp = await client.get(
        f"/api/v1/audit-logs?actor_id={admin_employee.id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    for log in resp.json():
        assert log["actor_id"] == admin_employee.id


async def test_filter_unknown_event_type_returns_empty(client, admin_token):
    resp = await client.get(
        "/api/v1/audit-logs?event_type=no.such.event.xyz",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert resp.json() == []


# ─── pagination ───────────────────────────────────────────────────────────────

async def test_pagination_headers_present(client, admin_token):
    for _ in range(4):
        await _create_asset(client, admin_token)
    resp = await client.get(
        "/api/v1/audit-logs?per_page=2",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert "x-total-count" in resp.headers
    assert "x-total-pages" in resp.headers
    total = int(resp.headers["x-total-count"])
    pages = int(resp.headers["x-total-pages"])
    assert total >= 4
    assert pages >= 2


async def test_pagination_per_page_limits_results(client, admin_token):
    for _ in range(5):
        await _create_asset(client, admin_token)
    resp = await client.get(
        "/api/v1/audit-logs?per_page=3",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert len(resp.json()) <= 3


async def test_pagination_page_2_disjoint_from_page_1(client, admin_token):
    for _ in range(6):
        await _create_asset(client, admin_token)
    page1 = await client.get(
        "/api/v1/audit-logs?per_page=3&page=1",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    page2 = await client.get(
        "/api/v1/audit-logs?per_page=3&page=2",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    ids1 = {log["id"] for log in page1.json()}
    ids2 = {log["id"] for log in page2.json()}
    assert ids1.isdisjoint(ids2)


async def test_pagination_beyond_last_page_returns_empty(client, admin_token):
    await _create_asset(client, admin_token)
    resp = await client.get(
        "/api/v1/audit-logs?per_page=50&page=9999",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert resp.json() == []


# ─── combined filter + pagination ────────────────────────────────────────────

async def test_filter_and_paginate_combo(client, admin_token, user_token, nw_mock):
    """Filter by event_type=asset + per_page=2 returns only asset.* events, paginated."""
    asset1 = await _create_asset(client, admin_token)
    await _create_asset(client, admin_token)
    await _create_asset(client, admin_token)
    # Also generate a non-asset event (assignment)
    await client.post(
        "/api/v1/assignments/assign",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"qr_token": asset1["qr_token"]},
    )

    resp = await client.get(
        "/api/v1/audit-logs?event_type=asset&per_page=2&page=1",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) <= 2
    for log in body:
        assert log["event_type"].startswith("asset")
    total = int(resp.headers["x-total-count"])
    assert total >= 3  # at least 3 asset.created events
