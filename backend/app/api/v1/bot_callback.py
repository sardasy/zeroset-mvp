"""Naver Works Bot Callback receiver — Phase 2-A skeleton.

Receives inbound events from NW and validates them. Command dispatch is
intentionally NOT implemented in this PR — every recognized message is
answered with a "기능 준비 중" placeholder so the signature-verification path
can be exercised end-to-end before any business logic is wired up.

The follow-up PR (A2) replaces the placeholder branch with a real
``BotCommandService``.

Security:
  * Every request must carry a valid ``X-WORKS-Signature`` header.
    HMAC-SHA256(NW_BOT_SECRET, raw_body) → base64. Reject with 401 otherwise.
  * If ``NW_BOT_SECRET`` is unset the endpoint refuses with 503 to avoid
    silently accepting unauthenticated traffic.
"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.config import settings
from app.core.deps import get_naver_works
from app.integrations.naver_works import NaverWorksClient, NaverWorksError

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/callback", status_code=status.HTTP_200_OK)
async def bot_callback(
    request: Request,
    x_works_signature: str | None = Header(default=None, alias="X-WORKS-Signature"),
    nw: NaverWorksClient = Depends(get_naver_works),
) -> dict[str, str]:
    """Receive a single bot callback event from Naver Works."""
    if not settings.nw_bot_secret:
        # Refuse to run with an unverifiable secret instead of accepting
        # signed-but-invalid bodies.
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "bot callback disabled (NW_BOT_SECRET not set)",
        )

    raw = await request.body()

    if not nw.verify_callback_signature(raw, x_works_signature):
        # 401 with no detail body — do not echo what failed (signature vs
        # missing header), since attackers probing the endpoint shouldn't get
        # information about why their request was rejected.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid signature")

    try:
        event = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid JSON") from exc

    event_type = event.get("type")
    source = event.get("source") or {}
    user_id = source.get("userId")
    channel_id = source.get("channelId")

    # System events (join, leave, ...) — acknowledge but do nothing.
    if event_type not in {"message", "postback"}:
        logger.info("Bot callback received system event: type=%s", event_type)
        return {"status": "ok"}

    # Message / postback events without source identification can't be replied
    # to — accept them silently.
    if not (user_id and channel_id):
        logger.warning(
            "Bot callback %s missing source.userId/channelId — ignoring",
            event_type,
        )
        return {"status": "ok"}

    # PR-A1 placeholder: the command dispatcher (BotCommandService) lands in
    # the follow-up PR. For now, every recognized event gets the same answer
    # so we can verify signatures, routing, and reply plumbing.
    try:
        await nw.reply_to_channel(
            channel_id=channel_id,
            text="🤖 ZeroSet 자산봇 — 기능 준비 중입니다.",
        )
    except NaverWorksError as exc:
        # Don't 5xx back to NW; we acknowledge receipt and let monitoring see
        # the warning. NW would otherwise retry and amplify the failure.
        logger.warning("Bot reply failed (%s): %s", type(exc).__name__, exc)

    return {"status": "ok"}
