from enum import Enum


class ScheduleFrequency(str, Enum):
    DAILY = "daily"
    SELECTED_DAYS = "selected_days"


class IntakeStatus(str, Enum):
    PENDING = "pending"
    TAKEN = "taken"
    SKIPPED = "skipped"
    UNCONFIRMED = "unconfirmed"


class NotificationStatus(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    CANCELLED = "cancelled"
