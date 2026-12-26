"""Stat Service: tính chỉ số chiến đấu, hiệu suất tu luyện, kiểm tra điều kiện (requirement engine)."""
from __future__ import annotations

import math
import random

from ..core import bignum
from ..core.clock import now
from .base import Service
from .player import PlayerCtx

COMBAT_KEYS = ["hp", "mp", "atk", "def", "spd", "res", "dao_luc"]


class StatService(Service):
    # ---------------------------------------------------------------- bonus tổng hợp
    def bonus_pct(self, ctx: PlayerCtx) -> dict[str, float]:
        """Tổng % cộng thêm theo khóa (atk, def, hp, spd, res, dao_luc, cultivation_pct, craft_pct, ...)."""
        out: dict[str, float] = {}

        def add(k, v):
            out[k] = out.get(k, 0.0) + float(v)

        reg = self.reg
        origin = reg.origins[ctx.player["origin"]]
        for k, v in origin["perk_effect"].items():
            add(k, v)
        for k, v in reg.orientations[ctx.player["orientation"]]["bonus"].items():
            add(k, v)
        if ctx.player["active_title"] and ctx.player["active_title"] in reg.titles:
            for k, v in reg.titles[ctx.player["active_title"]]["bonus"].items():
                add(k, v)
        body = reg.bodies[ctx.talents["body_id"]]
        add(body["stat"], body["stat_pct"])
        if ctx.talents["mutation_id"]:
            m = reg.mutations[ctx.talents["mutation_id"]]
            add(m["stat"], m["pct"])
            add(m["drawback"], -m["drawback_pct"])
            add("cultivation_pct", m["cultivation_pct"])
        for d in ctx.daos:
            dd = reg.daos.get(d["dao_id"])
            if dd and d["level"] > 0:
                add(dd["passive"]["stat"], dd["passive"]["pct_per_level"] * d["level"] * (1.5 if d["is_main"] else 1.0))
        for t in ctx.techniques:
            td = self.game.techniques.get_def(t["technique_id"])
            if not td:
                continue
            mult = 1.0 if t["is_main"] else 0.35
            for k, v in td["stats"].items():
                add(k, v * (1 + 0.15 * t["stage"]) * mult)
        for mrow in ctx.meridians:
            if mrow["level"] > 0:
                add(reg.meridians[mrow["meridian_idx"]]["stat"], 1.5 * mrow["level"])
        fusion = ctx.seed.get("fusion")
        if fusion:
            rule = next((f for f in reg.dao_seed["fusion_rules"] if f["result"] == fusion), None)
            if rule:
                for k, v in rule["bonus"].items():
                    add(k, v)
        add("hp", ctx.seed["stage"] * 2)
        if ctx.sect:
            add("cultivation_pct", 2 * ctx.sect["linh_mach"])
        add("cultivation_pct", min(50, ctx.dao_qua))
        for k, v in ctx.extra.get("bonus", {}).items():  # linh vật, cảnh giới tự sáng, đạo thống, nhân quả, ý chí Thiên Đạo
            add(k, v)
        add("atk", ctx.realm["limit_breaks"] * 2)
        add("hp", ctx.realm["limit_breaks"] * 2)
        return out

    def power_cap_pct(self, ctx: PlayerCtx) -> float:
        return self.reg.realm(ctx.realm_idx)["power_cap"] * 100

    # ---------------------------------------------------------------- chiến đấu
    def combat_stats(self, ctx: PlayerCtx) -> dict[str, int]:
        r, s = ctx.realm_idx, ctx.sub_stage
        st = ctx.stats
        g = 1.42 ** r * (1 + 0.06 * s)
        base = {
            "hp": 400 * g + st["the_chat"] * 10 + st["can_co"] * 4,
            "mp": 100 + st["linh_luc"] * 2 + 20 * r,
            "atk": 30 * g + st["linh_luc"] * 0.5,
            "def": 14 * g + st["the_chat"] * 0.6,
            "spd": 12 + r * 2 + s,
            "res": 5 + st["than_hon"] / 10,
            "dao_luc": 8 * g + math.log10(1 + bignum.to_int(st["dao_luc"])) * 5,
        }
        for a in ctx.artifacts:
            it = self.reg.items.get(a["item_id"])
            if not it:
                continue
            factor = 1 + 0.12 * a["level"]
            for k, v in it.get("stats", {}).items():
                base[k] = base.get(k, 0) + v * factor
            insc_pct = self.game.items.inscription_bonus(a)
            for k, v in insc_pct.items():
                base[k] = base.get(k, 0) * (1 + v / 100)
        bonus = self.bonus_pct(ctx)
        cap = self.power_cap_pct(ctx)
        out = {}
        for k in COMBAT_KEYS:
            pct = min(cap, bonus.get(k, 0.0))
            out[k] = int(base.get(k, 0) * (1 + pct / 100))
        out["res"] = min(75, out["res"])
        return out

    def power(self, ctx: PlayerCtx) -> int:
        c = self.combat_stats(ctx)
        return int(c["hp"] * 0.2 + c["atk"] * 2 + c["def"] * 1.5 + c["spd"] * 3 + c["res"] * 5 + c["dao_luc"] * 2)

    # ---------------------------------------------------------------- tu luyện
    def current_fatigue(self, ctx: PlayerCtx, t: int | None = None) -> int:
        t = t or now()
        bonus = self.bonus_pct(ctx).get("fatigue_recovery_pct", 0) + ctx.buildings.get("linh_tuyen", 0) * 5
        rate = 20 * (1 + bonus / 100) / 3600  # điểm/giây
        elapsed = max(0, t - (ctx.stats["fatigue_ts"] or t))
        return max(0, int(ctx.stats["fatigue"] - elapsed * rate))

    def region_qi(self, region_id: str) -> float:
        reg = self.reg.regions[region_id]
        qi = reg["spirit_qi"]
        qi *= self.game.world.qi_modifier(region_id)
        return qi

    def mechanic_factor(self, ctx: PlayerCtx, rng: random.Random | None = None) -> float:
        rd = self.reg.realm(ctx.realm_idx)
        m = rd["mechanic"]
        r = ctx.realm_idx
        st = ctx.stats
        opened = sum(1 for x in ctx.meridians if x["level"] > 0)
        levels = sum(x["level"] for x in ctx.meridians)
        if m == "khai_mach":
            return 1 + 0.04 * opened
        if m == "tu_linh":
            return math.sqrt(max(0.1, self.region_qi(ctx.player["current_region"])))
        if m == "huyen_mach":
            return 1 + 0.02 * levels
        if m == "dao_thai":
            return 1 + 0.08 * ctx.seed["stage"]
        if m == "linh_tuong":
            mt = ctx.main_technique
            return 1 + 0.06 * (mt["stage"] if mt else 0)
        if m == "van_tuong":
            return 1 + 0.04 * len([d for d in ctx.daos if d["level"] > 0])
        if m == "chieu_than":
            return 1 + st["than_hon"] / (400 + 40 * r)
        if m == "vo_cau":
            return 1.3 - st["impurity"] / 100 * 0.6
        if m == "hu_menh":
            rng = rng or random.Random()
            return max(0.6, rng.uniform(0.7, 1.3) + st["khi_van"] / 400)
        if m == "thien_tam":
            return min(1.5, 0.8 + st["dao_tam"] / (100 + 20 * r) * 0.5)
        if m == "hoa_gioi":
            return 1 + 0.07 * ctx.inner["stage"]
        if m == "bat_hu":
            return 1 + st["the_chat"] / (500 + 50 * r)
        return 1.0

    def cultivation_factors(self, ctx: PlayerCtx, rng: random.Random | None = None) -> dict[str, float]:
        reg = self.reg
        f: dict[str, float] = {}
        f["Linh khí khu vực"] = self.region_qi(ctx.player["current_region"])
        root = reg.roots[ctx.talents["root_id"]]
        f["Linh căn"] = root["mult"] * (0.6 + ctx.talents["root_purity"] / 250)
        mt = ctx.main_technique
        tech_f = 0.8
        if mt:
            td = self.game.techniques.get_def(mt["technique_id"])
            if td:
                stage_bonus = td["upgrade"][min(mt["stage"], len(td["upgrade"]) - 1)]["eff_bonus"]
                compat = 1.15 if (td["element"] in root["elements"] or td.get("universal")) else 0.9
                over = 0.7 if ctx.realm_idx > td["max_realm"] else 1.0
                tech_f = td["efficiency"] * (1 + stage_bonus) * compat * over
        f["Công pháp"] = tech_f
        levels = sum(x["level"] for x in ctx.meridians)
        f["Kinh mạch"] = 1 + 0.015 * levels
        f["Tâm cảnh"] = max(0.7, min(1.3, 0.85 + ctx.stats["dao_tam"] / (200 + 30 * ctx.realm_idx)))
        f["Thể chất"] = reg.bodies[ctx.talents["body_id"]]["mult"]
        inner_pct = reg.inner_world["stages"][ctx.inner["stage"]]["cultivation_pct"]
        for bid, lvl in ctx.buildings.items():
            b = reg.inner_buildings.get(bid)
            if b and b["effect"] == "cultivation_pct":
                inner_pct += b["per_level"] * lvl
        imbalance = abs(ctx.inner["balance"])
        f["Nội cảnh"] = (1 + inner_pct / 100) * (1 - min(0.3, imbalance * 0.02))
        f["Trận pháp"] = 1 + ctx.buff_pct("array") / 100
        b = self.bonus_pct(ctx)
        f["Bổ trợ & đan dược"] = 1 + (b.get("cultivation_pct", 0) + ctx.buff_pct("cultivation_speed")) / 100
        f["Cơ chế cảnh giới"] = self.mechanic_factor(ctx, rng)
        f["Thiên Đạo"] = self.game.heaven.law("tu_luyen")
        fat = self.current_fatigue(ctx)
        f["Mệt mỏi"] = max(0.25, 1 - max(0, fat - 40) / 160)
        return f

    @staticmethod
    def product(f: dict[str, float]) -> float:
        p = 1.0
        for v in f.values():
            p *= v
        return p

    # ---------------------------------------------------------------- tu vi yêu cầu
    def tu_vi_req(self, realm_idx: int, sub_stage: int) -> int:
        base = bignum.to_int(self.reg.realm(realm_idx)["tu_vi_base"])
        return base * (10 + 5 * min(sub_stage, 5)) // 10

    def base_gain(self, realm_idx: int, sub_stage: int) -> int:
        return 100 * (35 ** realm_idx) // (10 ** realm_idx) * (100 + 15 * sub_stage) // 100

    # ---------------------------------------------------------------- requirement engine
    REQ_LABELS = {
        "meridians_open": "Kinh mạch khai mở", "combat_guardian": "Đánh bại Hộ Cảnh Linh", "technique_mastery": "Cảnh giới công pháp chủ tu",
        "dao_seed_stage": "Giai đoạn đạo chủng", "main_dao_level": "Cấp đại đạo chủ tu", "daos_count": "Số đại đạo lĩnh ngộ",
        "regions_discovered": "Khu vực đã khám phá", "tribulation": "Vượt Thiên Kiếp", "stat_than_hon": "Thần hồn",
        "impurity_max": "Tạp chất tối đa", "stat_khi_van": "Khí vận", "npc_favor": "Hảo cảm NPC cao nhất",
        "stat_dao_tam": "Đạo tâm", "fragments_combined": "Mảnh đạo lý đã dung hợp", "inner_world_stage": "Giai đoạn nội cảnh",
        "stat_the_chat": "Thể chất", "dao_inscriptions": "Đạo văn đã khảm", "profession_level": "Cấp nghề cao nhất",
        "beast_level": "Cấp linh thú cao nhất", "karma_abs_max": "Nhân quả (|karma|) tối đa", "realm": "Cảnh giới",
    }

    async def check_req(self, ctx: PlayerCtx, req: dict, q=None) -> tuple[bool, int, int, str]:
        q = q or self.db
        t, v = req["type"], req["value"]
        label = self.REQ_LABELS.get(t, t)
        r = ctx.realm_idx
        if t == "meridians_open":
            cur = sum(1 for m in ctx.meridians if m["level"] > 0)
        elif t == "combat_guardian":
            cur = 1 if f"guard:{r}" in ctx.realm["trials_done"] else 0
        elif t == "tribulation":
            cur = 1 if f"trib:{r}" in ctx.realm["trials_done"] else 0
        elif t == "technique_mastery":
            mt = ctx.main_technique
            cur = mt["stage"] if mt else 0
        elif t == "dao_seed_stage":
            cur = ctx.seed["stage"]
        elif t == "main_dao_level":
            md = ctx.main_dao
            cur = md["level"] if md else 0
        elif t == "daos_count":
            cur = len([d for d in ctx.daos if d["level"] > 0])
        elif t == "regions_discovered":
            cur = ctx.regions_discovered
        elif t.startswith("stat_"):
            cur = ctx.stats[t[5:]]
        elif t == "impurity_max":
            cur = ctx.stats["impurity"]
            return cur <= v, cur, v, label
        elif t == "karma_abs_max":
            cur = abs(ctx.player["karma"])
            return cur <= v, cur, v, label
        elif t == "npc_favor":
            cur = await q.fetchval("SELECT COALESCE(MAX(favor),0) FROM npc_relationships WHERE other_kind='player' AND other_id=?",
                                   (str(ctx.pid),), 0)
        elif t == "fragments_combined":
            cur = ctx.fragments_combined
        elif t == "inner_world_stage":
            cur = ctx.inner["stage"]
        elif t == "dao_inscriptions":
            import json as _j
            cur = sum(len(_j.loads(a["inscriptions"])) for a in ctx.artifacts)
        elif t == "profession_level":
            cur = max([p["level"] for p in ctx.professions.values()] or [0])
        elif t == "beast_level":
            cur = max([b["level"] for b in ctx.beasts] or [0])
        elif t == "realm":
            cur = ctx.realm_idx
        else:
            return False, 0, v, f"Điều kiện chưa hỗ trợ: {t}"
        return cur >= v, cur, v, label
