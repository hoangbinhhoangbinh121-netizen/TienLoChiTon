"""Giới hạn lượt dùng theo tài khoản (không reset khi luân hồi) + làm sạch văn bản người chơi nhập."""
from __future__ import annotations

import re

from ..core.clock import day_key, now
from ..core.db import Tx
from ..core.errors import GameError, OnCooldown


async def use_daily(tx: Tx, uid: int, key: str, limit: int, msg: str) -> int:
    """Tăng bộ đếm trong ngày; vượt giới hạn → GameError. Trả về số lượt đã dùng."""
    k = f"{key}:{day_key()}"
    used = await tx.fetchval("SELECT count FROM usage_limits WHERE user_id=? AND key=?", (uid, k), 0)
    if used >= limit:
        raise GameError(msg)
    await tx.execute("INSERT INTO usage_limits(user_id, key, count, ts) VALUES (?,?,1,?) "
                     "ON CONFLICT(user_id, key) DO UPDATE SET count=count+1, ts=excluded.ts", (uid, k, now()))
    return used + 1


async def daily_used(q, uid: int, key: str) -> int:
    return await q.fetchval("SELECT count FROM usage_limits WHERE user_id=? AND key=?", (uid, f"{key}:{day_key()}"), 0)


def check_cooldown(last_ts: int, seconds: int, what: str) -> None:
    left = seconds - (now() - last_ts)
    if left > 0:
        raise OnCooldown(left, what)


def clean_text(text: str, lo: int, hi: int, what: str) -> str:
    """Văn bản tự do: bỏ mention, code block, chặn link."""
    t = re.sub(r"[ \t]+", " ", (text or "").replace("`", "'").replace("@", "＠").replace("<", "‹").replace(">", "›")).strip()
    if re.search(r"https?://|discord\.gg|www\.", t, re.I):
        raise GameError(f"{what} không được chứa liên kết.")
    if not lo <= len(t) <= hi:
        raise GameError(f"{what} cần {lo}–{hi} ký tự.")
    return t
