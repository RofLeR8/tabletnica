from datetime import date, datetime, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select, update

from app.main import app
from app.models import IntakeOccurrence, IntakeStatus, NotificationOutbox, PushSubscription
from app.worker import prepare_notifications


@pytest.mark.asyncio
async def test_auth_medicine_intake_and_owner_isolation(client):
    first = await client.post("/api/v1/auth/register", json={
        "email": "first@example.com", "password": "correct-horse-42",
        "timezoneName": "Europe/Moscow",
    })
    assert first.status_code == 201
    assert (await client.get("/api/v1/auth/me")).status_code == 200

    local_today = datetime.now(ZoneInfo("Europe/Moscow")).date().isoformat()
    created = await client.post("/api/v1/medicines", json={
        "name": "Тестовый препарат", "dosage": 250, "dosageUnit": "мг",
        "quantity": 1, "quantityUnit": "таблетка", "times": ["23:59"],
        "frequency": "daily", "specificDays": [], "startDate": local_today,
        "endDate": None, "reminderBefore": 15,
    })
    assert created.status_code == 201, created.text
    medicine_id = created.json()["id"]

    today = await client.get(f"/api/v1/intakes?date={local_today}")
    assert today.status_code == 200
    assert len(today.json()) == 1
    intake = today.json()[0]
    assert intake["medicineId"] == medicine_id
    assert intake["status"] == "pending"

    snoozed = await client.post(f"/api/v1/intakes/{intake['id']}/action", json={
        "action": "snooze", "delayMinutes": 1,
    })
    assert snoozed.status_code == 200, snoozed.text
    assert snoozed.json()["nextNotificationAt"] is not None

    taken = await client.post(f"/api/v1/intakes/{intake['id']}/action", json={"action": "taken"})
    assert taken.status_code == 200
    assert taken.json()["status"] == "taken"

    history = await client.get(f"/api/v1/history?from={local_today}&to={local_today}")
    assert history.status_code == 200
    assert history.json()[0]["status"] == "taken"

    await client.post("/api/v1/auth/logout")
    second = await client.post("/api/v1/auth/register", json={
        "email": "second@example.com", "password": "another-password-99",
        "timezoneName": "Europe/Moscow",
    })
    assert second.status_code == 201
    assert (await client.get(f"/api/v1/medicines/{medicine_id}")).status_code == 404
    assert (await client.get(f"/api/v1/intakes/{intake['id']}")).status_code == 404


@pytest.mark.asyncio
async def test_snooze_cannot_cross_local_midnight(client):
    await client.post("/api/v1/auth/register", json={
        "email": "snooze@example.com", "password": "valid-password-123",
        "timezoneName": "Europe/Moscow",
    })
    local_today = datetime.now(ZoneInfo("Europe/Moscow")).date().isoformat()
    medicine = await client.post("/api/v1/medicines", json={
        "name": "Лекарство", "quantity": 1, "quantityUnit": "таблетка",
        "times": ["23:59"], "frequency": "daily", "startDate": local_today,
    })
    assert medicine.status_code == 201, medicine.text
    intake = (await client.get(f"/api/v1/intakes?date={local_today}")).json()[0]
    response = await client.post(f"/api/v1/intakes/{intake['id']}/action", json={
        "action": "snooze", "delayMinutes": 1440,
    })
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_auth_is_required(client):
    assert (await client.get("/api/v1/medicines")).status_code == 401


@pytest.mark.asyncio
async def test_unconfirmed_intake_can_be_corrected_in_history(client):
    await client.post("/api/v1/auth/register", json={
        "email": "correction@example.com", "password": "valid-password-123",
        "timezoneName": "Europe/Moscow",
    })
    local_today = datetime.now(ZoneInfo("Europe/Moscow")).date().isoformat()
    medicine = await client.post("/api/v1/medicines", json={
        "name": "Лекарство", "quantity": 1, "quantityUnit": "таблетка",
        "times": ["23:59"], "frequency": "daily", "startDate": local_today,
    })
    assert medicine.status_code == 201
    intake = (await client.get(f"/api/v1/intakes?date={local_today}")).json()[0]
    async with app.state.test_session_factory() as session:
        await session.execute(update(IntakeOccurrence).where(
            IntakeOccurrence.id == UUID(intake["id"])
        ).values(status=IntakeStatus.UNCONFIRMED, next_notification_at=None))
        await session.commit()
    corrected = await client.patch(f"/api/v1/history/{intake['id']}", json={"status": "taken"})
    assert corrected.status_code == 200
    assert corrected.json()["status"] == "taken"


@pytest.mark.asyncio
async def test_worker_enqueues_a_due_reminder_for_each_enabled_device(client):
    account = await client.post("/api/v1/auth/register", json={
        "email": "devices@example.com", "password": "valid-password-123",
        "timezoneName": "Europe/Moscow",
    })
    user_id = UUID(account.json()["user"]["id"])
    local_today = datetime.now(ZoneInfo("Europe/Moscow")).date().isoformat()
    medicine = await client.post("/api/v1/medicines", json={
        "name": "Лекарство", "quantity": 1, "quantityUnit": "таблетка",
        "times": ["23:59"], "frequency": "daily", "startDate": local_today,
    })
    assert medicine.status_code == 201
    await client.get(f"/api/v1/intakes?date={local_today}")
    now = datetime.now(timezone.utc)
    async with app.state.test_session_factory() as session:
        occurrence = await session.scalar(select(IntakeOccurrence).where(
            IntakeOccurrence.user_id == user_id,
            IntakeOccurrence.local_date == date.fromisoformat(local_today),
        ))
        assert occurrence is not None
        occurrence.next_notification_at = now
        session.add_all([
            PushSubscription(user_id=user_id, endpoint="https://push.example/device-a",
                             p256dh_key="p256dh-device-a", auth_key="auth-device-a"),
            PushSubscription(user_id=user_id, endpoint="https://push.example/device-b",
                             p256dh_key="p256dh-device-b", auth_key="auth-device-b"),
        ])
        await session.flush()
        await prepare_notifications(session, now)
        await session.commit()
        rows = (await session.scalars(select(NotificationOutbox).where(
            NotificationOutbox.intake_occurrence_id == occurrence.id
        ))).all()
        assert len(rows) == 2
        assert all(row.status.value == "pending" for row in rows)


@pytest.mark.asyncio
async def test_statistics_count_resolved_intakes_and_ignore_pending(client):
    await client.post("/api/v1/auth/register", json={
        "email": "statistics@example.com", "password": "valid-password-123",
        "timezoneName": "Europe/Moscow",
    })
    now_local = datetime.now(ZoneInfo("Europe/Moscow"))
    local_today = now_local.date().isoformat()
    future_time = (now_local + timedelta(minutes=10)).strftime("%H:%M")
    intake_ids = []

    for name in ("Препарат А", "Препарат Б", "Препарат В"):
        medicine = await client.post("/api/v1/medicines", json={
            "name": name, "quantity": 1, "quantityUnit": "таблетка",
            "times": [future_time], "frequency": "daily", "startDate": local_today,
        })
        assert medicine.status_code == 201, medicine.text
        medicine_id = medicine.json()["id"]
        intakes = await client.get(f"/api/v1/intakes?date={local_today}")
        assert intakes.status_code == 200
        intake_ids.extend(
            item["id"] for item in intakes.json() if item["medicineId"] == medicine_id
        )

    assert len(intake_ids) == 3
    taken = await client.post(f"/api/v1/intakes/{intake_ids[0]}/action", json={"action": "taken"})
    skipped = await client.post(f"/api/v1/intakes/{intake_ids[1]}/action", json={"action": "skipped"})
    assert taken.status_code == 200
    assert skipped.status_code == 200

    response = await client.get("/api/v1/statistics")
    assert response.status_code == 200
    assert response.json() == {
        "total": 2, "taken": 1, "skipped": 1, "missed": 0, "percentage": 50,
    }


@pytest.mark.asyncio
async def test_device_push_subscription_can_be_enabled_and_disabled(client):
    await client.post("/api/v1/auth/register", json={
        "email": "push@example.com", "password": "valid-password-123",
        "timezoneName": "Europe/Moscow",
    })
    payload = {
        "endpoint": "https://push.example/subscription-for-this-device",
        "keys": {"p256dh": "public-encryption-key", "auth": "auth-secret-key"},
        "deviceName": "Test browser",
    }
    created = await client.post("/api/v1/push-subscriptions", json=payload)
    assert created.status_code == 201, created.text
    assert len((await client.get("/api/v1/push-subscriptions")).json()) == 1
    disabled = await client.request("DELETE", "/api/v1/push-subscriptions", json={
        "endpoint": payload["endpoint"],
    })
    assert disabled.status_code == 204
    assert (await client.get("/api/v1/push-subscriptions")).json() == []
