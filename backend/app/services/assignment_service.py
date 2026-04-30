"""Assignment service: assign / return / move + Naver Works notification.

Triggers:
  1. Insert assignment row
  2. Update asset.status / asset.location
  3. Audit log
  4. Fire-and-forget Naver Works notification (failure is logged, not raised)
"""

from __future__ import annotations

import json
import logging
import time
from datetime import UTC, datetime, timedelta

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.integrations.naver_works import NaverWorksClient, NaverWorksError
from app.models import (
    Asset,
    AssetStatus,
    Assignment,
    AssignmentAction,
    AuditLog,
    Employee,
)
from app.models.notification_outbox import NotificationOutbox

logger = logging.getLogger(__name__)


class AssignmentRuleError(Exception):
    """Business rule violation (e.g. trying to return someone else's asset)."""


class AssignmentService:
    def __init__(self, db: AsyncSession, nw: NaverWorksClient) -> None:
        self.db = db
        self.nw = nw

    async def assign(
        self,
        *,
        asset: Asset,
        actor: Employee,
        location: str | None = None,
        note: str | None = None,
    ) -> Assignment:
        if asset.status != AssetStatus.AVAILABLE:
            raise AssignmentRuleError(
                f"asset is not available (current status: {asset.status.value})"
            )

        # Look up previous holder for richer notification (common after admin return-on-behalf)
        prev = await self._latest_assignment(asset.id)
        prev_holder_id: int | None = (
            prev.employee_id
            if prev and prev.action == AssignmentAction.RETURNED and prev.employee_id
            else None
        )

        clean_location = location.strip() if location else None

        assignment = Assignment(
            asset_id=asset.id,
            employee_id=actor.id,
            actor_id=actor.id,
            action=AssignmentAction.ASSIGNED,
            location=clean_location,
            note=note,
        )
        asset.status = AssetStatus.ASSIGNED
        if clean_location:
            asset.location = clean_location

        self.db.add(assignment)
        self.db.add(
            AuditLog(
                actor_id=actor.id,
                actor_email=actor.email,
                event_type="assignment.assigned",
                target_type="asset",
                target_id=asset.id,
                payload={
                    "asset_no": asset.asset_no,
                    "previous_holder_id": prev_holder_id,
                },
            )
        )
        await self.db.flush()

        prev_msg = f" (이전 보유자 ID: {prev_holder_id})" if prev_holder_id else ""
        await self._notify(
            f"📥 {actor.name}({actor.department or '-'})님이 "
            f"{asset.asset_no} {asset.model} 인수했습니다.{prev_msg}",
            actor=actor,
        )
        return assignment

    async def return_(
        self,
        *,
        asset: Asset,
        actor: Employee,
        note: str | None = None,
    ) -> Assignment:
        latest = await self._latest_assignment(asset.id)
        if latest is None or latest.action == AssignmentAction.RETURNED:
            raise AssignmentRuleError("asset is already available")
        if latest.employee_id != actor.id and not actor.is_admin:
            raise AssignmentRuleError("only the current holder (or admin) can return this asset")

        assignment = Assignment(
            asset_id=asset.id,
            employee_id=None,
            actor_id=actor.id,
            action=AssignmentAction.RETURNED,
            note=note,
        )
        asset.status = AssetStatus.AVAILABLE

        self.db.add(assignment)
        self.db.add(
            AuditLog(
                actor_id=actor.id,
                actor_email=actor.email,
                event_type="assignment.returned",
                target_type="asset",
                target_id=asset.id,
                payload={
                    "asset_no": asset.asset_no,
                    "previous_holder_id": latest.employee_id,
                },
            )
        )
        await self.db.flush()

        await self._notify(
            f"📤 {actor.name}({actor.department or '-'})님이 "
            f"{asset.asset_no} {asset.model} 반납했습니다.",
            actor=actor,
        )
        return assignment

    async def move(
        self,
        *,
        asset: Asset,
        actor: Employee,
        location: str,
        note: str | None = None,
    ) -> Assignment:
        if asset.status == AssetStatus.RETIRED:
            raise AssignmentRuleError("retired asset cannot be moved")

        # Carry forward the current holder so subsequent current_holder() and
        # return_() checks can still identify who has the asset.
        latest = await self._latest_assignment(asset.id)
        current_holder_id: int | None = (
            latest.employee_id
            if latest and latest.action != AssignmentAction.RETURNED
            else None
        )

        assignment = Assignment(
            asset_id=asset.id,
            employee_id=current_holder_id,
            actor_id=actor.id,
            action=AssignmentAction.MOVED,
            location=location,
            note=note,
        )
        asset.location = location

        self.db.add(assignment)
        self.db.add(
            AuditLog(
                actor_id=actor.id,
                actor_email=actor.email,
                event_type="assignment.moved",
                target_type="asset",
                target_id=asset.id,
                payload={"asset_no": asset.asset_no, "location": location},
            )
        )
        await self.db.flush()

        await self._notify(
            f"📍 {actor.name}({actor.department or '-'})님이 "
            f"{asset.asset_no} {asset.model} 위치를 '{location}'로 변경했습니다.",
            actor=actor,
        )
        return assignment

    async def undo_last(self, *, actor: Employee) -> Assignment:
        """Cancel the actor's most recent ASSIGNED action if within 300 seconds."""
        result = await self.db.execute(
            select(Assignment)
            .where(Assignment.actor_id == actor.id, Assignment.action == AssignmentAction.ASSIGNED)
            .order_by(Assignment.id.desc())
            .limit(1)
        )
        last = result.scalar_one_or_none()
        if last is None:
            raise AssignmentRuleError("no recent assignment found for this actor")

        age = time.time() - last.occurred_at.timestamp()
        if age > 300:
            raise AssignmentRuleError("undo window expired (> 300 seconds)")

        # Re-fetch the asset to check current state
        asset_result = await self.db.execute(select(Asset).where(Asset.id == last.asset_id))
        asset = asset_result.scalar_one_or_none()
        if asset is None or asset.status != AssetStatus.ASSIGNED:
            raise AssignmentRuleError("asset is no longer in ASSIGNED state — cannot undo")

        compensating = Assignment(
            asset_id=asset.id,
            employee_id=None,
            actor_id=actor.id,
            action=AssignmentAction.RETURNED,
            note="undo: cancelled by actor",
        )
        asset.status = AssetStatus.AVAILABLE
        self.db.add(compensating)
        self.db.add(
            AuditLog(
                actor_id=actor.id,
                actor_email=actor.email,
                event_type="assignment.cancelled",
                target_type="asset",
                target_id=asset.id,
                payload={"asset_no": asset.asset_no, "original_assignment_id": last.id},
            )
        )
        await self.db.flush()
        return compensating

    async def void_assignment(self, *, actor: Employee, assignment_id: int) -> Assignment:
        """Admin: void a specific assignment by ID."""
        result = await self.db.execute(select(Assignment).where(Assignment.id == assignment_id))
        target = result.scalar_one_or_none()
        if target is None:
            raise AssignmentRuleError(f"assignment #{assignment_id} not found")

        # Check it's the most recent assignment for that asset
        latest = await self._latest_assignment(target.asset_id)
        if latest is None or latest.id != target.id:
            raise AssignmentRuleError("can only void the most recent assignment for this asset")

        asset_result = await self.db.execute(select(Asset).where(Asset.id == target.asset_id))
        asset = asset_result.scalar_one_or_none()
        if asset is None or asset.status == AssetStatus.AVAILABLE:
            raise AssignmentRuleError("asset is already available")

        compensating = Assignment(
            asset_id=asset.id,
            employee_id=None,
            actor_id=actor.id,
            action=AssignmentAction.RETURNED,
            note=f"voided by admin (original #{assignment_id})",
        )
        asset.status = AssetStatus.AVAILABLE
        self.db.add(compensating)
        self.db.add(
            AuditLog(
                actor_id=actor.id,
                actor_email=actor.email,
                event_type="assignment.admin_voided",
                target_type="asset",
                target_id=asset.id,
                payload={"asset_no": asset.asset_no, "voided_assignment_id": assignment_id},
            )
        )
        await self.db.flush()
        return compensating

    # ─── Helpers ─────────────────────────────────────────────────────────

    async def _latest_assignment(self, asset_id: int) -> Assignment | None:
        result = await self.db.execute(
            select(Assignment)
            .where(Assignment.asset_id == asset_id)
            # Secondary sort by id guards against same-millisecond INSERTs
            .order_by(Assignment.occurred_at.desc(), Assignment.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def _notify(self, text: str, *, actor: Employee | None = None) -> None:
        """Send Naver Works message. Best-effort: log on failure, do not raise.

        Routing logic:
        - If actor has a department and dept_channels maps it to a channel → use that channel
        - Otherwise fall back to the default channel (self.nw._channel_id)
        - Skip channel send if rate-limited (log warning)
        - Always attempt a direct DM if actor has nw_user_id (best-effort)
        """
        try:
            dept_channels: dict[str, str] = {}
            try:
                dept_channels = json.loads(settings.nw_dept_channels)
            except (json.JSONDecodeError, Exception):
                pass

            channel: str | None = None
            if actor and actor.department and actor.department in dept_channels:
                channel = dept_channels[actor.department]
            else:
                channel = self.nw._channel_id or None

            if channel:
                if self.nw._is_rate_limited(channel):
                    logger.warning(
                        "NW channel %s rate-limited — skipping channel notification", channel
                    )
                else:
                    await self.nw.send_text_message(channel_id=channel, text=text)
                    self.nw._mark_channel_sent(channel)

            # Direct message — always attempt if actor has nw_user_id
            if actor and actor.nw_user_id:
                try:
                    await self.nw.send_direct_message(nw_user_id=actor.nw_user_id, text=text)
                except NaverWorksError as exc:
                    logger.warning(
                        "NW DM failed (%s): %s",
                        type(exc).__name__,
                        exc.args[0][:120] if exc.args else "",
                    )
        except NaverWorksError as exc:
            logger.warning(
                "NW notification failed (%s): %s",
                type(exc).__name__,
                exc.args[0][:120] if exc.args else "",
            )
            try:
                self.db.add(NotificationOutbox(
                    text=text,
                    channel_id=channel,
                    nw_user_id=actor.nw_user_id if actor else None,
                    status="pending",
                    next_retry_at=datetime.now(UTC) + timedelta(minutes=5),
                ))
                await self.db.flush()
            except Exception:
                pass  # outbox write failure is non-fatal
