import httpx
import pytest

from app.integrations.pharmcontrol import get_pharmcontrol_client
from app.main import app


@pytest.mark.asyncio
async def test_selected_registry_record_is_verified_and_saved(client):
    await client.post("/api/v1/auth/register", json={
        "email": "grls@example.com", "password": "valid-password-123",
        "timezoneName": "Europe/Moscow",
    })
    record = {
        "id": 87321,
        "status": "Действующий",
        "registration_number": "ЛП-000001",
        "holder": {"name": "ТестФарм", "country": "Россия"},
        "trade_name": "Тестол",
        "inn_name": "Тестовое вещество",
        "dosage_forms": "таблетки, 10 мг, упаковка 20 шт.",
        "source_updated_at": "2026-12-10 00:00:00",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/grls-records")
        assert request.url.params["limit"] == "50"
        return httpx.Response(200, json={
            "generated_at": "2026-12-12T10:00:00+03:00",
            "query": request.url.params["q"],
            "limit": 50,
            "status": "",
            "items": [record],
        })

    external = httpx.AsyncClient(
        base_url="https://www.pharmcontrol.ru/api",
        transport=httpx.MockTransport(handler),
    )
    app.dependency_overrides[get_pharmcontrol_client] = lambda: external
    try:
        result = await client.post("/api/v1/medicines", json={
            "name": "Тестол", "grlsRecordId": 87321,
            "tradeName": "Тестол", "dosage": 10, "dosageUnit": "мг",
            "quantity": 1, "quantityUnit": "таблетка", "times": ["09:00"],
            "frequency": "daily", "startDate": "2026-12-12",
        })
        assert result.status_code == 201, result.text
        data = result.json()
        assert data["registryState"] == "active"
        assert data["registryStatus"] == "Действующий"
        assert data["dosageForms"] == record["dosage_forms"]
        assert data["registrationNumber"] == record["registration_number"]
    finally:
        app.dependency_overrides.pop(get_pharmcontrol_client, None)
        await external.aclose()


@pytest.mark.asyncio
async def test_active_only_registry_search_filters_inactive_records(client):
    await client.post("/api/v1/auth/register", json={
        "email": "active-search@example.com", "password": "valid-password-123",
        "timezoneName": "Europe/Moscow",
    })
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["status"] == "Действующий"
        base = {"registration_number": "ЛП-0001", "holder": {}, "trade_name": "Тест", "inn_name": "Тест", "dosage_forms": "таблетки"}
        return httpx.Response(200, json={
            "generated_at": "2026-12-12T10:00:00+03:00", "query": "тест", "limit": 20,
            "status": "Действующий", "items": [
                {**base, "id": 1, "status": "Действующий"},
                {**base, "id": 2, "status": "Истёкший"},
            ],
        })
    external = httpx.AsyncClient(base_url="https://www.pharmcontrol.ru/api", transport=httpx.MockTransport(handler))
    app.dependency_overrides[get_pharmcontrol_client] = lambda: external
    try:
        response = await client.get("/api/v1/pharmcontrol/grls-records?q=тест&active_only=true")
        assert response.status_code == 200, response.text
        assert [item["id"] for item in response.json()["items"]] == [1]
    finally:
        app.dependency_overrides.pop(get_pharmcontrol_client, None)
        await external.aclose()
