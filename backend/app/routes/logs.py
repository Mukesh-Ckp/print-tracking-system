import csv
import io
from datetime import date as Date
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.deps import get_current_admin
from app.ist_time import format_timestamp_ist
from app.schemas import PrintLogCreate, PrintLogRead

router = APIRouter()


@router.post("/log-print", response_model=PrintLogRead, status_code=201)
def log_print(payload: PrintLogCreate, db: Session = Depends(get_db)):
    """Public: Windows agent posts here (no admin token)."""
    return crud.create_print_log(db, payload)


@router.get("/logs", response_model=list[PrintLogRead])
def list_logs(
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
    limit: int = Query(500, ge=1, le=2000),
):
    return crud.get_logs(db, limit=limit)


@router.get("/logs/filter", response_model=list[PrintLogRead])
def filter_logs(
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
    username: Optional[str] = Query(None, description="Filter by username (partial match)"),
    filter_date: Optional[Date] = Query(None, alias="date", description="Calendar date in IST (Asia/Kolkata)"),
    device: Optional[str] = Query(None, description="Filter by device name (partial match)"),
    limit: int = Query(500, ge=1, le=2000),
):
    return crud.get_logs_filtered(
        db,
        username=username,
        date_filter=filter_date,
        device=device,
        limit=limit,
    )


def _csv_escape_row(row: list[str]) -> list[str]:
    return [s.replace("\r", " ").replace("\n", " ") for s in row]


@router.get("/logs/export")
def export_logs_csv(
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
    username: Optional[str] = Query(None),
    filter_date: Optional[Date] = Query(None, alias="date"),
    device: Optional[str] = Query(None),
    limit: int = Query(5000, ge=1, le=20000),
):
    """Download all matching prints as UTF-8 CSV (opens in Excel)."""
    rows = crud.get_logs_filtered(
        db,
        username=username,
        date_filter=filter_date,
        device=device,
        limit=limit,
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "id",
            "display_username",
            "username_source",
            "device_name",
            "ip_address",
            "printer_name",
            "document_name",
            "print_type",
            "pages",
            "timestamp_utc_iso",
            "timestamp_ist",
        ]
    )
    for r in rows:
        ts = r.timestamp
        utc_iso = ts.isoformat() if isinstance(ts, datetime) else str(ts)
        ist_str = format_timestamp_ist(ts) if isinstance(ts, datetime) else ""
        writer.writerow(
            _csv_escape_row(
                [
                    str(r.id),
                    r.username,
                    r.username_source,
                    r.device_name,
                    r.ip_address,
                    r.printer_name,
                    r.document_name or "",
                    r.print_type or "",
                    str(r.pages),
                    utc_iso,
                    ist_str,
                ]
            )
        )
    content = "\ufeff" + buf.getvalue()
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="print_logs.csv"',
        },
    )
