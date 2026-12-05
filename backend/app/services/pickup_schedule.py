"""Campus-local pickup date/time validation and timestamp construction."""
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("Asia/Kolkata")


def campus_now(now: datetime | None = None) -> datetime:
    if now is None:
        return datetime.now(LOCAL_TZ)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Current timestamp must be timezone-aware")
    return now.astimezone(LOCAL_TZ)


def local_pickup_datetime(pickup_date: date, pickup_time: time) -> datetime:
    if pickup_time.tzinfo is not None and pickup_time.utcoffset() is not None:
        raise ValueError("Pickup times must be campus local time without an offset")
    return datetime.combine(pickup_date, pickup_time.replace(tzinfo=None)).replace(tzinfo=LOCAL_TZ)


def pickup_window_datetimes(pickup_date: date | None, start_time: time, end_time: time) -> tuple[datetime, datetime] | None:
    if pickup_date is None:
        return None
    if start_time >= end_time:
        raise ValueError("pickup_start_time must precede pickup_end_time; overnight pickup is not supported")
    return local_pickup_datetime(pickup_date, start_time), local_pickup_datetime(pickup_date, end_time)


def validate_pickup_schedule(pickup_date: date | None, start_time: time, end_time: time,
                             now: datetime | None = None) -> None:
    if start_time.tzinfo is not None and start_time.utcoffset() is not None:
        raise ValueError("pickup_start_time must use campus local time without an offset")
    if end_time.tzinfo is not None and end_time.utcoffset() is not None:
        raise ValueError("pickup_end_time must use campus local time without an offset")
    if start_time >= end_time:
        raise ValueError("pickup_start_time must precede pickup_end_time; overnight pickup is not supported")
    if pickup_date is None:
        return
    local_now = campus_now(now)
    if pickup_date < local_now.date():
        raise ValueError("pickup_date must be today or a future date in Asia/Kolkata")
    _, deadline = pickup_window_datetimes(pickup_date, start_time, end_time)
    if deadline <= local_now:
        raise ValueError("pickup window has already expired in Asia/Kolkata")


def pickup_deadline_expired(pickup_date: date | None, end_time: time, now: datetime | None = None) -> bool:
    if pickup_date is None:
        return False
    local_now = campus_now(now)
    return local_pickup_datetime(pickup_date, end_time) <= local_now
