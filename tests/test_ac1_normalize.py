"""AC1：两条给定串归一化结果相同（硬编码断言）。"""

from app.normalize import normalize_customer_name

A = "示例科技（甲）有限公司"
B = "示例科技(甲)有限公司 "


def test_ac1_two_candidates_produce_identical_key():
    assert normalize_customer_name(A) == normalize_customer_name(B)


def test_ac1_expected_literal_value():
    # 硬编码期望值，防止“两边一起错成同一个字符串”仍然通过
    assert normalize_customer_name(A) == "示例科技(甲)"
    assert normalize_customer_name(B) == "示例科技(甲)"


def test_ac1_output_shape():
    v = normalize_customer_name(A)
    assert "（" not in v and "）" not in v
    assert v == v.strip()
    assert " " not in v
