"""Smoke test for asset CRUD + assignment flow.

Demonstrates how to:
  - spin up a test DB (testcontainers)
  - mock external integrations (NW, SF)
  - test API endpoints end-to-end
"""

from __future__ import annotations

import pytest


pytestmark = pytest.mark.asyncio


async def test_create_asset_and_assign_flow(client, admin_token, user_token, nw_mock):
    """A minimal happy path: admin creates asset → user scans QR → assigns."""

    # 1. Admin creates an asset
    resp = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "asset_no": "MS-NB-9999",
            "category": "notebook",
            "model": "LG gram 14 (test)",
            "serial": "TEST123",
        },
    )
    assert resp.status_code == 201, resp.text
    asset = resp.json()
    qr_token = asset["qr_token"]
    assert asset["status"] == "available"

    # 2. User scans QR
    resp = await client.get(
        f"/api/v1/assets/by-token/{qr_token}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["current_holder"] is None

    # 3. User performs "assign" action
    resp = await client.post(
        "/api/v1/assignments/assign",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"qr_token": qr_token, "location": "본사 3층"},
    )
    assert resp.status_code == 201

    # 4. Re-scan: holder is now visible
    resp = await client.get(
        f"/api/v1/assets/by-token/{qr_token}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "assigned"
    assert body["current_holder"] is not None
    assert body["location"] == "본사 3층"

    # 5. Naver Works was notified
    assert nw_mock.calls.call_count >= 1
