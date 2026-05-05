"""Add new columns to existing print_logs (SQLite / PostgreSQL)."""

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.constants import DEFAULT_PRINT_TYPE


def apply_print_log_migrations(engine: Engine) -> None:
    insp = inspect(engine)
    if "print_logs" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("print_logs")}
    stmts_add: list[str] = []
    if "username_source" not in cols:
        stmts_add.append("ALTER TABLE print_logs ADD COLUMN username_source VARCHAR(255)")
    if "print_type" not in cols:
        stmts_add.append("ALTER TABLE print_logs ADD COLUMN print_type VARCHAR(255)")

    if not stmts_add:
        return

    with engine.begin() as conn:
        for s in stmts_add:
            conn.execute(text(s))
        conn.execute(
            text(
                "UPDATE print_logs SET username_source = lower(trim(username)) "
                "WHERE username_source IS NULL OR username_source = ''"
            )
        )
        conn.execute(
            text("UPDATE print_logs SET print_type = :pt WHERE print_type IS NULL OR trim(print_type) = ''"),
            {"pt": DEFAULT_PRINT_TYPE},
        )
