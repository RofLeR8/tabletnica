import httpx
from fastapi import HTTPException, Request, status


def get_pharmcontrol_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.pharmcontrol_client


async def fetch_json(
    client: httpx.AsyncClient,
    path: str,
    params: dict[str, str | int],
) -> dict:
    try:
        response = await client.get(path.lstrip("/"), params=params)
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict):
            raise ValueError("PharmControl вернул неожиданный формат")
        return result
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Сервис PharmControl временно недоступен",
        ) from error
