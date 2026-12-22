"""Database + Transaction Manager (SQLite WAL qua aiosqlite).

- Một kết nối ghi (writer) duy nhất, được bảo vệ bởi asyncio.Lock: mọi giao dịch ghi
  chạy tuần tự trong `BEGIN IMMEDIATE` → không có race condition giữa các coroutine.
- Một kết nối đọc (reader) riêng: WAL cho phép đọc dữ liệu đã commit song song.
- Tự retry khi database bị khóa tạm thời (vd. công cụ admin/backup chạy song song).
- Event phát trong giao dịch được ghi vào bảng outbox CÙNG giao dịch → không mất event khi restart.
"""
from __future__ import annotations

import asyncio
import json
import logging
import random
import sqlite3
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Iterable

import aiosqlite

log = logging.getLogger("thaiso.db")

LOCK_RETRIES = 8


def now() -> int:
    return int(time.time())


class Tx:
    """Phiên giao dịch ghi. Chỉ tồn tại bên trong `async with db.tx()`."""

    def __init__(self, conn: aiosqlite.Connection, db: "Database"):
        self._conn = conn
        self.db = db
        self.emitted: list[tuple[str, dict]] = []
        self.after_commit: list = []

    async def execute(self, sql: str, params: Iterable[Any] = ()) -> aiosqlite.Cursor:
        return await self._conn.execute(sql, tuple(params))

    async def executemany(self, sql: str, seq) -> None:
        await self._conn.executemany(sql, seq)

    async def fetchone(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Row | None:
        cur = await self._conn.execute(sql, tuple(params))
        row = await cur.fetchone()
        await cur.close()
        return row

    async def fetchall(self, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        cur = await self._conn.execute(sql, tuple(params))
        rows = await cur.fetchall()
        await cur.close()
        return list(rows)

    async def fetchval(self, sql: str, params: Iterable[Any] = (), default=None):
        row = await self.fetchone(sql, params)
        return default if row is None else row[0]

    async def emit(self, event_type: str, payload: dict) -> None:
        """Ghi event vào outbox trong cùng giao dịch (bền vững, idempotent khi dispatch)."""
        await self._conn.execute(
            "INSERT INTO event_outbox(event_type, payload, created_at) VALUES (?,?,?)",
            (event_type, json.dumps(payload, ensure_ascii=False), now()),
        )
        self.emitted.append((event_type, payload))


class Database:
    def __init__(self, path: str):
        self.path = path
        self._writer: aiosqlite.Connection | None = None
        self._reader: aiosqlite.Connection | None = None
        self._write_lock = asyncio.Lock()
        self.on_commit_hook = None  # được EventBus gắn vào để dispatch sau commit

    async def connect(self) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._writer = await aiosqlite.connect(self.path, timeout=30, isolation_level=None)
        self._writer.row_factory = sqlite3.Row
        await self._writer.execute("PRAGMA journal_mode=WAL")
        await self._writer.execute("PRAGMA foreign_keys=ON")
        await self._writer.execute("PRAGMA synchronous=NORMAL")
        await self._writer.execute("PRAGMA busy_timeout=5000")
        self._reader = await aiosqlite.connect(self.path, timeout=30, isolation_level=None)
        self._reader.row_factory = sqlite3.Row
        await self._reader.execute("PRAGMA foreign_keys=ON")
        await self._reader.execute("PRAGMA busy_timeout=5000")

    async def close(self) -> None:
        for c in (self._reader, self._writer):
            if c is not None:
                await c.close()
        self._reader = self._writer = None

    @property
    def writer(self) -> aiosqlite.Connection:
        assert self._writer is not None, "Database chưa connect"
        return self._writer

    @asynccontextmanager
    async def tx(self) -> AsyncIterator[Tx]:
        """Giao dịch ghi nguyên tử. Lỗi bất kỳ → ROLLBACK toàn bộ."""
        async with self._write_lock:
            await self._begin_immediate()
            t = Tx(self.writer, self)
            try:
                yield t
            except BaseException:
                try:
                    await self.writer.execute("ROLLBACK")
                except Exception:  # pragma: no cover
                    log.exception("rollback failed")
                raise
            else:
                await self._commit()
        for cb in t.after_commit:
            try:
                res = cb()
                if asyncio.iscoroutine(res):
                    await res
            except Exception:  # pragma: no cover
                log.exception("after_commit callback failed")
        if t.emitted and self.on_commit_hook is not None:
            self.on_commit_hook()

    async def _begin_immediate(self) -> None:
        for attempt in range(LOCK_RETRIES):
            try:
                await self.writer.execute("BEGIN IMMEDIATE")
                return
            except sqlite3.OperationalError as e:
                if "locked" not in str(e) and "busy" not in str(e):
                    raise
                delay = min(2.0, 0.05 * (2 ** attempt)) + random.random() * 0.05
                log.warning("database locked, retry %s in %.2fs", attempt + 1, delay)
                await asyncio.sleep(delay)
        raise sqlite3.OperationalError("database is locked (hết số lần thử)")

    async def _commit(self) -> None:
        for attempt in range(LOCK_RETRIES):
            try:
                await self.writer.execute("COMMIT")
                return
            except sqlite3.OperationalError as e:
                if "locked" not in str(e) and "busy" not in str(e):
                    await self.writer.execute("ROLLBACK")
                    raise
                await asyncio.sleep(min(2.0, 0.05 * (2 ** attempt)))
        await self.writer.execute("ROLLBACK")
        raise sqlite3.OperationalError("commit failed: database locked")

    # ---- đọc (dữ liệu đã commit)
    async def fetchone(self, sql: str, params: Iterable[Any] = ()) -> sqlite3.Row | None:
        assert self._reader is not None
        cur = await self._reader.execute(sql, tuple(params))
        row = await cur.fetchone()
        await cur.close()
        return row

    async def fetchall(self, sql: str, params: Iterable[Any] = ()) -> list[sqlite3.Row]:
        assert self._reader is not None
        cur = await self._reader.execute(sql, tuple(params))
        rows = await cur.fetchall()
        await cur.close()
        return list(rows)

    async def fetchval(self, sql: str, params: Iterable[Any] = (), default=None):
        row = await self.fetchone(sql, params)
        return default if row is None else row[0]

    async def backup(self, dest: str) -> None:
        """Sao lưu trực tuyến bằng SQLite backup API (nhất quán, không khóa lâu)."""
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        async with self._write_lock:
            target = await aiosqlite.connect(dest)
            try:
                await self.writer.backup(target)
            finally:
                await target.close()

    async def restore_from(self, src: str) -> None:
        """Thay toàn bộ nội dung database đang chạy bằng file src (SQLite backup API ngược chiều, dưới khóa ghi).
        Kết nối giữ nguyên nên các service không cần mở lại."""
        async with self._write_lock:
            source = await aiosqlite.connect(src)
            try:
                await source.backup(self.writer)
            finally:
                await source.close()
            await self.writer.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    async def integrity_check(self) -> list[str]:
        rows = await self.fetchall("PRAGMA integrity_check")
        fk = await self.fetchall("PRAGMA foreign_key_check")
        out = [r[0] for r in rows if r[0] != "ok"]
        out += [f"foreign_key_violation: {tuple(r)}" for r in fk]
        return out
