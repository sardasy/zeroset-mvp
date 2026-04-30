"""Integration tests for employee API: list, get, sync, assets."""

from __future__ import annotations

import uuid

import pytest

pytestmark = pytest.mark.asyncio


# ─── NW mock fixtures ─────────────────────────────────────────────────────────

@pytest.fixture
def fake_nw():
    """Fake NaverWorksClient whose list_users returns two users."""
    from app.integrations.naver_works import NWUser

    class _FakeNW:
        async def list_users(self):
            return [
                NWUser("nw_admin", "admin@test.com", "Test Admin", "IT"),
                NWUser("nw_newbie", "newbie@test.com", "New Employee", "개발팀"),
            ]

        async def send_text_message(self, channel_id, text):
            pass

    return _FakeNW()


@pytest.fixture
def synced_client(client, fake_nw):
    """client fixture with get_naver_works overridden to return fake_nw."""
    from app.core.deps import get_naver_works
    from app.main import app

    app.dependency_overrides[get_naver_works] = lambda: fake_nw
    yield client
    app.dependency_overrides.pop(get_naver_works, None)


# ─── list ─────────────────────────────────────────────────────────────────────

async def test_list_employees_requires_admin(client, user_token):
    resp = await client.get(
        "/api/v1/employees",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 403


async def test_list_employees_requires_auth(client):
    resp = await client.get("/api/v1/employees")
    assert resp.status_code == 401


async def test_list_employees_returns_all(client, admin_token, admin_employee, user_employee):
    resp = await client.get(
        "/api/v1/employees",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    emails = {e["email"] for e in resp.json()}
    assert "admin@test.com" in emails
    assert "user@test.com" in emails


async def test_list_employees_filter_q_name(client, admin_token, admin_employee, user_employee):
    resp = await client.get(
        "/api/v1/employees?q=Admin",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    result = resp.json()
    assert len(result) == 1
    assert result[0]["email"] == "admin@test.com"


async def test_list_employees_filter_department(client, admin_token, admin_employee, user_employee):
    resp = await client.get(
        "/api/v1/employees?department=개발팀",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    result = resp.json()
    assert len(result) == 1
    assert result[0]["department"] == "개발팀"


async def test_list_employees_filter_is_active_false(client, admin_token, admin_employee, db_session):
    from app.models import Employee

    inactive = Employee(
        nw_user_id=f"nw_gone_{uuid.uuid4().hex[:6]}",
        email="gone@test.com",
        name="Inactive User",
        department="HR",
        role="user",
        is_active=False,
    )
    db_session.add(inactive)
    await db_session.flush()

    resp = await client.get(
        "/api/v1/employees?is_active=false",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    result = resp.json()
    assert all(not e["is_active"] for e in result)
    assert any(e["email"] == "gone@test.com" for e in result)


# ─── get one ─────────────────────────────────────────────────────────────────

async def test_get_employee(client, admin_token, admin_employee):
    resp = await client.get(
        f"/api/v1/employees/{admin_employee.id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == "admin@test.com"
    assert body["role"] == "admin"
    assert body["is_active"] is True


async def test_get_employee_not_found(client, admin_token):
    resp = await client.get(
        "/api/v1/employees/999999",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 404


async def test_get_employee_requires_admin(client, user_token, admin_employee):
    resp = await client.get(
        f"/api/v1/employees/{admin_employee.id}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 403


# ─── assets ───────────────────────────────────────────────────────────────────

async def test_get_employee_assets_empty(client, admin_token, user_employee):
    resp = await client.get(
        f"/api/v1/employees/{user_employee.id}/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert resp.json() == []


async def test_get_employee_assets_after_assign(
    client, admin_token, user_token, user_employee, nw_mock
):
    create_resp = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "asset_no": f"EMP-{uuid.uuid4().hex[:8]}",
            "category": "notebook",
            "model": "Test Laptop",
        },
    )
    assert create_resp.status_code == 201
    asset = create_resp.json()

    await client.post(
        "/api/v1/assignments/assign",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"qr_token": asset["qr_token"]},
    )

    resp = await client.get(
        f"/api/v1/employees/{user_employee.id}/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assets = resp.json()
    assert len(assets) == 1
    assert assets[0]["id"] == asset["id"]


async def test_get_employee_assets_excludes_returned(
    client, admin_token, user_token, user_employee, nw_mock
):
    create_resp = await client.post(
        "/api/v1/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={
            "asset_no": f"EMP-{uuid.uuid4().hex[:8]}",
            "category": "notebook",
            "model": "Returned Laptop",
        },
    )
    asset = create_resp.json()

    await client.post(
        "/api/v1/assignments/assign",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"qr_token": asset["qr_token"]},
    )
    await client.post(
        "/api/v1/assignments/return",
        headers={"Authorization": f"Bearer {user_token}"},
        json={"qr_token": asset["qr_token"]},
    )

    resp = await client.get(
        f"/api/v1/employees/{user_employee.id}/assets",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert resp.json() == []


# ─── sync ─────────────────────────────────────────────────────────────────────

async def test_sync_requires_admin(client, user_token):
    resp = await client.post(
        "/api/v1/employees/sync",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 403


async def test_sync_creates_and_updates(synced_client, admin_token, admin_employee):
    """nw_admin already exists → updated; nw_newbie is new → created."""
    resp = await synced_client.post(
        "/api/v1/employees/sync",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 202
    body = resp.json()
    assert body["created"] == 1   # nw_newbie
    assert body["updated"] == 1   # nw_admin
    assert body["deactivated"] == 0


async def test_sync_deactivates_absent_employees(
    synced_client, admin_token, admin_employee, user_employee
):
    """user_employee (nw_user_id='nw_user') is absent from fake NW → deactivated."""
    resp = await synced_client.post(
        "/api/v1/employees/sync",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 202
    body = resp.json()
    assert body["deactivated"] == 1  # user_employee gone from NW


async def test_sync_idempotent(synced_client, admin_token, admin_employee):
    """Running sync twice should not accumulate deactivations."""
    await synced_client.post(
        "/api/v1/employees/sync",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    resp = await synced_client.post(
        "/api/v1/employees/sync",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 202
    assert resp.json()["deactivated"] == 0


async def test_sync_response_schema(synced_client, admin_token, admin_employee):
    resp = await synced_client.post(
        "/api/v1/employees/sync",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 202
    body = resp.json()
    assert set(body.keys()) == {"created", "updated", "deactivated"}
    assert all(isinstance(v, int) for v in body.values())
