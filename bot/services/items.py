"""Item Service: sử dụng, trang bị/tháo, cường hóa, khảm đạo văn, phân giải, khóa, nguồn gốc, pháp bảo linh trí."""
from __future__ import annotations

import json
import random

from ..core import bignum
from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError
from ..core.events import ITEM_CONSUMED
from .base import Service

SLOTS = {"vu_khi": "Vũ khí", "ho_than": "Hộ thân", "bao_vat": "Bảo vật", "phu_tro": "Phụ trợ"}
SENTIENCE_STAGES = [(0, "Vô linh"), (100, "Sơ sinh linh trí"), (400, "Linh trí khai mở"), (1200, "Khí linh thành hình"), (3000, "Khí linh thông thiên")]


class ItemService(Service):
    def sentience_name(self, value: int) -> str:
        name = SENTIENCE_STAGES[0][1]
        for th, n in SENTIENCE_STAGES:
            if value >= th:
                name = n
        return name

    def inscription_bonus(self, inst: dict) -> dict[str, float]:
        out: dict[str, float] = {}
        for iid in json.loads(inst.get("inscriptions") or "[]"):
            it = self.reg.items.get(iid)
            if it and it.get("inscription"):
                k = it["inscription"]["stat"]
                out[k] = out.get(k, 0) + it["inscription"]["pct"]
        sent = inst.get("sentience", 0)
        if sent >= 400:
            out["atk"] = out.get("atk", 0) + min(20, sent / 200)
        return out

    # ---------------------------------------------------------------- sử dụng
    async def use(self, pid: int, item_id: str, qty: int = 1, choice: str | None = None, rng: random.Random | None = None) -> list[str]:
        rng = rng or random.Random()
        it = self.reg.item(item_id)
        use = it.get("use")
        if not use:
            raise GameError(f"**{it['name']}** không thể sử dụng trực tiếp.")
        if not 1 <= qty <= 99:
            raise GameError("Số lượng 1–99.")
        t = use["type"]
        if t in ("choice", "choice_realm_artifact", "learn_technique", "legacy", "reroll_root") and qty != 1:
            qty = 1
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            await self.inv.remove(tx, pid, item_id, qty)
            await tx.emit(ITEM_CONSUMED, {"player_id": pid, "item": item_id, "count": qty})
            lines = await self._apply_use(tx, ctx, it, use, qty, choice, rng)
            return lines

    async def _apply_use(self, tx: Tx, ctx, it: dict, use: dict, qty: int, choice: str | None, rng: random.Random) -> list[str]:
        pid = ctx.pid
        t = use["type"]
        stats = self.game.stats
        if t == "currency":
            amt = bignum.to_int(use["amount"]) * qty
            await self.cur.add(tx, pid, use["currency"], amt)
            return [f"Nhận {bignum.fmt(amt)} {self.reg.currencies[use['currency']]['name']}"]
        if t == "tu_vi_pct":
            req = stats.tu_vi_req(ctx.realm_idx, min(ctx.sub_stage, 3))
            gain = req * use["pct"] * qty // 100
            new = min(req * 3, ctx.tu_vi + gain)
            await tx.execute("UPDATE player_cultivation SET tu_vi=? WHERE player_id=?", (bignum.to_str(new), pid))
            await tx.execute("UPDATE player_stats SET impurity=MIN(100, impurity+?) WHERE player_id=?", (qty // 3, pid))
            return [f"Tu vi +{bignum.fmt(new - ctx.tu_vi, True)}" + (f" · tạp chất +{qty // 3} (đan độc)" if qty >= 3 else "")]
        if t == "foundation":
            await tx.execute("UPDATE player_stats SET can_co=can_co+? WHERE player_id=?", (use["value"] * qty, pid))
            return [f"Căn cơ +{use['value'] * qty}"]
        if t == "impurity":
            await tx.execute("UPDATE player_stats SET impurity=MAX(0, impurity+?) WHERE player_id=?", (use["value"] * qty, pid))
            return [f"Tạp chất {use['value'] * qty}"]
        if t == "fatigue":
            await tx.execute("UPDATE player_stats SET fatigue=MAX(0, fatigue+?), fatigue_ts=? WHERE player_id=?",
                             (use["value"] * qty, now(), pid))
            return [f"Mệt mỏi {use['value'] * qty}"]
        if t == "dao_tam":
            await tx.execute("UPDATE player_stats SET dao_tam=dao_tam+? WHERE player_id=?", (use["value"] * qty, pid))
            return [f"Đạo tâm +{use['value'] * qty}"]
        if t == "cam_ngo":
            await tx.execute("UPDATE player_stats SET cam_ngo=cam_ngo+? WHERE player_id=?", (use["value"] * qty, pid))
            return [f"Cảm ngộ +{use['value'] * qty}"]
        if t == "stat":
            col = use["stat"]
            if col not in ("the_chat", "than_hon", "linh_luc", "khi_van", "ngo_tinh"):
                raise GameError("Chỉ số không hợp lệ.")
            await tx.execute(f"UPDATE player_stats SET {col}={col}+? WHERE player_id=?", (use["value"] * qty, pid))
            return [f"{col.replace('_', ' ').title()} +{use['value'] * qty}"]
        if t == "breakthrough_bonus":
            cur = ctx.stats["breakthrough_bonus"]
            new = min(30, cur + use["pct"] * qty)
            await tx.execute("UPDATE player_stats SET breakthrough_bonus=? WHERE player_id=?", (new, pid))
            return [f"Tỉ lệ đột phá lần tới +{new - cur}% (tối đa 30%)"]
        if t == "buff":
            await tx.execute("INSERT INTO player_buffs(player_id, buff_key, pct, expires_at, source) VALUES (?,?,?,?,?)",
                             (pid, use["key"], use["pct"], now() + use["hours"] * 3600 * qty, f"item:{it['id']}"))
            return [f"Hiệu ứng {use['pct']}% trong {use['hours'] * qty} giờ"]
        if t == "meridian":
            return await self.game.cultivation.add_meridian_levels(tx, pid, use["levels"] * qty)
        if t == "dao_fragment":
            return [await self.game.daos.gain_fragment(tx, ctx, rng, source=it["name"], count=use["count"] * qty)]
        if t == "learn_technique":
            return [await self.game.techniques.learn(tx, pid, use["technique"], ctx)]
        if t == "learn_skill":
            return [await self.game.techniques.learn_skill(tx, pid, use["skill"])]
        if t == "legacy":
            lines = [f"Hấp thu **{it['name']}**"]
            try:
                lines.append(await self.game.techniques.learn(tx, pid, use["technique"], ctx))
            except GameError as e:
                lines.append(f"Công pháp: {e.message}")
            lines.append(await self.game.techniques.learn_skill(tx, pid, use["skill"]))
            await tx.execute("UPDATE player_stats SET cam_ngo=cam_ngo+? WHERE player_id=?", (use["cam_ngo"], pid))
            lines.append(f"Cảm ngộ +{use['cam_ngo']}")
            return lines
        if t == "beast_food":
            return await self.game.beasts.feed_tx(tx, ctx, it, qty)
        if t == "reroll_root":
            return [await self.game.talents.reroll_root(tx, pid, rng)]
        if t in ("choice", "choice_realm_artifact"):
            pool = self.choice_pool(it, ctx.realm_idx)
            if not choice or choice not in pool:
                raise GameError("Hãy chọn một vật phẩm hợp lệ trong rương.")
            qn = use.get("qty", 1)
            await self.inv.add(tx, pid, choice, qn, origin=f"rương {it['name']}")
            await tx.emit("ITEM_ACQUIRED", {"player_id": pid, "item": choice, "count": qn, "source": it["id"]})
            return [f"Chọn nhận {self.em.item(self.reg.items[choice])} **{self.reg.items[choice]['name']}** ×{qn}"]
        if t in ("spirit_exp", "spirit_evolve"):
            return await self.game.spirits.apply_item(tx, ctx, use, qty)
        if t == "karma_purge":
            return [await self.game.karma.purge(tx, ctx, use["value"] * qty)]
        if t == "knowledge":
            return [await self.game.library.add_points(tx, pid, use["value"] * qty)]
        if t == "timeline_ticket":
            return [await self.game.timelines.add_tickets(tx, pid, use["value"] * qty)]
        if t == "heaven_contrib":
            pts = await self.game.heaven.contribute(tx, ctx, use["value"] * qty)
            return [f"Công đức Thiên Đạo +{pts}"]
        if t == "doctrine_prestige":
            return [await self.game.doctrines.add_prestige_for(tx, ctx, use["value"] * qty)]
        raise GameError("Hiệu ứng vật phẩm chưa được hỗ trợ.")

    def choice_pool(self, it: dict, realm_idx: int) -> list[str]:
        use = it["use"]
        if use["type"] == "choice":
            return list(use["pool"])
        g = min(11, realm_idx // 3)
        return [i["id"] for i in self.reg.items.values() if i["category"] == "phap_bao" and i["grade"] == g and i["tradeable"]][:25]

    # ---------------------------------------------------------------- pháp bảo
    async def _own_instance(self, tx: Tx, pid: int, instance_id: str) -> dict:
        inst = await self.inv.get_instance(tx, instance_id)
        if not inst or inst["owner_id"] != pid:
            raise GameError("Không tìm thấy pháp bảo của đạo hữu với mã này.")
        return inst

    async def equip(self, pid: int, instance_id: str) -> str:
        async with self.db.tx() as tx:
            inst = await self._own_instance(tx, pid, instance_id)
            it = self.reg.item(inst["item_id"])
            if it["category"] != "phap_bao":
                raise GameError("Chỉ trang bị được pháp bảo.")
            realm = await tx.fetchval("SELECT realm_idx FROM player_realms WHERE player_id=?", (pid,), 0)
            if it["grade"] > realm // 3 + 1:
                raise GameError(f"Cảnh giới chưa đủ để điều khiển pháp bảo {self.reg.grade_name(it['grade'])} phẩm.")
            await tx.execute("DELETE FROM player_artifacts WHERE player_id=? AND slot=?", (pid, it["slot"]))
            await tx.execute("DELETE FROM player_artifacts WHERE instance_id=?", (instance_id,))
            await tx.execute("INSERT INTO player_artifacts(player_id, slot, instance_id) VALUES (?,?,?)", (pid, it["slot"], instance_id))
            await self._remember(tx, inst, "Được chủ nhân trang bị")
            return f"Trang bị **{it['name']}** vào ô {SLOTS[it['slot']]}"

    async def unequip(self, pid: int, slot: str) -> str:
        if slot not in SLOTS:
            raise GameError("Ô trang bị: " + ", ".join(SLOTS))
        async with self.db.tx() as tx:
            c = await tx.execute("DELETE FROM player_artifacts WHERE player_id=? AND slot=?", (pid, slot))
            if c.rowcount == 0:
                raise GameError("Ô này đang trống.")
            return f"Đã tháo trang bị ô {SLOTS[slot]}"

    async def enhance(self, pid: int, instance_id: str, rng: random.Random | None = None) -> str:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            inst = await self._own_instance(tx, pid, instance_id)
            it = self.reg.item(inst["item_id"])
            lvl = inst["level"]
            if lvl >= 15:
                raise GameError("Pháp bảo đã cường hóa tối đa (+15).")
            cost = int(it["value"] * 0.2 * (lvl + 1) ** 1.5)
            await self.cur.add(tx, pid, "linh_thach", -max(100, cost))
            ores = [i for i in self.reg.items.values() if i["category"] == "khoang_thach" and i["grade"] == it["grade"] and "use" not in i]
            ore = ores[lvl % len(ores)] if ores else None
            if ore:
                await self.inv.remove(tx, pid, ore["id"], 1 + lvl // 3)
            chance = max(20, 100 - lvl * 6)
            if rng.randint(1, 100) <= chance:
                await tx.execute("UPDATE item_instances SET level=level+1 WHERE instance_id=?", (instance_id,))
                await self._remember(tx, inst, f"Cường hóa thành công +{lvl + 1}")
                return f"✨ **{it['name']}** cường hóa thành công **+{lvl + 1}** (tỉ lệ {chance}%)"
            await self._remember(tx, inst, f"Cường hóa thất bại ở +{lvl}")
            return f"💥 Cường hóa thất bại (tỉ lệ {chance}%). Pháp bảo giữ nguyên +{lvl}, nguyên liệu đã tiêu hao."

    async def inscribe(self, pid: int, instance_id: str, inscription_item: str) -> str:
        ins = self.reg.item(inscription_item)
        if ins["category"] != "dao_van":
            raise GameError("Chỉ có thể khảm đạo văn.")
        async with self.db.tx() as tx:
            inst = await self._own_instance(tx, pid, instance_id)
            it = self.reg.item(inst["item_id"])
            slots = 1 + it["grade"] // 3
            cur = json.loads(inst["inscriptions"])
            if len(cur) >= slots:
                raise GameError(f"Pháp bảo này chỉ có {slots} ô đạo văn.")
            await self.inv.remove(tx, pid, inscription_item, 1)
            cur.append(inscription_item)
            await tx.execute("UPDATE item_instances SET inscriptions=? WHERE instance_id=?", (json.dumps(cur), instance_id))
            await self._remember(tx, inst, f"Khảm {ins['name']}")
            return f"Khảm **{ins['name']}** vào {it['name']} ({len(cur)}/{slots})"

    async def dismantle(self, pid: int, instance_id: str) -> list[str]:
        async with self.db.tx() as tx:
            inst = await self._own_instance(tx, pid, instance_id)
            if inst["locked"]:
                raise GameError("Pháp bảo đang khóa.")
            if await tx.fetchval("SELECT 1 FROM player_artifacts WHERE instance_id=?", (instance_id,)):
                raise GameError("Hãy tháo pháp bảo trước khi phân giải.")
            it = self.reg.item(inst["item_id"])
            await tx.execute("UPDATE item_instances SET destroyed=1, owner_id=NULL WHERE instance_id=?", (instance_id,))
            stones = it["value"] // 4 + inst["level"] * 200
            await self.cur.add(tx, pid, "linh_thach", stones)
            ores = [i for i in self.reg.items.values() if i["category"] == "khoang_thach" and i["grade"] == it["grade"] and "use" not in i]
            lines = [f"Phân giải **{it['name']}** → {bignum.fmt(stones)} Linh Thạch"]
            if ores:
                await self.inv.add(tx, pid, ores[0]["id"], 1 + inst["level"] // 2, origin="phân giải")
                lines.append(f"{ores[0]['name']} ×{1 + inst['level'] // 2}")
            for ins in json.loads(inst["inscriptions"]):
                await self.inv.add(tx, pid, ins, 1, origin="phân giải")
                lines.append(f"Thu hồi đạo văn {self.reg.items[ins]['name']}")
            await self.game.daos.record_action(tx, pid, "craft", 2)
            return lines

    async def toggle_lock(self, pid: int, target: str) -> str:
        async with self.db.tx() as tx:
            inst = await self.inv.get_instance(tx, target)
            if inst and inst["owner_id"] == pid:
                new = 0 if inst["locked"] else 1
                await tx.execute("UPDATE item_instances SET locked=? WHERE instance_id=?", (new, target))
                return f"{'Khóa' if new else 'Mở khóa'} pháp bảo `{target}`"
            row = await tx.fetchone("SELECT locked FROM player_inventory WHERE player_id=? AND item_id=?", (pid, target))
            if not row:
                raise GameError("Không tìm thấy vật phẩm.")
            new = 0 if row["locked"] else 1
            await tx.execute("UPDATE player_inventory SET locked=? WHERE player_id=? AND item_id=?", (new, pid, target))
            return f"{'Khóa' if new else 'Mở khóa'} **{self.reg.items[target]['name']}**"

    async def set_inheritable(self, pid: int, instance_id: str) -> str:
        async with self.db.tx() as tx:
            inst = await self._own_instance(tx, pid, instance_id)
            await tx.execute("UPDATE item_instances SET inheritable=0 WHERE owner_id=?", (pid,))
            await tx.execute("UPDATE item_instances SET inheritable=1 WHERE instance_id=?", (instance_id,))
            return f"Đánh dấu **{self.reg.items[inst['item_id']]['name']}** làm pháp bảo truyền kiếp (luân hồi giữ lại)."

    async def origin(self, pid: int, instance_id: str) -> dict:
        inst = await self.inv.get_instance(self.db, instance_id)
        if not inst:
            raise GameError("Không tìm thấy instance.")
        return {**inst, "def": self.reg.items[inst["item_id"]], "memory": json.loads(inst["memory"]),
                "sentience_name": self.sentience_name(inst["sentience"])}

    async def _remember(self, tx: Tx, inst: dict, event: str) -> None:
        mem = json.loads(inst["memory"])
        mem.append({"ts": now(), "event": event})
        await tx.execute("UPDATE item_instances SET memory=? WHERE instance_id=?", (json.dumps(mem[-20:], ensure_ascii=False), inst["instance_id"]))

    async def nurture_equipped(self, tx: Tx, pid: int, amount: int) -> list[str]:
        """Ôn dưỡng: pháp bảo có thể nảy sinh linh trí (chỉ pháp bảo sentient)."""
        rows = await tx.fetchall("SELECT i.* FROM player_artifacts a JOIN item_instances i ON i.instance_id=a.instance_id WHERE a.player_id=?", (pid,))
        out = []
        for r in rows:
            it = self.reg.items.get(r["item_id"])
            if not it or not it.get("sentient"):
                continue
            before = self.sentience_name(r["sentience"])
            new = r["sentience"] + amount * (1 + it["grade"] // 3)
            await tx.execute("UPDATE item_instances SET sentience=? WHERE instance_id=?", (new, r["instance_id"]))
            after = self.sentience_name(new)
            if after != before:
                await self._remember(tx, dict(r), f"Thức tỉnh: {after}")
                out.append(f"🔮 **{it['name']}** — {after}! Khí linh ghi nhớ chủ nhân.")
            else:
                out.append(f"{it['name']}: linh trí {new}")
        return out or ["Không có pháp bảo linh tính nào đang trang bị."]

    async def transfer_instance(self, tx: Tx, instance_id: str, from_pid: int | None, to_pid: int | None, event: str) -> None:
        inst = await self.inv.get_instance(tx, instance_id)
        if not inst or inst["owner_id"] != from_pid:
            raise GameError("Pháp bảo không thuộc quyền sở hữu.")
        if inst["locked"]:
            raise GameError("Pháp bảo đang khóa.")
        if from_pid and await tx.fetchval("SELECT 1 FROM player_artifacts WHERE instance_id=?", (instance_id,)):
            raise GameError("Hãy tháo pháp bảo trước.")
        await tx.execute("UPDATE item_instances SET owner_id=? WHERE instance_id=?", (to_pid, instance_id))
        await self._remember(tx, inst, event)
