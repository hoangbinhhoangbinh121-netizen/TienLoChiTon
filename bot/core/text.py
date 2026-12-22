"""Tiện ích văn bản: chuẩn hóa tiếng Việt, chuẩn hóa giftcode, thanh tiến độ."""
from __future__ import annotations

import re
import unicodedata


def strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    norm = unicodedata.normalize("NFD", text)
    return "".join(c for c in norm if unicodedata.category(c) != "Mn")


def normalize(text: str) -> str:
    """So khớp tên không dấu, không phân biệt hoa thường, gộp khoảng trắng."""
    return re.sub(r"\s+", " ", strip_accents(text).lower()).strip()


def normalize_code(code: str) -> str:
    """Chuẩn hóa giftcode: bỏ mọi khoảng trắng, viết hoa, bỏ dấu."""
    return re.sub(r"[\s\-_]+", "", strip_accents(code)).upper()


NAME_RE = re.compile(r"^[\w\sÀ-ỹ]{2,24}$", re.UNICODE)


def valid_name(name: str) -> bool:
    name = name.strip()
    return bool(NAME_RE.match(name)) and "@" not in name and "`" not in name


def bar(cur: int, total: int, width: int = 12) -> str:
    if total <= 0:
        return "▰" * width
    filled = max(0, min(width, cur * width // total))
    return "▰" * filled + "▱" * (width - filled)


def clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"
