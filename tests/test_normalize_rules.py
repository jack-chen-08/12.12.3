"""归一化规则的细节用例（非 AC 主项，但锁住规则语义）。"""

from __future__ import annotations

import pytest

from app.normalize import InvalidCustomerName, normalize_customer_name


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("　示例科技　有限公司　", "示例科技"),          # 全角空格
        ("示例科技\u00a0有限公司", "示例科技"),          # 不换行空格
        ("示例科技（甲）有限公司", "示例科技(甲)"),
        ("示例科技(甲)有限公司", "示例科技(甲)"),
        ("示例科技【甲】有限公司", "示例科技(甲)"),
        ("示例科技〔甲〕有限公司", "示例科技(甲)"),
        ("示例科技·甲有限公司", "示例科技甲"),
        ("ABC 科技", "abc科技"),
        ("ＡＢＣ科技", "abc科技"),
        ("K科技", "k科技"),                              # NFKC 归一化开尔文符号
        ("示例科技股份有限公司", "示例科技"),
        ("示例科技有限责任公司", "示例科技"),
        ("示例科技集团有限公司", "示例科技"),
    ],
)
def test_rule_table(raw, expected):
    assert normalize_customer_name(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["示例科技（甲）有限公司", "  ABC 科技 有限公司 ", "博远【北京】咨询有限公司"],
)
def test_idempotent(raw):
    once = normalize_customer_name(raw)
    assert normalize_customer_name(once) == once


@pytest.mark.parametrize("bad", ["", "   ", "有限公司", None, 123])
def test_invalid_input_raises(bad):
    with pytest.raises(InvalidCustomerName):
        normalize_customer_name(bad)


def test_suffix_not_stripped_when_it_is_the_whole_name():
    """'有限公司' 归一化后为空 -> 报错，而不是返回空 key。"""
    with pytest.raises(InvalidCustomerName):
        normalize_customer_name("有限公司")


def test_casefold_handles_german_sharp_s():
    assert normalize_customer_name("Straße 有限公司") == "strasse"
