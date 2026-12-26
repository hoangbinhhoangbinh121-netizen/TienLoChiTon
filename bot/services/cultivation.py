"""Cultivation Service: Linh tức tuần hoàn (?tuluyen), bế quan, ngộ đạo, kinh mạch."""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field

from ..core import bignum
from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError, OnCooldown
from ..core.events import CULTIVATION_COMPLETED, ITEM_CONSUMED
from .base import Service

CULTIVATE_COOLDOWN = 45
NGODAO_COOLDOWN = 120
FATIGUE_PER_SESSION = 12
MAX_FATIGUE = 200

CLOSED_MODES = {
    "tinh_tam": {"name": "Tĩnh tâm", "desc": "Giảm mệt mỏi, tăng đạo tâm.", "tu_vi": 0.3},
    "tinh_luyen": {"name": "Tinh luyện linh lực", "desc": "Tích lũy tu vi đều đặn.", "tu_vi": 1.0},
    "cung_co": {"name": "Củng cố căn cơ", "desc": "Tăng căn cơ, giảm tạp chất.", "tu_vi": 0.4},
    "nghien_cuu": {"name": "Nghiên cứu công pháp", "desc": "Tăng thuần thục công pháp chủ tu.", "tu_vi": 0.4},
    "cam_ngo": {"name": "Cảm ngộ đại đạo", "desc": "Nhận mảnh đạo lý & cảm ngộ.", "tu_vi": 0.3},
    "dien_hoa": {"name": "Diễn hóa nội cảnh", "desc": "Mở rộng nội cảnh, cân bằng sinh thái.", "tu_vi": 0.3},
    "on_duong": {"name": "Ôn dưỡng pháp bảo", "desc": "Tăng linh trí pháp bảo đang trang bị.", "tu_vi": 0.3},
}
NGODAO_METHODS = {
    "quan_sat": ("Quan sát thiên địa", "region"),
    "co_thu": ("Nghiên cứu cổ thư", "technique"),
}


@dataclass
class CultivationResult:
    gain: int
    steps: list[str]
    factors: dict[str, float]
    tu_vi: int
    req: int
    capped: bool
    fatigue: int
    extras: list[str] = field(default_factory=list)


class CultivationService(Service):
    async def cultivate(self, pid: int, rng: random.Random | None = None) -> CultivationResult:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            if ctx.cult["closed_mode"]:
                raise GameError("Đạo hữu đang bế quan. Dùng `?bequan ketthuc` để xuất quan trước.")
            t = now()
            last = ctx.cult["last_cultivate_ts"]
            if t - last < CULTIVATE_COOLDOWN:
                raise OnCooldown(CULTIVATE_COOLDOWN - (t - last), "Linh tức đang tuần hoàn")
            stats = self.game.stats
            factors = stats.cultivation_factors(ctx, rng)
            base = stats.base_gain(ctx.realm_idx, ctx.sub_stage)
            st = ctx.stats
            # 1. Hấp thu linh khí
            absorbed = bignum.mul_ratio(base, factors["Linh khí khu vực"] * factors["Trận pháp"])
            # 2. Chuyển hóa linh tức
            converted = bignum.mul_ratio(absorbed, factors["Linh căn"] * factors["Thể chất"])
            # 3. Vận chuyển qua kinh mạch
            circulated = bignum.mul_ratio(converted, factors["Kinh mạch"] * factors["Công pháp"])
            # 4. Tinh luyện tạp chất
            refine_loss_pct = st["impurity"] / 4
            refined = bignum.mul_ratio(circulated, (1 - refine_loss_pct / 100) * factors["Tâm cảnh"] * factors["Nội cảnh"])
            # 5. Tích lũy đạo lực (hệ số còn lại)
            rest = factors["Bổ trợ & đan dược"] * factors["Cơ chế cảnh giới"] * factors["Thiên Đạo"] * factors["Mệt mỏi"]
            gain = max(1, bignum.mul_ratio(refined, rest * (1 + st["ngo_tinh"] / 200)))
            dao_luc_gain = max(1, gain // 50)
            # 6. Củng cố căn cơ
            fatigue_now = stats.current_fatigue(ctx, t)
            exhausted = fatigue_now >= 120
            can_co_gain = 1 if (not exhausted and rng.random() < 0.35) else 0
            req = stats.tu_vi_req(ctx.realm_idx, min(ctx.sub_stage, 3))
            cap = req * 3
            new_tv = ctx.tu_vi + gain
            capped = False
            if new_tv > cap:
                gain = max(0, cap - ctx.tu_vi)
                new_tv = cap
                capped = True
            imp_delta = -1 if rng.random() < 0.3 else 0
            mt = ctx.main_technique
            td = self.game.techniques.get_def(mt["technique_id"]) if mt else None
            flaw = (td or {}).get("flaw") if (mt and not mt["flaw_fixed"]) else None
            imp_delta += (flaw or {}).get("impurity", 0)
            fat_add = FATIGUE_PER_SESSION + (flaw or {}).get("fatigue", 0)
            new_fat = min(MAX_FATIGUE, fatigue_now + fat_add)
            await tx.execute(
                "UPDATE player_cultivation SET tu_vi=?, total_tu_vi=?, last_cultivate_ts=?, sessions=sessions+1 WHERE player_id=?",
                (bignum.to_str(new_tv), bignum.to_str(bignum.to_int(ctx.cult["total_tu_vi"]) + gain), t, pid))
            await tx.execute(
                "UPDATE player_stats SET fatigue=?, fatigue_ts=?, impurity=MAX(0, MIN(100, impurity+?)), can_co=can_co+?, "
                "dao_luc=? WHERE player_id=?",
                (new_fat, t, imp_delta, can_co_gain, bignum.to_str(bignum.to_int(st["dao_luc"]) + dao_luc_gain), pid))
            extras = []
            extras += await self.meridian_progress(tx, ctx, 6 + ctx.realm_idx // 3, rng)
            extras += await self.game.techniques.add_mastery(tx, pid, 8 + ctx.stats["ngo_tinh"] // 3)
            extras += await self.game.daos.record_action(tx, pid, "cultivate", 2)
            await self.game.players.touch(tx, pid)
            await self.game.world.add_community(tx, "community_cultivations", 1)
            await tx.emit(CULTIVATION_COMPLETED, {"player_id": pid, "gain": str(gain), "exhausted": exhausted,
                                                  "realm": ctx.realm_idx})
            steps = [
                f"Hấp thu linh khí: **{bignum.fmt(absorbed, True)}** (linh khí ×{factors['Linh khí khu vực']:.2f})",
                f"Chuyển hóa linh tức: **{bignum.fmt(converted, True)}** (linh căn & thể chất)",
                f"Vận chuyển kinh mạch: **{bignum.fmt(circulated, True)}** (công pháp ×{factors['Công pháp']:.2f})",
                f"Tinh luyện tạp chất: hao **{refine_loss_pct:.1f}%**" + (" · tạp chất giảm" if imp_delta < 0 else ""),
                f"Tích lũy đạo lực: **+{bignum.fmt(dao_luc_gain, True)}** đạo lực",
                "Củng cố căn cơ: **+1 căn cơ**" if can_co_gain else
                ("Củng cố căn cơ: *mệt mỏi quá độ, căn cơ không tăng*" if exhausted else "Củng cố căn cơ: ổn định"),
            ]
            return CultivationResult(gain, steps, factors, new_tv, req, capped, new_fat, extras)

    async def meridian_progress(self, tx: Tx, ctx, amount: int, rng: random.Random) -> list[str]:
        """Tu luyện đả thông kinh mạch: ưu tiên kinh mạch cấp thấp nhất."""
        rows = sorted(ctx.meridians, key=lambda m: (m["level"], m["meridian_idx"]))
        target = next((m for m in rows if m["level"] < self.reg.meridians[m["meridian_idx"]]["max_level"]), None)
        if not target:
            return []
        need = 30 * (target["level"] + 1) ** 2
        prog = target["progress"] + amount
        out = []
        lvl = target["level"]
        if prog >= need:
            prog -= need
            lvl += 1
            name = self.reg.meridians[target["meridian_idx"]]["name"]
            out.append(f"{self.em.get('status.meridian')} {name} {'khai mở' if lvl == 1 else 'thăng'} cấp **{lvl}**")
        await tx.execute("UPDATE player_meridians SET level=?, progress=? WHERE player_id=? AND meridian_idx=?",
                         (lvl, prog, ctx.pid, target["meridian_idx"]))
        return out

    async def add_meridian_levels(self, tx: Tx, pid: int, levels: int) -> list[str]:
        out = []
        for _ in range(levels):
            row = await tx.fetchone("SELECT meridian_idx, level FROM player_meridians WHERE player_id=? AND level<9 "
                                    "ORDER BY level, meridian_idx LIMIT 1", (pid,))
            if not row:
                break
            await tx.execute("UPDATE player_meridians SET level=level+1, progress=0 WHERE player_id=? AND meridian_idx=?",
                             (pid, row["meridian_idx"]))
            out.append(f"{self.reg.meridians[row['meridian_idx']]['name']} → cấp {row['level'] + 1}")
        return out

    # ------------------------------------------------------------------ bế quan
    async def closed_start(self, pid: int, mode: str, hours: int) -> dict:
        if mode not in CLOSED_MODES:
            raise GameError("Chế độ bế quan không hợp lệ.")
        if not 1 <= hours <= 24:
            raise GameError("Thời gian bế quan từ 1 đến 24 giờ.")
        async with self.db.tx() as tx:
            row = await tx.fetchone("SELECT closed_mode FROM player_cultivation WHERE player_id=?", (pid,))
            if row is None:
                await self.game.players.require(pid, tx)
            if row["closed_mode"]:
                raise GameError("Đạo hữu đang bế quan.")
            await tx.execute("UPDATE player_cultivation SET closed_mode=?, closed_start=?, closed_hours=? WHERE player_id=?",
                             (mode, now(), hours, pid))
        return {"mode": mode, "hours": hours, "ends": now() + hours * 3600}

    async def closed_status(self, pid: int) -> dict | None:
        row = await self.db.fetchone("SELECT closed_mode, closed_start, closed_hours FROM player_cultivation WHERE player_id=?", (pid,))
        if not row or not row["closed_mode"]:
            return None
        elapsed = now() - row["closed_start"]
        total = row["closed_hours"] * 3600
        return {"mode": row["closed_mode"], "elapsed": min(elapsed, total), "total": total, "start": row["closed_start"],
                "done": elapsed >= total}

    async def closed_finish(self, pid: int, rng: random.Random | None = None) -> dict:
        """Tính tiến trình bế quan theo timestamp (hỗ trợ ngoại tuyến). Xuất quan sớm vẫn nhận phần đã tu."""
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            mode = ctx.cult["closed_mode"]
            if not mode:
                raise GameError("Đạo hữu không trong trạng thái bế quan.")
            t = now()
            total = ctx.cult["closed_hours"] * 3600
            elapsed = max(0, min(t - ctx.cult["closed_start"], total))
            hours = elapsed / 3600
            early = elapsed < total
            eff = 0.8 if early else 1.0  # xuất quan sớm giảm hiệu quả
            stats = self.game.stats
            factors = stats.cultivation_factors(ctx, rng)
            factors["Mệt mỏi"] = 1.0  # bế quan không chịu mệt mỏi
            law_bonus = 1.15 if "luat_thoi_gian" in json.loads(ctx.inner["laws"]) else 1.0
            mult = stats.product(factors) * law_bonus
            sessions_equiv = hours * 3600 / 300  # mỗi 5 phút bế quan ~ 1 lần tu luyện
            base = stats.base_gain(ctx.realm_idx, ctx.sub_stage)
            gain = bignum.mul_ratio(base, mult * sessions_equiv * CLOSED_MODES[mode]["tu_vi"] * eff)
            req = stats.tu_vi_req(ctx.realm_idx, min(ctx.sub_stage, 3))
            new_tv = min(req * 3, ctx.tu_vi + gain)
            gain = new_tv - ctx.tu_vi
            out = {"mode": mode, "hours": round(hours, 2), "gain": gain, "early": early, "lines": []}
            lines = out["lines"]
            h = max(0, int(hours))
            if mode == "tinh_tam":
                await tx.execute("UPDATE player_stats SET dao_tam=dao_tam+?, fatigue=0, fatigue_ts=? WHERE player_id=?", (1 + h // 3, t, pid))
                lines.append(f"Đạo tâm +{1 + h // 3}, mệt mỏi được xóa bỏ")
            elif mode == "cung_co":
                await tx.execute("UPDATE player_stats SET can_co=can_co+?, impurity=MAX(0, impurity-?) WHERE player_id=?",
                                 (1 + h // 2, 2 * h + 1, pid))
                lines.append(f"Căn cơ +{1 + h // 2}, tạp chất -{2 * h + 1}")
            elif mode == "nghien_cuu":
                lines += await self.game.techniques.add_mastery(tx, pid, 60 * max(1, h))
                lines.append(f"Thuần thục công pháp +{60 * max(1, h)}")
            elif mode == "cam_ngo":
                await tx.execute("UPDATE player_stats SET cam_ngo=cam_ngo+? WHERE player_id=?", (2 * max(1, h), pid))
                lines.append(f"Cảm ngộ +{2 * max(1, h)}")
                for _ in range(max(1, h // 4)):
                    lines.append(await self.game.daos.gain_fragment(tx, ctx, rng, source="bế quan cảm ngộ"))
            elif mode == "dien_hoa":
                lines += await self.game.inner.closed_evolve(tx, ctx, max(1, h))
            elif mode == "on_duong":
                lines += await self.game.items.nurture_equipped(tx, pid, 5 * max(1, h))
            elif mode == "tinh_luyen":
                lines += await self.meridian_progress(tx, ctx, 20 * max(1, h), rng)
            mt = ctx.main_technique
            if mt and mode != "tinh_tam":
                td = self.game.techniques.get_def(mt["technique_id"])
                if td and td.get("flaw", {}) and not mt["flaw_fixed"] and td["flaw"].get("dao_tam"):
                    await tx.execute("UPDATE player_stats SET dao_tam=MAX(1, dao_tam+?) WHERE player_id=?", (td["flaw"]["dao_tam"], pid))
                    lines.append(f"Khiếm khuyết công pháp: đạo tâm {td['flaw']['dao_tam']}")
            await tx.execute("UPDATE player_cultivation SET tu_vi=?, total_tu_vi=?, closed_mode=NULL, closed_start=NULL, "
                             "closed_hours=NULL WHERE player_id=?",
                             (bignum.to_str(new_tv), bignum.to_str(bignum.to_int(ctx.cult["total_tu_vi"]) + gain), pid))
            lines += await self.game.daos.record_action(tx, pid, "closed", max(1, h) * 3)
            await tx.emit("CLOSED_DOOR_DONE", {"player_id": pid, "mode": mode, "hours": h})
            out["tu_vi"] = new_tv
            out["req"] = req
            return out

    # ------------------------------------------------------------------ ngộ đạo
    async def ngodao(self, pid: int, method: str, rng: random.Random | None = None) -> list[str]:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            t = now()
            if t - ctx.cult["last_ngodao_ts"] < NGODAO_COOLDOWN:
                raise OnCooldown(NGODAO_COOLDOWN - (t - ctx.cult["last_ngodao_ts"]), "Tâm thần chưa hồi phục để ngộ đạo")
            await tx.execute("UPDATE player_cultivation SET last_ngodao_ts=? WHERE player_id=?", (t, pid))
            lines = []
            if method == "quan_sat":
                region = self.reg.regions[ctx.player["current_region"]]
                el = rng.choice(region["elements"])
                lines.append(f"Đạo hữu ngồi tĩnh tọa giữa **{region['name']}**, quan sát {self.reg.elements[el]['name']} chi lực vận chuyển.")
                lines.append(await self.game.daos.gain_fragment(tx, ctx, rng, element=el, source="quan sát thiên địa"))
            elif method == "co_thu":
                cost = "co_thu_rach"
                if await self.inv.count(tx, pid, cost) <= 0 and await self.inv.count(tx, pid, "ngo_dao_thach") <= 0:
                    raise GameError("Cần **Cổ Thư Rách** hoặc **Ngộ Đạo Thạch** để nghiên cứu cổ thư.",
                                    hint="Cổ thư có thể nhặt khi khám phá hoặc mua Ngộ Đạo Thạch ở cửa hàng.")
                used = cost if await self.inv.count(tx, pid, cost) > 0 else "ngo_dao_thach"
                await self.inv.remove(tx, pid, used, 1)
                await tx.emit(ITEM_CONSUMED, {"player_id": pid, "item": used, "count": 1})
                lines.append(f"Đạo hữu lật giở {self.reg.items[used]['name']}, chữ cổ hóa thành đạo văn.")
                for _ in range(2):
                    lines.append(await self.game.daos.gain_fragment(tx, ctx, rng, source="nghiên cứu cổ thư"))
                lines += await self.game.daos.record_action(tx, pid, "study", 3)
            else:
                raise GameError("Phương thức ngộ đạo không hợp lệ.")
            cam = 1 + ctx.stats["ngo_tinh"] // 5
            cam = int(cam * (1 + self.game.stats.bonus_pct(ctx).get("cam_ngo_pct", 0) / 100))
            await tx.execute("UPDATE player_stats SET cam_ngo=cam_ngo+? WHERE player_id=?", (cam, pid))
            lines.append(f"Cảm ngộ **+{cam}**")
            lines += await self.game.daos.record_action(tx, pid, "ngodao", 2)
            return lines
