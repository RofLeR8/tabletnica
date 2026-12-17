from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.config import get_settings
from app.db import get_db_session
from app.models import PushSubscription, User
from app.schemas.push import PushSubscriptionCreate, PushSubscriptionRead
from app.schemas.base import ApiModel

router = APIRouter(tags=["push"])


class PushSubscriptionDelete(ApiModel):
    endpoint: str


@router.get("/push/vapid-public-key")
async def vapid_public_key(_: User = Depends(get_current_user)) -> dict[str, str | None]:
    return {"publicKey": get_settings().vapid_public_key}


@router.get("/push-subscriptions", response_model=list[PushSubscriptionRead])
async def list_subscriptions(
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db_session)
) -> list[PushSubscriptionRead]:
    rows = (await session.scalars(select(PushSubscription).where(
        PushSubscription.user_id == user.id, PushSubscription.is_active.is_(True)
    ))).all()
    return [PushSubscriptionRead(id=row.id, device_name=row.device_name,
                                 created_at=row.created_at.isoformat()) for row in rows]


@router.post("/push-subscriptions", response_model=PushSubscriptionRead,
             status_code=status.HTTP_201_CREATED)
async def create_subscription(
    payload: PushSubscriptionCreate,
    user: User = Depends(get_current_user), session: AsyncSession = Depends(get_db_session),
) -> PushSubscriptionRead:
    row = await session.scalar(select(PushSubscription).where(
        PushSubscription.endpoint == payload.endpoint
    ))
    if row is not None and row.user_id != user.id:
        raise HTTPException(status_code=409, detail="Подписка уже используется")
    if row is None:
        row = PushSubscription(user_id=user.id, endpoint=payload.endpoint,
                               p256dh_key=payload.keys.p256dh, auth_key=payload.keys.auth,
                               device_name=payload.device_name)
        session.add(row)
    else:
        # A browser subscription belongs to the account currently signed in on this device.
        row.user_id = user.id
        row.p256dh_key = payload.keys.p256dh
        row.auth_key = payload.keys.auth
        row.device_name = payload.device_name
        row.is_active = True
        row.last_seen_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(row)
    return PushSubscriptionRead(id=row.id, device_name=row.device_name,
                               created_at=row.created_at.isoformat())


@router.delete("/push-subscriptions/{subscription_id}", status_code=204)
async def delete_subscription(
    subscription_id: UUID, user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    row = await session.scalar(select(PushSubscription).where(
        PushSubscription.id == subscription_id, PushSubscription.user_id == user.id
    ))
    if row is not None:
        row.is_active = False
        await session.commit()
    return Response(status_code=204)


@router.delete("/push-subscriptions", status_code=204)
async def delete_current_subscription(
    payload: PushSubscriptionDelete,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    row = await session.scalar(select(PushSubscription).where(
        PushSubscription.endpoint == payload.endpoint,
        PushSubscription.user_id == user.id,
    ))
    if row is not None:
        row.is_active = False
        await session.commit()
    return Response(status_code=204)
