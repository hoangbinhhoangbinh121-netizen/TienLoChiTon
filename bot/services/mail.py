"""Mail Service: thư cá nhân, thư toàn máy chủ, đính kèm vật phẩm, nhận tất cả, lưu trữ, lịch sử."""
from __future__ import annotations

import json

from ..core.clock import now
from ..core.db import Tx
from ..core.errors import AlreadyClaimed, GameError
from ..core.events import MAIL_CLAIMED
from .base import Service


class MailService(Service):
    async def send(self, tx: Tx, *, recipient: int | None, title: str, body: str, attachments: list[dict] | None = None,
                   sender: str = "Thiên Đạo", guild_id: int | None = None, expires_at: int = 0, only_existing: bool = False) -> int:
        attachments = attachments or []
        if attachments:
            errs = self.game.rewards.validate(attachments, "mail")
            if errs:
                raise GameError("Đính kèm lỗi: " + "; ".join(errs[:3]))
        cur = await tx.execute(
            "INSERT INTO mail(recipient_id, guild_id, sender, title, body, attachments, created_at, expires_at, min_created_before) "
            "VALUES (?,?,?,?,?,?,?,?,?)", (recipient, guild_id, sender, title[:100], body[:1500], json.dumps(attachments, ensure_ascii=False),
                                           now(), expires_at, now() if only_existing else None))
        return cur.lastrowid

    async def inbox(self, pid: int, guild_id: int | None = None, include_archived: bool = False) -> list[dict]:
        created = await self.db.fetchval("SELECT first_seen FROM accounts WHERE user_id=?", (pid,), 0)
        rows = await self.db.fetchall(
            "SELECT m.*, c.read_at, c.claimed_at, COALESCE(c.archived,0) AS archived FROM mail m "
            "LEFT JOIN mail_claims c ON c.mail_id=m.mail_id AND c.player_id=? "
            "WHERE (m.recipient_id=? OR (m.recipient_id IS NULL AND (m.guild_id IS NULL OR m.guild_id=?) "
            "AND (m.min_created_before IS NULL OR m.min_created_before>=?))) "
            "AND (m.expires_at=0 OR m.expires_at>?) ORDER BY m.mail_id DESC LIMIT 50",
            (pid, pid, guild_id or 0, created, now()))
        out = [dict(r) | {"attachments": json.loads(r["attachments"])} for r in rows]
        return [m for m in out if include_archived or not m["archived"]]

    async def _accessible(self, tx: Tx, pid: int, mail_id: int, guild_id: int | None) -> dict:
        m = await tx.fetchone("SELECT * FROM mail WHERE mail_id=?", (mail_id,))
        if not m:
            raise GameError("Thư không tồn tại.")
        if m["recipient_id"] not in (None, pid):
            raise GameError("Thư không dành cho đạo hữu.")
        if m["recipient_id"] is None and m["guild_id"] and m["guild_id"] != guild_id:
            raise GameError("Thư này thuộc máy chủ khác.")
        if m["expires_at"] and m["expires_at"] < now():
            raise GameError("Thư đã hết hạn.")
        if m["min_created_before"] is not None:
            created = await tx.fetchval("SELECT first_seen FROM accounts WHERE user_id=?", (pid,), 0)
            if created > m["min_created_before"]:
                raise GameError("Thư này không dành cho đạo hữu.")
        return dict(m)

    async def read(self, pid: int, mail_id: int, guild_id: int | None = None) -> dict:
        async with self.db.tx() as tx:
            m = await self._accessible(tx, pid, mail_id, guild_id)
            await tx.execute("INSERT INTO mail_claims(mail_id, player_id, read_at) VALUES (?,?,?) "
                             "ON CONFLICT(mail_id, player_id) DO UPDATE SET read_at=COALESCE(read_at, excluded.read_at)", (mail_id, pid, now()))
            return m | {"attachments": json.loads(m["attachments"])}

    async def claim(self, pid: int, mail_id: int, guild_id: int | None = None) -> list[str]:
        async with self.db.tx() as tx:
            await self.game.players.require(pid, tx)
            m = await self._accessible(tx, pid, mail_id, guild_id)
            att = json.loads(m["attachments"])
            if not att:
                raise GameError("Thư không có vật phẩm đính kèm.")
            row = await tx.fetchone("SELECT claimed_at FROM mail_claims WHERE mail_id=? AND player_id=?", (mail_id, pid))
            if row and row["claimed_at"]:
                raise AlreadyClaimed("Đã nhận đính kèm thư này.")
            await tx.execute("INSERT INTO mail_claims(mail_id, player_id, read_at, claimed_at) VALUES (?,?,?,?) "
                             "ON CONFLICT(mail_id, player_id) DO UPDATE SET claimed_at=excluded.claimed_at, read_at=COALESCE(read_at, excluded.read_at)",
                             (mail_id, pid, now(), now()))
            lines = await self.game.rewards.grant(tx, pid, att, source=f"mail:{mail_id}", idem_key=f"mail:{mail_id}:{pid}")
            await tx.emit(MAIL_CLAIMED, {"player_id": pid, "mail": mail_id})
            return lines

    async def claim_all(self, pid: int, guild_id: int | None = None) -> tuple[int, list[str]]:
        n, lines = 0, []
        for m in await self.inbox(pid, guild_id):
            if m["attachments"] and not m["claimed_at"]:
                try:
                    lines += await self.claim(pid, m["mail_id"], guild_id)
                    n += 1
                except GameError:
                    continue
        return n, lines

    async def archive(self, pid: int, mail_id: int, guild_id: int | None = None) -> None:
        async with self.db.tx() as tx:
            await self._accessible(tx, pid, mail_id, guild_id)
            await tx.execute("INSERT INTO mail_claims(mail_id, player_id, archived) VALUES (?,?,1) "
                             "ON CONFLICT(mail_id, player_id) DO UPDATE SET archived=1", (mail_id, pid))
