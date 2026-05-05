"""India (IST) calendar boundaries for filters and monthly quotas."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def ist_month_start(now_utc: datetime | None = None) -> datetime:
    """First instant of the current calendar month in IST, as timezone-aware datetime."""
    if now_utc is None:
        now_utc = datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    now_ist = now_utc.astimezone(IST)
    return now_ist.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def ist_calendar_day_bounds(d: date) -> tuple[datetime, datetime]:
    """Interpret *d* as a civil calendar day in IST; return [start, end) for querying UTC timestamps."""
    start = datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=IST)
    end = start + timedelta(days=1)
    return start, end


def format_timestamp_ist(ts: datetime) -> str:
    """dd-mm-yyyy 24h time + IST label for CSV / logs."""
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    local = ts.astimezone(IST)
    return local.strftime("%d-%m-%Y %H:%M:%S IST")
