"""customer-report-normalize：客户标识归一化 + 报备单模型。"""

from .db import create_sqlite, init_db, make_engine, make_session_factory
from .models import ImmutableReportedAtError, ReportRecord
from .normalize import InvalidCustomerName, normalize_customer_name
from .repo import create_report_record, deactivate

__all__ = [
    "ReportRecord",
    "ImmutableReportedAtError",
    "normalize_customer_name",
    "InvalidCustomerName",
    "create_report_record",
    "deactivate",
    "make_engine",
    "make_session_factory",
    "init_db",
    "create_sqlite",
]
