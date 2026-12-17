from datetime import date, time

from app.services.scheduling import occurrence_datetime, weekday_for_schedule


def test_occurrence_uses_account_timezone():
    result = occurrence_datetime(date(2026, 12, 12), time(9, 0), "Europe/Moscow")
    assert result.isoformat() == "2026-12-12T06:00:00+00:00"


def test_weekday_is_sunday_zero_for_frontend_consistency():
    assert weekday_for_schedule(date(2026, 12, 13)) == 0
    assert weekday_for_schedule(date(2026, 12, 14)) == 1
