"""Event Bus bền vững (transactional outbox).

- Service phát event bằng `tx.emit(...)` → ghi vào event_outbox trong cùng giao dịch nghiệp vụ.
- Sau commit, EventBus.dispatch_pending() gọi từng handler đã đăng ký. Mỗi handler chạy trong
  giao dịch riêng, ghi (event_id, handler) vào event_handled cùng giao dịch → idempotent:
  restart giữa chừng sẽ chạy lại handler chưa xong, không bao giờ chạy trùng handler đã xong.
"""
from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Awaitable, Callable

from .db import Database, Tx, now

log = logging.getLogger("thaiso.events")

# Danh sách event chuẩn
PLAYER_CREATED = "PLAYER_CREATED"
CULTIVATION_COMPLETED = "CULTIVATION_COMPLETED"
REALM_ADVANCED = "REALM_ADVANCED"
DAO_AWAKENED = "DAO_AWAKENED"
ITEM_ACQUIRED = "ITEM_ACQUIRED"
ITEM_CONSUMED = "ITEM_CONSUMED"
TECHNIQUE_LEARNED = "TECHNIQUE_LEARNED"
PROFESSION_ADVANCED = "PROFESSION_ADVANCED"
REGION_DISCOVERED = "REGION_DISCOVERED"
NPC_INTERACTED = "NPC_INTERACTED"
QUEST_COMPLETED = "QUEST_COMPLETED"
SECT_JOINED = "SECT_JOINED"
GIFTCODE_REDEEMED = "GIFTCODE_REDEEMED"
COMPENSATION_CLAIMED = "COMPENSATION_CLAIMED"
LEGACY_REWARD_CLAIMED = "LEGACY_REWARD_CLAIMED"
MAIL_CLAIMED = "MAIL_CLAIMED"
REWARD_GRANTED = "REWARD_GRANTED"
WORLD_EVENT_STARTED = "WORLD_EVENT_STARTED"

ALL_CORE_EVENTS = [
    PLAYER_CREATED, CULTIVATION_COMPLETED, REALM_ADVANCED, DAO_AWAKENED, ITEM_ACQUIRED, ITEM_CONSUMED,
    TECHNIQUE_LEARNED, PROFESSION_ADVANCED, REGION_DISCOVERED, NPC_INTERACTED, QUEST_COMPLETED, SECT_JOINED,
    GIFTCODE_REDEEMED, COMPENSATION_CLAIMED, LEGACY_REWARD_CLAIMED, MAIL_CLAIMED, REWARD_GRANTED,
    WORLD_EVENT_STARTED,
]


@dataclass
class Event:
    id: int
    type: str
    payload: dict

    @property
    def player_id(self) -> int | None:
        return self.payload.get("player_id")


Handler = Callable[[Tx, Event], Awaitable[None]]
MAX_ATTEMPTS = 5


class EventBus:
    def __init__(self, db: Database):
        self.db = db
        self._handlers: dict[str, list[tuple[str, Handler]]] = {}
        self._wildcard: list[tuple[str, Handler]] = []
        self._dispatch_lock = asyncio.Lock()
        self._scheduled = False
        self.closed = False
        db.on_commit_hook = self.schedule_dispatch

    def subscribe(self, event_type: str, name: str, handler: Handler) -> None:
        """name phải duy nhất & ổn định (dùng cho idempotency)."""
        if event_type == "*":
            self._wildcard.append((name, handler))
        else:
            self._handlers.setdefault(event_type, []).append((name, handler))

    def handlers_for(self, event_type: str) -> list[tuple[str, Handler]]:
        return self._handlers.get(event_type, []) + self._wildcard

    def schedule_dispatch(self) -> None:
        if self._scheduled or self.closed:
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return
        self._scheduled = True
        loop.create_task(self._run_scheduled())

    async def _run_scheduled(self) -> None:
        self._scheduled = False
        if self.closed:
            return
        try:
            await self.dispatch_pending()
        except Exception:  # pragma: no cover
            log.exception("dispatch failed")

    async def close(self) -> None:
        self.closed = True
        async with self._dispatch_lock:
            pass

    async def dispatch_pending(self, max_rounds: int = 20) -> int:
        """Xử lý mọi event chưa dispatch. Trả về số event đã hoàn tất."""
        total = 0
        async with self._dispatch_lock:
            for _ in range(max_rounds):
                rows = await self.db.fetchall(
                    "SELECT event_id, event_type, payload, attempts FROM event_outbox "
                    "WHERE dispatched=0 AND attempts < ? ORDER BY event_id LIMIT 200", (MAX_ATTEMPTS,))
                if not rows:
                    break
                for r in rows:
                    ev = Event(r["event_id"], r["event_type"], json.loads(r["payload"]))
                    ok = await self._dispatch_one(ev)
                    if ok:
                        total += 1
        return total

    async def _dispatch_one(self, ev: Event) -> bool:
        done = {row[0] for row in await self.db.fetchall(
            "SELECT handler FROM event_handled WHERE event_id=?", (ev.id,))}
        all_ok = True
        for name, handler in self.handlers_for(ev.type):
            if name in done:
                continue
            try:
                async with self.db.tx() as tx:
                    cur = await tx.execute(
                        "INSERT OR IGNORE INTO event_handled(event_id, handler, handled_at) VALUES (?,?,?)",
                        (ev.id, name, now()))
                    if cur.rowcount == 0:
                        continue  # đã xử lý bởi tiến trình khác
                    await handler(tx, ev)
            except Exception as e:
                all_ok = False
                log.exception("handler %s failed for event %s", name, ev.id)
                async with self.db.tx() as tx:
                    await tx.execute("UPDATE event_outbox SET attempts=attempts+1, last_error=? WHERE event_id=?",
                                     (f"{name}: {e!r}"[:500], ev.id))
        if all_ok:
            async with self.db.tx() as tx:
                await tx.execute("UPDATE event_outbox SET dispatched=1 WHERE event_id=?", (ev.id,))
        return all_ok
