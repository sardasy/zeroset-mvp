"""Integration tests for asset CRUD + QR label PDF."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.asyncio

_ASSET_PAYLOAD = {
    "asset_no": "MS-NB-0001",
    "category": "notebook",
    "model": "LG gram 14",
    "serial": "SN-TEST-001",
}


async def test_create_asset_returns_201(client, admin_token):
    resp = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json=_ASSET_PAYLOAD,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["asset_no"] == "MS-NB-0001"
    assert body["status"] == "available"
    assert len(body["qr_token"]) == 22


async def test_create_asset_requires_admin(client, user_token):
    resp = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {user_token}"},
        json=_ASSET_PAYLOAD,
    )
    assert resp.status_code == 403


async def test_create_asset_duplicate_asset_no_returns_error(client, admin_token):
    await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET_PAYLOAD, "asset_no": "DUP-001"},
    )
    resp = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET_PAYLOAD, "asset_no": "DUP-001"},
    )
    # unique constraint → 500 or 409 depending on error handler; must not be 2xx
    assert resp.status_code >= 400


async def test_list_assets_returns_all(client, admin_token):
    # Create two assets
    for i in range(2):
        await client.post(
            "/api/v1/assets",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={**_ASSET_PAYLOAD, "asset_no": f"LIST-{i}"},
        )
    resp = await client.get(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert len(resp.json()) >= 2


async def test_list_assets_filter_by_category(client, admin_token):
    await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET_PAYLOAD, "asset_no": "CAT-NB-01", "category": "notebook"},
    )
    await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET_PAYLOAD, "asset_no": "CAT-MON-01", "category": "monitor"},
    )
    resp = await client.get(
        "/api/v1/assets?category=monitor",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    for item in resp.json():
        assert item["category"] == "monitor"


async def test_list_assets_search_by_asset_no(client, admin_token):
    await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET_PAYLOAD, "asset_no": "SEARCH-UNIQUE-XYZ"},
    )
    resp = await client.get(
        "/api/v1/assets?q=SEARCH-UNIQUE",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert any("SEARCH-UNIQUE-XYZ" in a["asset_no"] for a in resp.json())


async def test_get_asset_by_id(client, admin_token):
    create = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET_PAYLOAD, "asset_no": "GET-BY-ID-001"},
    )
    asset_id = create.json()["id"]

    resp = await client.get(
        f"/api/v1/assets/{asset_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["id"] == asset_id
    assert resp.json()["current_holder"] is None


async def test_get_asset_by_id_not_found(client, admin_token):
    resp = await client.get(
        "/api/v1/assets/999999",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 404


async def test_get_asset_by_token(client, admin_token, user_token):
    create = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET_PAYLOAD, "asset_no": "TOKEN-SCAN-001"},
    )
    qr_token = create.json()["qr_token"]

    resp = await client.get(
        f"/api/v1/assets/by-token/{qr_token}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["qr_token"] == qr_token
    assert resp.json()["current_holder"] is None


async def test_get_asset_by_token_not_found(client, user_token):
    resp = await client.get(
        "/api/v1/assets/by-token/nonexistent_token",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 404


async def test_qr_batch_pdf_returns_pdf(client, admin_token):
    create = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={**_ASSET_PAYLOAD, "asset_no": "PDF-LABEL-001"},
    )
    asset_id = create.json()["id"]

    resp = await client.post(
        "/api/v1/assets/qr-batch.pdf",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"asset_ids": [asset_id]},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content[:4] == b"%PDF"


async def test_qr_batch_pdf_requires_admin(client, user_token):
    resp = await client.post(
        "/api/v1/assets/qr-batch.pdf",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"asset_ids": [1]},
    )
    assert resp.status_code == 403
