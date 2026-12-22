"""Talent Service: linh căn (tiến hóa, tẩy luyện có giới hạn) và thể chất (cây tiến hóa)."""
from __future__ import annotations

import json
import random

from ..core.clock import now
from ..core.errors import GameError
from .base import Service

REROLL_COOLDOWN = 30 * 86400


class TalentService(Service):
    async def info(self, pid: int) -> dict:
        ctx = await self.game.players.load(pid)
        root = self.reg.roots[ctx.talents["root_id"]]
        body = self.reg.bodies[ctx.talents["body_id"]]
        mut = self.reg.mutations.get(ctx.talents["mutation_id"] or "")
        root_evo = None
        if root.get("evolve"):
            ev = root["evolve"]
            el = root["elements"][0]
            best = max([d["level"] for d in ctx.daos if self.reg.daos[d["dao_id"]]["element"] == el] or [0])
            root_evo = {"to": self.reg.roots[ev["to"]], "purity": (ctx.talents["root_purity"], ev["purity"]),
                        "dao": (best, ev["dao_element_level"]), "ok": ctx.talents["root_purity"] >= ev["purity"] and best >= ev["dao_element_level"]}
        body_evo = None
        if body.get("evolve"):
            ev = body["evolve"]
            have = await self.inv.count(self.db, pid, ev["item"])
            body_evo = {"to": self.reg.bodies[ev["to"]], "realm": (ctx.realm_idx, ev["realm"]),
                        "the_chat": (ctx.stats["the_chat"], ev["stat_the_chat"]), "item": (have, ev["qty"], ev["item"]),
                        "ok": ctx.realm_idx >= ev["realm"] and ctx.stats["the_chat"] >= ev["stat_the_chat"] and have >= ev["qty"]}
        tree = [b for b in self.reg.bodies.values() if b["line"] == body["line"]]
        return {"ctx": ctx, "root": root, "body": body, "mutation": mut, "root_evo": root_evo, "body_evo": body_evo,
                "tree": tree, "purity": ctx.talents["root_purity"], "history": json.loads(ctx.talents["history"])}

    async def purify(self, tx, pid: int, amount: int) -> int:
        await tx.execute("UPDATE player_talents SET root_purity=MIN(100, root_purity+?) WHERE player_id=?", (amount, pid))
        return await tx.fetchval("SELECT root_purity FROM player_talents WHERE player_id=?", (pid,))

    async def evolve_root(self, pid: int) -> str:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            root = self.reg.roots[ctx.talents["root_id"]]
            ev = root.get("evolve")
            if not ev:
                raise GameError("Linh căn này không có nhánh tiến hóa trực tiếp. Hãy nâng độ tinh thuần hoặc phá hạn để biến dị.")
            el = root["elements"][0]
            best = max([d["level"] for d in ctx.daos if self.reg.daos[d["dao_id"]]["element"] == el] or [0])
            if ctx.talents["root_purity"] < ev["purity"] or best < ev["dao_element_level"]:
                raise GameError(f"Điều kiện: {ev['desc']}. Hiện: tinh thuần {ctx.talents['root_purity']}%, đại đạo hệ cấp {best}.")
            hist = json.loads(ctx.talents["history"])
            hist.append({"ts": now(), "event": f"Tiến hóa {root['name']} → {self.reg.roots[ev['to']]['name']}"})
            await tx.execute("UPDATE player_talents SET root_id=?, root_purity=80, history=? WHERE player_id=?",
                             (ev["to"], json.dumps(hist, ensure_ascii=False), pid))
            return self.reg.roots[ev["to"]]["name"]

    async def reroll_root(self, tx, pid: int, rng: random.Random) -> str:
        """Tẩy Căn Lệnh: giới hạn 30 ngày/lần trên toàn tài khoản để chống khai thác."""
        last = await tx.fetchval("SELECT last_root_reroll FROM accounts WHERE user_id=?", (pid,), 0)
        if now() - last < REROLL_COOLDOWN:
            days = (REROLL_COOLDOWN - (now() - last)) // 86400 + 1
            raise GameError(f"Linh căn vừa tẩy luyện, cần chờ {days} ngày nữa.")
        origin = await tx.fetchval("SELECT origin FROM players WHERE player_id=?", (pid,))
        old = await tx.fetchone("SELECT * FROM player_talents WHERE player_id=?", (pid,))
        root, purity = self.game.players.roll_root(rng, origin)
        hist = json.loads(old["history"])
        hist.append({"ts": now(), "event": f"Tẩy luyện: {self.reg.roots[old['root_id']]['name']} → {self.reg.roots[root]['name']}"})
        await tx.execute("UPDATE player_talents SET root_id=?, root_purity=?, history=?, last_change_ts=? WHERE player_id=?",
                         (root, purity, json.dumps(hist, ensure_ascii=False), now(), pid))
        await tx.execute("UPDATE accounts SET last_root_reroll=? WHERE user_id=?", (now(), pid))
        return f"Linh căn tẩy luyện thành **{self.reg.roots[root]['name']}** (tinh thuần {purity}%)"

    async def evolve_body(self, pid: int) -> str:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            body = self.reg.bodies[ctx.talents["body_id"]]
            ev = body.get("evolve")
            if not ev:
                raise GameError("Thể chất đã ở đỉnh cây tiến hóa." if body["tier"] else
                                "Phàm Thể không thể tiến hóa trực tiếp — cần cơ duyên (Tinh huyết) để thức tỉnh một nhánh linh thể.")
            if ctx.realm_idx < ev["realm"]:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(ev['realm'])['name']}**.")
            if ctx.stats["the_chat"] < ev["stat_the_chat"]:
                raise GameError(f"Cần thể chất ≥ {ev['stat_the_chat']} (hiện {ctx.stats['the_chat']}).")
            await self.inv.remove(tx, pid, ev["item"], ev["qty"])
            hist = json.loads(ctx.talents["history"])
            hist.append({"ts": now(), "event": f"Thể chất tiến hóa → {self.reg.bodies[ev['to']]['name']}"})
            await tx.execute("UPDATE player_talents SET body_id=?, history=? WHERE player_id=?",
                             (ev["to"], json.dumps(hist, ensure_ascii=False), pid))
            return self.reg.bodies[ev["to"]]["name"]

    async def awaken_body(self, pid: int, line_item: str) -> str:
        """Phàm Thể dùng Tinh huyết để thức tỉnh nhánh linh thể tầng 1."""
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            if ctx.talents["body_id"] != "pham_the":
                raise GameError("Chỉ Phàm Thể mới có thể thức tỉnh nhánh mới.")
            line = line_item.replace("_tinh_huyet", "")
            target = next((b for b in self.reg.bodies.values() if b["line"] == line and b["tier"] == 1), None)
            if not target:
                raise GameError("Tinh huyết không hợp lệ.")
            await self.inv.remove(tx, pid, line_item, 1)
            hist = json.loads(ctx.talents["history"])
            hist.append({"ts": now(), "event": f"Thức tỉnh {target['name']}"})
            await tx.execute("UPDATE player_talents SET body_id=?, history=? WHERE player_id=?",
                             (target["id"], json.dumps(hist, ensure_ascii=False), pid))
            return target["name"]
