from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.deps import get_current_admin
from app.schemas import (
    NotificationRead,
    UserAliasUpdate,
    UserQuotaRead,
    UserQuotaUpdate,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/user-alias", response_model=dict)
def set_user_alias(
    payload: UserAliasUpdate,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    crud.upsert_user_alias(db, payload)
    return {"ok": True}


@router.post("/user-quota", response_model=UserQuotaRead)
def set_user_quota(
    payload: UserQuotaUpdate,
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
):
    key = payload.source_username.strip().lower()
    row = crud.upsert_user_quota(db, payload)
    if row is None:
        return UserQuotaRead(source_username=key, monthly_page_limit=None)
    return UserQuotaRead(
        source_username=row.source_username,
        monthly_page_limit=row.monthly_page_limit,
    )


@router.get("/quotas", response_model=list[UserQuotaRead])
def get_quotas(db: Session = Depends(get_db), _: str = Depends(get_current_admin)):
    rows = crud.list_quotas(db)
    return [
        UserQuotaRead(source_username=r.source_username, monthly_page_limit=r.monthly_page_limit)
        for r in rows
    ]


@router.get("/monthly-usage")
def monthly_usage(db: Session = Depends(get_db), _: str = Depends(get_current_admin)):
    return crud.monthly_pages_by_user(db)


@router.get("/notifications", response_model=list[NotificationRead])
def get_notifications(
    db: Session = Depends(get_db),
    _: str = Depends(get_current_admin),
    limit: int = Query(30, ge=1, le=100),
    after_id: Optional[int] = Query(None, description="Only notifications with id greater than this (for polling)"),
):
    rows = list(crud.list_notifications(db, limit=min(200, max(limit * 4, 50))))
    out = [NotificationRead(id=r.id, message=r.message, created_at=r.created_at) for r in rows]
    if after_id is not None:
        out = [n for n in out if n.id > after_id]
    return out[:limit]
