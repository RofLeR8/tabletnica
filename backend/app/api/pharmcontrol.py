import httpx
from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_current_user
from app.integrations.pharmcontrol import fetch_json, get_pharmcontrol_client
from app.models import User
from app.schemas.pharmcontrol import DrugSuggestionsResponse, GRLSRecordsResponse

router = APIRouter(prefix="/pharmcontrol", tags=["pharmcontrol"])
ACTIVE_REGISTRY_STATUSES = {
    "действующий",
    "изменённый",
    "выдано по правилам еаэс",
    "действует на подтверждении государственной регистрации",
}


@router.get("/drug-suggestions", response_model=DrugSuggestionsResponse)
async def drug_suggestions(
    q: str = Query(min_length=2, max_length=120),
    limit: int = Query(default=10, ge=1, le=20),
    _: User = Depends(get_current_user),
    client: httpx.AsyncClient = Depends(get_pharmcontrol_client),
) -> DrugSuggestionsResponse:
    payload = await fetch_json(client, "/drug-suggestions", {"q": q.strip(), "limit": limit})
    return DrugSuggestionsResponse.model_validate(payload)


@router.get("/grls-records", response_model=GRLSRecordsResponse)
async def grls_records(
    q: str = Query(min_length=2, max_length=160),
    limit: int = Query(default=20, ge=1, le=50),
    registry_status: str | None = Query(default=None, alias="status", max_length=100),
    active_only: bool = Query(default=False),
    _: User = Depends(get_current_user),
    client: httpx.AsyncClient = Depends(get_pharmcontrol_client),
) -> GRLSRecordsResponse:
    params: dict[str, str | int] = {"q": q.strip(), "limit": limit}
    if registry_status:
        params["status"] = registry_status
    elif active_only:
        params["status"] = "Действующий"
    payload = await fetch_json(client, "/grls-records", params)
    if active_only:
        items = payload.get("items", [])
        if isinstance(items, list):
            payload["items"] = [
                item for item in items
                if isinstance(item, dict)
                and str(item.get("status", "")).strip().casefold() in ACTIVE_REGISTRY_STATUSES
            ]
    return GRLSRecordsResponse.model_validate(payload)
