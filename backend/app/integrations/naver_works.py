"""Naver Works API 2.0 client.

Implements three concerns:
  1. OAuth 2.0 — for employee SSO (interactive flow)
  2. Service Account JWT — for server-to-server (Bot, Directory)
  3. Domain methods — send_message, list_users, get_user

Docs: https://developers.worksmobile.com/kr/docs/bot-api
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx
from authlib.jose import jwt as authlib_jwt

from app.config import settings

# Module-level rate-limit state (shared across all NaverWorksClient instances in a process)
_last_channel_send: dict[str, float] = {}
_NOTIFY_COOLDOWN_SECS = 60


class NaverWorksError(Exception):
    """Domain error for any Naver Works API failure."""


@dataclass(frozen=True)
class NWUser:
    user_id: str
    email: str
    name: str
    department: str | None


class NaverWorksClient:
    """Stateless client. Tokens are fetched per-request and cached briefly."""

    AUTH_BASE = "https://auth.worksmobile.com"
    API_BASE = "https://www.worksapis.com/v1.0"

    def __init__(self) -> None:
        self._client_id = settings.nw_client_id
        self._client_secret = settings.nw_client_secret
        self._service_account = settings.nw_service_account
        self._private_key_path = Path(settings.nw_private_key_path) if settings.nw_private_key_path else None
        self._bot_id = settings.nw_bot_id
        self._channel_id = settings.nw_notification_channel_id

        self._cached_token: str | None = None
        self._cached_token_expiry: float = 0.0

    # ─── OAuth 2.0 (직원 SSO) ─────────────────────────────────────────────

    def authorize_url(self, state: str, scope: str = "user.read") -> str:
        params = {
            "client_id": self._client_id,
            "redirect_uri": settings.nw_redirect_uri,
            "response_type": "code",
            "scope": scope,
            "state": state,
        }
        return f"{self.AUTH_BASE}/oauth2/v2.0/authorize?{urlencode(params)}"

    async def exchange_code(self, code: str) -> dict[str, Any]:
        """Exchange auth code for access_token. Used in OAuth callback."""
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.AUTH_BASE}/oauth2/v2.0/token",
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": settings.nw_redirect_uri,
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                },
                timeout=10.0,
            )
        if resp.status_code != 200:
            raise NaverWorksError(f"token exchange failed: {resp.status_code} {resp.text}")
        return resp.json()

    async def get_user_by_token(self, access_token: str) -> NWUser:
        """Fetch the OAuth-authenticated user's profile."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.API_BASE}/users/me",
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=10.0,
            )
        if resp.status_code != 200:
            raise NaverWorksError(f"get user failed: {resp.status_code} {resp.text}")
        data = resp.json()
        return NWUser(
            user_id=data["userId"],
            email=data.get("email", ""),
            name=data.get("userName", {}).get("formattedName", ""),
            department=(data.get("organizations") or [{}])[0].get("primary", {}).get("name"),
        )

    # ─── Service Account JWT (서버 간 호출) ──────────────────────────────

    async def _get_service_token(self) -> str:
        """Obtain (and cache) a service account access token."""
        if self._cached_token and self._cached_token_expiry > time.time() + 60:
            return self._cached_token

        if not self._private_key_path or not self._private_key_path.exists():
            raise NaverWorksError("NW_PRIVATE_KEY_PATH not configured")

        private_key = self._private_key_path.read_text()
        now = int(time.time())
        claims = {
            "iss": self._client_id,
            "sub": self._service_account,
            "iat": now,
            "exp": now + 3600,
        }
        assertion = authlib_jwt.encode({"alg": "RS256"}, claims, private_key).decode()

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.AUTH_BASE}/oauth2/v2.0/token",
                data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                    "assertion": assertion,
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "scope": "bot,bot.read,directory.read",
                },
                timeout=10.0,
            )
        if resp.status_code != 200:
            raise NaverWorksError(f"service token failed: {resp.status_code} {resp.text}")

        data = resp.json()
        self._cached_token = data["access_token"]
        self._cached_token_expiry = time.time() + int(data.get("expires_in", 3600))
        return self._cached_token

    # ─── Rate limiting ──────────────────────────────────────────────────

    def _is_rate_limited(self, channel_id: str) -> bool:
        """Return True if a message was sent to channel_id within the cooldown window."""
        last = _last_channel_send.get(channel_id)
        if last is None:
            return False
        return (time.time() - last) < _NOTIFY_COOLDOWN_SECS

    def _mark_channel_sent(self, channel_id: str) -> None:
        """Record the current timestamp for channel_id."""
        _last_channel_send[channel_id] = time.time()

    # ─── Bot API (알림) ─────────────────────────────────────────────────

    async def send_text_message(self, channel_id: str | None, text: str) -> None:
        token = await self._get_service_token()
        target_channel = channel_id or self._channel_id
        if not target_channel:
            raise NaverWorksError("channel_id not configured — set NW_NOTIFICATION_CHANNEL_ID")

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.API_BASE}/bots/{self._bot_id}/channels/{target_channel}/messages",
                headers={"Authorization": f"Bearer {token}"},
                json={"content": {"type": "text", "text": text}},
                timeout=10.0,
            )
        if resp.status_code not in (200, 201):
            raise NaverWorksError(f"send message failed: {resp.status_code} {resp.text}")

    async def send_direct_message(self, nw_user_id: str, text: str) -> None:
        """Send a direct message to a specific NW user via the Bot DM API."""
        token = await self._get_service_token()
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.API_BASE}/bots/{self._bot_id}/users/{nw_user_id}/messages",
                headers={"Authorization": f"Bearer {token}"},
                json={"content": {"type": "text", "text": text}},
                timeout=10.0,
            )
        if resp.status_code not in (200, 201):
            raise NaverWorksError(f"send DM failed: {resp.status_code} {resp.text}")

    # ─── Bot Callback (Phase 2-A) ────────────────────────────────────────

    @staticmethod
    def verify_callback_signature(raw_body: bytes, header_signature: str | None) -> bool:
        """Verify the X-WORKS-Signature header on an inbound bot callback.

        NW signs each webhook POST as base64(HMAC_SHA256(NW_BOT_SECRET, raw_body)).
        Returns False if NW_BOT_SECRET is unset or the signature does not match.
        Constant-time comparison guards against timing oracles.

        Read settings on each call so tests that toggle ``settings.nw_bot_secret``
        between cases don't need to recreate the client.
        """
        secret = settings.nw_bot_secret
        if not secret or not header_signature:
            return False
        digest = hmac.new(secret.encode(), raw_body, hashlib.sha256).digest()
        expected = base64.b64encode(digest).decode()
        return hmac.compare_digest(expected, header_signature)

    async def reply_to_channel(self, *, channel_id: str, text: str) -> None:
        """Reply to a channel discovered from a callback event source.channelId.

        Thin wrapper over :meth:`send_text_message` that makes the Phase 2-A
        intent (responding to an inbound message) explicit at call sites.
        """
        await self.send_text_message(channel_id=channel_id, text=text)

    # ─── Directory API (직원 동기화) ────────────────────────────────────

    async def list_users(self) -> list[NWUser]:
        """Fetch all active users in the domain."""
        token = await self._get_service_token()
        results: list[NWUser] = []
        cursor: str | None = None

        async with httpx.AsyncClient() as client:
            while True:
                params: dict[str, Any] = {"count": 100}
                if cursor:
                    params["cursor"] = cursor
                resp = await client.get(
                    f"{self.API_BASE}/users",
                    headers={"Authorization": f"Bearer {token}"},
                    params=params,
                    timeout=15.0,
                )
                if resp.status_code != 200:
                    raise NaverWorksError(f"list users failed: {resp.status_code} {resp.text}")
                payload = resp.json()
                for u in payload.get("users", []):
                    results.append(
                        NWUser(
                            user_id=u["userId"],
                            email=u.get("email", ""),
                            name=u.get("userName", {}).get("formattedName", ""),
                            department=(u.get("organizations") or [{}])[0]
                            .get("primary", {})
                            .get("name"),
                        )
                    )
                cursor = payload.get("responseMetaData", {}).get("nextCursor")
                if not cursor:
                    break
        return results
