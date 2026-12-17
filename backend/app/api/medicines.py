import asyncio
from datetime import datetime, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Response, status
import httpx
from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.dependencies import get_current_user
from app.db import get_db_session
from app.integrations.pharmcontrol import fetch_json, get_pharmcontrol_client
from app.models import MedicationSchedule, Medicine, ScheduleTime, User
from app.schemas.medicine import MedicineCreate, MedicineRead
from app.schemas.pharmcontrol import GRLSLinkRequest, GRLSRecord, GRLSRecordsResponse
from app.models import IntakeOccurrence, IntakeStatus, NotificationOutbox
from app.services.scheduling import generate_occurrences_for_date

router = APIRouter(prefix="/medicines", tags=["medicines"])
ACTIVE_REGISTRY_STATUSES = {
    "Действующий",
    "Изменённый",
    "Выдано по правилам ЕАЭС",
    "Действует на подтверждении государственной регистрации",
}
INACTIVE_REGISTRY_STATUSES = {"Исключённый", "Истёкший"}


async def rebuild_future_occurrences(
    session: AsyncSession, user: User, medicine_id: UUID
) -> None:
    today = datetime.now(timezone.utc).astimezone(ZoneInfo(user.timezone_name)).date()
    now = datetime.now(timezone.utc)
    pending_ids = select(IntakeOccurrence.id).where(
        IntakeOccurrence.user_id == user.id,
        IntakeOccurrence.medicine_id == medicine_id,
        IntakeOccurrence.scheduled_at > now,
        IntakeOccurrence.status == IntakeStatus.PENDING,
    )
    await session.execute(delete(NotificationOutbox).where(
        NotificationOutbox.intake_occurrence_id.in_(pending_ids)
    ))
    await session.execute(delete(IntakeOccurrence).where(IntakeOccurrence.id.in_(pending_ids)))
    for offset in range(31):
        await generate_occurrences_for_date(session, user, today + timedelta(days=offset))
    user.scheduling_horizon_through = today + timedelta(days=30)


def registry_state(status_value: str | None, record_id: int | None) -> str:
    if record_id is None:
        return "not_linked"
    if status_value in ACTIVE_REGISTRY_STATUSES:
        return "active"
    if status_value in INACTIVE_REGISTRY_STATUSES:
        return "inactive"
    return "unknown"


def to_read(medicine: Medicine) -> MedicineRead:
    schedule = medicine.schedule
    if schedule is None:
        raise RuntimeError("Активное лекарство должно иметь расписание")
    return MedicineRead(
        id=medicine.id,
        name=medicine.name,
        description=medicine.description or "",
        dosage=medicine.strength_amount,
        dosage_unit=medicine.strength_unit,
        quantity=medicine.intake_quantity,
        quantity_unit=medicine.intake_unit,
        instruction=medicine.instruction or "",
        color=medicine.color,
        times=[item.time_of_day.strftime("%H:%M") for item in schedule.times],
        frequency=schedule.frequency,
        specific_days=schedule.weekdays or [],
        start_date=schedule.start_date,
        end_date=schedule.end_date,
        reminder_before=medicine.reminder_before_minutes,
        is_active=medicine.is_active,
        created_at=medicine.created_at.isoformat(),
        updated_at=medicine.updated_at.isoformat(),
        grls_record_id=medicine.grls_record_id,
        registration_number=medicine.registration_number,
        trade_name=medicine.trade_name,
        inn_name=medicine.inn_name,
        manufacturer=medicine.holder_name,
        dosage_forms=medicine.dosage_forms,
        package_description=medicine.package_description,
        registry_status=medicine.registry_status,
        registry_state=registry_state(medicine.registry_status, medicine.grls_record_id),
        registry_checked_at=(
            medicine.registry_checked_at.isoformat() if medicine.registry_checked_at else None
        ),
        source_updated_at=medicine.source_updated_at,
    )


def medicine_query(user_id: UUID):
    return (
        select(Medicine)
        .where(
            Medicine.user_id == user_id,
            Medicine.archived_at.is_(None),
        )
        .options(selectinload(Medicine.schedule).selectinload(MedicationSchedule.times))
    )


async def find_registry_record(
    client: httpx.AsyncClient,
    record_id: int,
    search_terms: list[str],
) -> GRLSRecord | None:
    checked: set[str] = set()
    for term in search_terms:
        query = term.strip()
        if len(query) < 2 or query.casefold() in checked:
            continue
        checked.add(query.casefold())
        payload = await fetch_json(client, "/grls-records", {"q": query, "limit": 50})
        try:
            response = GRLSRecordsResponse.model_validate(payload)
        except ValidationError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="PharmControl вернул данные ГРЛС в неожиданном формате",
            ) from error
        match = next((record for record in response.items if record.id == record_id), None)
        if match is not None:
            return match
    return None


def apply_registry_record(medicine: Medicine, record: GRLSRecord) -> None:
    medicine.grls_record_id = record.id
    medicine.registration_number = record.registration_number
    medicine.trade_name = record.trade_name
    medicine.inn_name = record.inn_name
    medicine.holder_name = record.holder.name if record.holder else None
    medicine.dosage_forms = record.dosage_forms
    medicine.registry_status = record.status
    medicine.source_updated_at = record.source_updated_at
    medicine.registry_checked_at = datetime.now(timezone.utc)


async def refresh_registry_status(
    medicine: Medicine,
    client: httpx.AsyncClient,
    *,
    force: bool = False,
) -> None:
    if medicine.grls_record_id is None:
        return
    now = datetime.now(timezone.utc)
    if (
        not force
        and medicine.registry_checked_at is not None
        and now - medicine.registry_checked_at < timedelta(hours=24)
    ):
        return
    try:
        record = await find_registry_record(
            client,
            medicine.grls_record_id,
            [medicine.trade_name or "", medicine.inn_name or "", medicine.name],
        )
    except (HTTPException, ValidationError):
        return
    if record is not None:
        apply_registry_record(medicine, record)


async def build_medicine(payload: MedicineCreate, user_id: UUID) -> Medicine:
    values = payload.model_dump()
    schedule_times = values.pop("times")
    frequency = values.pop("frequency")
    weekdays = values.pop("specific_days")
    start_date = values.pop("start_date")
    end_date = values.pop("end_date")
    dosage = values.pop("dosage")
    dosage_unit = values.pop("dosage_unit")
    quantity = values.pop("quantity")
    quantity_unit = values.pop("quantity_unit")
    reminder_before = values.pop("reminder_before")
    manufacturer = values.pop("manufacturer")
    registry_checked_at = values.pop("registry_checked_at")

    checked_at = (
        datetime.fromisoformat(registry_checked_at.replace("Z", "+00:00"))
        if registry_checked_at
        else None
    )
    medicine = Medicine(
        user_id=user_id,
        strength_amount=dosage,
        strength_unit=dosage_unit,
        intake_quantity=quantity,
        intake_unit=quantity_unit,
        reminder_before_minutes=reminder_before,
        holder_name=manufacturer,
        registry_checked_at=checked_at,
        **values,
    )
    medicine.schedule = MedicationSchedule(
        frequency=frequency,
        weekdays=weekdays,
        start_date=start_date,
        end_date=end_date,
        times=[ScheduleTime(time_of_day=value) for value in schedule_times],
    )
    return medicine


@router.get("", response_model=list[MedicineRead])
async def list_medicines(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    client: httpx.AsyncClient = Depends(get_pharmcontrol_client),
) -> list[MedicineRead]:
    medicines = (await session.scalars(medicine_query(user.id))).all()
    await asyncio.gather(*(refresh_registry_status(item, client) for item in medicines))
    if medicines:
        await session.commit()
    return [to_read(item) for item in medicines]


@router.post("", response_model=MedicineRead, status_code=status.HTTP_201_CREATED)
async def create_medicine(
    payload: MedicineCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    client: httpx.AsyncClient = Depends(get_pharmcontrol_client),
) -> MedicineRead:
    medicine = await build_medicine(payload, user.id)
    if medicine.grls_record_id is not None:
        record = await find_registry_record(
            client,
            medicine.grls_record_id,
            [medicine.trade_name or "", medicine.inn_name or "", medicine.name],
        )
        if record is None:
            raise HTTPException(
                status_code=422,
                detail="Не удалось подтвердить выбранную запись ГРЛС. Обновите результаты поиска.",
            )
        apply_registry_record(medicine, record)
    session.add(medicine)
    await session.flush()
    await rebuild_future_occurrences(session, user, medicine.id)
    await session.commit()
    await session.refresh(medicine)
    saved = await session.scalar(
        medicine_query(user.id).where(Medicine.id == medicine.id)
    )
    return to_read(saved or medicine)


@router.get("/{medicine_id}", response_model=MedicineRead)
async def get_medicine(
    medicine_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> MedicineRead:
    medicine = await session.scalar(medicine_query(user.id).where(Medicine.id == medicine_id))
    if medicine is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Лекарство не найдено")
    return to_read(medicine)


@router.put("/{medicine_id}", response_model=MedicineRead)
async def update_medicine(
    medicine_id: UUID,
    payload: MedicineCreate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    client: httpx.AsyncClient = Depends(get_pharmcontrol_client),
) -> MedicineRead:
    medicine = await session.scalar(medicine_query(user.id).where(Medicine.id == medicine_id))
    if medicine is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Лекарство не найдено")

    replacement = await build_medicine(payload, user.id)
    if replacement.grls_record_id is not None:
        if replacement.grls_record_id == medicine.grls_record_id:
            record = await find_registry_record(
                client,
                replacement.grls_record_id,
                [medicine.trade_name or "", medicine.inn_name or "", medicine.name],
            ) if (
                medicine.registry_checked_at is None
                or datetime.now(timezone.utc) - medicine.registry_checked_at >= timedelta(hours=24)
            ) else None
            if record is not None:
                apply_registry_record(replacement, record)
            else:
                replacement.grls_record_id = medicine.grls_record_id
                replacement.registration_number = medicine.registration_number
                replacement.trade_name = medicine.trade_name
                replacement.inn_name = medicine.inn_name
                replacement.holder_name = medicine.holder_name
                replacement.dosage_forms = medicine.dosage_forms
                replacement.registry_status = medicine.registry_status
                replacement.registry_checked_at = medicine.registry_checked_at
                replacement.source_updated_at = medicine.source_updated_at
        else:
            record = await find_registry_record(
                client,
                replacement.grls_record_id,
                [replacement.trade_name or "", replacement.inn_name or "", replacement.name],
            )
            if record is None:
                raise HTTPException(
                    status_code=422,
                    detail="Не удалось подтвердить выбранную запись ГРЛС. Обновите результаты поиска.",
                )
            apply_registry_record(replacement, record)
    for field in (
        "name", "description", "grls_record_id", "registration_number", "trade_name",
        "inn_name", "holder_name", "dosage_forms", "package_description", "registry_status",
        "registry_checked_at", "source_updated_at", "strength_amount", "strength_unit",
        "intake_quantity", "intake_unit", "instruction", "color", "reminder_before_minutes",
    ):
        setattr(medicine, field, getattr(replacement, field))
    replacement_schedule = replacement.schedule
    medicine.schedule.frequency = replacement_schedule.frequency
    medicine.schedule.weekdays = replacement_schedule.weekdays
    medicine.schedule.start_date = replacement_schedule.start_date
    medicine.schedule.end_date = replacement_schedule.end_date
    medicine.schedule.times = replacement_schedule.times
    medicine.updated_at = datetime.now(timezone.utc)
    await rebuild_future_occurrences(session, user, medicine.id)
    await session.commit()

    updated = await session.scalar(medicine_query(user.id).where(Medicine.id == medicine.id))
    return to_read(updated or medicine)


@router.delete("/{medicine_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_medicine(
    medicine_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    medicine = await session.scalar(
        select(Medicine).where(
            Medicine.id == medicine_id,
            Medicine.user_id == user.id,
            Medicine.archived_at.is_(None),
        )
    )
    if medicine is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Лекарство не найдено")
    medicine.is_active = False
    medicine.archived_at = datetime.now(timezone.utc)
    await rebuild_future_occurrences(session, user, medicine.id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{medicine_id}/grls-link", response_model=MedicineRead)
async def link_grls_record(
    medicine_id: UUID,
    payload: GRLSLinkRequest,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
    client: httpx.AsyncClient = Depends(get_pharmcontrol_client),
) -> MedicineRead:
    medicine = await session.scalar(medicine_query(user.id).where(Medicine.id == medicine_id))
    if medicine is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Лекарство не найдено")
    record_id = payload.record_id
    record = await find_registry_record(
        client,
        record_id,
        [medicine.name, medicine.trade_name or "", medicine.inn_name or ""],
    )
    if record is None:
        raise HTTPException(
            status_code=422,
            detail="Запись не найдена в актуальной выдаче ГРЛС",
        )
    apply_registry_record(medicine, record)
    await session.commit()
    linked = await session.scalar(medicine_query(user.id).where(Medicine.id == medicine.id))
    return to_read(linked or medicine)
