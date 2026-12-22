"""Reward Service — điểm cấp thưởng DUY NHẤT cho giftcode, đền bù, thư, nhiệm vụ, thành tựu, phúc lợi.

Bảo đảm:
- Kiểm tra toàn bộ phần thưởng TRƯỚC khi cấp (cấu hình sai → không cấp gì).
- Idempotency key UNIQUE trong reward_transactions → không bao giờ cấp trùng.
- Chạy bên trong Tx của nghiệp vụ gọi → lỗi bất kỳ rollback toàn bộ (không cấp từng phần).
"""
from __future__ import annotations

import json

from ..core import bignum
from ..core.clock import now
from ..core.db import Tx
from ..core.errors import AlreadyClaimed, GameError
from ..core.events import ITEM_ACQUIRED, REWARD_GRANTED
from .base import Service


class RewardService(Service):
    def validate(self, rewards: list[dict], ctx: str = "rewards") -> list[str]:
        if not isinstance(rewards, list) or not rewards:
            return [f"{ctx}: danh sách phần thưởng rỗng"]
        errs = []
        for rw in rewards:
            if not isinstance(rw, dict):
                errs.append(f"{ctx}: phần thưởng không hợp lệ {rw!r}")
                continue
            if rw.get("type") == "currency":
                try:
                    if bignum.to_int(rw.get("amount")) <= 0:
                        errs.append(f"{ctx}: số lượng tiền tệ phải > 0")
                except ValueError:
                    errs.append(f"{ctx}: số lượng tiền tệ sai {rw.get('amount')!r}")
            errs += self.reg.validate_reward(rw, ctx)
        return errs

    async def already(self, q, idem_key: str) -> bool:
        return bool(await q.fetchval("SELECT 1 FROM reward_transactions WHERE idempotency_key=?", (idem_key,)))

    async def grant(self, tx: Tx, pid: int, rewards: list[dict], *, source: str, idem_key: str) -> list[str]:
        errs = self.validate(rewards, source)
        if errs:
            raise GameError("Cấu hình phần thưởng lỗi, không thể cấp: " + "; ".join(errs[:3]))
        cur = await tx.execute(
            "INSERT OR IGNORE INTO reward_transactions(player_id, idempotency_key, source, rewards, ts) VALUES (?,?,?,?,?)",
            (pid, idem_key, source, json.dumps(rewards, ensure_ascii=False), now()))
        if cur.rowcount == 0:
            raise AlreadyClaimed("Phần thưởng này đã được nhận trước đó.")
        lines = []
        for rw in rewards:
            lines.append(await self._apply(tx, pid, rw, source))
        await tx.emit(REWARD_GRANTED, {"player_id": pid, "source": source, "idem": idem_key, "count": len(rewards)})
        return lines

    async def _apply(self, tx: Tx, pid: int, rw: dict, source: str) -> str:
        t = rw["type"]
        if t == "currency":
            amt = bignum.to_int(rw["amount"])
            await self.cur.add(tx, pid, rw["key"], amt)
            return self.describe_one(rw)
        if t == "item":
            qty = int(rw["qty"])
            await self.inv.add(tx, pid, rw["key"], qty, origin=source)
            await tx.emit(ITEM_ACQUIRED, {"player_id": pid, "item": rw["key"], "count": qty, "source": source})
            return self.describe_one(rw)
        if t == "title":
            c = await tx.execute("INSERT OR IGNORE INTO player_titles(player_id, title_id, obtained_at) VALUES (?,?,?)",
                                 (pid, rw["key"], now()))
            line = self.describe_one(rw)
            return line if c.rowcount else line + " *(đã sở hữu)*"
        if t == "buff":
            await tx.execute(
                "INSERT INTO player_buffs(player_id, buff_key, pct, expires_at, source) VALUES (?,?,?,?,?)",
                (pid, rw["key"], int(rw["pct"]), now() + int(rw["hours"]) * 3600, source))
            return self.describe_one(rw)
        raise GameError(f"Loại thưởng không hỗ trợ: {t}")

    def describe_one(self, rw: dict) -> str:
        t = rw["type"]
        if t == "currency":
            c = self.reg.currencies[rw["key"]]
            return f"{self.em.get(c['emoji'])} **{bignum.fmt(rw['amount'])}** {c['name']}"
        if t == "item":
            it = self.reg.item(rw["key"])
            return f"{self.em.item(it)} **{rw['qty']}×** {it['name']} *({self.reg.grade_name(it['grade'])})*"
        if t == "title":
            return f"{self.em.get('ui.title')} Danh hiệu **{self.reg.titles[rw['key']]['name']}**"
        if t == "buff":
            names = {"cultivation_speed": "hiệu suất tu luyện", "array": "trận pháp tụ linh"}
            hours = int(rw["hours"])
            dur = f"{hours // 24} ngày" if hours % 24 == 0 and hours >= 24 else f"{hours} giờ"
            return f"{self.em.get('status.buff')} {dur} tăng {names.get(rw['key'], rw['key'])} **{rw['pct']}%**"
        if t == "legacy":
            return f"{self.em.get('ui.legacy_reward')} {rw['qty']}× `{rw['old_key']}` *(vật phẩm cũ — chờ ánh xạ)*"
        return str(rw)

    def describe(self, rewards: list[dict]) -> list[str]:
        return [self.describe_one(r) for r in rewards]
