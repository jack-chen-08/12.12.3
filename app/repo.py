"""报备单 DAO：插入时归一化并生成 customer_key。"""

from __future__ import annotations

import datetime as dt

from sqlalchemy.orm import Session

from .models import ReportRecord
from .normalize import normalize_customer_name

__all__ = ["create_report_record", "deactivate"]


def create_report_record(
    session: Session,
    *,
    org_id: str,
    site_id: str,
    customer_name_raw: str,
    reported_at: dt.datetime,
    is_active: bool = True,
    customer_key: str | None = None,
) -> ReportRecord:
    """新建报备单。customer_key 缺省即归一化结果。"""
    norm = normalize_customer_name(customer_name_raw)
    rec = ReportRecord(
        org_id=org_id,
        site_id=site_id,
        customer_key=customer_key if customer_key is not None else norm,
        customer_name_raw=customer_name_raw,
        customer_name_norm=norm,
        is_active=is_active,
        reported_at=reported_at,
    )
    session.add(rec)
    session.flush()
    return rec


def deactivate(session: Session, record: ReportRecord) -> ReportRecord:
    """停用（释放部分唯一索引占位）。不触碰 reported_at。"""
    record.is_active = False
    session.flush()
    return record
