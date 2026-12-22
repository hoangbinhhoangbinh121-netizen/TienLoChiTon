"""Welfare Service: điểm danh, quà tân thủ (1 lần/tài khoản kể cả luân hồi), quà mốc cảnh giới, quà cộng đồng,
đổi vật phẩm sự kiện, lịch sử nhận thưởng. Mọi phần thưởng qua RewardService."""
from __future__ import annotations

import datetime as dt
import json

from ..core import bignum
from ..core.clock import day_key, now
from ..core.db import Tx
from ..core.errors import AlreadyClaimed, GameError
from ..core.events import Event
from .base import Service


class WelfareService(Service):
    @property
    def cfg(self) -> dict:
        return self.reg.rewards_config["welfare"]

    async def checkin(self, pid: int) -> dict:
        async with self.db.tx() as tx:
            await self.game.players.require(pid, tx)
            today = day_key()
            row = await tx.fetchone("SELECT * FROM checkins WHERE player_id=?", (pid,))
            if row and row["last_day"] == today:
                raise AlreadyClaimed("Hôm nay đạo hữu đã điểm danh.")
            yesterday = (dt.date.fromisoformat(today) - dt.timedelta(days=1)).isoformat()
            streak = (row["streak"] + 1) if row and row["last_day"] == yesterday else 1
            total = (row["total"] if row else 0) + 1
            await tx.execute("INSERT INTO checkins(player_id, streak, total, last_day) VALUES (?,?,?,?) ON CONFLICT(player_id) DO UPDATE SET "
                             "streak=excluded.streak, total=excluded.total, last_day=excluded.last_day", (pid, streak, total, today))
            rewards = list(self.cfg["checkin_base"])
            mult = 1 + min(streak, 30) // 7
            rewards = [dict(r, amount=str(bignum.to_int(r["amount"]) * mult)) if r["type"] == "currency" else r for r in rewards]
            bonus = self.cfg["checkin_streak_bonus"].get(str(streak))
            if bonus:
                rewards += bonus
            lines = await self.game.rewards.grant(tx, pid, rewards, source="checkin", idem_key=f"checkin:{today}:{pid}")
            await tx.emit("CHECKED_IN", {"player_id": pid, "streak": streak})
            return {"streak": streak, "total": total, "lines": lines}

    async def status(self, pid: int) -> dict:
        ck = await self.db.fetchone("SELECT * FROM checkins WHERE player_id=?", (pid,))
        claims = {r[0] for r in await self.db.fetchall("SELECT claim_key FROM welfare_claims WHERE player_id=?", (pid,))}
        highest = await self.db.fetchval("SELECT highest_realm FROM player_realms WHERE player_id=?", (pid,), 0)
        milestones = []
        for r_str, rw in self.cfg["realm_milestones"].items():
            r = int(r_str)
            milestones.append({"realm": r, "reached": highest >= r, "claimed": f"realm:{r}" in claims, "rewards": rw})
        comm = self.cfg["community"]
        progress = bignum.to_int(await self.db.fetchval("SELECT value FROM world_state WHERE key=?", (comm["goal_key"],), "0"))
        round_no = progress // comm["goal"]
        return {"checkin": dict(ck) if ck else None, "checked_today": bool(ck and ck["last_day"] == day_key()),
                "newbie_claimed": "newbie" in claims, "milestones": milestones,
                "community": {"progress": progress % comm["goal"], "goal": comm["goal"], "round": round_no,
                              "claimable": round_no > 0 and f"community:{round_no}" not in claims},
                "event_item": await self.inv.count(self.db, pid, self.cfg["event_exchange"]["item"])}

    async def _claim_key(self, tx: Tx, pid: int, key: str) -> None:
        c = await tx.execute("INSERT OR IGNORE INTO welfare_claims(player_id, claim_key, claimed_at) VALUES (?,?,?)", (pid, key, now()))
        if c.rowcount == 0:
            raise AlreadyClaimed("Phúc lợi này đã được nhận.")

    async def claim_newbie(self, pid: int) -> list[str]:
        async with self.db.tx() as tx:
            await self.game.players.require(pid, tx)
            await self._claim_key(tx, pid, "newbie")
            await tx.execute("UPDATE accounts SET newbie_claimed=1 WHERE user_id=?", (pid,))
            return await self.game.rewards.grant(tx, pid, self.cfg["newbie"], source="newbie", idem_key=f"newbie:{pid}")

    async def claim_milestone(self, pid: int, realm: int) -> list[str]:
        rw = self.cfg["realm_milestones"].get(str(realm))
        if not rw:
            raise GameError("Mốc cảnh giới không tồn tại.")
        async with self.db.tx() as tx:
            highest = await tx.fetchval("SELECT highest_realm FROM player_realms WHERE player_id=?", (pid,), 0)
            if highest < realm:
                raise GameError(f"Chưa đạt **{self.reg.realm(realm)['name']}**.")
            await self._claim_key(tx, pid, f"realm:{realm}")
            return await self.game.rewards.grant(tx, pid, rw, source=f"milestone:{realm}", idem_key=f"milestone:{realm}:{pid}")

    async def claim_community(self, pid: int) -> list[str]:
        comm = self.cfg["community"]
        async with self.db.tx() as tx:
            await self.game.players.require(pid, tx)
            progress = bignum.to_int(await tx.fetchval("SELECT value FROM world_state WHERE key=?", (comm["goal_key"],), "0"))
            round_no = progress // comm["goal"]
            if round_no < 1:
                raise GameError("Cộng đồng chưa đạt mục tiêu.")
            await self._claim_key(tx, pid, f"community:{round_no}")
            return await self.game.rewards.grant(tx, pid, comm["rewards"], source="community", idem_key=f"community:{round_no}:{pid}")

    async def exchange_event(self, pid: int) -> list[str]:
        ex = self.cfg["event_exchange"]
        async with self.db.tx() as tx:
            await self.inv.remove(tx, pid, ex["item"], ex["qty"])
            n = await self.counters.incr(tx, pid, "event_exchange", 1)
            return await self.game.rewards.grant(tx, pid, ex["rewards"], source="event_exchange", idem_key=f"event_ex:{pid}:{n}")

    async def history(self, pid: int, limit: int = 15) -> list[dict]:
        rows = await self.db.fetchall("SELECT * FROM reward_transactions WHERE player_id=? ORDER BY id DESC LIMIT ?", (pid, limit))
        return [dict(r) | {"rewards": json.loads(r["rewards"])} for r in rows]

    async def on_realm_advanced(self, tx: Tx, ev: Event) -> None:
        """Mốc cảnh giới lớn → gửi thư thông báo có quà (idempotent nhờ event_handled)."""
        p = ev.payload
        if not p.get("major"):
            return
        r = p["realm"]
        if str(r) in self.cfg["realm_milestones"]:
            pid = p["player_id"]
            await self.game.mail.send(tx, recipient=pid, title=f"Chúc mừng đạt {self.reg.realm(r)['name']}",
                                      body="Thiên Đạo ghi nhận đột phá của đạo hữu. Hãy vào **Phúc Lợi → Mốc cảnh giới** để nhận quà, "
                                           "kèm theo phần quà chúc mừng trong thư này.",
                                      attachments=[{"type": "item", "key": "tu_linh_dan", "qty": 1 + r // 3}])
