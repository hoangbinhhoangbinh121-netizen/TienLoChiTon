"""Realm Service: xem trước đột phá, đột phá tiểu/đại cảnh giới, phá hạn."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from ..core import bignum
from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError
from ..core.events import ITEM_CONSUMED, REALM_ADVANCED
from .base import Service


@dataclass
class Check:
    label: str
    ok: bool
    current: str
    need: str
    hint: str = ""


@dataclass
class Preview:
    kind: str  # minor|major|peak
    realm_idx: int
    sub_stage: int
    target: str
    checks: list[Check]
    chance: int
    resources: list[dict] = field(default_factory=list)

    @property
    def ready(self) -> bool:
        return all(c.ok for c in self.checks)


HINTS = {
    "Tu vi": "Dùng `?tuluyen` hoặc `?bequan` (Tinh luyện linh lực).",
    "Căn cơ": "Bế quan chế độ Củng cố căn cơ, dùng Cố Cơ Đan.",
    "Đạo tâm": "Bế quan Tĩnh tâm, dùng Định Tâm Đan; thất bại đột phá cũng rèn đạo tâm.",
    "Cảm ngộ": "Dùng `?ngodao`, bế quan Cảm ngộ đại đạo, luận đạo với NPC.",
    "Kinh mạch khai mở": "Tu luyện thường xuyên hoặc dùng Khai Mạch Đan.",
    "Đánh bại Hộ Cảnh Linh": "Dùng `?dotpha thuthach` khi đạt Đạo Mãn.",
    "Vượt Thiên Kiếp": "Dùng `?dotpha thienkiep` khi đạt Đạo Mãn.",
    "Cảnh giới công pháp chủ tu": "Tu luyện / bế quan Nghiên cứu công pháp.",
    "Giai đoạn đạo chủng": "Đa dạng hoạt động để đạo chủng sinh trưởng (`?daochung`).",
    "Cấp đại đạo chủ tu": "Dung hợp mảnh đạo lý (`?ngodao ketHop`).",
    "Số đại đạo lĩnh ngộ": "Ngộ đạo ở nhiều khu vực khác nhau.",
    "Khu vực đã khám phá": "Dùng `?didi` và `?khampha`.",
    "Giai đoạn nội cảnh": "Nâng cấp nội cảnh (`?noicanh`).",
    "Tạp chất tối đa": "Bế quan Củng cố căn cơ, dùng Tẩy Tủy Đan.",
    "Hảo cảm NPC cao nhất": "Trò chuyện, tặng quà NPC (`?npc`).",
    "Đạo văn đã khảm": "Khảm đạo văn lên pháp bảo (`?phapbao khamdaovan`).",
    "Cấp nghề cao nhất": "Chế tạo với `?nghenghiep chetao`.",
    "Cấp linh thú cao nhất": "Nuôi dưỡng linh thú (`?linhthu cho_an`).",
}


class RealmService(Service):
    async def preview(self, pid: int, q=None) -> Preview:
        q = q or self.db
        ctx = await self.game.players.load(pid, q)
        return await self._preview(ctx, q)

    async def _preview(self, ctx, q) -> Preview:
        stats = self.game.stats
        r, s = ctx.realm_idx, ctx.sub_stage
        rd = self.reg.realm(r)
        checks: list[Check] = []
        if s < 3:
            req = stats.tu_vi_req(r, s)
            checks.append(Check("Tu vi", ctx.tu_vi >= req, bignum.fmt(ctx.tu_vi, True), bignum.fmt(req, True), HINTS["Tu vi"]))
            chance = max(30, min(99, 97 - ctx.stats["impurity"] // 4 + ctx.stats["breakthrough_bonus"]))
            return Preview("minor", r, s, f"{rd['name']} · {rd['substages'][s + 1]}", checks, chance)
        if r >= len(self.reg.realms) - 1:
            return Preview("peak", r, s, "Đỉnh phong — không còn cảnh giới cao hơn", [Check("Cảnh giới", False, rd["name"], "—")], 0)
        req = stats.tu_vi_req(r, 3)
        nxt = self.reg.realm(r + 1)
        checks.append(Check("Tu vi", ctx.tu_vi >= req, bignum.fmt(ctx.tu_vi, True), bignum.fmt(req, True), HINTS["Tu vi"]))
        checks.append(Check("Căn cơ", ctx.stats["can_co"] >= rd["foundation_req"], str(ctx.stats["can_co"]), str(rd["foundation_req"]), HINTS["Căn cơ"]))
        checks.append(Check("Đạo tâm", ctx.stats["dao_tam"] >= rd["dao_tam_req"], str(ctx.stats["dao_tam"]), str(rd["dao_tam_req"]), HINTS["Đạo tâm"]))
        checks.append(Check("Cảm ngộ", ctx.stats["cam_ngo"] >= rd["cam_ngo_req"], str(ctx.stats["cam_ngo"]), str(rd["cam_ngo_req"]), HINTS["Cảm ngộ"]))
        for rq in rd["requirements"]:
            ok, cur, need, label = await stats.check_req(ctx, rq, q)
            if rq["type"] in ("impurity_max", "karma_abs_max"):
                checks.append(Check(label, ok, str(cur), f"≤ {need}", HINTS.get(label, "")))
            else:
                checks.append(Check(label, ok, str(cur), str(need), HINTS.get(label, "")))
        for res in rd["resources"]:
            if "item" in res:
                have = await self.inv.count(q, ctx.pid, res["item"])
                it = self.reg.items[res["item"]]
                checks.append(Check(it["name"], have >= res["qty"], str(have), str(res["qty"]),
                                    "Rơi từ boss, khu vực cùng tầng, hoặc Hộ Cảnh Linh."))
            else:
                have = await self.cur.get(q, ctx.pid, res["currency"])
                need = bignum.to_int(res["amount"])
                checks.append(Check(self.reg.currencies[res["currency"]]["name"], have >= need, bignum.fmt(have, True),
                                    bignum.fmt(need, True), "Khám phá, chiến đấu, giao dịch."))
        chance = self.major_chance(ctx, rd)
        return Preview("major", r, s, nxt["name"], checks, chance, rd["resources"])

    def major_chance(self, ctx, rd) -> int:
        st = ctx.stats
        c = rd["base_success"]
        c += max(0, st["can_co"] - rd["foundation_req"]) // 2
        c += max(0, st["dao_tam"] - rd["dao_tam_req"]) // 5
        c += ctx.realm["limit_breaks"] * 5
        c += st["breakthrough_bonus"]
        c += int(self.game.stats.bonus_pct(ctx).get("breakthrough_pct", 0))
        c += self.game.world.breakthrough_bonus(ctx.player["current_region"])
        c -= st["impurity"] // 2
        c += min(15, ctx.realm["fail_count"] * 3)  # kinh nghiệm thất bại
        return max(5, min(98, c))

    async def attempt(self, pid: int, rng: random.Random | None = None) -> dict:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            if ctx.cult["closed_mode"]:
                raise GameError("Đang bế quan, không thể đột phá.")
            pv = await self._preview(ctx, tx)
            if pv.kind == "peak":
                raise GameError("Đã đạt đỉnh phong.")
            missing = [c for c in pv.checks if not c.ok]
            if missing:
                return {"ok": False, "blocked": True, "preview": pv, "missing": missing}
            roll = rng.randint(1, 100)
            success = roll <= pv.chance
            r, s = ctx.realm_idx, ctx.sub_stage
            stats = self.game.stats
            out = {"ok": success, "blocked": False, "preview": pv, "roll": roll, "kind": pv.kind, "lines": []}
            if pv.kind == "minor":
                req = stats.tu_vi_req(r, s)
                if success:
                    await self._set_tu_vi(tx, pid, ctx.tu_vi - req)
                    await tx.execute("UPDATE player_realms SET sub_stage=sub_stage+1, last_breakthrough_ts=? WHERE player_id=?", (now(), pid))
                    await tx.execute("UPDATE player_stats SET breakthrough_bonus=0, linh_luc=linh_luc+?, can_co=can_co+1 WHERE player_id=?",
                                     (2 + r, pid))
                    await tx.emit(REALM_ADVANCED, {"player_id": pid, "realm": r, "sub": s + 1, "major": False})
                    out["lines"].append(f"Tiến vào **{pv.target}**")
                else:
                    loss = req // 5
                    await self._set_tu_vi(tx, pid, ctx.tu_vi - loss)
                    await tx.execute("UPDATE player_realms SET fail_count=fail_count+1 WHERE player_id=?", (pid,))
                    await tx.execute("UPDATE player_stats SET dao_tam=dao_tam+1, breakthrough_bonus=0 WHERE player_id=?", (pid,))
                    await tx.emit("BREAKTHROUGH_FAILED", {"player_id": pid, "realm": r})
                    out["lines"].append(f"Linh lực tán loạn, hao tổn {bignum.fmt(loss, True)} tu vi.")
                    out["reasons"] = self.failure_reasons(ctx, pv)
                return out
            rd = self.reg.realm(r)
            # tiêu hao tài nguyên (thất bại vẫn tiêu hao vật phẩm, hoàn 50% tiền tệ)
            for res in rd["resources"]:
                if "item" in res:
                    await self.inv.remove(tx, pid, res["item"], res["qty"])
                    await tx.emit(ITEM_CONSUMED, {"player_id": pid, "item": res["item"], "count": res["qty"]})
                else:
                    amt = bignum.to_int(res["amount"])
                    await self.cur.add(tx, pid, res["currency"], -(amt if success else amt // 2))
            req = stats.tu_vi_req(r, 3)
            if success:
                nr = r + 1
                gain = rd["stat_gain"]
                await self._set_tu_vi(tx, pid, ctx.tu_vi - req)
                await tx.execute(
                    "UPDATE player_realms SET realm_idx=?, sub_stage=0, last_breakthrough_ts=?, fail_count=0, "
                    "highest_realm=MAX(highest_realm, ?) WHERE player_id=?", (nr, now(), nr, pid))
                await tx.execute(
                    "UPDATE player_stats SET linh_luc=linh_luc+?, than_hon=than_hon+?, the_chat=the_chat+?, ngo_tinh=ngo_tinh+?, "
                    "dao_tam=dao_tam+?, khi_van=khi_van+?, cam_ngo=cam_ngo-?, breakthrough_bonus=0, impurity=MIN(100, impurity+5) "
                    "WHERE player_id=?",
                    (gain["linh_luc"], gain["than_hon"], gain["the_chat"], gain["ngo_tinh"], gain["dao_tam"], gain["khi_van"],
                     rd["cam_ngo_req"], pid))
                await tx.emit(REALM_ADVANCED, {"player_id": pid, "realm": nr, "sub": 0, "major": True, "from": r})
                nd = self.reg.realm(nr)
                out["lines"] += [f"**{nd['ascend_effect']}**", f"Năng lực mới: *{nd['ability']}*",
                                 f"Chỉ số: linh lực +{gain['linh_luc']}, thần hồn +{gain['than_hon']}, thể chất +{gain['the_chat']}"]
                if nd["unlocks"]["features"]:
                    out["lines"].append("Mở khóa: " + ", ".join(nd["unlocks"]["features"]))
                out["new_realm"] = nr
            else:
                loss = req * 3 // 10
                await self._set_tu_vi(tx, pid, ctx.tu_vi - loss)
                await tx.execute("UPDATE player_realms SET fail_count=fail_count+1 WHERE player_id=?", (pid,))
                await tx.execute("UPDATE player_stats SET can_co=MAX(1, can_co-2), dao_tam=dao_tam+2, breakthrough_bonus=0 "
                                 "WHERE player_id=?", (pid,))
                await tx.emit("BREAKTHROUGH_FAILED", {"player_id": pid, "realm": r, "major": True})
                out["lines"].append(f"Bình cảnh phản phệ: hao tổn {bignum.fmt(loss, True)} tu vi, căn cơ −2, đạo tâm +2.")
                out["reasons"] = self.failure_reasons(ctx, pv)
            return out

    def failure_reasons(self, ctx, pv: Preview) -> list[str]:
        st = ctx.stats
        reasons = []
        if st["impurity"] >= 20:
            reasons.append(f"Tạp chất cao ({st['impurity']}) làm giảm {st['impurity'] // 2}% tỉ lệ → bế quan *Củng cố căn cơ* hoặc dùng Tẩy Tủy Đan.")
        if st["breakthrough_bonus"] == 0:
            reasons.append("Chưa dùng Phá Cảnh Đan để tăng tỉ lệ.")
        if ctx.realm["limit_breaks"] == 0 and ctx.realm_idx >= 2:
            reasons.append("Có thể `?phahan` để tăng 5% tỉ lệ mỗi lần phá hạn.")
        reasons.append(f"Tỉ lệ lần này {pv.chance}% — mỗi lần thất bại tăng thêm 3% (tối đa 15%).")
        return reasons

    async def _set_tu_vi(self, tx: Tx, pid: int, value: int) -> None:
        await tx.execute("UPDATE player_cultivation SET tu_vi=? WHERE player_id=?", (bignum.to_str(max(0, value)), pid))

    # ---------------------------------------------------------------- phá hạn
    def limit_preview(self, ctx) -> tuple[list[Check], dict]:
        r, s = ctx.realm_idx, ctx.sub_stage
        rd = self.reg.realm(r)
        stats = self.game.stats
        checks = []
        if r < 2:
            checks.append(Check("Cảnh giới", False, rd["name"], self.reg.realm(2)["name"], "Phá hạn mở từ Huyền Mạch Cảnh."))
        if s < 3:
            checks.append(Check("Tiểu cảnh giới", False, rd["substages"][s], "Đạo Mãn trở lên"))
        if s >= 5:
            checks.append(Check("Tiểu cảnh giới", False, rd["substages"][s], "Đã Phá Hạn tối đa"))
        req = stats.tu_vi_req(r, 3) * 2
        checks.append(Check("Tu vi", ctx.tu_vi >= req, bignum.fmt(ctx.tu_vi, True), bignum.fmt(req, True), HINTS["Tu vi"]))
        cc = rd["foundation_req"] * 13 // 10
        checks.append(Check("Căn cơ", ctx.stats["can_co"] >= cc, str(ctx.stats["can_co"]), str(cc), HINTS["Căn cơ"]))
        mat = rd["special_resource"]
        return checks, {"tu_vi": req, "item": mat, "qty": 2}

    async def limit_break(self, pid: int, rng: random.Random | None = None) -> dict:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            checks, cost = self.limit_preview(ctx)
            have = await self.inv.count(tx, pid, cost["item"])
            checks.append(Check(self.reg.items[cost["item"]]["name"], have >= cost["qty"], str(have), str(cost["qty"])))
            missing = [c for c in checks if not c.ok]
            if missing:
                return {"ok": False, "missing": missing}
            await self.inv.remove(tx, pid, cost["item"], cost["qty"])
            await self._set_tu_vi(tx, pid, ctx.tu_vi - cost["tu_vi"])
            await tx.execute("UPDATE player_realms SET sub_stage=sub_stage+1, limit_breaks=limit_breaks+1 WHERE player_id=?", (pid,))
            unlocks = await self._limit_unlock(tx, ctx, rng)
            await tx.emit("LIMIT_BROKEN", {"player_id": pid, "realm": ctx.realm_idx, "sub": ctx.sub_stage + 1})
            return {"ok": True, "unlocks": unlocks, "new_sub": ctx.sub_stage + 1}

    async def _limit_unlock(self, tx: Tx, ctx, rng: random.Random) -> list[str]:
        pid = ctx.pid
        out = []
        await tx.execute("UPDATE player_stats SET can_co=can_co+?, dao_tam=dao_tam+3 WHERE player_id=?", (5 + ctx.realm_idx, pid))
        out.append(f"**Căn cơ đặc biệt**: căn cơ +{5 + ctx.realm_idx}, đạo tâm +3")
        options = ["mutation", "technique", "inscription", "title", "branch"]
        pick = rng.choice(options)
        if pick == "mutation" and not ctx.talents["mutation_id"]:
            m = rng.choice(list(self.reg.mutations.values()))
            await tx.execute("UPDATE player_talents SET mutation_id=? WHERE player_id=?", (m["id"], pid))
            out.append(f"**Biến dị**: linh căn thức tỉnh {m['name']}")
        elif pick == "technique":
            specials = [t for t in self.reg.techniques.values() if t["special"] and t["req"]["realm"] <= ctx.realm_idx + 3]
            t = rng.choice(specials)
            await self.inv.add(tx, pid, t["scroll"], 1, origin="phá hạn")
            out.append(f"**Công pháp ẩn**: nhận {self.reg.items[t['scroll']]['name']}")
        elif pick == "inscription":
            pool = [i for i in self.reg.items.values() if i["category"] == "dao_van" and i["grade"] <= ctx.realm_idx // 3 + 1]
            it = rng.choice(pool)
            await self.inv.add(tx, pid, it["id"], 1, origin="phá hạn")
            await tx.execute("INSERT OR IGNORE INTO player_titles(player_id, title_id, obtained_at) VALUES (?,?,?)",
                             (pid, "dao_van_doc_nhat", now()))
            out.append(f"**Đạo văn độc nhất**: {it['name']} + danh hiệu Đạo Văn Độc Nhất")
        elif pick == "branch":
            branch = rng.choice(self.reg.dao_seed["branches"])
            out += await self.game.daos.record_action(tx, pid, branch["actions"][0], 50)
            out.append(f"**Nhánh tiến hóa mới**: đạo chủng hướng về {branch['name']}")
        else:
            await tx.execute("INSERT OR IGNORE INTO player_titles(player_id, title_id, obtained_at) VALUES (?,?,?)",
                             (pid, "pha_han_gia", now()))
            out.append("**Danh hiệu**: Phá Hạn Giả")
        return out
