import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import get_settings

router = APIRouter(tags=["auth"])


def _consteq_str(a: str, b: str) -> bool:
    """Timing-safe compare for unequal-length strings (compare_digest requires same length)."""
    da = hashlib.sha256(a.encode("utf-8")).digest()
    db = hashlib.sha256(b.encode("utf-8")).digest()
    return secrets.compare_digest(da, db)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=128)
    password: str = Field(..., min_length=1, max_length=256)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@router.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest):
    settings = get_settings()
    if not _consteq_str(body.username, settings.admin_username):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    if not _consteq_str(body.password, settings.admin_password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    token = jwt.encode(
        {"sub": settings.admin_username, "exp": exp},
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    return TokenResponse(access_token=token)
