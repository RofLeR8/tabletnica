from datetime import date, time
from decimal import Decimal
from uuid import UUID

from pydantic import Field, model_validator

from app.models.enums import ScheduleFrequency
from app.schemas.base import ApiModel


class MedicineCreate(ApiModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = ""
    dosage: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=3)
    dosage_unit: str | None = Field(default=None, max_length=32)
    quantity: Decimal = Field(default=Decimal("1"), gt=0, max_digits=12, decimal_places=3)
    quantity_unit: str = Field(default="таблетка", min_length=1, max_length=32)
    instruction: str = ""
    color: str = Field(default="#6A4BB5", pattern=r"^#[0-9A-Fa-f]{6}$")
    reminder_before: int = Field(default=15, ge=0, le=1440)
    grls_record_id: int | None = None
    registration_number: str | None = Field(default=None, max_length=100)
    trade_name: str | None = Field(default=None, max_length=255)
    inn_name: str | None = Field(default=None, max_length=255)
    manufacturer: str | None = Field(default=None, max_length=255)
    dosage_forms: str | None = None
    package_description: str | None = None
    registry_status: str | None = Field(default=None, max_length=100)
    registry_checked_at: str | None = None
    source_updated_at: str | None = Field(default=None, max_length=40)
    times: list[time] = Field(min_length=1, max_length=8)
    frequency: ScheduleFrequency
    specific_days: list[int] = Field(default_factory=list)
    start_date: date
    end_date: date | None = None

    @model_validator(mode="after")
    def validate_schedule(self) -> "MedicineCreate":
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("Дата окончания курса должна быть не раньше даты начала")
        if self.frequency == ScheduleFrequency.SELECTED_DAYS and not self.specific_days:
            raise ValueError("Для расписания по дням недели выберите хотя бы один день")
        if len(set(self.specific_days)) != len(self.specific_days):
            raise ValueError("Дни недели не должны повторяться")
        if any(day < 0 or day > 6 for day in self.specific_days):
            raise ValueError("День недели должен быть числом от 0 до 6")
        if len(set(self.times)) != len(self.times):
            raise ValueError("Время приёма не должно повторяться")
        return self


class MedicineRead(ApiModel):
    id: UUID
    name: str
    description: str
    dosage: Decimal | None
    dosage_unit: str | None
    quantity: Decimal
    quantity_unit: str
    instruction: str
    color: str
    times: list[str]
    frequency: ScheduleFrequency
    specific_days: list[int]
    start_date: date
    end_date: date | None
    reminder_before: int
    is_active: bool
    created_at: str
    updated_at: str
    grls_record_id: int | None
    registration_number: str | None
    trade_name: str | None
    inn_name: str | None
    manufacturer: str | None
    dosage_forms: str | None
    package_description: str | None
    registry_status: str | None
    registry_state: str
    registry_checked_at: str | None
    source_updated_at: str | None

