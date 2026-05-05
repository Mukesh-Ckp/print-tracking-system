from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class UserAlias(Base):
    """Maps normalized Windows username (lowercase) to admin display name."""

    __tablename__ = "user_aliases"

    source_username: Mapped[str] = mapped_column(String(255), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)


class UserQuota(Base):
    """Monthly page limit per user (source_username key, lowercase). Null limit = unlimited."""

    __tablename__ = "user_quotas"

    source_username: Mapped[str] = mapped_column(String(255), primary_key=True)
    monthly_page_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ActivityNotification(Base):
    __tablename__ = "activity_notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )


class PrintLog(Base):
    __tablename__ = "print_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username_source: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    device_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    ip_address: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    printer_name: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    document_name: Mapped[str] = mapped_column(String(1024), nullable=False, default="")
    print_type: Mapped[str] = mapped_column(String(255), nullable=False, default="Monochrome, Single-Sided (Simplex)")
    pages: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )
