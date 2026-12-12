"""SQLAlchemy 2.0 ORM 模型 + 不变量（部分唯一索引 / reported_at 不可变）。"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    Boolean,
    DateTime,
    Index,
    Integer,
    String,
    event,
    inspect,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

__all__ = [
    "Base",
    "ReportRecord",
    "ImmutableReportedAtError",
    "ACTIVE_KEY_INDEX_NAME",
    "SQLITE_GUARD_DDL",
    "install_sqlite_guards",
]

ACTIVE_KEY_INDEX_NAME = "uq_report_record_active_key"


class Base(DeclarativeBase):
    pass


class ImmutableReportedAtError(RuntimeError):
    """ORM 层拒绝：reported_at 只允许在 INSERT 时写一次。"""


class ReportRecord(Base):
    """报备单。同一 (org_id, site_id, customer_key) 至多一条 is_active=true。"""

    __tablename__ = "report_record"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[str] = mapped_column(String(64), nullable=False)
    site_id: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_key: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_name_raw: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_name_norm: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reported_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.timezone.utc),
    )

    __table_args__ = (
        # 真·部分唯一索引：仅对 is_active=1 的行生效
        Index(
            ACTIVE_KEY_INDEX_NAME,
            "org_id",
            "site_id",
            "customer_key",
            unique=True,
            sqlite_where=text("is_active = 1"),
            postgresql_where=text("is_active"),
        ),
    )

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        return (
            f"<ReportRecord id={self.id} key={self.customer_key!r} "
            f"active={self.is_active} reported_at={self.reported_at!r}>"
        )


# ---------------------------------------------------------------- ORM 层不变量
@event.listens_for(Session, "before_flush")
def _reject_reported_at_mutation(session: Session, _flush_ctx, _instances) -> None:
    """ORM 层：任何把已持久化对象的 reported_at 改掉的 flush 都直接拒绝。"""
    for obj in session.dirty:
        if not isinstance(obj, ReportRecord):
            continue
        state = inspect(obj)
        if state.transient or state.pending:
            continue
        if state.attrs.reported_at.history.has_changes():
            raise ImmutableReportedAtError(
                "report_record.reported_at is immutable: "
                "it may only be written once on INSERT"
            )


# ------------------------------------------------------------- 数据库层不变量
# SQLite 没有存储过程，用 BEFORE UPDATE OF 触发器实现同一约束。
SQLITE_GUARD_DDL: tuple[str, ...] = (
    """
    CREATE TRIGGER IF NOT EXISTS trg_report_record_reported_at_immutable
    BEFORE UPDATE OF reported_at ON report_record
    FOR EACH ROW
    WHEN NEW.reported_at IS NOT OLD.reported_at
    BEGIN
        SELECT RAISE(ABORT, 'report_record.reported_at is immutable');
    END
    """,
)


def install_sqlite_guards(engine) -> None:
    """在 SQLite 库上安装数据库级触发器（幂等）。"""
    with engine.begin() as conn:
        for ddl in SQLITE_GUARD_DDL:
            conn.exec_driver_sql(ddl)
