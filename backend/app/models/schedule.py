from datetime import date, datetime, time
from uuid import UUID, uuid4

from sqlalchemy import (
    Date,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    JSON,
    Time,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import ScheduleFrequency


class MedicationSchedule(Base):
    __tablename__ = "medication_schedules"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    medicine_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("medicines.id", ondelete="RESTRICT"),
        unique=True,
        index=True,
    )
    frequency: Mapped[ScheduleFrequency] = mapped_column(
        SqlEnum(
            ScheduleFrequency,
            name="schedule_frequency",
            values_callable=lambda enum_type: [item.value for item in enum_type],
        )
    )
    weekdays: Mapped[list[int]] = mapped_column(JSON, default=list)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    medicine: Mapped["Medicine"] = relationship(back_populates="schedule")
    times: Mapped[list["ScheduleTime"]] = relationship(
        back_populates="schedule", cascade="all, delete-orphan", order_by="ScheduleTime.time_of_day"
    )


class ScheduleTime(Base):
    __tablename__ = "schedule_times"
    __table_args__ = (UniqueConstraint("schedule_id", "time_of_day"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    schedule_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("medication_schedules.id", ondelete="CASCADE"),
        index=True,
    )
    time_of_day: Mapped[time] = mapped_column(Time)

    schedule: Mapped[MedicationSchedule] = relationship(back_populates="times")
