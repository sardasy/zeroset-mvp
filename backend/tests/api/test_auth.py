"""Integration tests for the Naver Works OAuth SSO flow."""

from __future__ import annotations

import httpx
import pytest
import respx

pytestmark = pytest.mark.asyncio

_NW_USER_PAYLOAD = {
    "userId": "nw_new_user",
    "email": "newuser@company.com",
    "userName": {"formattedName": "김철수"},
    "organizations": [{"primary": {"name": "영업팀"}}],
}


async def test_nw_login_redirects_to_naver_works(client):
    """GET /nw/login must redirect to the NW OAuth authorize URL."""
    resp = await client.get("/api/v1/auth/nw/login", follow_redirects=False)
    assert resp.status_code == 302
    location = resp.headers["location"]
    assert "auth.worksmobile.com" in location
    assert "client_id=" in location
    assert "response_type=code" in location
    assert "oauth_state" in resp.headers.get("set-cookie", "")


async def test_nw_login_next_admin_sets_cookie(client):
    """?next=admin must persist in the oauth_next cookie."""
    resp = await client.get("/api/v1/auth/nw/login?next=admin", follow_redirects=False)
    assert resp.status_code == 302
    set_cookie = resp.headers.get("set-cookie", "")
    assert "oauth_next" in set_cookie


async def test_nw_callback_creates_employee_and_redirects(client, db_session):
    """Full OAuth callback: new employee is created and tokens are returned in redirect URL."""
    state = "teststate123"
    client.cookies.set("oauth_state", state)
    client.cookies.set("oauth_next", "pwa")

    with respx.mock(assert_all_called=False) as mock:
        mock.post(url__regex=r".*/oauth2/v2.0/token").mock(
            return_value=httpx.Response(200, json={"access_token": "nw_access_token"})
        )
        mock.get(url__regex=r".*/users/me").mock(
            return_value=httpx.Response(200, json=_NW_USER_PAYLOAD)
        )
        resp = await client.get(
            f"/api/v1/auth/nw/callback?code=authcode&state={state}",
            follow_redirects=False,
        )

    assert resp.status_code == 302
    location = resp.headers["location"]
    assert "auth/callback" in location
    assert "access=" in location
    assert "refresh=" in location
    assert "localhost:5174" in location  # PWA URL


async def test_nw_callback_admin_redirects_to_admin_url(client, db_session):
    """With oauth_next=admin, callback redirects to admin frontend."""
    state = "admstate456"
    client.cookies.set("oauth_state", state)
    client.cookies.set("oauth_next", "admin")

    with respx.mock(assert_all_called=False) as mock:
        mock.post(url__regex=r".*/oauth2/v2.0/token").mock(
            return_value=httpx.Response(200, json={"access_token": "nw_access_token"})
        )
        mock.get(url__regex=r".*/users/me").mock(
            return_value=httpx.Response(200, json={**_NW_USER_PAYLOAD, "userId": "nw_admin2"})
        )
        resp = await client.get(
            f"/api/v1/auth/nw/callback?code=authcode&state={state}",
            follow_redirects=False,
        )

    assert resp.status_code == 302
    assert "localhost:5173" in resp.headers["location"]  # Admin URL


async def test_nw_callback_invalid_state_returns_400(client):
    """Mismatched state must return 400."""
    client.cookies.set("oauth_state", "correct_state")
    resp = await client.get(
        "/api/v1/auth/nw/callback?code=x&state=wrong_state",
        follow_redirects=False,
    )
    assert resp.status_code == 400


async def test_refresh_token_returns_new_pair(client, user_refresh_token):
    """Valid stored refresh token → new access+refresh pair."""
    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": user_refresh_token})
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["token_type"] == "bearer"
    # New refresh token must differ from the old one (rotation)
    assert body["refresh_token"] != user_refresh_token


async def test_refresh_token_rotation_invalidates_old(client, user_refresh_token):
    """Using the same refresh token twice must return 401 on the second use."""
    resp1 = await client.post("/api/v1/auth/refresh", json={"refresh_token": user_refresh_token})
    assert resp1.status_code == 200

    resp2 = await client.post("/api/v1/auth/refresh", json={"refresh_token": user_refresh_token})
    assert resp2.status_code == 401
    assert "reuse" in resp2.json()["detail"]


async def test_refresh_with_access_token_returns_401(client, user_token):
    """Passing an access token to /refresh must be rejected."""
    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": user_token})
    assert resp.status_code == 401


async def test_refresh_with_invalid_token_returns_401(client):
    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": "garbage"})
    assert resp.status_code == 401


async def test_me_returns_user_info(client, user_employee, user_token):
    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["email"] == user_employee.email
    assert body["is_admin"] is False


async def test_me_admin_flag(client, admin_employee, admin_token):
    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["is_admin"] is True


async def test_me_without_token_returns_401(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


async def test_me_with_garbage_token_returns_401(client):
    resp = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage"})
    assert resp.status_code == 401


async def test_health_deep_returns_ok(client):
    """GET /health/deep must confirm database connectivity."""
    resp = await client.get("/health/deep")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["checks"]["database"] == "ok"
