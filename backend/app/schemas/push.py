from uuid import UUID

from pydantic import Field

from app.schemas.base import ApiModel


class PushKeys(ApiModel):
    p256dh: str = Field(min_length=8, max_length=512)
    auth: str = Field(min_length=8, max_length=256)


class PushSubscriptionCreate(ApiModel):
    endpoint: str = Field(min_length=20, max_length=2048)
    keys: PushKeys
    device_name: str | None = Field(default=None, max_length=255)


class PushSubscriptionRead(ApiModel):
    id: UUID
    device_name: str | None
    created_at: str

