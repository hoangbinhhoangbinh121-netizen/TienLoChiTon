"""Beast Service: kết duyên, nuôi dưỡng, tiến hóa, thức tỉnh huyết mạch, kỹ năng, đồng hành, nội cảnh, tính cách."""
from __future__ import annotations

import json
import random

from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError
from .base import Service

MAX_BEASTS = 12


def beast_exp_next(level: int) -> int:
    return 40 * level * level + 60


class BeastService(Service):
    async def list(self, pid: int) -> list[dict]:
        return [dict(r) for r in await self.db.fetchall("SELECT * FROM player_beasts WHERE player_id=? ORDER BY active DESC, level DESC", (pid,))]

    async def get(self, q, pid: int, uid: int) -> dict:
        r = await q.fetchone("SELECT * FROM player_beasts WHERE beast_uid=? AND player_id=?", (uid, pid))
        if not r:
            raise GameError("Không tìm thấy linh thú này.")
        return dict(r)

    async def bond(self, pid: int, species_id: str, rng: random.Random | None = None, *, encounter_token: str | None = None) -> dict:
        """Kết duyên với linh thú gặp khi khám phá. encounter_token chống bấm lại nhiều lần."""
        rng = rng or random.Random()
        sp = self.reg.beasts.get(species_id)
        if not sp:
            raise GameError("Linh thú không tồn tại.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            if encounter_token:
                c = await tx.execute("INSERT OR IGNORE INTO welfare_claims(player_id, claim_key, claimed_at) VALUES (?,?,?)",
                                     (pid, f"encounter:{encounter_token}", now()))
                if c.rowcount == 0:
                    raise GameError("Cơ duyên này đã qua.")
            if len(ctx.beasts) >= MAX_BEASTS:
                raise GameError(f"Chỉ nuôi tối đa {MAX_BEASTS} linh thú.")
            rate = sp["catch_rate"] + ctx.stats["khi_van"] // 5 + (10 if "ngu_linh_su" in ctx.professions else 0)
            rate -= max(0, sp["tier"] - ctx.realm_idx // 2) * 5
            if rng.randint(1, 100) > max(3, rate):
                await tx.execute("UPDATE player_stats SET fatigue=MAX(0, fatigue-3) WHERE player_id=?", (pid,))
                return {"ok": False, "rate": rate}
            pers = rng.choice(self.reg.meta["personalities"])
            cur = await tx.execute("INSERT INTO player_beasts(player_id, species_id, personality, obtained_at, active) VALUES (?,?,?,?,?)",
                                   (pid, species_id, pers, now(), 0 if ctx.active_beast else 1))
            await tx.emit("BEAST_BONDED", {"player_id": pid, "species": species_id})
            await self.game.daos.record_action(tx, pid, "beast_feed", 5)
            return {"ok": True, "rate": rate, "uid": cur.lastrowid, "personality": pers}

    async def feed_tx(self, tx: Tx, ctx, food: dict, qty: int) -> list[str]:
        b = ctx.active_beast
        if not b:
            raise GameError("Chưa có linh thú đồng hành (đặt bằng `?linhthu dongHanh <mã>`).")
        use = food["use"]
        pers_mult = 1.5 if b["personality"] == "Tham ăn" else 1.0
        exp = int(use["exp"] * qty * pers_mult * (1 + ctx.buildings.get("thu_lan", 0) * 0.04))
        bond = min(100, b["bond"] + use["bond"] * qty)
        lines = await self._add_exp(tx, b, exp)
        await tx.execute("UPDATE player_beasts SET bond=? WHERE beast_uid=?", (bond, b["beast_uid"]))
        await tx.emit("BEAST_FED", {"player_id": ctx.pid, "beast": b["beast_uid"]})
        await self.game.daos.record_action(tx, ctx.pid, "beast_feed", qty)
        name = b["nickname"] or self.reg.beasts[b["species_id"]]["name"]
        return [f"🐾 {name} +{exp} kinh nghiệm, gắn kết {bond}/100"] + lines

    async def _add_exp(self, tx: Tx, b: dict, exp: int) -> list[str]:
        lvl, cur = b["level"], b["exp"] + exp
        out = []
        while lvl < 100 and cur >= beast_exp_next(lvl):
            cur -= beast_exp_next(lvl)
            lvl += 1
        if lvl != b["level"]:
            out.append(f"Linh thú thăng cấp **{lvl}**")
            skills = json.loads(b["skills"])
            sp = self.reg.beasts[b["species_id"]]
            if lvl >= 10 and sp["skill"] not in skills:
                skills.append(sp["skill"])
                out.append(f"Lĩnh ngộ kỹ năng **{sp['skill']}**")
            await tx.execute("UPDATE player_beasts SET skills=? WHERE beast_uid=?", (json.dumps(skills, ensure_ascii=False), b["beast_uid"]))
        await tx.execute("UPDATE player_beasts SET level=?, exp=? WHERE beast_uid=?", (lvl, cur, b["beast_uid"]))
        return out

    async def set_active(self, pid: int, uid: int) -> str:
        async with self.db.tx() as tx:
            b = await self.get(tx, pid, uid)
            await tx.execute("UPDATE player_beasts SET active=0 WHERE player_id=?", (pid,))
            await tx.execute("UPDATE player_beasts SET active=1, in_inner_world=0 WHERE beast_uid=?", (uid,))
            return f"**{b['nickname'] or self.reg.beasts[b['species_id']]['name']}** trở thành linh thú đồng hành"

    async def toggle_inner(self, pid: int, uid: int) -> str:
        async with self.db.tx() as tx:
            b = await self.get(tx, pid, uid)
            stage = await tx.fetchval("SELECT stage FROM inner_worlds WHERE player_id=?", (pid,), 0)
            if stage < 1:
                raise GameError("Nội cảnh cần đạt **Đạo Thụ** để nuôi linh thú.")
            new = 0 if b["in_inner_world"] else 1
            await tx.execute("UPDATE player_beasts SET in_inner_world=?, active=CASE WHEN ?=1 THEN 0 ELSE active END WHERE beast_uid=?",
                             (new, new, uid))
            return "Đưa linh thú vào nội cảnh" if new else "Đưa linh thú ra khỏi nội cảnh"

    async def rename(self, pid: int, uid: int, name: str) -> str:
        from ..core.text import valid_name
        if not valid_name(name):
            raise GameError("Tên không hợp lệ.")
        async with self.db.tx() as tx:
            await self.get(tx, pid, uid)
            await tx.execute("UPDATE player_beasts SET nickname=? WHERE beast_uid=?", (name.strip(), uid))
            return f"Đặt tên linh thú: **{name.strip()}**"

    async def evolve(self, pid: int, uid: int) -> str:
        async with self.db.tx() as tx:
            b = await self.get(tx, pid, uid)
            sp = self.reg.beasts[b["species_id"]]
            if not sp["evolve_to"]:
                raise GameError("Linh thú đã ở hình thái cuối.")
            if b["level"] < sp["evolve_level"]:
                raise GameError(f"Cần đạt cấp {sp['evolve_level']} (hiện {b['level']}).")
            if b["bond"] < 50:
                raise GameError("Cần gắn kết ≥ 50.")
            parts = [i for i in self.reg.items.values() if i["category"] == "nguyen_lieu" and "Yêu Đan" in i["name"]]
            part = parts[min(len(parts) - 1, sp["tier"] // 4)]
            await self.inv.remove(tx, pid, part["id"], 1 + sp["stage"])
            await tx.execute("UPDATE player_beasts SET species_id=? WHERE beast_uid=?", (sp["evolve_to"], uid))
            return f"Linh thú tiến hóa thành **{self.reg.beasts[sp['evolve_to']]['name']}** (tiêu hao {part['name']} ×{1 + sp['stage']})"

    async def awaken(self, pid: int, uid: int) -> str:
        async with self.db.tx() as tx:
            b = await self.get(tx, pid, uid)
            sp = self.reg.beasts[b["species_id"]]
            if b["bloodline"] >= 3:
                raise GameError("Huyết mạch đã thức tỉnh hoàn toàn.")
            need = 30 + b["bloodline"] * 25
            if b["level"] < need:
                raise GameError(f"Cần linh thú cấp {need}.")
            parts = [i for i in self.reg.items.values() if "Tinh Huyết Thú" in i["name"]]
            part = parts[min(len(parts) - 1, b["bloodline"])]
            await self.inv.remove(tx, pid, part["id"], 2)
            await tx.execute("UPDATE player_beasts SET bloodline=bloodline+1, bond=MIN(100, bond+10) WHERE beast_uid=?", (uid,))
            return f"Thức tỉnh **{sp['bloodline']}** tầng {b['bloodline'] + 1}"

    async def train(self, pid: int, uid: int) -> list[str]:
        """Huấn luyện bằng linh thạch (thay thức ăn)."""
        async with self.db.tx() as tx:
            b = await self.get(tx, pid, uid)
            cost = 100 * b["level"]
            await self.cur.add(tx, pid, "linh_thach", -cost)
            exp = 30 * b["level"]
            lines = await self._add_exp(tx, b, exp)
            await tx.execute("UPDATE player_beasts SET bond=MIN(100, bond+1) WHERE beast_uid=?", (uid,))
            return [f"Huấn luyện tốn {cost} Linh Thạch, +{exp} kinh nghiệm"] + lines

    def support_bonus(self, beast: dict | None, kind: str) -> float:
        if not beast:
            return 0.0
        sp = self.reg.beasts[beast["species_id"]]
        if sp["support"] != kind:
            return 0.0
        return 0.05 + beast["bond"] / 1000 + beast["bloodline"] * 0.03
