"""Database-backed Web Push worker. Run as: python -m app.worker"""
import asyncio
import json
import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from pywebpush import WebPushException, webpush
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.db import SessionFactory, engine
from app.models import (
    IntakeOccurrence, IntakeStatus, NotificationOutbox, NotificationStatus,
    PushSubscription, User,
)
from app.services.scheduling import generate_occurrences_for_date

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pill.worker")


async def prepare_notifications(session, now: datetime) -> None:
    due = (await session.scalars(
        select(IntakeOccurrence)
        .where(IntakeOccurrence.status == IntakeStatus.PENDING,
              IntakeOccurrence.next_notification_at.is_not(None),
              IntakeOccurrence.next_notification_at <= now)
        .with_for_update(skip_locked=True)
    )).all()
    for intake in due:
        subscriptions = (await session.scalars(select(PushSubscription).where(
            PushSubscription.user_id == intake.user_id,
            PushSubscription.is_active.is_(True),
        ))).all()
        for subscription in subscriptions:
            session.add(NotificationOutbox(
                intake_occurrence_id=intake.id,
                push_subscription_id=subscription.id,
                scheduled_for=intake.next_notification_at,
                next_attempt_at=now,
            ))
        # Clear so the occurrence cannot be enqueued repeatedly. Snooze sets it again.
        intake.next_notification_at = None


async def expire_old_intakes(session, now: datetime) -> None:
    users = (await session.scalars(select(User).where(User.is_active.is_(True)))).all()
    for user in users:
        today = now.astimezone(ZoneInfo(user.timezone_name)).date()
        await session.execute(
            update(IntakeOccurrence)
            .where(IntakeOccurrence.user_id == user.id,
                   IntakeOccurrence.local_date < today,
                   IntakeOccurrence.status == IntakeStatus.PENDING)
            .values(status=IntakeStatus.UNCONFIRMED, next_notification_at=None,
                    resolved_at=now, updated_at=now)
        )
        # Extend the rolling horizon only when it is close to expiring.
        through = today + timedelta(days=30)
        next_day = today if user.scheduling_horizon_through is None else max(
            today, user.scheduling_horizon_through + timedelta(days=1)
        )
        while next_day <= through:
            await generate_occurrences_for_date(session, user, next_day)
            next_day += timedelta(days=1)
        user.scheduling_horizon_through = through


async def deliver_outbox(session, now: datetime) -> None:
    rows = (await session.scalars(
        select(NotificationOutbox)
        .options(selectinload(NotificationOutbox.intake),
                 selectinload(NotificationOutbox.subscription))
        .where(NotificationOutbox.status == NotificationStatus.PENDING,
               NotificationOutbox.next_attempt_at <= now)
        .order_by(NotificationOutbox.next_attempt_at)
        .limit(100)
        .with_for_update(skip_locked=True)
    )).all()
    settings = get_settings()
    for row in rows:
        intake = row.intake
        subscription = row.subscription
        if (intake is None or subscription is None or not subscription.is_active
                or intake.user_id != subscription.user_id
                or intake.status != IntakeStatus.PENDING):
            row.status = NotificationStatus.CANCELLED
            continue
        payload = json.dumps({
            "title": "Пора принять лекарство",
            "body": f"{intake.medicine_name} · {intake.intake_quantity} {intake.intake_unit}",
            "url": f"/intakes/{intake.id}",
            "intakeId": str(intake.id),
        }, ensure_ascii=False)
        try:
            if not settings.vapid_private_key or not settings.vapid_public_key:
                raise RuntimeError("VAPID keys are not configured")
            from pathlib import Path
            if not Path(settings.vapid_private_key).is_file():
                raise RuntimeError(f"VAPID private key file does not exist: {settings.vapid_private_key}")
            await asyncio.to_thread(
                webpush,
                subscription_info={
                    "endpoint": subscription.endpoint,
                    "keys": {"p256dh": subscription.p256dh_key,
                             "auth": subscription.auth_key},
                },
                data=payload,
                vapid_private_key=settings.vapid_private_key,
                vapid_claims={"sub": settings.vapid_subject},
                ttl=3600,
            )
            row.status = NotificationStatus.SENT
            row.sent_at = now
            subscription.last_seen_at = now
        except Exception as error:  # provider failures are persisted for retry/inspection
            row.attempt_count += 1
            row.last_error = str(error)[:2000]
            if isinstance(error, WebPushException) and getattr(error.response, "status_code", 0) in (404, 410):
                subscription.is_active = False
                row.status = NotificationStatus.FAILED
            elif row.attempt_count >= 5:
                row.status = NotificationStatus.FAILED
            else:
                row.next_attempt_at = now + timedelta(seconds=min(300, 10 * 2 ** row.attempt_count))
            logger.warning("push delivery failed (%s): %s", row.id, error)


async def run_once() -> None:
    now = datetime.now(timezone.utc)
    async with SessionFactory() as session:
        await expire_old_intakes(session, now)
        await prepare_notifications(session, now)
        await session.flush()
        await deliver_outbox(session, now)
        await session.commit()


async def main() -> None:
    logger.info("Notification worker started")
    try:
        while True:
            try:
                await run_once()
            except Exception:
                logger.exception("Worker iteration failed")
            await asyncio.sleep(10)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
