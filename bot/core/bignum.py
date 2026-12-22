"""Số lớn chính xác cho tiền tệ / tu vi.

SQLite INTEGER chỉ tới 2^63-1, trong khi tu vi cảnh giới cao vượt 10^21.
Thống nhất: mọi số dư tiền tệ & tu vi lưu dạng TEXT chuỗi thập phân, tính toán bằng int Python
(độ chính xác tuyệt đối, không dùng float).
"""
from __future__ import annotations

MAX_DIGITS = 120  # chặn dữ liệu bất thường


def to_int(value) -> int:
    if value is None:
        return 0
    if isinstance(value, bool):
        raise ValueError("bool không phải số")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        raise ValueError("Không dùng float cho số dư")
    s = str(value).strip().replace("_", "").replace(".", "").replace(",", "")
    if not s:
        return 0
    neg = s.startswith("-")
    digits = s[1:] if neg or s.startswith("+") else s
    if not digits.isdigit() or len(digits) > MAX_DIGITS:
        raise ValueError(f"Số không hợp lệ: {value!r}")
    n = int(digits)
    return -n if neg else n


def to_str(value: int) -> str:
    if not isinstance(value, int):
        value = to_int(value)
    return str(value)


UNITS = [(10 ** 24, "Tỷ Tỷ Tỷ"), (10 ** 18, "Tỷ Tỷ"), (10 ** 12, "Nghìn Tỷ"), (10 ** 9, "Tỷ"), (10 ** 6, "Triệu")]


def fmt(value, short: bool = False) -> str:
    n = to_int(value)
    if short:
        for base, name in UNITS:
            if abs(n) >= base:
                whole = n * 100 // base
                return f"{whole / 100:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".") + f" {name}"
    return f"{n:,}".replace(",", ".")


def pct(value: int, percent_x100: int) -> int:
    """value * percent/100 với percent lưu dạng nguyên x100 (vd 25% = 2500)."""
    return value * percent_x100 // 10000


def mul_ratio(value: int, ratio: float) -> int:
    """Nhân với hệ số hiệu suất (float chỉ dùng cho hệ số, kết quả làm tròn về int chính xác)."""
    r = int(round(ratio * 10000))
    return value * r // 10000
