"""Audit Service: nhật ký thao tác admin + nhật ký sự kiện quan trọng."""
from __future__ import annotations

import json

from ..core.clock import now
from ..core.db import Tx
from ..core.events import Event
from .base import Service

AUDITED_EVENTS = {"REALM_ADVANCED", "GIFTCODE_REDEEMED", "COMPENSATION_CLAIMED", "LEGACY_REWARD_CLAIMED", "MAIL_CLAIMED",
                  "REINCARNATED", "WORLD_EVENT_STARTED"}


class AuditService(Service):
    async def log(self, tx: Tx, admin_id: int, action: str, target: str | None, data: dict) -> None:
        await tx.execute("INSERT INTO admin_audit_logs(admin_id, action, target, data, ts) VALUES (?,?,?,?,?)",
                         (admin_id, action, target, json.dumps(data, ensure_ascii=False, default=str), now()))

    async def on_event(self, tx: Tx, ev: Event) -> None:
        if ev.type in AUDITED_EVENTS:
            await tx.execute("INSERT INTO transaction_logs(kind, player_id, data, ts) VALUES (?,?,?,?)",
                             (f"event:{ev.type}", ev.player_id, json.dumps(ev.payload, ensure_ascii=False), now()))

    async def recent(self, limit: int = 20) -> list[dict]:
        rows = await self.db.fetchall("SELECT * FROM admin_audit_logs ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]
