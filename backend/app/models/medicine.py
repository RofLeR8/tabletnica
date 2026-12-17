from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Medicine(Base):
    __tablename__ = "medicines"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    # Identity and optional GRLS link. Registry values are snapshots for display and refresh.
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    grls_record_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    registration_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    trade_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    inn_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    holder_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dosage_forms: Mapped[str | None] = mapped_column(Text, nullable=True)
    package_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    registry_status: Mapped[str | None] = mapped_column(String(100), nullable=True)
    registry_checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source_updated_at: Mapped[str | None] = mapped_column(String(40), nullable=True)

    # Product strength and amount used in one intake are intentionally separate.
    strength_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    strength_unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    intake_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=1)
    intake_unit: Mapped[str] = mapped_column(String(32), default="таблетка")
    instruction: Mapped[str | None] = mapped_column(Text, nullable=True)
    color: Mapped[str] = mapped_column(String(16), default="#6A4BB5")

    reminder_before_minutes: Mapped[int] = mapped_column(Integer, default=15, server_default="15")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    schedule: Mapped["MedicationSchedule | None"] = relationship(
        back_populates="medicine", uselist=False, cascade="all, delete-orphan"
    )
