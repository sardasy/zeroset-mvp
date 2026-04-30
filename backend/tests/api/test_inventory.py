"""Integration tests for inventory audit mode."""

from __future__ import annotations

import uuid

import pytest

pytestmark = pytest.mark.asyncio

_ASSET_BASE = {"category": "notebook", "model": "Test Laptop"}


@pytest.fixture
async def asset(client, admin_token):
    """Create a fresh asset for each test."""
    resp = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET_BASE, "asset_no": f"INV-{uuid.uuid4().hex[:8]}"},
    )
    assert resp.status_code == 201
    return resp.json()


# ─── start audit ─────────────────────────────────────────────────────────────

async def test_start_audit_returns_201(client, admin_token):
    resp = await client.post(
        "/api/v1/inventory/audits",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Q2 2026 Audit"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Q2 2026 Audit"
    assert body["status"] == "open"
    assert body["ended_at"] is None


async def test_cannot_start_second_audit_while_open(client, admin_token):
    await client.post(
        "/api/v1/inventory/audits",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "First Audit"},
    )
    resp = await client.post(
        "/api/v1/inventory/audits",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Second Audit"},
    )
    assert resp.status_code == 409
    assert "already open" in resp.json()["detail"]


# ─── close audit ─────────────────────────────────────────────────────────────

async def test_close_audit(client, admin_token):
    start_resp = await client.post(
        "/api/v1/inventory/audits",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Closeable Audit"},
    )
    audit_id = start_resp.json()["id"]

    close_resp = await client.post(
        f"/api/v1/inventory/audits/{audit_id}/close",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert close_resp.status_code == 200
    body = close_resp.json()
    assert body["status"] == "closed"
    assert body["ended_at"] is not None
    assert body["ended_by_id"] is not None


# ─── active audit ─────────────────────────────────────────────────────────────

async def test_get_active_audit_none_when_no_audit(client, admin_token):
    resp = await client.get(
        "/api/v1/inventory/audits/active",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert resp.json() is None


async def test_get_active_audit_returns_open(client, admin_token):
    await client.post(
        "/api/v1/inventory/audits",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Active Audit"},
    )
    resp = await client.get(
        "/api/v1/inventory/audits/active",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body is not None
    assert body["status"] == "open"
    assert body["name"] == "Active Audit"


# ─── report ──────────────────────────────────────────────────────────────────

async def test_report_shows_unscanned_assets(client, admin_token, asset):
    """Asset created but never scanned should appear in unscanned list."""
    start_resp = await client.post(
        "/api/v1/inventory/audits",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Unscanned Test Audit"},
    )
    audit_id = start_resp.json()["id"]

    report_resp = await client.get(
        f"/api/v1/inventory/audits/{audit_id}/report",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert report_resp.status_code == 200
    body = report_resp.json()
    assert body["scanned_count"] == 0
    unscanned_nos = [a["asset_no"] for a in body["unscanned"]]
    assert asset["asset_no"] in unscanned_nos


async def test_report_excludes_scanned_assets(client, admin_token, user_token, asset, nw_mock):
    """Asset scanned via get_asset_by_token should NOT appear in unscanned list."""
    start_resp = await client.post(
        "/api/v1/inventory/audits",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"name": "Scanned Test Audit"},
    )
    audit_id = start_resp.json()["id"]

    # Scan the asset via authenticated QR token lookup
    scan_resp = await client.get(
        f"/api/v1/assets/by-token/{asset['qr_token']}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert scan_resp.status_code == 200

    report_resp = await client.get(
        f"/api/v1/inventory/audits/{audit_id}/report",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert report_resp.status_code == 200
    body = report_resp.json()
    assert body["scanned_count"] == 1
    unscanned_nos = [a["asset_no"] for a in body["unscanned"]]
    assert asset["asset_no"] not in unscanned_nos
