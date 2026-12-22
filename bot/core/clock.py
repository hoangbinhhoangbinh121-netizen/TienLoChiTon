"""Đồng hồ trò chơi (cho phép dịch thời gian trong test: tu luyện ngoại tuyến, hết hạn...)."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

_OFFSET = 0
VN_TZ = timezone(timedelta(hours=7))


def now() -> int:
    return int(time.time()) + _OFFSET


def advance(seconds: int) -> None:
    global _OFFSET
    _OFFSET += seconds


def reset() -> None:
    global _OFFSET
    _OFFSET = 0


def vn_dt(ts: int | None = None) -> datetime:
    return datetime.fromtimestamp(now() if ts is None else ts, VN_TZ)


def day_key(ts: int | None = None) -> str:
    return vn_dt(ts).strftime("%Y-%m-%d")


def week_key(ts: int | None = None) -> str:
    y, w, _ = vn_dt(ts).isocalendar()
    return f"{y}-W{w:02d}"


def month_key(ts: int | None = None) -> str:
    return vn_dt(ts).strftime("%Y-%m")


def period_key(period: str | None, ts: int | None = None) -> str:
    if period == "day":
        return day_key(ts)
    if period == "week":
        return week_key(ts)
    if period == "month":
        return month_key(ts)
    return "once"


def fmt_ts(ts: int | None) -> str:
    if not ts:
        return "—"
    return vn_dt(ts).strftime("%d/%m/%Y %H:%M")


def fmt_duration(seconds: int) -> str:
    seconds = max(0, int(seconds))
    d, r = divmod(seconds, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    parts = []
    if d:
        parts.append(f"{d} ngày")
    if h:
        parts.append(f"{h} giờ")
    if m:
        parts.append(f"{m} phút")
    if not parts:
        parts.append(f"{s} giây")
    return " ".join(parts)
