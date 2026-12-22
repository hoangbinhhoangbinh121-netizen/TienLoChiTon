"""Chống spam: khóa thao tác theo người chơi + cooldown trong bộ nhớ.

Giao dịch DB đã tuần tự hóa nên dữ liệu luôn nhất quán; lớp này chặn spam để
người chơi không bấm liên tục (mỗi người chỉ một thao tác nặng tại một thời điểm).
"""
from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager

from .errors import Busy, OnCooldown


class UserLocks:
    def __init__(self):
        self._locks: dict[int, asyncio.Lock] = {}

    @asynccontextmanager
    async def hold(self, user_id: int, wait: bool = False):
        lock = self._locks.setdefault(user_id, asyncio.Lock())
        if lock.locked() and not wait:
            raise Busy()
        async with lock:
            yield


class Cooldowns:
    def __init__(self):
        self._until: dict[tuple[int, str], float] = {}

    def check(self, user_id: int, key: str, seconds: float, what: str = "Thao tác") -> None:
        t = time.monotonic()
        until = self._until.get((user_id, key), 0)
        if until > t:
            raise OnCooldown(until - t, what)
        self._until[(user_id, key)] = t + seconds
        if len(self._until) > 50000:  # dọn rác
            for k in [k for k, v in self._until.items() if v < t]:
                self._until.pop(k, None)

    def reset(self, user_id: int, key: str) -> None:
        self._until.pop((user_id, key), None)
