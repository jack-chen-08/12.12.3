#!/usr/bin/env python3
"""真实跑一遍：建库 -> 插报备单 -> 演示 AC3/AC4 拦截。运行：python3 examples/demo.py"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy.exc import IntegrityError  # noqa: E402

from app.db import create_sqlite, make_session_factory  # noqa: E402
from app.models import ImmutableReportedAtError  # noqa: E402
from app.normalize import normalize_customer_name  # noqa: E402
from app.repo import create_report_record  # noqa: E402

T0 = dt.datetime(2026, 12, 12, 10, 0, 0, tzinfo=dt.timezone.utc)


def main() -> int:
    print("AC1:", normalize_customer_name("示例科技（甲）有限公司"),
          "==", normalize_customer_name("示例科技(甲)有限公司 "))

    db = ROOT / "docs" / "run" / "demo.sqlite3"
    db.unlink(missing_ok=True)
    engine = create_sqlite(db)
    Session = make_session_factory(engine)
    s = Session()

    rec = create_report_record(
        s, org_id="org-1", site_id="site-a",
        customer_name_raw="示例科技（甲）有限公司", reported_at=T0,
    )
    s.commit()
    print("inserted:", rec)

    try:
        create_report_record(
            s, org_id="org-1", site_id="site-a",
            customer_name_raw="示例科技(甲)有限公司 ", reported_at=T0,
        )
        s.commit()
        print("AC3 FAIL: duplicate active key accepted")
    except IntegrityError as e:
        s.rollback()
        print("AC3 OK: duplicate active key rejected ->", type(e).__name__)

    rec.reported_at = T0 + dt.timedelta(days=1)
    try:
        s.commit()
        print("AC4 FAIL: reported_at update accepted")
    except ImmutableReportedAtError as e:
        s.rollback()
        print("AC4 OK: reported_at update rejected ->", type(e).__name__)

    s.close()
    engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
