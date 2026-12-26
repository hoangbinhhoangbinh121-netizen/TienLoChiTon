"""Data Registry: nạp JSON trong data/, đánh chỉ mục, kiểm tra tham chiếu chéo.

Mọi module tra cứu dữ liệu tĩnh qua Registry — không hardcode dữ liệu game trong code.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .errors import GameError


class Registry:
    def __init__(self, data_dir: str | Path):
        self.dir = Path(data_dir)
        self.raw: dict[str, Any] = {}
        self.load()

    def _j(self, name: str):
        return json.loads((self.dir / f"{name}.json").read_text(encoding="utf-8"))

    def load(self) -> None:
        for p in self.dir.glob("*.json"):
            self.raw[p.stem] = json.loads(p.read_text(encoding="utf-8"))
        r = self.raw
        self.meta = r["meta"]
        self.version = self.meta["version"]
        self.grades: list[str] = self.meta["grades"]
        self.grade_colors: list[int] = self.meta["grade_colors"]
        self.elements = {e["id"]: e for e in self.meta["elements"]}
        self.counters: dict[str, list[str]] = self.meta["counters"]
        self.currencies = {c["id"]: c for c in r["currencies"]}
        self.realms: list[dict] = r["realms"]
        self.daos = {d["id"]: d for d in r["daos"]}
        self.dao_list: list[dict] = r["daos"]
        self.roots = {x["id"]: x for x in r["spirit_roots"]}
        self.bodies = {x["id"]: x for x in r["bodies"]}
        self.mutations = {x["id"]: x for x in r["mutations"]}
        self.dao_seed = r["dao_seed"]
        self.inner_world = r["inner_world"]
        self.inner_buildings = {b["id"]: b for b in self.inner_world["buildings"]}
        self.techniques = {t["id"]: t for t in r["techniques"]}
        self.skills = {s["id"]: s for s in r["skills"]}
        self.items = {i["id"]: i for i in r["items"]}
        self.beasts = {b["id"]: b for b in r["beasts"]}
        self.regions = {x["id"]: x for x in r["regions"]}
        self.region_list: list[dict] = r["regions"]
        self.npcs = {n["id"]: n for n in r["npcs"]}
        self.professions = {p["id"]: p for p in r["professions"]}
        self.recipes = {x["id"]: x for x in r["recipes"]}
        en = r["enemies"]
        self.enemies = {e["id"]: e for e in en["enemies"]}
        self.guardians = {g["id"]: g for g in en["guardians"]}
        self.bosses = {b["id"]: b for b in en["bosses"]}
        self.dungeons = {d["id"]: d for d in en["dungeons"]}
        self.quests = {q["id"]: q for q in r["quests"]}
        self.achievements = {a["id"]: a for a in r["achievements"]}
        self.titles: dict[str, dict] = r["titles"]
        self.origins = {o["id"]: o for o in r["origins"]}
        self.odds: dict = r["odds"]  # mọi tỉ lệ ngẫu nhiên (rơi đồ, tư chất) — nguồn duy nhất cho gameplay và bảng ?tilerot
        self.orientations = {o["id"]: o for o in r["orientations"]}
        self.meridians: list[dict] = r["meridians"]
        self.shop: list[dict] = r["shop"]
        self.world_events = {w["id"]: w for w in r["world_events"]}
        self.rewards_config = r["rewards_config"]
        # V1.1.0 Vạn Vật Khai Đạo
        self.spirits: dict = r["spirits"]
        self.spirit_kinds = {k["id"]: k for k in self.spirits["kinds"]}
        self.heaven: dict = r["heaven"]
        self.creation: dict = r["creation"]
        self.timelines = {t["id"]: t for t in r["timelines"]}
        self.karma: dict = r["karma"]
        self.karma_kinds = {k["id"]: k for k in self.karma["kinds"]}
        self.doctrine: dict = r["doctrine"]
        self.library: dict = r["library"]
        self.secret_realms = {reg["secret_realm"]["id"]: {**reg["secret_realm"], "region": reg["id"]}
                              for reg in self.region_list}

    # ------------------------------------------------------------ tra cứu an toàn
    def realm(self, idx: int) -> dict:
        return self.realms[max(0, min(idx, len(self.realms) - 1))]

    def item(self, item_id: str) -> dict:
        it = self.items.get(item_id)
        if it is None:
            raise GameError(f"Vật phẩm `{item_id}` không tồn tại.")
        return it

    def find_item(self, query: str) -> dict | None:
        q = query.strip().lower()
        if q in self.items:
            return self.items[q]
        for it in self.items.values():
            if it["name"].lower() == q:
                return it
        from .text import normalize
        nq = normalize(query)
        for it in self.items.values():
            if normalize(it["name"]) == nq:
                return it
        cands = [it for it in self.items.values() if nq and nq in normalize(it["name"])]
        return cands[0] if len(cands) == 1 else None

    def find_by_name(self, table: dict[str, dict], query: str) -> dict | None:
        from .text import normalize
        q = query.strip()
        if q in table:
            return table[q]
        nq = normalize(q)
        exact = [v for v in table.values() if normalize(v.get("name", "")) == nq]
        if exact:
            return exact[0]
        cands = [v for v in table.values() if nq and nq in normalize(v.get("name", ""))]
        return cands[0] if len(cands) == 1 else None

    def grade_name(self, g: int) -> str:
        return self.grades[max(0, min(g, len(self.grades) - 1))]

    def grade_color(self, g: int) -> int:
        return self.grade_colors[max(0, min(g, len(self.grade_colors) - 1))]

    def element_mult(self, attacker: str, defender: str) -> float:
        if defender in self.counters.get(attacker, []):
            return 1.3
        if attacker in self.counters.get(defender, []):
            return 0.8
        return 1.0

    # ------------------------------------------------------------ kiểm tra toàn vẹn
    def validate(self) -> list[str]:
        errs: list[str] = []

        def need(cond, msg):
            if not cond:
                errs.append(msg)

        need(len(self.realms) == 36, "cần 36 cảnh giới")
        need(len(self.daos) == 108, "cần 108 đại đạo")
        need(len([x for x in self.roots.values() if not x["special"]]) >= 30, "cần >=30 linh căn")
        need(len([x for x in self.roots.values() if x["special"]]) >= 12, "cần >=12 linh căn đặc thù")
        need(len(self.bodies) >= 40, "cần >=40 thể chất")
        need(len(self.mutations) >= 20, "cần >=20 biến dị")
        need(len([t for t in self.techniques.values() if not t["special"]]) >= 120, "cần >=120 công pháp")
        need(len([t for t in self.techniques.values() if t["special"]]) >= 20, "cần >=20 công pháp đặc biệt")
        need(len(self.skills) >= 100, "cần >=100 thần thông")
        need(len(self.items) >= 500, "cần >=500 vật phẩm")
        need(len([i for i in self.items.values() if i["category"] == "truyen_thua"]) >= 30, "cần >=30 truyền thừa")
        need(len(self.beasts) >= 80, "cần >=80 linh thú")
        need(len(self.regions) >= 72, "cần >=72 khu vực")
        need(len(self.npcs) >= 100, "cần >=100 NPC")
        need(len(self.professions) == 20, "cần 20 nghề")
        errs += self._validate_v11()
        ids = [r["id"] for r in self.realms]
        need(len(set(ids)) == len(ids), "ID cảnh giới trùng")
        for r in self.realms:
            for res in r["resources"]:
                if "item" in res:
                    need(res["item"] in self.items, f"realm {r['id']} thiếu item {res['item']}")
                if "currency" in res:
                    need(res["currency"] in self.currencies, f"realm {r['id']} currency sai")
            need(r["guardian"] in self.guardians, f"thiếu hộ cảnh {r['guardian']}")
        for rc in self.recipes.values():
            need(rc["output"] in self.items, f"recipe {rc['id']} output sai")
            need(rc["profession"] in self.professions, f"recipe {rc['id']} nghề sai")
            for i in rc["inputs"]:
                need(i["item"] in self.items, f"recipe {rc['id']} input {i['item']} sai")
        for it in self.items.values():
            use = it.get("use") or {}
            if use.get("type") == "learn_technique":
                need(use["technique"] in self.techniques, f"item {it['id']} công pháp sai")
            if use.get("type") == "learn_skill":
                need(use["skill"] in self.skills, f"item {it['id']} thần thông sai")
            if use.get("type") == "choice":
                for p in use["pool"]:
                    need(p in self.items, f"item {it['id']} pool sai {p}")
        for q in self.quests.values():
            for rw in q["rewards"]:
                errs += self.validate_reward(rw, f"quest {q['id']}")
        for a in self.achievements.values():
            for rw in a["rewards"]:
                errs += self.validate_reward(rw, f"achievement {a['id']}")
        for gc in self.rewards_config["giftcodes"] + self.rewards_config["compensation_templates"]:
            for rw in gc["rewards"]:
                errs += self.validate_reward(rw, f"reward_cfg {gc.get('code') or gc.get('id')}")
        for b in self.beasts.values():
            if b["evolve_to"]:
                need(b["evolve_to"] in self.beasts, f"beast {b['id']} evolve sai")
        for reg in self.region_list:
            for res in reg["resources"]:
                need(res in self.items, f"region {reg['id']} resource {res} sai")
            for e in reg["enemies"]:
                need(e in self.enemies, f"region {reg['id']} enemy sai")
        for s in self.shop:
            need(s["item"] in self.items, f"shop item sai {s['item']}")
        ox = self.odds["explore"]
        need(all(v >= 0 for v in ox["weights"].values()) and sum(ox["weights"].values()) > 0, "odds: trọng số khám phá sai")
        for r in ox["relics"]:
            need(r in self.items, f"odds: di vật {r} không tồn tại")
        need(all(0 <= self.odds[k][c] <= 1 for k, c in (("explore", "rare_chance"), ("combat", "region_item_chance"),
                                                      ("combat", "material_chance"), ("secret_realm", "legacy_chance"))),
             "odds: xác suất phải trong [0, 1]")
        for lt in self.odds["loot_tables"]:
            need(all(k in self.odds["loot_sources"] and 0 <= v <= 1 for k, v in lt["chance"].items()), f"odds: bảng rơi {lt['id']} sai nguồn/xác suất")
            need(len(lt["grade_window"]) == 2 and min(lt["grade_window"]) >= 0, f"odds: bảng rơi {lt['id']} grade_window sai")
        need(any(i["category"] == self.odds["world_event_items"]["category"] for i in self.items.values()), "odds: thiếu vật phẩm sự kiện")
        for o in self.odds["aptitude"]["special_origins"] + list(self.odds["aptitude"]["body_origin_bonus"]):
            need(o in self.origins, f"odds: xuất thân {o} không tồn tại")
        for b in self.bosses.values():
            for d in b["drops"]:
                need(0 <= d["chance"] <= 100, f"boss {b['id']} tỉ lệ rơi sai")
        return errs

    def _validate_v11(self) -> list[str]:
        errs: list[str] = []

        def need(cond, msg):
            if not cond:
                errs.append(msg)
        need(len(self.spirit_kinds) == 10 and len(self.spirits["stages"]) == 7, "linh vật: cần 10 loại, 7 giai đoạn")
        need(self.spirits["essence_item"] in self.items, "linh vật: thiếu vật phẩm thức tỉnh")
        for it in self.items.values():
            if "spirit_kind" in it:
                need(it["spirit_kind"] in self.spirit_kinds, f"linh tủy {it['id']} sai loại")
        for d in self.heaven["destinies"]:
            need(d["law"] in self.heaven["laws"], f"thiên mệnh {d['id']} sai luật")
        need(self.heaven["omen_event"] in self.world_events, "thiếu sự kiện dị tượng")
        need(all(lw in self.heaven["wills"] for lw in self.heaven["laws"]), "thiếu ý chí cho một thiên luật")
        for rk in self.heaven["ranking_rewards"] + [{"rewards": self.heaven["destiny_rewards"]["items"]}]:
            for rw in rk["rewards"]:
                errs += self.validate_reward(rw, "thiên đạo")
        need(self.creation["research_item"] in self.items, "sáng đạo: thiếu vật phẩm")
        need(all(abs(sum(d["weights"].values()) - 1) < 1e-6 for d in self.creation["directions"]), "sáng đạo: trọng số hướng phải bằng 1")
        for t in self.timelines.values():
            need(t["token"] in self.items and all(e["relic"] in self.items for e in t["endings"].values()), f"dòng thời gian {t['id']} thiếu di vật")
        need(self.karma["cut_item"] in self.items, "nhân quả: thiếu vật phẩm cắt")
        for k in self.karma_kinds.values():
            errs += self.validate_reward(k["reward"], f"nhân quả {k['id']}")
        need(all(e["kind"] in self.karma_kinds for e in self.karma["events"].values()), "nhân quả: sự kiện sai loại")
        need(all(x["id"] in self.items for x in self.library["exchange"]), "đạo tàng: vật phẩm đổi sai")
        return errs

    def validate_reward(self, rw: dict, ctx: str) -> list[str]:
        t = rw.get("type")
        if t == "currency":
            return [] if rw.get("key") in self.currencies else [f"{ctx}: tiền tệ sai {rw}"]
        if t == "item":
            return [] if rw.get("key") in self.items and int(rw.get("qty", 0)) > 0 else [f"{ctx}: item sai {rw}"]
        if t == "title":
            return [] if rw.get("key") in self.titles else [f"{ctx}: title sai {rw}"]
        if t == "buff":
            return [] if rw.get("pct", 0) > 0 and rw.get("hours", 0) > 0 else [f"{ctx}: buff sai {rw}"]
        return [f"{ctx}: loại thưởng không hỗ trợ {rw}"]
