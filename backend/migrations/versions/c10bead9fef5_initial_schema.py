"""Initial schema for the Pill Reminder MVP."""
from alembic import op
import sqlalchemy as sa

revision = "c10bead9fef5"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("timezone_name", sa.String(64), nullable=False),
        sa.Column("scheduling_horizon_through", sa.Date()),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table(
        "medicines",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False), sa.Column("description", sa.Text()),
        sa.Column("grls_record_id", sa.Integer()), sa.Column("registration_number", sa.String(100)),
        sa.Column("trade_name", sa.String(255)), sa.Column("inn_name", sa.String(255)),
        sa.Column("holder_name", sa.String(255)), sa.Column("dosage_forms", sa.Text()),
        sa.Column("package_description", sa.Text()), sa.Column("registry_status", sa.String(100)),
        sa.Column("registry_checked_at", sa.DateTime(timezone=True)), sa.Column("source_updated_at", sa.String(40)),
        sa.Column("strength_amount", sa.Numeric(12, 3)), sa.Column("strength_unit", sa.String(32)),
        sa.Column("intake_quantity", sa.Numeric(12, 3), server_default="1", nullable=False),
        sa.Column("intake_unit", sa.String(32), server_default="таблетка", nullable=False),
        sa.Column("instruction", sa.Text()), sa.Column("color", sa.String(16), server_default="#6A4BB5", nullable=False),
        sa.Column("reminder_before_minutes", sa.Integer(), server_default="15", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_medicines_user_id", "medicines", ["user_id"])
    op.create_index("ix_medicines_grls_record_id", "medicines", ["grls_record_id"])
    op.create_table(
        "push_subscriptions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("endpoint", sa.Text(), nullable=False, unique=True),
        sa.Column("p256dh_key", sa.Text(), nullable=False), sa.Column("auth_key", sa.Text(), nullable=False),
        sa.Column("device_name", sa.String(255)), sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_push_subscriptions_user_id", "push_subscriptions", ["user_id"])
    op.create_table(
        "medication_schedules",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("medicine_id", sa.Uuid(), sa.ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("frequency", sa.Enum("daily", "selected_days", name="schedule_frequency"), nullable=False),
        sa.Column("weekdays", sa.JSON(), nullable=False), sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date()), sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_medication_schedules_medicine_id", "medication_schedules", ["medicine_id"])
    op.create_table(
        "intake_occurrences",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("medicine_id", sa.Uuid(), sa.ForeignKey("medicines.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("schedule_id", sa.Uuid(), sa.ForeignKey("medication_schedules.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False), sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("medicine_name", sa.String(255), nullable=False), sa.Column("intake_quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("intake_unit", sa.String(32), nullable=False), sa.Column("strength_amount", sa.Numeric(12, 3)),
        sa.Column("strength_unit", sa.String(32)),
        sa.Column("status", sa.Enum("pending", "taken", "skipped", "unconfirmed", name="intake_status"), server_default="pending", nullable=False),
        sa.Column("next_notification_at", sa.DateTime(timezone=True)), sa.Column("taken_at", sa.DateTime(timezone=True)),
        sa.Column("resolved_at", sa.DateTime(timezone=True)), sa.Column("notes", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("schedule_id", "scheduled_at", name="uq_intake_schedule_time"),
    )
    for column in ("user_id", "medicine_id", "schedule_id", "scheduled_at", "local_date", "next_notification_at", "status"):
        op.create_index(f"ix_intake_occurrences_{column}", "intake_occurrences", [column])
    op.create_table(
        "schedule_times",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("schedule_id", sa.Uuid(), sa.ForeignKey("medication_schedules.id", ondelete="CASCADE"), nullable=False),
        sa.Column("time_of_day", sa.Time(), nullable=False), sa.UniqueConstraint("schedule_id", "time_of_day"),
    )
    op.create_index("ix_schedule_times_schedule_id", "schedule_times", ["schedule_id"])
    op.create_table(
        "notification_outbox",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("intake_occurrence_id", sa.Uuid(), sa.ForeignKey("intake_occurrences.id", ondelete="CASCADE"), nullable=False),
        sa.Column("push_subscription_id", sa.Uuid(), sa.ForeignKey("push_subscriptions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Enum("pending", "sent", "failed", "cancelled", name="notification_status"), server_default="pending", nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False), sa.Column("last_error", sa.Text()),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("intake_occurrence_id", "push_subscription_id", "scheduled_for", name="uq_notification_delivery"),
    )
    for column in ("intake_occurrence_id", "push_subscription_id", "scheduled_for", "status", "next_attempt_at"):
        op.create_index(f"ix_notification_outbox_{column}", "notification_outbox", [column])


def downgrade() -> None:
    op.drop_table("notification_outbox")
    op.drop_index("ix_schedule_times_schedule_id", table_name="schedule_times")
    op.drop_table("schedule_times")
    for column in ("user_id", "medicine_id", "schedule_id", "scheduled_at", "local_date", "next_notification_at", "status"):
        op.drop_index(f"ix_intake_occurrences_{column}", table_name="intake_occurrences")
    op.drop_table("intake_occurrences")
    op.drop_index("ix_medication_schedules_medicine_id", table_name="medication_schedules")
    op.drop_table("medication_schedules")
    op.drop_index("ix_push_subscriptions_user_id", table_name="push_subscriptions")
    op.drop_table("push_subscriptions")
    op.drop_index("ix_medicines_grls_record_id", table_name="medicines")
    op.drop_index("ix_medicines_user_id", table_name="medicines")
    op.drop_table("medicines")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
