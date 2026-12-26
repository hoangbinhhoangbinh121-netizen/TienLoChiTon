"""Profession Service: 20 nghề, cấp độ, chuyên môn, công cụ, chế tạo theo công thức, quan hệ liên nghề."""
from __future__ import annotations

import json
import random

from ..core import bignum
from ..core.clock import now
from ..core.errors import GameError
from ..core.events import ITEM_ACQUIRED, PROFESSION_ADVANCED
from .base import Service

MAX_PROFESSIONS = 3


def exp_to_next(level: int) -> int:
    return 50 * level * level + 50


class ProfessionService(Service):
    async def learn(self, pid: int, prof_id: str) -> str:
        p = self.reg.professions.get(prof_id)
        if not p:
            raise GameError("Nghề nghiệp không tồn tại.")
        async with self.db.tx() as tx:
            rows = await tx.fetchall("SELECT profession_id FROM player_professions WHERE player_id=?", (pid,))
            if any(r[0] == prof_id for r in rows):
                raise GameError("Đã học nghề này.")
            realm = await tx.fetchval("SELECT realm_idx FROM player_realms WHERE player_id=?", (pid,), 0)
            limit = MAX_PROFESSIONS + realm // 6
            if len(rows) >= limit:
                raise GameError(f"Cảnh giới hiện tại chỉ kiêm được {limit} nghề.")
            await tx.execute("INSERT INTO player_professions(player_id, profession_id) VALUES (?,?)", (pid, prof_id))
            return f"Bái nhập nghề **{p['name']}**"

    def level(self, ctx, prof_id: str) -> int:
        """Cấp nghề của người chơi (0 nếu chưa học) — các hệ V1.1.0 dùng để cộng hiệu quả nghề."""
        p = ctx.professions.get(prof_id)
        return p["level"] if p else 0

    def recipes_for(self, prof_id: str) -> list[dict]:
        return sorted([r for r in self.reg.recipes.values() if r["profession"] == prof_id], key=lambda r: r["level_req"])

    async def tool_bonus(self, q, pid: int, prof_id: str) -> int:
        best = 0
        for tid in self.reg.professions[prof_id]["tools"]:
            if await self.inv.count(q, pid, tid) > 0:
                best = max(best, self.reg.items[tid]["tool_bonus"])
        return best

    def spec_effects(self, prow: dict) -> dict[str, int]:
        p = self.reg.professions[prow["profession_id"]]
        chosen = json.loads(prow["specs"])
        out: dict[str, int] = {}
        for s in p["spec_tree"]:
            if s["id"] in chosen:
                out[s["effect"]] = out.get(s["effect"], 0) + s["value"]
        return out

    async def choose_spec(self, pid: int, prof_id: str, spec_id: str) -> str:
        p = self.reg.professions.get(prof_id)
        if not p:
            raise GameError("Nghề không tồn tại.")
        spec = next((s for s in p["spec_tree"] if s["id"] == spec_id), None)
        if not spec:
            raise GameError("Chuyên môn không tồn tại.")
        async with self.db.tx() as tx:
            row = await tx.fetchone("SELECT * FROM player_professions WHERE player_id=? AND profession_id=?", (pid, prof_id))
            if not row:
                raise GameError("Chưa học nghề này.")
            if row["level"] < spec["level_req"]:
                raise GameError(f"Cần cấp nghề {spec['level_req']}.")
            specs = json.loads(row["specs"])
            if spec_id in specs:
                raise GameError("Đã lĩnh hội chuyên môn này.")
            specs.append(spec_id)
            await tx.execute("UPDATE player_professions SET specs=? WHERE player_id=? AND profession_id=?", (json.dumps(specs), pid, prof_id))
            return f"Lĩnh hội chuyên môn **{spec['name']}** ({spec['effect']} {spec['value']:+d}%)"

    async def craft(self, pid: int, recipe_id: str, times: int = 1, rng: random.Random | None = None) -> dict:
        rng = rng or random.Random()
        rc = self.reg.recipes.get(recipe_id)
        if not rc:
            raise GameError("Công thức không tồn tại.")
        if not 1 <= times <= 10:
            raise GameError("Mỗi lần chế tạo 1–10 mẻ.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            prow = ctx.professions.get(rc["profession"])
            if not prow:
                raise GameError(f"Chưa học nghề **{self.reg.professions[rc['profession']]['name']}**.")
            if prow["level"] < rc["level_req"]:
                raise GameError(f"Cần cấp nghề {rc['level_req']} (hiện {prow['level']}).")
            spec = self.spec_effects(prow)
            cost_mult = (100 + spec.get("cost_pct", 0)) / 100
            for _ in range(times):
                for inp in rc["inputs"]:
                    await self.inv.remove(tx, pid, inp["item"], inp["qty"])
                for cur, amt in rc["cost"].items():
                    await self.cur.add(tx, pid, cur, -int(bignum.to_int(amt) * cost_mult))
            bonus = self.game.stats.bonus_pct(ctx)
            tool = await self.tool_bonus(tx, pid, rc["profession"])
            room = ctx.buildings.get("luyen_dan_phong", 0) * 3 if rc["profession"] == "luyen_dan_su" else 0
            chance = min(98, rc["base_success"] + tool + spec.get("success_pct", 0) + (prow["level"] - rc["level_req"]) * 2 + room)
            craft_pct = bonus.get("craft_pct", 0) + spec.get("extra_pct", 0)
            made = 0
            for _ in range(times):
                if rng.randint(1, 100) <= chance:
                    q = rc["qty"]
                    if rng.random() * 100 < craft_pct:
                        q += 1
                    made += q
            lines = []
            out_item = self.reg.items[rc["output"]]
            if made:
                await self.inv.add(tx, pid, rc["output"], made, origin=f"chế tạo bởi {ctx.player['dao_hieu']}")
                await tx.emit(ITEM_ACQUIRED, {"player_id": pid, "item": rc["output"], "count": made, "source": "craft"})
                lines.append(f"{self.em.item(out_item)} Thành phẩm: **{out_item['name']}** ×{made}")
            else:
                lines.append("Thất bại toàn bộ — nguyên liệu hóa thành tro bụi.")
            exp = rc["exp"] * times * (1 if made else 0.4)
            level, cur_exp = prow["level"], prow["exp"] + int(exp)
            maxlv = self.reg.professions[rc["profession"]]["max_level"]
            leveled = False
            while level < maxlv and cur_exp >= exp_to_next(level):
                cur_exp -= exp_to_next(level)
                level += 1
                leveled = True
            await tx.execute("UPDATE player_professions SET level=?, exp=?, crafted=crafted+? WHERE player_id=? AND profession_id=?",
                             (level, cur_exp, times, pid, rc["profession"]))
            await tx.execute("UPDATE player_stats SET fatigue=MAX(0, fatigue-?) WHERE player_id=?", (3 * times, pid))
            lines.append(f"Kinh nghiệm nghề +{int(exp)} (tỉ lệ thành công {chance}%)")
            if leveled:
                p = self.reg.professions[rc["profession"]]
                lines.append(f"🎖️ **{p['name']}** thăng cấp **{level}**")
                for tt in p["titles"]:
                    if prow["level"] < tt["level"] <= level:
                        tid = self._title_id(tt["title"])
                        await tx.execute("INSERT OR IGNORE INTO player_titles(player_id, title_id, obtained_at) VALUES (?,?,?)",
                                         (pid, tid, now()))
                        lines.append(f"Danh hiệu nghề: **{tt['title']}**")
                await tx.emit(PROFESSION_ADVANCED, {"player_id": pid, "profession": rc["profession"], "level": level})
            for _ in range(times):
                await tx.emit("CRAFT_DONE", {"player_id": pid, "profession": rc["profession"], "recipe": recipe_id})
            await self.game.daos.record_action(tx, pid, "craft", 3 * times)
            return {"lines": lines, "made": made, "chance": chance}

    def _title_id(self, title: str) -> str:
        from ..core.text import strip_accents
        import re
        return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]", "_", strip_accents(title).lower())).strip("_")
