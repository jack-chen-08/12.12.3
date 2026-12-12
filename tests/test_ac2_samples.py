"""AC2：examples/samples_50.csv 共 50 条虚构样例，逐条断言归一化结果。"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from app.normalize import normalize_customer_name

CSV_PATH = Path(__file__).resolve().parents[1] / "examples" / "samples_50.csv"


def _load_rows() -> list[dict[str, str]]:
    with CSV_PATH.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


ROWS = _load_rows()


def test_ac2_sample_count_is_exactly_50():
    assert len(ROWS) == 50
    assert [r["case_id"] for r in ROWS] == [str(i) for i in range(1, 51)]


@pytest.mark.parametrize(
    "row", ROWS, ids=[f"case{r['case_id']}" for r in ROWS]
)
def test_ac2_each_sample_normalizes_as_expected(row):
    raw = row["customer_name_raw"]
    expected = row["expected_norm"]
    got = normalize_customer_name(raw)
    assert got == expected, (
        f"case {row['case_id']} ({row['note']}): raw={raw!r} "
        f"expected={expected!r} got={got!r}"
    )


def test_ac2_all_expected_values_are_canonical():
    """期望值本身必须是归一化的（幂等性），否则表里写着未归一化的期望。"""
    for row in ROWS:
        expected = row["expected_norm"]
        assert normalize_customer_name(expected) == expected, row["case_id"]
