from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.models.enums import IntakeStatus
from app.schemas.base import ApiModel


class IntakeRead(ApiModel):
    id: UUID
    medicine_id: UUID
    medicine_name: str
    intake_quantity: Decimal
    intake_unit: str
    strength_amount: Decimal | None
    strength_unit: str | None
    scheduled_time: str
    local_date: date
    taken_at: str | None
    resolved_at: str | None
    next_notification_at: str | None
    status: IntakeStatus
    notes: str | None


class IntakeStatisticsRead(ApiModel):
    total: int
    taken: int
    skipped: int
    missed: int
    percentage: int


class IntakeActionRequest(ApiModel):
    action: Literal["taken", "skipped", "snooze"]
    delay_minutes: int | None = Field(default=None, ge=1, le=1440)

    @model_validator(mode="after")
    def validate_delay(self) -> "IntakeActionRequest":
        if self.action == "snooze" and self.delay_minutes is None:
            raise ValueError("Для откладывания укажите задержку в минутах")
        if self.action != "snooze" and self.delay_minutes is not None:
            raise ValueError("Задержка используется только для действия snooze")
        return self


class IntakeCorrectionRequest(ApiModel):
    status: Literal["taken", "skipped"]
