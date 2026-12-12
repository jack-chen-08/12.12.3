"""客户标识归一化。

规则（顺序固定，README 有逐条说明）：
1. NFKC 规范化：全角字符（含全角字母/数字/空格/括号）转半角；
2. 统一括号：中文圆括号（）及【】〔〕〖〗统一为 ASCII 括号 ();
3. 删除所有空白（首、尾、内部，含全角空格 U+3000 与不换行空格）；
4. 删除间隔点噪声（· • ・ ‧ ∙ ⋅）；
5. 大小写统一为小写（casefold）；
6. 反复剥离尾部企业后缀噪声：股份有限公司/有限责任公司/集团有限公司/有限/公司 等，
   保留主体（主体为空则报错，不允许静默产生空 key）。
"""

from __future__ import annotations

import unicodedata

__all__ = ["normalize_customer_name", "SUFFIXES", "MIDDLE_DOTS", "BRACKET_MAP"]

# 尾部企业后缀噪声，长的在前，循环剥离直到稳定
SUFFIXES: tuple[str, ...] = (
    "股份有限公司",
    "有限责任公司",
    "集团有限公司",
    "股份公司",
    "有限公司",
    "有限",
    "公司",
)

# 间隔点/连接符噪声
MIDDLE_DOTS: str = "·•・‧∙⋅"

# 中文括号族 -> ASCII 圆括号
BRACKET_MAP: dict[str, str] = {
    "（": "(",
    "）": ")",
    "【": "(",
    "】": ")",
    "〔": "(",
    "〕": ")",
    "〖": "(",
    "〗": ")",
}

_BRACKET_TABLE = str.maketrans(BRACKET_MAP)


class InvalidCustomerName(ValueError):
    """原始名称为空或归一化后主体为空。"""


def normalize_customer_name(raw: str | None) -> str:
    """把客户名称归一化为稳定的 customer_key。"""
    if raw is None:
        raise InvalidCustomerName("customer name is None")
    if not isinstance(raw, str):
        raise InvalidCustomerName(f"customer name must be str, got {type(raw)!r}")

    s = unicodedata.normalize("NFKC", raw)
    s = s.translate(_BRACKET_TABLE)
    s = "".join(ch for ch in s if not ch.isspace())
    for dot in MIDDLE_DOTS:
        s = s.replace(dot, "")
    s = s.casefold()

    changed = True
    while changed:
        changed = False
        for suffix in SUFFIXES:
            if s.endswith(suffix) and len(s) > len(suffix):
                s = s[: -len(suffix)]
                changed = True
                break

    if not s or s in SUFFIXES:
        raise InvalidCustomerName(f"normalized name is empty for raw={raw!r}")
    return s
