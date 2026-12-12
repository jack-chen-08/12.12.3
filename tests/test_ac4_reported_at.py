"""AC4：reported_at 只在 INSERT 时写入一次；UPDATE 修改必须被拒（ORM 层 + DB 层）。"""

from __future__ import annotations

import datetime as dt

import pytest
from sqlalchemy import text, update
from sqlalchemy.exc import IntegrityError

from app.db import make_session_factory
from app.models import ImmutableReportedAtError, ReportRecord
from app.repo import create_report_record

T0 = dt.datetime(2026, 2, 1, 8, 30, 0, tzinfo=dt.timezone.utc)
T1 = dt.datetime(2026, 3, 1, 8, 30, 0, tzinfo=dt.timezone.utc)


def _seed(session) -> ReportRecord:
    rec = create_report_record(
        session,
        org_id="org-9",
        site_id="site-z",
        customer_name_raw="康泰生物医药（上海）有限公司",
        reported_at=T0,
    )
    session.commit()
    return rec


# ------------------------------------------------------------------ ORM 层
def test_ac4_orm_update_of_reported_at_raises(session):
    rec = _seed(session)
    rec.reported_at = T1
    with pytest.raises(ImmutableReportedAtError):
        session.commit()
    session.rollback()


def test_ac4_orm_update_message_is_explicit(session):
    rec = _seed(session)
    rec.reported_at = T1
    with pytest.raises(ImmutableReportedAtError) as ei:
        session.flush()
    assert "immutable" in str(ei.value)
    session.rollback()


def test_ac4_orm_update_of_other_columns_still_works(session):
    rec = _seed(session)
    rec.customer_name_raw = "康泰生物医药(上海)有限公司"
    rec.is_active = False
    session.commit()

    fresh = make_session_factory(session.get_bind())()
    try:
        got = fresh.get(ReportRecord, rec.id)
        assert got.is_active is False
        # SQLite 不保存时区，读回来是 naive；按 UTC 语义比较
        assert got.reported_at.replace(tzinfo=dt.timezone.utc) == T0
    finally:
        fresh.close()


def test_ac4_orm_bulk_update_statement_is_rejected(session):
    """Core UPDATE 语句绕过 before_flush，必须由 DB 触发器兜住。"""
    rec = _seed(session)
    with pytest.raises(IntegrityError):
        session.execute(
            update(ReportRecord)
            .where(ReportRecord.id == rec.id)
            .values(reported_at=T1)
        )
        session.commit()
    session.rollback()


# --------------------------------------------------------------- 数据库层
def test_ac4_raw_sql_update_of_reported_at_is_rejected(engine, session):
    rec = _seed(session)
    with pytest.raises(IntegrityError) as ei:
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "UPDATE report_record SET reported_at=? WHERE id=?",
                ("2026-03-01 08:30:00.000000", rec.id),
            )
    assert "immutable" in str(ei.value.orig).lower()


def test_ac4_trigger_exists_in_sqlite_master(session):
    rows = session.execute(
        text(
            "SELECT sql FROM sqlite_master WHERE type='trigger' "
            "AND name='trg_report_record_reported_at_immutable'"
        )
    ).scalars().all()
    assert len(rows) == 1
    assert "BEFORE UPDATE OF reported_at" in rows[0]


def test_ac4_insert_writes_reported_at_once(engine, session):
    rec = _seed(session)
    stored = session.execute(
        text("SELECT reported_at FROM report_record WHERE id=:i"), {"i": rec.id}
    ).scalar_one()
    assert stored.startswith("2026-02-01 08:30:00")
