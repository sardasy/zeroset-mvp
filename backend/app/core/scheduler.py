"""Background scheduler: NW directory sync + notification outbox retry."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta

logger = logging.getLogger(__name__)

_tasks: list[asyncio.Task] = []

_MAX_NOTIFY_ATTEMPTS = 5
_RETRY_DELAYS_MIN = [5, 15, 30, 60, 120]


def _seconds_until_next_2am_utc() -> float:
    now = datetime.now(UTC)
    target = now.replace(hour=2, minute=0, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


async def _sync_loop() -> None:
    from app.database import _SessionLocal  # noqa: PLC2701
    from app.integrations.naver_works import NaverWorksClient
    from app.services.employee_service import EmployeeService

    while True:
        delay = _seconds_until_next_2am_utc()
        logger.info("Next NW directory sync in %.0f s (%.1f h)", delay, delay / 3600)
        await asyncio.sleep(delay)

        try:
            nw = NaverWorksClient()
            async with _SessionLocal() as session:
                svc = EmployeeService(session, nw)
                stats = await svc.sync_from_naver_works()
                await session.commit()
            logger.info("NW directory sync complete: %s", stats)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("NW directory sync failed — will retry tomorrow")


async def _retry_notifications_loop() -> None:
    from sqlalchemy import select
    from sqlalchemy import update as sa_update

    from app.database import _SessionLocal  # noqa: PLC2701
    from app.integrations.naver_works import NaverWorksClient, NaverWorksError
    from app.models.notification_outbox import NotificationOutbox

    while True:
        await asyncio.sleep(300)  # every 5 minutes
        try:
            now = datetime.now(UTC)
            nw = NaverWorksClient()
            async with _SessionLocal() as session:
                async with session.begin():
                    result = await session.execute(
                        select(NotificationOutbox)
                        .where(
                            NotificationOutbox.status == "pending",
                            NotificationOutbox.next_retry_at <= now,
                        )
                        .limit(50)
                        .with_for_update(skip_locked=True)
                    )
                    rows = list(result.scalars().all())

                    for row in rows:
                        success = False
                        try:
                            if row.channel_id:
                                await nw.send_text_message(channel_id=row.channel_id, text=row.text)
                            if row.nw_user_id:
                                await nw.send_direct_message(nw_user_id=row.nw_user_id, text=row.text)
                            success = True
                        except NaverWorksError as exc:
                            logger.warning("Outbox retry failed for id=%d: %s", row.id, exc)

                        row.attempts += 1
                        row.last_attempt_at = now
                        if success:
                            row.status = "sent"
                        elif row.attempts >= _MAX_NOTIFY_ATTEMPTS:
                            row.status = "failed"
                            logger.error(
                                "Outbox item %d permanently failed after %d attempts",
                                row.id,
                                row.attempts,
                            )
                        else:
                            delay_min = _RETRY_DELAYS_MIN[min(row.attempts, len(_RETRY_DELAYS_MIN) - 1)]
                            row.next_retry_at = now + timedelta(minutes=delay_min)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Notification outbox retry loop error")


def start() -> None:
    _tasks.append(asyncio.create_task(_sync_loop(), name="nw-directory-sync"))
    _tasks.append(asyncio.create_task(_retry_notifications_loop(), name="notification-retry"))


async def stop() -> None:
    for t in _tasks:
        if not t.done():
            t.cancel()
            try:
                await t
            except asyncio.CancelledError:
                pass
    _tasks.clear()
