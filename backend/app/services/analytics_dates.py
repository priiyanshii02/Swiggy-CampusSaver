"""Local-calendar analytics range validation and time grouping."""
from datetime import date, datetime, time, timedelta, timezone

from app.services.pickup_schedule import LOCAL_TZ, campus_now

DEFAULT_RANGE_DAYS = 30
MAX_RANGE_DAYS = 366
GROUPINGS = {"daily", "weekly", "monthly"}


def analytics_date_range(start_date: date | None = None, end_date: date | None = None,
                         *, now: datetime | None = None) -> tuple[date, date, datetime, datetime]:
    local_today = campus_now(now).date()
    end = end_date or local_today
    start = start_date or (end - timedelta(days=DEFAULT_RANGE_DAYS - 1))
    if start > end:
        raise ValueError("start_date must be on or before end_date")
    if (end - start).days + 1 > MAX_RANGE_DAYS:
        raise ValueError(f"date range cannot exceed {MAX_RANGE_DAYS} calendar days")
    begin_at = datetime.combine(start, time.min, LOCAL_TZ).astimezone(timezone.utc)
    end_exclusive = datetime.combine(end + timedelta(days=1), time.min, LOCAL_TZ).astimezone(timezone.utc)
    return start, end, begin_at, end_exclusive


def validate_grouping(group_by: str) -> str:
    if group_by not in GROUPINGS:
        raise ValueError("group_by must be daily, weekly, or monthly")
    return group_by


def local_period(timestamp: datetime, group_by: str) -> date:
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        # SQLite returns timezone-naive values for timezone-aware columns.
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    local_day = timestamp.astimezone(LOCAL_TZ).date()
    if group_by == "weekly":
        return local_day - timedelta(days=local_day.weekday())
    if group_by == "monthly":
        return local_day.replace(day=1)
    return local_day
