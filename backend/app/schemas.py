from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.constants import DEFAULT_PRINT_TYPE, PRINT_TYPE_OPTIONS


class PrintLogCreate(BaseModel):
    username: str = Field(..., min_length=1, max_length=255)
    device_name: str = Field(..., min_length=1, max_length=255)
    ip_address: str = Field(default="", max_length=64)
    printer_name: str = Field(..., min_length=1, max_length=512)
    document_name: str = Field(default="", max_length=1024)
    pages: int = Field(..., ge=0)
    print_type: str = Field(default=DEFAULT_PRINT_TYPE, max_length=255)
    timestamp: Optional[datetime] = None

    @field_validator("print_type", mode="before")
    @classmethod
    def validate_print_type(cls, v):
        if v is None or (isinstance(v, str) and not v.strip()):
            return DEFAULT_PRINT_TYPE
        s = str(v).strip()
        if s not in PRINT_TYPE_OPTIONS:
            return DEFAULT_PRINT_TYPE
        return s

    @field_validator("pages", mode="before")
    @classmethod
    def pages_must_be_int(cls, v):
        if isinstance(v, bool):
            raise TypeError("pages must be an integer")
        if isinstance(v, int):
            return v
        if isinstance(v, float) and v.is_integer():
            return int(v)
        if isinstance(v, str) and v.strip().lstrip("-").isdigit():
            return int(v)
        raise TypeError("pages must be an integer")


class PrintLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    username_source: str
    device_name: str
    ip_address: str
    printer_name: str
    print_type: str
    pages: int
    timestamp: datetime


class UserAliasUpdate(BaseModel):
    source_username: str = Field(..., min_length=1, max_length=255)
    display_name: str = Field(..., min_length=1, max_length=255)


class UserQuotaUpdate(BaseModel):
    source_username: str = Field(..., min_length=1, max_length=255)
    monthly_page_limit: Optional[int] = Field(default=None)

    @field_validator("monthly_page_limit")
    @classmethod
    def quota_range(cls, v: Optional[int]) -> Optional[int]:
        if v is None:
            return v
        if v < 1 or v > 1_000_000:
            raise ValueError("monthly_page_limit must be between 1 and 1000000")
        return v


class UserQuotaRead(BaseModel):
    source_username: str
    monthly_page_limit: Optional[int]


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    message: str
    created_at: datetime
