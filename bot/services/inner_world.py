"""Inner World Service: nội cảnh thế giới — mở rộng, địa hình, kiến trúc, quy luật, sinh thái, thu hoạch."""
from __future__ import annotations

import json
import random

from ..core import bignum
from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError
from .base import Service

HARVEST_MIN_INTERVAL = 3600
HARVEST_MAX_HOURS = 24


class InnerWorldService(Service):
    def stage_def(self, idx: int) -> dict:
        return self.reg.inner_world["stages"][idx]

    async def view(self, pid: int) -> dict:
        ctx = await self.game.players.load(pid)
        inner = ctx.inner
        st = self.stage_def(inner["stage"])
        nxt = self.stage_def(inner["stage"] + 1) if inner["stage"] + 1 < len(self.reg.inner_world["stages"]) else None
        hours = min(HARVEST_MAX_HOURS, (now() - inner["last_harvest_ts"]) / 3600)
        return {"ctx": ctx, "stage": st, "next": nxt, "buildings": ctx.buildings, "terrains": json.loads(inner["terrains"]),
                "laws": json.loads(inner["laws"]), "pending_hours": hours, "balance": inner["balance"], "area": inner["area"],
                "civilization": inner["civilization"]}

    async def expand(self, pid: int, terrain: str, amount: int = 1) -> str:
        if terrain not in {t["id"] for t in self.reg.inner_world["terrains"]}:
            raise GameError("Địa hình không hợp lệ.")
        if not 1 <= amount <= 50:
            raise GameError("Mỗi lần mở rộng 1–50 mẫu.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            inner = ctx.inner
            cost = 200 * (inner["stage"] + 1) * amount * (1 + inner["area"] // 50)
            await self.cur.add(tx, pid, "linh_thach", -cost)
            terrains = json.loads(inner["terrains"])
            terrains[terrain] = terrains.get(terrain, 0) + amount
            # địa hình cân bằng: thủy vực/rừng cổ +, hỏa sơn/khoáng -
            bal = {"thuy_vuc": 1, "rung_co": 1, "thao_nguyen": 1, "hoa_son": -1, "son_mach": 0, "tinh_khong": 0}.get(terrain, 0)
            await tx.execute("UPDATE inner_worlds SET area=area+?, terrains=?, balance=MAX(-20, MIN(20, balance+?)) WHERE player_id=?",
                             (amount, json.dumps(terrains), bal * (1 if amount < 5 else 2), pid))
            await tx.emit("INNER_EXPANDED", {"player_id": pid, "amount": amount})
            name = next(t["name"] for t in self.reg.inner_world["terrains"] if t["id"] == terrain)
            return f"Mở rộng **{amount}** mẫu {name} (−{bignum.fmt(cost)} Linh Thạch)"

    async def build(self, pid: int, building_id: str) -> str:
        b = self.reg.inner_buildings.get(building_id)
        if not b:
            raise GameError("Kiến trúc không tồn tại.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            st = self.stage_def(ctx.inner["stage"])
            lvl = ctx.buildings.get(building_id, 0)
            if b.get("civilization") and not st["civilization"]:
                raise GameError("Văn minh giả lập chỉ hình thành từ giai đoạn **Tiểu Thế Giới**.")
            if lvl == 0 and len(ctx.buildings) >= st["max_buildings"]:
                raise GameError(f"Giai đoạn {st['name']} chỉ chứa tối đa {st['max_buildings']} loại kiến trúc.")
            if lvl >= b["max"]:
                raise GameError("Kiến trúc đã đạt cấp tối đa.")
            if lvl >= 5 * (ctx.inner["stage"] + 1):
                raise GameError("Cần nâng giai đoạn nội cảnh để nâng cấp tiếp.")
            cost = 500 * (lvl + 1) ** 2 * (ctx.inner["stage"] + 1)
            await self.cur.add(tx, pid, "linh_thach", -cost)
            await tx.execute("INSERT INTO inner_world_buildings(player_id, building_id, level) VALUES (?,?,1) "
                             "ON CONFLICT(player_id, building_id) DO UPDATE SET level=level+1", (pid, building_id))
            await tx.execute("UPDATE inner_worlds SET balance=MAX(-20, MIN(20, balance+?)) WHERE player_id=?", (b["balance"], pid))
            if building_id == "van_minh_thanh":
                await tx.execute("UPDATE inner_worlds SET civilization=civilization+1 WHERE player_id=?", (pid,))
            await tx.emit("INNER_BUILT", {"player_id": pid, "building": building_id, "level": lvl + 1})
            return f"{b['name']} đạt cấp **{lvl + 1}** (−{bignum.fmt(cost)} Linh Thạch)"

    async def set_law(self, pid: int, law_id: str) -> str:
        law = next((l for l in self.reg.inner_world["laws"] if l["id"] == law_id), None)
        if not law:
            raise GameError("Quy luật không tồn tại.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            if ctx.inner["stage"] < law["stage"]:
                raise GameError(f"Cần nội cảnh giai đoạn **{self.stage_def(law['stage'])['name']}**.")
            laws = json.loads(ctx.inner["laws"])
            if law_id in laws:
                raise GameError("Quy luật này đã được thiết lập.")
            if len(laws) >= max(1, ctx.inner["stage"] - 3):
                raise GameError("Nội cảnh chưa đủ vững để thêm quy luật.")
            await self.cur.add(tx, pid, "dao_tinh", -(2 + len(laws) * 2))
            laws.append(law_id)
            await tx.execute("UPDATE inner_worlds SET laws=? WHERE player_id=?", (json.dumps(laws), pid))
            return f"Thiết lập **{law['name']}**"

    async def stabilize(self, pid: int) -> str:
        """Khắc phục mất cân bằng sinh thái."""
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            bal = ctx.inner["balance"]
            if bal == 0:
                raise GameError("Sinh thái nội cảnh đang cân bằng.")
            cost = 300 * abs(bal) * (ctx.inner["stage"] + 1)
            await self.cur.add(tx, pid, "linh_thach", -cost)
            await tx.execute("UPDATE inner_worlds SET balance=0 WHERE player_id=?", (pid,))
            return f"Điều hòa sinh thái (độ lệch {bal} → 0), −{bignum.fmt(cost)} Linh Thạch"

    async def advance_stage(self, pid: int) -> str:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            stages = self.reg.inner_world["stages"]
            if ctx.inner["stage"] + 1 >= len(stages):
                raise GameError("Nội cảnh đã đạt Độc Lập Kỷ Nguyên.")
            nxt = stages[ctx.inner["stage"] + 1]
            if ctx.realm_idx < nxt["realm_req"]:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(nxt['realm_req'])['name']}**.")
            if ctx.inner["area"] < nxt["area_req"]:
                raise GameError(f"Cần diện tích ≥ {nxt['area_req']} mẫu (hiện {ctx.inner['area']}).")
            if abs(ctx.inner["balance"]) > 5:
                raise GameError("Sinh thái mất cân bằng (|độ lệch| > 5), cần điều hòa trước.")
            for cur, amt in nxt["cost"].items():
                await self.cur.add(tx, pid, cur, -bignum.to_int(amt))
            await tx.execute("UPDATE inner_worlds SET stage=? WHERE player_id=?", (nxt["idx"], pid))
            await tx.emit("INNER_STAGE_UP", {"player_id": pid, "stage": nxt["idx"]})
            return f"Nội cảnh diễn hóa thành **{nxt['name']}** — tu luyện +{nxt['cultivation_pct']}%"

    async def harvest(self, pid: int, rng: random.Random | None = None) -> list[str]:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            elapsed = now() - ctx.inner["last_harvest_ts"]
            if elapsed < HARVEST_MIN_INTERVAL:
                raise GameError(f"Nội cảnh cần thêm {(HARVEST_MIN_INTERVAL - elapsed) // 60 + 1} phút để sinh trưởng.")
            hours = min(HARVEST_MAX_HOURS, elapsed // 3600)
            laws = json.loads(ctx.inner["laws"])
            mult = (1.2 if "luat_sinh_truong" in laws else 1.0) * (1 - min(0.5, abs(ctx.inner["balance"]) * 0.03))
            terrains = json.loads(ctx.inner["terrains"])
            lines = []
            tier = min(79, ctx.inner["stage"] * 10 + ctx.realm_idx)
            herbs = [i for i in self.reg.items.values() if i["category"] == "linh_duoc" and i["grade"] <= tier // 6 + 1]
            ores = [i for i in self.reg.items.values() if i["category"] == "khoang_thach" and i["grade"] <= tier // 6 + 1 and "use" not in i]
            beasts_in = [b for b in ctx.beasts if b["in_inner_world"]]
            for bid, lvl in ctx.buildings.items():
                b = self.reg.inner_buildings[bid]
                if b["effect"] != "yield" and b["yield"] is None:
                    continue
                qty = int(lvl * hours * mult * b["per_level"] / 2)
                if b["yield"] == "herb" and herbs:
                    qty += terrains.get("thao_nguyen", 0) // 5
                    if qty > 0:
                        it = rng.choice(herbs)
                        await self.inv.add(tx, pid, it["id"], qty, origin="nội cảnh")
                        lines.append(f"{self.em.item(it)} {it['name']} ×{qty}")
                elif b["yield"] == "ore" and ores:
                    qty += terrains.get("hoa_son", 0) // 5
                    if qty > 0:
                        it = rng.choice(ores)
                        await self.inv.add(tx, pid, it["id"], qty, origin="nội cảnh")
                        lines.append(f"{self.em.item(it)} {it['name']} ×{qty}")
                elif b["yield"] == "beast_food":
                    if qty > 0:
                        await self.inv.add(tx, pid, "linh_coc", qty, origin="nội cảnh")
                        lines.append(f"{self.em.item(self.reg.items['linh_coc'])} Linh Cốc ×{qty}")
                    for bb in beasts_in:
                        await tx.execute("UPDATE player_beasts SET exp=exp+? WHERE beast_uid=?", (int(20 * hours * lvl), bb["beast_uid"]))
                    if beasts_in:
                        lines.append(f"🐾 {len(beasts_in)} linh thú trong nội cảnh nhận kinh nghiệm")
                elif b["yield"] == "fragment":
                    for _ in range(min(5, int(hours * lvl * b["per_level"] / 20))):
                        lines.append(await self.game.daos.gain_fragment(tx, ctx, rng, source="Đạo Đài nội cảnh"))
                elif b["yield"] == "linh_thach":
                    amt = int(200 * lvl * hours * mult * (1 + ctx.inner["civilization"] / 10))
                    if amt:
                        await self.cur.add(tx, pid, "linh_thach", amt)
                        lines.append(f"{self.em.get('currency.spirit_stone')} Văn minh nội cảnh cống nạp {bignum.fmt(amt)} Linh Thạch")
            if not lines:
                lines.append("Nội cảnh chưa có kiến trúc sản xuất. Xây **Dược Viên**, **Khoáng Mạch**...")
            await tx.execute("UPDATE inner_worlds SET last_harvest_ts=? WHERE player_id=?", (now(), pid))
            await self.game.daos.record_action(tx, pid, "harvest", int(hours))
            await tx.emit("INNER_HARVESTED", {"player_id": pid, "hours": hours})
            return lines

    async def closed_evolve(self, tx: Tx, ctx, hours: int) -> list[str]:
        """Bế quan Diễn hóa nội cảnh: tăng diện tích & kéo cân bằng về 0."""
        area = hours * (1 + ctx.inner["stage"])
        bal = ctx.inner["balance"]
        new_bal = bal - (1 if bal > 0 else -1 if bal < 0 else 0) * min(abs(bal), hours)
        await tx.execute("UPDATE inner_worlds SET area=area+?, balance=? WHERE player_id=?", (area, new_bal, ctx.pid))
        return [f"Nội cảnh mở rộng +{area} mẫu, độ lệch sinh thái {bal} → {new_bal}"]
