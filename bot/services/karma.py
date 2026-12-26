"""Nhân quả chuyên sâu: Nhân Quả Ấn sinh từ hành động thật (event), theo tài khoản qua nhiều kiếp; kết quả, cắt đứt, lời hứa với NPC."""
from __future__ import annotations

from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError
from ..core.events import Event
from .base import Service
from .limits import use_daily


class KarmaService(Service):
    @property
    def cfg(self) -> dict:
        return self.reg.karma

    async def add(self, tx: Tx, uid: int, kind: str, other_kind: str, other_id: str, weight: int, due: int = 0) -> None:
        life = await tx.fetchval("SELECT life_no FROM players WHERE player_id=?", (uid,), 1)
        m = self.cfg["max_weight"]
        await tx.execute(
            "INSERT INTO karma_seals(user_id, kind, other_kind, other_id, weight, life_no, due, created_at) VALUES (?,?,?,?,?,?,?,?) "
            "ON CONFLICT(user_id, kind, other_kind, other_id) WHERE status='open' DO UPDATE SET "
            f"weight=MAX(-{m}, MIN({m}, weight+excluded.weight)), due=MAX(due, excluded.due)",
            (uid, kind, other_kind, other_id, weight, life, due, now()))

    async def on_event(self, tx: Tx, ev: Event) -> None:
        pid = ev.player_id
        if not pid:
            return
        rule = self.cfg["events"].get(ev.type)
        if rule:
            other = ev.payload.get(rule.get("field", rule["other"]))
            if other is not None and str(other) != str(pid):
                await self.add(tx, pid, rule["kind"], rule["other"], str(other), rule["weight"])
        if ev.type == "NPC_INTERACTED" and ev.payload.get("kind") == "quest":
            npc = ev.payload["npc"]
            await self.add(tx, pid, "cuu_tro", "npc", npc, 5)
            r = await tx.fetchone("SELECT * FROM karma_seals WHERE user_id=? AND kind='loi_hua' AND other_id=? AND status='open' AND due>=?",
                                  (pid, npc, now()))
            if r:  # giữ lời hứa
                await tx.execute("UPDATE karma_seals SET due=0, weight=MIN(?, weight+?) WHERE id=?",
                                 (self.cfg["max_weight"], self.cfg["promise_keep"], r["id"]))
                await self._toward_zero(tx, pid, 1)

    async def _shift_karma(self, tx: Tx, pid: int, d: int) -> None:
        await tx.execute("UPDATE players SET karma=karma+? WHERE player_id=?", (d, pid))

    async def _toward_zero(self, tx: Tx, pid: int, n: int) -> int:
        k = await tx.fetchval("SELECT karma FROM players WHERE player_id=?", (pid,), 0)
        new = max(0, k - n) if k > 0 else min(0, k + n)
        await tx.execute("UPDATE players SET karma=? WHERE player_id=?", (new, pid))
        return new

    async def purge(self, tx: Tx, ctx, n: int) -> str:
        return f"Nhân quả bản thân: {ctx.player['karma']} → {await self._toward_zero(tx, ctx.pid, n)}"

    # ---------------------------------------------------------------- lời hứa
    async def promise(self, uid: int, npc_id: str) -> str:
        """Hứa giúp NPC: hoàn thành lời nhờ vả (?npc) trong hạn → ấn nặng thêm; trễ hạn → nghiệp."""
        d = self.reg.npcs.get(npc_id)
        if not d:
            raise GameError("NPC không tồn tại.")
        async with self.db.tx() as tx:
            await self.game.players.require(uid, tx)
            await self.sweep_promises(tx, uid)
            if await tx.fetchval("SELECT COUNT(*) FROM karma_seals WHERE user_id=? AND due>0 AND status='open'", (uid,), 0) >= self.cfg["promise_max"]:
                raise GameError(f"Chỉ giữ tối đa {self.cfg['promise_max']} lời hứa cùng lúc.")
            if await tx.fetchval("SELECT due FROM karma_seals WHERE user_id=? AND kind='loi_hua' AND other_id=? AND status='open'", (uid, npc_id), 0):
                raise GameError(f"Đang có lời hứa với {d['name']}.")
            due = now() + self.cfg["promise_hours"] * 3600
            await self.add(tx, uid, "loi_hua", "npc", npc_id, 0, due)
            req = self.game.npcs.npc_request(npc_id)
            return f"Hứa với **{d['name']}**: giao {self.reg.items[req['item']]['name']} ×{req['qty']} trước <t:{due}:R>"

    async def sweep_promises(self, tx: Tx, uid: int | None = None) -> int:
        rows = await tx.fetchall("SELECT * FROM karma_seals WHERE status='open' AND due>0 AND due<? AND (? IS NULL OR user_id=?)", (now(), uid, uid))
        for r in rows:
            await tx.execute("UPDATE karma_seals SET due=0, weight=MAX(?, weight+?) WHERE id=?",
                             (-self.cfg["max_weight"], self.cfg["promise_break"], r["id"]))
            await self._shift_karma(tx, r["user_id"], -2)
            await self.game.npcs._change_favor(tx, r["other_id"], r["user_id"], -10)
        return len(rows)

    # ---------------------------------------------------------------- đọc
    async def luck(self, q, uid: int) -> float:
        s = await q.fetchval("SELECT COALESCE(SUM(weight),0) FROM karma_seals WHERE user_id=? AND status='open'", (uid,), 0)
        cap = self.cfg["luck_cap"]
        return round(max(-cap, min(cap, s / self.cfg["luck_div"])), 2)

    def level_name(self, weight: int) -> str:
        return [x["name"] for x in self.cfg["levels"] if abs(weight) >= x["min"]][-1]

    async def other_name(self, r: dict) -> str:
        k, i = r["other_kind"], r["other_id"]
        if k == "npc":
            return self.reg.npcs[i]["name"] if i in self.reg.npcs else i
        if k == "dao":
            return self.reg.daos[i]["name"] if i in self.reg.daos else i
        sql = {"sect": "SELECT name FROM sects WHERE sect_id=?", "doctrine": "SELECT name FROM doctrines WHERE id=?",
               "realm": "SELECT name FROM custom_realms WHERE id=?", "player": "SELECT dao_hieu FROM players WHERE player_id=?"}[k]
        name = await self.db.fetchval(sql, (int(i),))
        if not name and k == "player":
            name = await self.db.fetchval("SELECT dao_hieu FROM player_past_lives WHERE user_id=? ORDER BY life_no DESC LIMIT 1", (int(i),))
        return name or "—"

    async def view(self, uid: int) -> dict:
        async with self.db.tx() as tx:
            await self.game.players.require(uid, tx)
            await self.sweep_promises(tx, uid)
        rows = await self.db.fetchall("SELECT * FROM karma_seals WHERE user_id=? AND status='open' ORDER BY due DESC, ABS(weight) DESC LIMIT 100", (uid,))
        p = await self.db.fetchone("SELECT karma, life_no FROM players WHERE player_id=?", (uid,))
        return {"seals": [dict(r) | {"name": await self.other_name(dict(r))} for r in rows[:25]], "total": len(rows), "karma": p["karma"],
                "life_no": p["life_no"], "luck": await self.luck(self.db, uid)}

    async def _get(self, tx: Tx, uid: int, sid: int) -> dict:
        r = await tx.fetchone("SELECT * FROM karma_seals WHERE id=? AND user_id=? AND status='open'", (sid, uid))
        if not r:
            raise GameError("Nhân Quả Ấn không tồn tại hoặc đã kết thúc.")
        return dict(r)

    # ---------------------------------------------------------------- kết quả / cắt đứt
    async def resolve(self, uid: int, sid: int) -> list[str]:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            r = await self._get(tx, uid, sid)
            if r["due"]:
                raise GameError("Lời hứa còn chưa hoàn thành.")
            if r["weight"] < self.cfg["resolve_min"]:
                raise GameError(f"Ấn cần nặng ≥ {self.cfg['resolve_min']} (hiện {r['weight']}).")
            await use_daily(tx, uid, "karma_resolve", 1, "Mỗi ngày chỉ kết một nhân quả.")
            past = r["life_no"] < ctx.player["life_no"]
            mult = r["weight"] / self.cfg["resolve_min"] * (self.cfg["past_life_mult"] if past else 1)
            rw = dict(self.reg.karma_kinds[r["kind"]]["reward"])
            rw["amount"] = str(int(int(rw["amount"]) * mult))
            lines = await self.game.rewards.grant(tx, uid, [rw], source="nhan_qua", idem_key=f"karma:{sid}")
            if past:
                lines.append("Túc duyên kiếp trước: thưởng ×1.5")
            await tx.execute("UPDATE karma_seals SET status='resolved', closed_at=? WHERE id=?", (now(), sid))
            await tx.execute("UPDATE player_stats SET khi_van=khi_van+1 WHERE player_id=?", (uid,))
            await self._toward_zero(tx, uid, 1)
            if r["other_kind"] == "npc" and r["other_id"] in self.reg.npcs:
                fav = await self.game.npcs._change_favor(tx, r["other_id"], uid, 5)
                lines.append(f"Hảo cảm {self.reg.npcs[r['other_id']]['name']}: {fav}")
            await tx.emit("KARMA_RESOLVED", {"player_id": uid, "kind": r["kind"]})
            return lines + ["Khí vận +1"]

    def cut_cost(self, ctx, r: dict) -> int:
        base = 1 + abs(r["weight"]) // 20
        return max(1, base - self.game.professions.level(ctx, "nhan_qua_su") // 10)

    async def cut(self, uid: int, sid: int) -> list[str]:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            r = await self._get(tx, uid, sid)
            cost = self.cut_cost(ctx, r)
            await self.inv.remove(tx, uid, self.cfg["cut_item"], cost)
            await tx.execute("UPDATE karma_seals SET status='cut', due=0, closed_at=? WHERE id=?", (now(), sid))
            k = await self._toward_zero(tx, uid, 2)
            await tx.emit("KARMA_CUT", {"player_id": uid, "kind": r["kind"]})
            return [f"Cắt đứt **{self.reg.karma_kinds[r['kind']]['name']}** · Nhân Quả Thạch −{cost} · nhân quả bản thân {k}"]
