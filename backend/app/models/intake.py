from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Date,
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.enums import IntakeStatus


class IntakeOccurrence(Base):
    __tablename__ = "intake_occurrences"
    __table_args__ = (
        UniqueConstraint("schedule_id", "scheduled_at", name="uq_intake_schedule_time"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    medicine_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medicines.id", ondelete="RESTRICT"), index=True
    )
    schedule_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("medication_schedules.id", ondelete="RESTRICT"), index=True
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    local_date: Mapped[date] = mapped_column(Date, index=True)
    medicine_name: Mapped[str] = mapped_column(String(255))
    intake_quantity: Mapped[float] = mapped_column(Numeric(12, 3))
    intake_unit: Mapped[str] = mapped_column(String(32))
    strength_amount: Mapped[float | None] = mapped_column(Numeric(12, 3), nullable=True)
    strength_unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[IntakeStatus] = mapped_column(
        SqlEnum(
            IntakeStatus,
            name="intake_status",
            values_callable=lambda enum_type: [item.value for item in enum_type],
        ),
        default=IntakeStatus.PENDING,
        server_default=IntakeStatus.PENDING.value,
        index=True,
    )
    next_notification_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    medicine: Mapped["Medicine"] = relationship()
    notifications: Mapped[list["NotificationOutbox"]] = relationship(
        back_populates="intake", cascade="all, delete-orphan"
    )
