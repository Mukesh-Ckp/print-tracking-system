from datetime import date, datetime, timezone
from typing import Optional, Sequence

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.constants import DEFAULT_PRINT_TYPE, PRINT_TYPE_OPTIONS
from app.ist_time import ist_calendar_day_bounds, ist_month_start
from app.models import ActivityNotification, PrintLog, UserAlias, UserQuota
from app.schemas import PrintLogCreate, UserAliasUpdate, UserQuotaUpdate


def _normalize_source(username: str) -> str:
    return username.strip().lower()


def _resolve_display_name(db: Session, source_key: str, original_username: str) -> str:
    alias = db.get(UserAlias, source_key)
    if alias:
        return alias.display_name
    return original_username.strip()


def sum_pages_this_month(db: Session, source_key: str) -> int:
    start = ist_month_start()
    stmt = select(func.coalesce(func.sum(PrintLog.pages), 0)).where(
        PrintLog.username_source == source_key,
        PrintLog.timestamp >= start,
    )
    v = db.scalar(stmt)
    return int(v or 0)


def create_print_log(db: Session, payload: PrintLogCreate) -> PrintLog:
    source_key = _normalize_source(payload.username)
    display = _resolve_display_name(db, source_key, payload.username)
    pt = payload.print_type.strip()
    if pt not in PRINT_TYPE_OPTIONS:
        pt = DEFAULT_PRINT_TYPE

    ts = payload.timestamp
    row = PrintLog(
        username_source=source_key,
        username=display,
        device_name=payload.device_name,
        ip_address=payload.ip_address or "",
        printer_name=payload.printer_name,
        document_name=(payload.document_name or "")[:1024],
        print_type=pt,
        pages=payload.pages,
    )
    if ts is not None:
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        row.timestamp = ts

    before = sum_pages_this_month(db, source_key)
    db.add(row)
    db.flush()

    after_total = before + payload.pages
    quota_row = db.get(UserQuota, source_key)
    limit = quota_row.monthly_page_limit if quota_row else None

    short_printer = payload.printer_name[:48] + ("…" if len(payload.printer_name) > 48 else "")
    db.add(
        ActivityNotification(
            message=f"Print: {display} — {payload.pages} page(s) · {short_printer}",
        )
    )

    if limit is not None and after_total > limit:
        db.add(
            ActivityNotification(
                message=(
                    f"Quota: {display} exceeded monthly limit ({limit} pages; "
                    f"this month: {after_total} pages)."
                ),
            )
        )

    db.commit()
    db.refresh(row)
    return row


def get_logs(db: Session, limit: int = 500) -> Sequence[PrintLog]:
    stmt = select(PrintLog).order_by(PrintLog.timestamp.desc()).limit(limit)
    return db.scalars(stmt).all()


def get_logs_filtered(
    db: Session,
    *,
    username: Optional[str] = None,
    date_filter: Optional[date] = None,
    device: Optional[str] = None,
    limit: int = 500,
) -> Sequence[PrintLog]:
    stmt = select(PrintLog)
    if username:
        u = f"%{username}%"
        stmt = stmt.where(
            or_(
                PrintLog.username.ilike(u),
                PrintLog.username_source.ilike(u),
                PrintLog.printer_name.ilike(u),
                PrintLog.document_name.ilike(u),
                PrintLog.device_name.ilike(u),
            )
        )
    if device:
        stmt = stmt.where(PrintLog.device_name.ilike(f"%{device}%"))
    if date_filter:
        day_start, day_end = ist_calendar_day_bounds(date_filter)
        stmt = stmt.where(PrintLog.timestamp >= day_start, PrintLog.timestamp < day_end)
    stmt = stmt.order_by(PrintLog.timestamp.desc()).limit(limit)
    return db.scalars(stmt).all()


def upsert_user_alias(db: Session, payload: UserAliasUpdate) -> UserAlias:
    key = _normalize_source(payload.source_username)
    name = payload.display_name.strip()
    row = db.get(UserAlias, key)
    if row:
        row.display_name = name
    else:
        row = UserAlias(source_username=key, display_name=name)
        db.add(row)
    db.execute(update(PrintLog).where(PrintLog.username_source == key).values(username=name))
    db.commit()
    db.refresh(row)
    return row


def upsert_user_quota(db: Session, payload: UserQuotaUpdate) -> UserQuota | None:
    key = _normalize_source(payload.source_username)
    row = db.get(UserQuota, key)
    limit_val = payload.monthly_page_limit
    if limit_val is None:
        if row:
            db.delete(row)
        db.commit()
        return None
    if row:
        row.monthly_page_limit = limit_val
    else:
        row = UserQuota(source_username=key, monthly_page_limit=limit_val)
        db.add(row)
    db.commit()
    db.refresh(row)
    return row


def list_quotas(db: Session) -> Sequence[UserQuota]:
    return db.scalars(select(UserQuota).order_by(UserQuota.source_username)).all()


def monthly_pages_by_user(db: Session) -> dict[str, int]:
    start = ist_month_start()
    stmt = (
        select(PrintLog.username_source, func.coalesce(func.sum(PrintLog.pages), 0))
        .where(PrintLog.timestamp >= start)
        .group_by(PrintLog.username_source)
    )
    out: dict[str, int] = {}
    for row in db.execute(stmt).all():
        out[str(row[0])] = int(row[1])
    return out


def list_notifications(db: Session, limit: int = 40) -> Sequence[ActivityNotification]:
    stmt = (
        select(ActivityNotification)
        .order_by(ActivityNotification.id.desc())
        .limit(min(limit, 200))
    )
    return db.scalars(stmt).all()
