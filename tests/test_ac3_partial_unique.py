"""AC3：同一 (org_id, site_id, customer_key) 只能有一条 is_active=true。"""

from __future__ import annotations

import datetime as dt

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models import ACTIVE_KEY_INDEX_NAME, ReportRecord
from app.repo import create_report_record, deactivate

T0 = dt.datetime(2026, 1, 5, 9, 0, 0, tzinfo=dt.timezone.utc)


def test_ac3_second_active_row_same_key_is_rejected(session):
    first = create_report_record(
        session,
        org_id="org-1",
        site_id="site-a",
        customer_name_raw="示例科技（甲）有限公司",
        reported_at=T0,
    )
    assert first.is_active is True
    session.commit()

    with pytest.raises(IntegrityError) as ei:
        create_report_record(
            session,
            org_id="org-1",
            site_id="site-a",
            customer_name_raw="示例科技(甲)有限公司 ",
            reported_at=T0 + dt.timedelta(hours=1),
        )
        session.commit()

    msg = str(ei.value.orig).lower()
    assert "unique" in msg
    assert ACTIVE_KEY_INDEX_NAME in msg or "report_record" in msg
    session.rollback()


def test_ac3_index_is_a_real_partial_index(session):
    row = session.execute(
        text(
            "SELECT sql FROM sqlite_master "
            "WHERE type='index' AND name=:n"
        ),
        {"n": ACTIVE_KEY_INDEX_NAME},
    ).scalar_one()
    assert row is not None
    assert "CREATE UNIQUE INDEX" in row.upper()
    assert "WHERE is_active = 1" in row


def test_ac3_same_key_in_other_scope_is_allowed(session):
    """org/site 不同 -> 允许并存。"""
    create_report_record(
        session, org_id="org-1", site_id="site-a",
        customer_name_raw="示例科技（甲）有限公司", reported_at=T0,
    )
    other = create_report_record(
        session, org_id="org-1", site_id="site-b",
        customer_name_raw="示例科技(甲)有限公司", reported_at=T0,
    )
    assert other.id is not None
    session.commit()


def test_ac3_after_deactivate_new_active_row_is_allowed(session):
    old = create_report_record(
        session, org_id="org-1", site_id="site-a",
        customer_name_raw="蓝海数据科技（乙）有限公司", reported_at=T0,
    )
    session.commit()

    deactivate(session, old)
    session.commit()

    new = create_report_record(
        session, org_id="org-1", site_id="site-a",
        customer_name_raw="蓝海数据科技(乙) 有限公司",
        reported_at=T0 + dt.timedelta(days=1),
    )
    session.commit()

    active = session.execute(
        text(
            "SELECT COUNT(*) FROM report_record "
            "WHERE org_id='org-1' AND site_id='site-a' AND is_active=1"
        )
    ).scalar_one()
    assert active == 1
    assert new.id != old.id


def test_ac3_db_level_rejects_duplicate_active_row(engine):
    """绕过 ORM，直接用 DBAPI 插入，证明是索引在拦截而不是 Python 代码。"""
    ins = (
        "INSERT INTO report_record "
        "(org_id, site_id, customer_key, customer_name_raw, customer_name_norm,"
        " is_active, reported_at, created_at) "
        "VALUES ('o','s','k','raw','raw',1,'2026-01-05 09:00:00.000000',"
        "'2026-01-05 09:00:00.000000')"
    )
    with engine.begin() as conn:
        conn.exec_driver_sql(ins)

    with pytest.raises(IntegrityError):
        with engine.begin() as conn:
            conn.exec_driver_sql(ins)


def test_ac3_model_has_all_required_columns():
    cols = {c.name for c in ReportRecord.__table__.columns}
    assert cols == {
        "id",
        "org_id",
        "site_id",
        "customer_key",
        "customer_name_raw",
        "customer_name_norm",
        "is_active",
        "reported_at",
        "created_at",
    }
