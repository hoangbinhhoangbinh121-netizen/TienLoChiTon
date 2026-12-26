"""Dao Service: 108 đại đạo, mảnh đạo lý, bản mệnh đạo chủng (ghi nhận lịch sử, tiến hóa, dung hợp)."""
from __future__ import annotations

import json
import random

from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError
from ..core.events import DAO_AWAKENED
from .base import Service

FRAGMENTS_PER_COMBINE = 3


class DaoService(Service):
    # ---------------------------------------------------------------- mảnh đạo lý
    def daos_for_element(self, el: str) -> list[dict]:
        return [d for d in self.reg.dao_list if d["element"] == el]

    async def gain_fragment(self, tx: Tx, ctx, rng: random.Random, element: str | None = None, dao_id: str | None = None,
                            source: str = "", count: int = 1) -> str:
        if dao_id is None:
            pool = []
            if element:
                pool = self.daos_for_element(element)
            md = ctx.main_dao
            if md and rng.random() < 0.35:
                pool = [self.reg.daos[md["dao_id"]]]
            if not pool:
                tier_cap = 1 + ctx.realm_idx // 6
                pool = [d for d in self.reg.dao_list if d["tier"] <= tier_cap]
            dao_id = rng.choice(pool)["id"]
        mult = self.game.world.fragment_modifier(ctx.player["current_region"])
        count = max(1, int(count * mult + 0.5))
        await tx.execute(
            "INSERT INTO player_dao_fragments(player_id, dao_id, count) VALUES (?,?,?) "
            "ON CONFLICT(player_id, dao_id) DO UPDATE SET count=count+excluded.count", (ctx.pid, dao_id, count))
        await tx.emit("DAO_FRAGMENT_GAINED", {"player_id": ctx.pid, "dao": dao_id, "count": count, "source": source})
        d = self.reg.daos[dao_id]
        return f"{self.em.get(d['emoji'])} Mảnh đạo lý **{d['name']}** ×{count}" + (f" *({source})*" if source else "")

    async def fragments(self, pid: int) -> list[dict]:
        rows = await self.db.fetchall("SELECT * FROM player_dao_fragments WHERE player_id=? AND count>0 ORDER BY count DESC", (pid,))
        return [dict(r) for r in rows]

    async def combine(self, pid: int, dao_id: str) -> list[str]:
        """Kết hợp mảnh đạo lý → lĩnh ngộ/nâng cấp đại đạo (mở khóa nhận thức mới)."""
        d = self.reg.daos.get(dao_id)
        if not d:
            raise GameError("Đại đạo không tồn tại.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            frag = await tx.fetchval("SELECT count FROM player_dao_fragments WHERE player_id=? AND dao_id=?", (pid, dao_id), 0)
            row = await tx.fetchone("SELECT * FROM player_daos WHERE player_id=? AND dao_id=?", (pid, dao_id))
            level = row["level"] if row else 0
            if level >= 9:
                raise GameError("Đại đạo này đã Hợp Đạo (cấp tối đa).")
            need = d["evolve"]["level_req_fragments"][level]
            realm_need = d["evolve"]["level_realm_req"][level]
            if ctx.realm_idx < realm_need:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(realm_need)['name']}** để lĩnh ngộ cấp tiếp theo.")
            if frag < need:
                raise GameError(f"Cần {need} mảnh đạo lý {d['name']}, hiện có {frag}.")
            await tx.execute("UPDATE player_dao_fragments SET count=count-?, combined_total=combined_total+? WHERE player_id=? AND dao_id=?",
                             (need, need, pid, dao_id))
            if row:
                await tx.execute("UPDATE player_daos SET level=level+1 WHERE player_id=? AND dao_id=?", (pid, dao_id))
            else:
                is_main = 0 if ctx.main_dao else 1
                await tx.execute("INSERT INTO player_daos(player_id, dao_id, level, is_main) VALUES (?,?,1,?)", (pid, dao_id, is_main))
            new_level = level + 1
            names = self.reg.meta["dao_levels"]
            lines = [f"{self.em.get(d['emoji'])} **{d['name']}** đạt **{names[new_level]}** (cấp {new_level})"]
            if new_level == 1:
                lines.append(f"Thức tỉnh đại đạo — bị động: +{d['passive']['pct_per_level']}% {d['passive']['stat']} mỗi cấp.")
                await tx.emit(DAO_AWAKENED, {"player_id": pid, "dao": dao_id})
            if new_level == 3:
                lines.append(f"Lĩnh ngộ thần thông chủ động **{d['active']['skill_name']}** (khi là đại đạo chủ tu).")
            if new_level == 5:
                lines.append(f"Ngưng tụ **{d['inscription']}**.")
            if new_level == 6:
                lines.append(f"Ngộ ra **{d['intent']}**.")
            if new_level == 7:
                lines.append(f"Triển khai **{d['domain']}** (Đạo vực, cần cảnh giới Đạo Vực Cảnh).")
            await tx.execute("UPDATE player_stats SET cam_ngo=cam_ngo+? WHERE player_id=?", (need, pid))
            await tx.emit("DAO_FRAGMENTS_COMBINED", {"player_id": pid, "dao": dao_id, "count": need})
            lines += await self.record_action(tx, pid, "ngodao", need)
            return lines

    async def set_main(self, pid: int, dao_id: str) -> str:
        async with self.db.tx() as tx:
            row = await tx.fetchone("SELECT level FROM player_daos WHERE player_id=? AND dao_id=?", (pid, dao_id))
            if not row or row["level"] < 1:
                raise GameError("Đạo hữu chưa lĩnh ngộ đại đạo này.")
            last = await self.counters.get(tx, pid, "dao_main_change")
            if now() - last < 86400:
                raise GameError("Chỉ có thể đổi đại đạo chủ tu mỗi 24 giờ.")
            await tx.execute("UPDATE player_daos SET is_main=0 WHERE player_id=?", (pid,))
            await tx.execute("UPDATE player_daos SET is_main=1 WHERE player_id=? AND dao_id=?", (pid, dao_id))
            await tx.execute("INSERT INTO player_counters(player_id, counter, value) VALUES (?,?,?) "
                             "ON CONFLICT(player_id, counter) DO UPDATE SET value=excluded.value", (pid, "dao_main_change", now()))
            return self.reg.daos[dao_id]["name"]

    def relation(self, a: str, b: str) -> str:
        da, db_ = self.reg.daos[a], self.reg.daos[b]
        if da["generates"] == db_["group"]:
            return "tương sinh"
        if da["counters"] == db_["group"]:
            return "tương khắc"
        return "trung lập"

    # ---------------------------------------------------------------- đạo chủng
    def branch_for_action(self, action: str) -> str | None:
        for b in self.reg.dao_seed["branches"]:
            if action in b["actions"]:
                return b["id"]
        return None

    async def record_action(self, tx: Tx, pid: int, action: str, amount: int = 1) -> list[str]:
        """Đạo chủng ghi nhận lịch sử hành động → nhánh phát triển + sinh trưởng."""
        branch = self.branch_for_action(action)
        if not branch:
            return []
        row = await tx.fetchone("SELECT * FROM player_dao_seeds WHERE player_id=?", (pid,))
        if not row:
            return []
        branches = json.loads(row["branches"])
        branches[branch] = branches.get(branch, 0) + amount
        growth = row["growth"] + amount
        await tx.execute("UPDATE player_dao_seeds SET branches=?, growth=? WHERE player_id=?", (json.dumps(branches), growth, pid))
        return []

    def seed_info(self, seed: dict) -> dict:
        stages = self.reg.dao_seed["stages"]
        st = seed["stage"]
        nxt = stages[st + 1] if st + 1 < len(stages) else None
        branches = seed["branches"] if isinstance(seed["branches"], dict) else json.loads(seed["branches"])
        top = sorted(branches.items(), key=lambda kv: -kv[1])
        primary = top[0][0] if top and top[0][1] > 0 else None
        return {"stage": stages[st], "next": nxt, "branches": top, "primary": primary}

    async def evolve_seed(self, pid: int) -> list[str]:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            seed = ctx.seed
            stages = self.reg.dao_seed["stages"]
            if seed["stage"] + 1 >= len(stages):
                raise GameError("Đạo chủng đã đạt Đạo Nguyên.")
            nxt = stages[seed["stage"] + 1]
            if seed["growth"] < nxt["growth_req"]:
                raise GameError(f"Đạo chủng cần {nxt['growth_req']} sinh trưởng (hiện {seed['growth']}). Đa dạng hoạt động để nuôi dưỡng.")
            if ctx.realm_idx < nxt["realm_req"]:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(nxt['realm_req'])['name']}**.")
            if seed["stability"] < 40:
                raise GameError("Đạo chủng bất ổn (độ ổn định < 40). Bế quan Tĩnh tâm để ổn định.")
            hist = json.loads(seed["history"])
            hist.append({"ts": now(), "event": f"Tiến hóa thành {nxt['name']}"})
            info = self.seed_info(seed)
            await tx.execute("UPDATE player_dao_seeds SET stage=?, stability=MIN(100, stability+5), history=? WHERE player_id=?",
                             (nxt["idx"], json.dumps(hist[-30:], ensure_ascii=False), pid))
            await tx.emit("DAO_SEED_EVOLVED", {"player_id": pid, "stage": nxt["idx"]})
            lines = [f"Đạo chủng tiến hóa thành **{nxt['name']}**", f"Kỹ năng đạo chủng: **{nxt['skill']}**"]
            if info["primary"]:
                br = next(b for b in self.reg.dao_seed["branches"] if b["id"] == info["primary"])
                lines.append(f"Nhánh chủ đạo: **{br['name']}** (do lịch sử hành động)")
            return lines

    async def fuse_seed(self, pid: int, a: str, b: str) -> str:
        rule = next((f for f in self.reg.dao_seed["fusion_rules"] if {f["a"], f["b"]} == {a, b}), None)
        if not rule:
            raise GameError("Hai nhánh này không tương thích để dung hợp.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            seed = ctx.seed
            if seed["fusion"]:
                raise GameError(f"Đạo chủng đã dung hợp thành **{seed['fusion']}**.")
            if seed["stage"] < 3:
                raise GameError("Đạo chủng cần đạt **Đạo Thụ** để dung hợp.")
            br = seed["branches"]
            need = 200 * (seed["stage"] + 1)
            if br.get(a, 0) < need or br.get(b, 0) < need:
                raise GameError(f"Mỗi nhánh cần ≥ {need} điểm (hiện {br.get(a, 0)} / {br.get(b, 0)}).")
            hist = json.loads(seed["history"])
            hist.append({"ts": now(), "event": f"Dung hợp thành {rule['result']}"})
            await tx.execute("UPDATE player_dao_seeds SET fusion=?, name=?, stability=MAX(0, stability-15), history=? WHERE player_id=?",
                             (rule["result"], rule["result"], json.dumps(hist[-30:], ensure_ascii=False), pid))
            return rule["result"]
