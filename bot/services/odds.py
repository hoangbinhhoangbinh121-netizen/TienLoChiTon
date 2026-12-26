"""Bảng tỉ lệ: rơi vật phẩm (khám phá, chiến đấu, phó bản, boss, bí cảnh) và tư chất (linh căn, thể chất).

Tính trực tiếp từ data/odds.json + data registry, cùng các hàm mà gameplay dùng để quay ngẫu nhiên
(World.explore_weights, Combat.material_pool, Player.root_weights…), nên bảng luôn khớp với tỉ lệ thật.
Tỉ lệ là "mỗi lượt" trước buff cá nhân (rơi đồ % từ công pháp/linh thú); hiệu ứng thế giới đang diễn ra có ghi riêng.
"""
from __future__ import annotations

from collections import defaultdict

from .base import Service

SOURCES = {"explore": "Khám phá", "region": "Chiến đấu khu vực", "dungeon": "Phó bản", "boss": "Boss", "secret": "Bí cảnh"}
EXPLORE_LABEL = {"resource": "Thu thập tài nguyên", "fragment": "Mảnh đạo lý", "enemy": "Gặp yêu thú (chiến đấu)",
                 "beast": "Gặp linh thú (kết duyên)", "npc": "Gặp NPC", "stones": "Túi linh thạch", "relic": "Di tích"}


def cap(p: float) -> float:
    return max(0.0, min(1.0, p))


def pct(p: float) -> str:
    """Định dạng xác suất 0..1 thành phần trăm dễ đọc."""
    v = p * 100
    if v <= 0:
        return "0%"
    if v >= 99.995:
        return "100%"
    if v >= 10:
        return f"{v:.1f}%".replace(".0%", "%")
    if v >= 0.01:
        return f"{v:.2f}%"
    return "<0.01%"


def rarity(p: float, tiers: list[dict]) -> str:
    for t in tiers:
        if p >= t["min"]:
            return t["name"]
    return tiers[-1]["name"]


class OddsService(Service):
    # ------------------------------------------------------------------ khám phá
    def explore_outcomes(self, region_id: str) -> list[tuple[str, float]]:
        w = self.game.world.explore_weights(region_id)
        tot = sum(w.values())
        return [(k, v / tot) for k, v in w.items()]

    def loot_drops(self, source: str, tier: int) -> dict[str, float]:
        """Bảng rơi bổ sung (loot_tables) cho một nguồn ở cấp `tier` — đúng như Combat.roll_loot."""
        out: dict[str, float] = defaultdict(float)
        for t in self.reg.odds["loot_tables"]:
            p = t["chance"].get(source)
            pool = self.game.combat.loot_pool(t, tier) if p else []
            for it in pool:
                out[it["id"]] += p / len(pool)
        return out

    def loot_rows(self, source: str, tier: int) -> list[dict]:
        rows = []
        for t in self.reg.odds["loot_tables"]:
            p = t["chance"].get(source)
            pool = self.game.combat.loot_pool(t, tier) if p else []
            if pool:
                rows.append({"label": f"{t['name']} (ngẫu nhiên 1/{len(pool)})", "chance": p, "items": {i["id"]: p / len(pool) for i in pool}})
        return rows

    def battle_drops(self, region: dict, tier: int, mult: float, source: str = "region") -> dict[str, float]:
        """Xác suất mỗi vật phẩm rơi sau MỘT trận thắng (theo after_battle)."""
        oc = self.reg.odds["combat"]
        out: dict[str, float] = defaultdict(float)
        res = region["resources"]
        p_item = cap(oc["region_item_chance"] * mult)
        for i in res:
            out[i] += p_item / len(res)
        parts = self.game.combat.material_pool(tier)
        if parts:
            p_mat = cap(oc["material_chance"] * mult)
            for it in parts:
                out[it["id"]] += p_mat / len(parts)
        for i, p in self.loot_drops(source, tier).items():
            out[i] += p
        return dict(out)

    def explore_drops(self, region: dict) -> dict[str, float]:
        """Xác suất có được mỗi vật phẩm sau MỘT lần ?khampha tại khu vực (gồm cả trận đánh gặp phải, giả định thắng)."""
        ox = self.reg.odds["explore"]
        oc = dict(self.explore_outcomes(region["id"]))
        out: dict[str, float] = defaultdict(float)
        common, rare = region["resources"][:ox["common_slots"]], region["resources"][ox["common_slots"]:]
        for i in common:
            out[i] += oc.get("resource", 0) / len(common)
        for i in rare:
            out[i] += oc.get("resource", 0) * ox["rare_chance"] / len(rare)
        for i in ox["relics"]:
            out[i] += oc.get("relic", 0) / len(ox["relics"])
        if region["enemies"]:
            tiers = [self.reg.enemies[e]["tier"] for e in region["enemies"]]
            for t in tiers:
                for i, p in self.battle_drops(region, t, 1.0, "explore").items():
                    out[i] += oc.get("enemy", 0) * p / len(tiers)
        for i, p in self.loot_drops("explore_any", self.game.world.region_tier(region)).items():
            out[i] += p
        return dict(out)

    def region_fight_drops(self, region: dict) -> dict[str, float]:
        tiers = [self.reg.enemies[e]["tier"] for e in region["enemies"]]
        out: dict[str, float] = defaultdict(float)
        for t in tiers:
            for i, p in self.battle_drops(region, t, self.reg.odds["combat"]["mult"]["region"]).items():
                out[i] += p / len(tiers)
        return dict(out)

    def dungeon_drops(self, d: dict) -> dict[str, float]:
        oc = self.reg.odds["combat"]
        return self.battle_drops(self.reg.regions[d["region"]], d["enemy_tier"] + oc["tier_bonus"]["dungeon"], oc["mult"]["dungeon"],
                                 "dungeon")

    def boss_drops(self, boss: dict) -> list[dict]:
        """Rơi riêng của boss (ngoài phần chiến đấu chung): mỗi dòng = một lượt quay độc lập."""
        rows = []
        for d in boss["drops"]:
            p = d["chance"] / 100
            if d["pool"] == "artifacts":
                pool = self.game.combat.boss_artifact_pool(d["grade"])
                rows.append({"label": f"Pháp bảo phẩm {self.reg.grades[d['grade']]} (ngẫu nhiên 1/{len(pool)})", "chance": p,
                             "items": {i["id"]: p / len(pool) for i in pool}})
            elif d["pool"] == "realm_mats":
                iid = f"realm_mat_{d['idx']:02d}"
                rows.append({"label": self.reg.items[iid]["name"], "chance": p, "items": {iid: p}})
        return rows + self.loot_rows("boss", boss["tier"])

    def secret_drops(self, region: dict) -> tuple[dict[str, float], float, list[dict]]:
        """Bí cảnh (khi vượt đủ 3 tầng): rơi chiến đấu ×drop_mult + truyền thừa."""
        o = self.reg.odds["secret_realm"]
        sr = region["secret_realm"]
        drops = self.battle_drops(region, sr["enemy_tier"] + 1, o["drop_mult"], "secret_realm")
        return drops, o["legacy_chance"], self.game.world.legacy_pool(region)

    # ------------------------------------------------------------------ tra theo vật phẩm
    def item_sources(self) -> dict[str, list[tuple[str, str, float]]]:
        """item_id → [(nguồn, nơi, xác suất mỗi lượt)] cho MỌI vật phẩm rơi ngẫu nhiên trong game."""
        out: dict[str, list[tuple[str, str, float]]] = defaultdict(list)
        for reg in self.reg.region_list:
            for i, p in self.explore_drops(reg).items():
                out[i].append(("explore", reg["name"], p))
            for i, p in self.region_fight_drops(reg).items():
                out[i].append(("region", reg["name"], p))
            drops, lc, pool = self.secret_drops(reg)
            for i, p in drops.items():
                out[i].append(("secret", reg["secret_realm"]["name"], p))
            for it in pool:
                out[it["id"]].append(("secret", reg["secret_realm"]["name"], lc / len(pool)))
        for d in self.reg.dungeons.values():
            for i, p in self.dungeon_drops(d).items():
                out[i].append(("dungeon", d["name"], p))
        for b in self.reg.bosses.values():
            for row in self.boss_drops(b):
                for i, p in row["items"].items():
                    out[i].append(("boss", b["name"], p))
        for i in out:
            out[i].sort(key=lambda r: -r[2])
        return dict(out)

    def item_summary(self) -> list[dict]:
        """Mỗi vật phẩm rơi được: nguồn tốt nhất + số nơi rơi. Sắp theo phẩm cấp rồi tên."""
        rows = []
        for iid, src in self.item_sources().items():
            it = self.reg.items[iid]
            best = src[0]
            rows.append({"id": iid, "name": it["name"], "grade": it["grade"], "category": it["category"],
                         "best_source": best[0], "best_place": best[1], "best": best[2], "places": len(src)})
        return sorted(rows, key=lambda r: (r["grade"], r["name"]))

    def drop_rarity(self, p: float) -> str:
        return rarity(p, self.reg.odds["drop_rarity_tiers"])

    def other_sources(self) -> dict[str, list[str]]:
        """Nguồn cố định (không ngẫu nhiên) của vật phẩm: cửa hàng, chế tạo, nhiệm vụ, thành tựu, giftcode, đền bù."""
        out: dict[str, list[str]] = defaultdict(list)
        for s in self.reg.shop:
            out[s["item"]].append("Cửa hàng")
        for rc in self.reg.recipes.values():
            out[rc["output"]].append(f"Chế tạo ({self.reg.professions[rc['profession']]['name']})")
        for q in self.reg.quests.values():
            for rw in q["rewards"]:
                if rw.get("type") == "item":
                    out[rw["key"]].append("Nhiệm vụ")
        for a in self.reg.achievements.values():
            for rw in a["rewards"]:
                if rw.get("type") == "item":
                    out[rw["key"]].append("Thành tựu")
        rc = self.reg.rewards_config
        for gc in rc["giftcodes"]:
            for rw in gc["rewards"]:
                if rw.get("type") == "item":
                    out[rw["key"]].append("Giftcode")
        for t in rc["compensation_templates"]:
            for rw in t["rewards"]:
                if rw.get("type") == "item":
                    out[rw["key"]].append("Đền bù")
        for nid in self.reg.npcs:
            for st in self.game.npcs.npc_stock(nid):
                out[st["item"]].append("Mua của NPC")
        for t in self.reg.techniques.values():  # phá hạn: công pháp ẩn (đặc biệt)
            if t["special"] and t.get("scroll") in self.reg.items:
                out[t["scroll"]].append("Phá hạn")
        for it in self.reg.items.values():
            if it["category"] == "dao_van":
                out[it["id"]].append("Phá hạn")
        out["phao_hoa_khai_gioi"].append("Sự kiện thế giới")
        for it in self.game.world.event_item_pool():
            out[it["id"]].append("Sự kiện thế giới")
        for t in self.reg.timelines.values():
            for i in [t["token"]] + [e["relic"] for e in t["endings"].values()]:
                out[i].append(f"Dòng thời gian ({t['name']})")
        for x in self.reg.library["exchange"]:
            out[x["id"]].append("Đạo Tàng")
        for it in self.reg.items.values():
            use = it.get("use") or {}
            if use.get("type") == "choice":
                for p in use["pool"]:
                    out[p].append(f"Rương ({it['name']})")
        return {k: sorted(set(v)) for k, v in out.items()}

    def unobtainable_by_drop(self) -> list[dict]:
        src = self.item_sources()
        return [i for i in self.reg.items.values() if i["id"] not in src]

    # ------------------------------------------------------------------ tư chất
    def root_grade(self, root: dict) -> dict:
        grades = self.reg.odds["aptitude"]["grades"]
        g = grades[0]
        for x in grades:
            if root["mult"] >= x["min_mult"]:
                g = x
        return g

    def root_table(self, origin: str | None = None) -> list[dict]:
        roots, weights = self.game.players.root_weights(origin)
        tot = sum(weights)
        rows = []
        for r, w in zip(roots, weights):
            g = self.root_grade(r)
            evo = r.get("evolve") or {}
            rows.append({"id": r["id"], "name": r["name"], "grade": g, "chance": w / tot, "mult": r["mult"],
                         "rarity": rarity(w / tot, self.reg.odds["aptitude"]["rarity_tiers"]),
                         "elements": [self.reg.elements[e]["name"] for e in r["elements"]], "special": r["special"],
                         "evolve_to": self.reg.roots[evo["to"]]["name"] if evo.get("to") in self.reg.roots else None,
                         "evolve_desc": evo.get("desc")})
        order = {g["id"]: i for i, g in enumerate(self.reg.odds["aptitude"]["grades"])}
        return sorted(rows, key=lambda r: (-order[r["grade"]["id"]], -r["mult"], -r["chance"], r["name"]))

    def root_grade_summary(self, origin: str | None = None) -> list[dict]:
        rows = self.root_table(origin)
        out = []
        for g in reversed(self.reg.odds["aptitude"]["grades"]):
            mine = [r for r in rows if r["grade"]["id"] == g["id"]]
            if mine:
                out.append({"grade": g, "count": len(mine), "chance": sum(r["chance"] for r in mine),
                            "mult": (min(r["mult"] for r in mine), max(r["mult"] for r in mine))})
        return out

    def body_table(self, origin: str | None = None) -> list[dict]:
        bodies, weights = self.game.players.body_weights(origin)
        tot = sum(weights)
        names = self.reg.odds["aptitude"]["body_tier_names"]
        rows = [{"id": b["id"], "name": b["name"], "tier": b["tier"], "tier_name": names[min(b["tier"], len(names) - 1)],
                 "chance": w / tot, "mult": b["mult"], "stat": b.get("stat"), "stat_pct": b.get("stat_pct", 0)}
                for b, w in zip(bodies, weights)]
        return sorted(rows, key=lambda r: (-r["tier"], -r["chance"], r["name"]))

    def evolved_bodies(self) -> list[dict]:
        names = self.reg.odds["aptitude"]["body_tier_names"]
        return [{"name": b["name"], "tier": b["tier"], "tier_name": names[min(b["tier"], len(names) - 1)], "mult": b["mult"]}
                for b in sorted(self.reg.bodies.values(), key=lambda b: (b["tier"], b["name"])) if b["tier"] >= 2]
