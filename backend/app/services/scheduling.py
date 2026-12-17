from datetime import date, datetime, time, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models import IntakeOccurrence, IntakeStatus, MedicationSchedule, Medicine, User


def weekday_for_schedule(day: date) -> int:
    # Keep JavaScript Date.getDay() semantics used by the existing client: Sunday is 0.
    return (day.weekday() + 1) % 7


def occurrence_datetime(day: date, at: time, timezone_name: str) -> datetime:
    return datetime.combine(day, at, tzinfo=ZoneInfo(timezone_name)).astimezone(timezone.utc)


def normalize_utc(value: datetime) -> datetime:
    # SQLite drops tzinfo from DateTime(timezone=True); normalize it for local tests.
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


async def generate_occurrences_for_date(
    session: AsyncSession,
    user: User,
    target_date: date,
) -> list[IntakeOccurrence]:
    medicines = (
        await session.scalars(
            select(Medicine)
            .join(MedicationSchedule)
            .where(
                Medicine.user_id == user.id,
                Medicine.is_active.is_(True),
                Medicine.archived_at.is_(None),
                MedicationSchedule.is_active.is_(True),
                MedicationSchedule.start_date <= target_date,
                (MedicationSchedule.end_date.is_(None))
                | (MedicationSchedule.end_date >= target_date),
            )
            .options(selectinload(Medicine.schedule).selectinload(MedicationSchedule.times))
        )
    ).all()
    schedule_data = [
        (medicine, medicine.schedule)
        for medicine in medicines
        if medicine.schedule is not None
        and (
            medicine.schedule.frequency.value == "daily"
            or weekday_for_schedule(target_date) in (medicine.schedule.weekdays or [])
        )
    ]
    if not schedule_data:
        return []

    schedule_ids = [schedule.id for _, schedule in schedule_data]
    existing = (
        await session.scalars(
            select(IntakeOccurrence).where(
                IntakeOccurrence.user_id == user.id,
                IntakeOccurrence.local_date == target_date,
                IntakeOccurrence.schedule_id.in_(schedule_ids),
            )
        )
    ).all()
    existing_keys = {(item.schedule_id, normalize_utc(item.scheduled_at)) for item in existing}
    now = datetime.now(timezone.utc)
    created: list[IntakeOccurrence] = []
    rows_to_insert: list[dict] = []

    for medicine, schedule in schedule_data:
        for schedule_time in schedule.times:
            scheduled_at = occurrence_datetime(
                target_date, schedule_time.time_of_day, user.timezone_name
            )
            key = (schedule.id, normalize_utc(scheduled_at))
            if key in existing_keys:
                continue

            next_notification_at = None
            if scheduled_at > now:
                reminder_at = scheduled_at - timedelta(minutes=medicine.reminder_before_minutes)
                next_notification_at = max(reminder_at, now)

            occurrence = IntakeOccurrence(
                id=uuid4(),
                user_id=user.id,
                medicine_id=medicine.id,
                schedule_id=schedule.id,
                scheduled_at=scheduled_at,
                local_date=target_date,
                medicine_name=medicine.name,
                intake_quantity=medicine.intake_quantity,
                intake_unit=medicine.intake_unit,
                strength_amount=medicine.strength_amount,
                strength_unit=medicine.strength_unit,
                status=IntakeStatus.PENDING,
                next_notification_at=next_notification_at,
            )
            created.append(occurrence)
            rows_to_insert.append({
                "id": occurrence.id,
                "user_id": occurrence.user_id,
                "medicine_id": occurrence.medicine_id,
                "schedule_id": occurrence.schedule_id,
                "scheduled_at": occurrence.scheduled_at,
                "local_date": occurrence.local_date,
                "medicine_name": occurrence.medicine_name,
                "intake_quantity": occurrence.intake_quantity,
                "intake_unit": occurrence.intake_unit,
                "strength_amount": occurrence.strength_amount,
                "strength_unit": occurrence.strength_unit,
                "status": occurrence.status,
                "next_notification_at": occurrence.next_notification_at,
            })
            existing_keys.add(key)

    if rows_to_insert:
        dialect = session.get_bind().dialect.name
        if dialect == "postgresql":
            statement = pg_insert(IntakeOccurrence).values(rows_to_insert)
            await session.execute(statement.on_conflict_do_nothing(
                index_elements=["schedule_id", "scheduled_at"]
            ))
        elif dialect == "sqlite":
            statement = sqlite_insert(IntakeOccurrence).values(rows_to_insert)
            await session.execute(statement.on_conflict_do_nothing(
                index_elements=["schedule_id", "scheduled_at"]
            ))
        else:
            session.add_all(created)
            await session.flush()
    return created


def day_end_utc(local_date: date, timezone_name: str) -> datetime:
    next_day = local_date + timedelta(days=1)
    return datetime.combine(next_day, time.min, tzinfo=ZoneInfo(timezone_name)).astimezone(
        timezone.utc
    )
