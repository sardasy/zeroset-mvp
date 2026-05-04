"""Tests for the Naver Works Bot Callback endpoint (Phase 2-A skeleton).

Covers:
  * 503 when NW_BOT_SECRET is unset (refuse to run unauthenticated)
  * 401 on missing / wrong signature
  * 200 on valid signature for an unsupported event type (system events)
  * 200 + reply attempt for message events
  * Bot reply failures do NOT escalate to 5xx (NW would otherwise retry)

The reply path is patched with a recording stub instead of mocking out NW
HTTP calls, because reply_to_channel is a wrapper over send_text_message that
this PR doesn't change — testing the wrapper is enough at this layer.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from typing import Any
from unittest.mock import AsyncMock

import pytest

from app.api.v1 import bot_callback as bot_callback_module
from app.config import settings
from app.integrations.naver_works import NaverWorksClient, NaverWorksError
from app.main import app

pytestmark = pytest.mark.asyncio

TEST_SECRET = "phase2a-test-secret"


def _sign(body: bytes, secret: str = TEST_SECRET) -> str:
    return base64.b64encode(
        hmac.new(secret.encode(), body, hashlib.sha256).digest()
    ).decode()


@pytest.fixture
def bot_secret_set():
    """Configure NW_BOT_SECRET for the duration of the test."""
    original = settings.nw_bot_secret
    settings.nw_bot_secret = TEST_SECRET
    yield TEST_SECRET
    settings.nw_bot_secret = original


@pytest.fixture
def fake_nw():
    """Override the bot-callback NW dependency with a recording mock.

    The mock's ``reply_to_channel`` is an AsyncMock so tests can assert the
    reply was attempted (and with what arguments). ``verify_callback_signature``
    delegates to the real implementation so we exercise the actual HMAC code
    path, not a stub.
    """
    fake = AsyncMock(spec=NaverWorksClient)
    # Use the real verify so signature logic is exercised end-to-end.
    fake.verify_callback_signature = NaverWorksClient.verify_callback_signature

    # bot_callback uses Depends(get_naver_works); override that dependency.
    from app.core.deps import get_naver_works

    app.dependency_overrides[get_naver_works] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_naver_works, None)


# ─── Configuration guard ─────────────────────────────────────────────────────


async def test_callback_returns_503_when_secret_unset(client):
    """Refuses to accept any traffic when NW_BOT_SECRET is empty."""
    original = settings.nw_bot_secret
    settings.nw_bot_secret = ""
    try:
        resp = await client.post("/api/v1/bot/callback", content=b"{}")
        assert resp.status_code == 503
        assert "NW_BOT_SECRET" in resp.json()["detail"]
    finally:
        settings.nw_bot_secret = original


# ─── Signature verification ──────────────────────────────────────────────────


async def test_missing_signature_header_is_401(client, bot_secret_set, fake_nw):
    body = json.dumps({"type": "message"}).encode()
    resp = await client.post("/api/v1/bot/callback", content=body)
    assert resp.status_code == 401


async def test_wrong_signature_is_401(client, bot_secret_set, fake_nw):
    body = json.dumps({"type": "message"}).encode()
    resp = await client.post(
        "/api/v1/bot/callback",
        content=body,
        headers={"X-WORKS-Signature": "definitely-not-the-signature"},
    )
    assert resp.status_code == 401
    fake_nw.reply_to_channel.assert_not_called()


async def test_signature_must_match_exact_body_bytes(client, bot_secret_set, fake_nw):
    """A signature for body A must not validate body B (defense against replay)."""
    body_a = b'{"type":"message","source":{"userId":"u","channelId":"c"}}'
    body_b = b'{"type":"message","source":{"userId":"u","channelId":"OTHER"}}'
    sig_for_a = _sign(body_a)

    resp = await client.post(
        "/api/v1/bot/callback",
        content=body_b,
        headers={"X-WORKS-Signature": sig_for_a},
    )
    assert resp.status_code == 401


# ─── Event handling ──────────────────────────────────────────────────────────


async def test_valid_message_triggers_placeholder_reply(client, bot_secret_set, fake_nw):
    body = json.dumps(
        {
            "type": "message",
            "source": {"userId": "nw_user_xyz", "channelId": "channel_abc"},
            "content": {"type": "text", "text": "hi"},
        }
    ).encode()
    resp = await client.post(
        "/api/v1/bot/callback",
        content=body,
        headers={"X-WORKS-Signature": _sign(body)},
    )
    assert resp.status_code == 200
    fake_nw.reply_to_channel.assert_awaited_once()
    kwargs = fake_nw.reply_to_channel.await_args.kwargs
    assert kwargs["channel_id"] == "channel_abc"
    assert "준비 중" in kwargs["text"]


async def test_postback_event_also_triggers_placeholder(client, bot_secret_set, fake_nw):
    body = json.dumps(
        {
            "type": "postback",
            "source": {"userId": "nw_user", "channelId": "ch"},
            "content": {"postback": "cmd:my_assets"},
        }
    ).encode()
    resp = await client.post(
        "/api/v1/bot/callback",
        content=body,
        headers={"X-WORKS-Signature": _sign(body)},
    )
    assert resp.status_code == 200
    fake_nw.reply_to_channel.assert_awaited_once()


async def test_join_event_acknowledged_without_reply(client, bot_secret_set, fake_nw):
    """System events (join, leave) get 200 OK but no reply attempt."""
    body = json.dumps({"type": "join", "source": {"channelId": "ch"}}).encode()
    resp = await client.post(
        "/api/v1/bot/callback",
        content=body,
        headers={"X-WORKS-Signature": _sign(body)},
    )
    assert resp.status_code == 200
    fake_nw.reply_to_channel.assert_not_called()


async def test_message_without_channel_id_acknowledged_without_reply(
    client, bot_secret_set, fake_nw
):
    body = json.dumps(
        {"type": "message", "source": {"userId": "u"}, "content": {"text": "x"}}
    ).encode()
    resp = await client.post(
        "/api/v1/bot/callback",
        content=body,
        headers={"X-WORKS-Signature": _sign(body)},
    )
    assert resp.status_code == 200
    fake_nw.reply_to_channel.assert_not_called()


async def test_invalid_json_body_is_400(client, bot_secret_set, fake_nw):
    body = b"not-json"
    resp = await client.post(
        "/api/v1/bot/callback",
        content=body,
        headers={"X-WORKS-Signature": _sign(body)},
    )
    assert resp.status_code == 400


# ─── Reply failure isolation ─────────────────────────────────────────────────


async def test_reply_failure_does_not_5xx_to_naver_works(client, bot_secret_set, fake_nw):
    """If our reply call to NW fails, we still 200 so NW does not retry."""
    fake_nw.reply_to_channel.side_effect = NaverWorksError("simulated NW outage")

    body = json.dumps(
        {
            "type": "message",
            "source": {"userId": "u", "channelId": "c"},
            "content": {"type": "text", "text": "hi"},
        }
    ).encode()
    resp = await client.post(
        "/api/v1/bot/callback",
        content=body,
        headers={"X-WORKS-Signature": _sign(body)},
    )
    assert resp.status_code == 200
    fake_nw.reply_to_channel.assert_awaited_once()


# ─── Pure-function signature tests (no FastAPI machinery) ────────────────────


async def test_verify_signature_returns_false_when_secret_unset():
    original = settings.nw_bot_secret
    settings.nw_bot_secret = ""
    try:
        assert NaverWorksClient.verify_callback_signature(b"body", "sig") is False
    finally:
        settings.nw_bot_secret = original


async def test_verify_signature_returns_false_for_none_header():
    original = settings.nw_bot_secret
    settings.nw_bot_secret = TEST_SECRET
    try:
        assert NaverWorksClient.verify_callback_signature(b"body", None) is False
    finally:
        settings.nw_bot_secret = original


async def test_verify_signature_accepts_correct_hmac():
    original = settings.nw_bot_secret
    settings.nw_bot_secret = TEST_SECRET
    try:
        body = b"correct body bytes"
        good = _sign(body)
        assert NaverWorksClient.verify_callback_signature(body, good) is True
    finally:
        settings.nw_bot_secret = original
