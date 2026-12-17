from datetime import date, datetime, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.db import get_db_session
from app.models import IntakeOccurrence, IntakeStatus, NotificationOutbox, NotificationStatus, User
from app.schemas.intake import (
    IntakeActionRequest, IntakeCorrectionRequest, IntakeRead, IntakeStatisticsRead,
)
from app.services.scheduling import day_end_utc, generate_occurrences_for_date

router = APIRouter(tags=["intakes"])


def utc_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def to_read(item: IntakeOccurrence) -> IntakeRead:
    return IntakeRead(
        id=item.id,
        medicine_id=item.medicine_id,
        medicine_name=item.medicine_name,
        intake_quantity=item.intake_quantity,
        intake_unit=item.intake_unit,
        strength_amount=item.strength_amount,
        strength_unit=item.strength_unit,
        scheduled_time=utc_iso(item.scheduled_at) or "",
        local_date=item.local_date,
        taken_at=utc_iso(item.taken_at),
        resolved_at=utc_iso(item.resolved_at),
        next_notification_at=utc_iso(item.next_notification_at),
        status=item.status,
        notes=item.notes,
    )


async def get_owned_intake(
    intake_id: UUID,
    user_id: UUID,
    session: AsyncSession,
) -> IntakeOccurrence:
    item = await session.scalar(
        select(IntakeOccurrence).where(
            IntakeOccurrence.id == intake_id,
            IntakeOccurrence.user_id == user_id,
        ).with_for_update()
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Приём не найден")
    return item


async def cancel_pending_notifications(session: AsyncSession, intake_id: UUID) -> None:
    await session.execute(
        update(NotificationOutbox)
        .where(
            NotificationOutbox.intake_occurrence_id == intake_id,
            NotificationOutbox.status == NotificationStatus.PENDING,
        )
        .values(status=NotificationStatus.CANCELLED)
    )


@router.get("/intakes", response_model=list[IntakeRead])
async def list_intakes(
    requested_date: date | None = Query(default=None, alias="date"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[IntakeRead]:
    local_today = datetime.now(ZoneInfo(user.timezone_name)).date()
    target_date = requested_date or local_today
    if target_date >= local_today and target_date <= local_today + timedelta(days=30):
        await generate_occurrences_for_date(session, user, target_date)
        await session.commit()
    items = (
        await session.scalars(
            select(IntakeOccurrence)
            .where(IntakeOccurrence.user_id == user.id, IntakeOccurrence.local_date == target_date)
            .order_by(IntakeOccurrence.scheduled_at)
        )
    ).all()
    return [to_read(item) for item in items]


@router.get("/intakes/{intake_id}", response_model=IntakeRead)
async def read_intake(
    intake_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IntakeRead:
    return to_read(await get_owned_intake(intake_id, user.id, session))


@router.get("/history", response_model=list[IntakeRead])
async def get_history(
    from_date: date = Query(alias="from"),
    to_date: date = Query(alias="to"),
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[IntakeRead]:
    if to_date < from_date:
        raise HTTPException(status_code=422, detail="Некорректный диапазон дат")
    if (to_date - from_date).days > 366:
        raise HTTPException(status_code=422, detail="Диапазон не может превышать год")
    items = (
        await session.scalars(
            select(IntakeOccurrence)
            .where(
                IntakeOccurrence.user_id == user.id,
                IntakeOccurrence.local_date >= from_date,
                IntakeOccurrence.local_date <= to_date,
            )
            .order_by(IntakeOccurrence.scheduled_at.desc())
        )
    ).all()
    return [to_read(item) for item in items]


@router.get("/statistics", response_model=IntakeStatisticsRead)
async def get_statistics(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IntakeStatisticsRead:
    counts = dict((await session.execute(
        select(IntakeOccurrence.status, func.count(IntakeOccurrence.id))
        .where(
            IntakeOccurrence.user_id == user.id,
            IntakeOccurrence.status != IntakeStatus.PENDING,
        )
        .group_by(IntakeOccurrence.status)
    )).all())
    taken = counts.get(IntakeStatus.TAKEN, 0)
    skipped = counts.get(IntakeStatus.SKIPPED, 0)
    missed = counts.get(IntakeStatus.UNCONFIRMED, 0)
    total = taken + skipped + missed
    return IntakeStatisticsRead(
        total=total,
        taken=taken,
        skipped=skipped,
        missed=missed,
        percentage=round(taken / total * 100) if total else 0,
    )


@router.post("/intakes/{intake_id}/action", response_model=IntakeRead)
async def act_on_intake(
    intake_id: UUID,
    payload: IntakeActionRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IntakeRead:
    item = await get_owned_intake(intake_id, user.id, session)
    if item.status != IntakeStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Приём уже закрыт")

    now = datetime.now(timezone.utc)
    if payload.action == "snooze":
        next_time = now + timedelta(minutes=payload.delay_minutes or 0)
        end_of_date = day_end_utc(item.local_date, user.timezone_name)
        if next_time >= end_of_date:
            raise HTTPException(
                status_code=422,
                detail="Выберите интервал, который заканчивается до конца даты приёма",
            )
        item.next_notification_at = next_time
    else:
        item.status = IntakeStatus.TAKEN if payload.action == "taken" else IntakeStatus.SKIPPED
        item.taken_at = now if payload.action == "taken" else None
        item.resolved_at = now
        item.next_notification_at = None
        await cancel_pending_notifications(session, item.id)

    item.updated_at = now
    await session.commit()
    await session.refresh(item)
    return to_read(item)


@router.patch("/history/{intake_id}", response_model=IntakeRead)
async def correct_unconfirmed_intake(
    intake_id: UUID,
    payload: IntakeCorrectionRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IntakeRead:
    item = await get_owned_intake(intake_id, user.id, session)
    if item.status != IntakeStatus.UNCONFIRMED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Из истории можно исправить только неподтверждённый приём",
        )
    now = datetime.now(timezone.utc)
    item.status = IntakeStatus.TAKEN if payload.status == "taken" else IntakeStatus.SKIPPED
    item.taken_at = now if payload.status == "taken" else None
    item.resolved_at = now
    item.next_notification_at = None
    await cancel_pending_notifications(session, item.id)
    await session.commit()
    await session.refresh(item)
    return to_read(item)
