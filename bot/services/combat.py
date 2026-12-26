"""Combat Service: chiến đấu theo lượt (PvE, boss nhiều giai đoạn, phó bản tổ đội, PvP tự nguyện, thiên kiếp)."""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field

from ..core import bignum
from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError, OnCooldown
from .base import Service

STATUS_NAMES = {"burn": "Thiêu đốt", "poison": "Trúng độc", "bleed": "Chảy máu", "freeze": "Đóng băng", "stun": "Choáng",
                "slow": "Trì hoãn", "armor_break": "Phá giáp", "blind": "Mù lòa", "silence": "Câm lặng", "regen": "Hồi sinh lực"}
DOT = {"burn", "poison", "bleed"}
SKIP = {"freeze", "stun"}
FIGHT_COOLDOWN = 20


@dataclass
class Fighter:
    name: str
    side: int
    hp: int
    max_hp: int
    mp: int
    max_mp: int
    atk: int
    df: int
    spd: int
    res: int
    dao_luc: int
    element: str
    skills: list[dict] = field(default_factory=list)
    cooldowns: dict[str, int] = field(default_factory=dict)
    statuses: dict[str, int] = field(default_factory=dict)
    shield: int = 0
    phases: list[dict] | None = None
    phase_idx: int = 0
    atk_mult: float = 1.0
    phap_tuong: bool = False
    phap_tuong_used: bool = False
    domain_pct: int = 0
    beast: dict | None = None
    pid: int | None = None

    @property
    def alive(self) -> bool:
        return self.hp > 0


@dataclass
class BattleResult:
    winner: int
    rounds: list[list[str]]
    fighters: list[Fighter]

    def summary_hp(self) -> str:
        return " · ".join(f"{f.name}: {max(0, f.hp)}/{f.max_hp}" for f in self.fighters)


class CombatService(Service):
    # ---------------------------------------------------------------- tạo chiến binh
    def fighter_from_ctx(self, ctx, side: int = 0) -> Fighter:
        s = self.game.stats.combat_stats(ctx)
        root = self.reg.roots[ctx.talents["root_id"]]
        skills = []
        for ps in ctx.skills:
            if ps["slot"] is None:
                continue
            sd = self.reg.skills.get(ps["skill_id"])
            if sd:
                skills.append({**sd, "level": ps["level"]})
        md = ctx.main_dao
        if md and md["level"] >= 3:
            dd = self.reg.daos[md["dao_id"]]
            skills.append({"id": "dao_" + dd["id"], "name": dd["active"]["skill_name"], "element": dd["element"], "kind": "damage",
                           "power": dd["active"]["power"] / 100 * (1 + 0.1 * md["level"]), "mp": 20 + 5 * md["level"],
                           "cooldown": dd["active"]["cooldown"], "status": None, "status_chance": 0, "level": md["level"]})
        beast = None
        ab = ctx.active_beast
        if ab:
            bd = self.reg.beasts[ab["species_id"]]
            lv = ab["level"]
            beast = {"name": ab["nickname"] or bd["name"], "atk": int(bd["base_stats"]["atk"] * (1 + lv * 0.08) * (1 + ab["bond"] / 200)),
                     "element": bd["element"], "skill": bd["skill"]}
        domain = 0
        if md and ctx.realm_idx >= 15 and md["level"] >= 7:
            domain = 15 + md["level"]
        return Fighter(ctx.player["dao_hieu"], side, s["hp"], s["hp"], s["mp"], s["mp"], s["atk"], s["def"], s["spd"], s["res"],
                       s["dao_luc"], root["elements"][0], skills, phap_tuong=ctx.realm_idx >= 9, domain_pct=domain, beast=beast,
                       pid=ctx.pid)

    def fighter_from_enemy(self, e: dict, side: int = 1, mult: float = 1.0, name: str | None = None) -> Fighter:
        hp = int(e["hp"] * mult)
        el = e.get("element", "hon_don")
        skills = [sk for sk in self.reg.skills.values() if sk["element"] == el and sk["kind"] in ("damage", "stun", "debuff")]
        tier = e.get("tier", 0)
        skills = sorted(skills, key=lambda x: abs(x["grade"] - tier // 3))[:2]
        phases = e.get("phases") if isinstance(e.get("phases"), list) else None
        return Fighter(name or e["name"], side, hp, hp, 50 + tier * 20, 50 + tier * 20, int(e["atk"] * mult), int(e["def"] * mult),
                       e["spd"], e.get("res", 5), e.get("dao_luc", 5), el, [dict(s, level=1) for s in skills], phases=phases)

    # ---------------------------------------------------------------- mô phỏng
    def simulate(self, team_a: list[Fighter], team_b: list[Fighter], rng: random.Random | None = None,
                 max_rounds: int = 30) -> BattleResult:
        rng = rng or random.Random()
        fighters = team_a + team_b
        rounds: list[list[str]] = []
        for rnd in range(1, max_rounds + 1):
            log: list[str] = []
            order = sorted([f for f in fighters if f.alive],
                           key=lambda f: f.spd * (0.7 if "slow" in f.statuses else 1.0) + rng.random() * 5, reverse=True)
            for actor in order:
                if not actor.alive:
                    continue
                foes = [f for f in fighters if f.side != actor.side and f.alive]
                if not foes:
                    break
                self._tick_status(actor, log)
                if not actor.alive:
                    continue
                if any(s in actor.statuses for s in SKIP):
                    log.append(f"⛓️ {actor.name} bị khống chế, mất lượt.")
                    self._decay(actor)
                    continue
                self._act(actor, foes, [f for f in fighters if f.side == actor.side and f.alive], log, rng, rnd)
                self._decay(actor)
                for f in fighters:
                    self._check_phase(f, log)
            rounds.append(log)
            a_alive = any(f.alive for f in team_a)
            b_alive = any(f.alive for f in team_b)
            if not a_alive or not b_alive:
                return BattleResult(0 if a_alive else 1, rounds, fighters)
        # hết lượt: bên còn % sinh lực cao hơn thắng
        pa = sum(max(0, f.hp) / f.max_hp for f in team_a) / len(team_a)
        pb = sum(max(0, f.hp) / f.max_hp for f in team_b) / len(team_b)
        rounds[-1].append("⌛ Hết giờ — phân định theo sinh lực còn lại.")
        return BattleResult(0 if pa > pb else 1, rounds, fighters)

    def _tick_status(self, f: Fighter, log: list[str]) -> None:
        for st in list(f.statuses):
            if st in DOT:
                dmg = max(1, f.max_hp * 5 // 100)
                f.hp -= dmg
                log.append(f"🔥 {f.name} chịu {STATUS_NAMES[st]} −{dmg}")
            elif st == "regen":
                heal = f.max_hp * 5 // 100
                f.hp = min(f.max_hp, f.hp + heal)
                log.append(f"💚 {f.name} hồi +{heal}")

    def _decay(self, f: Fighter) -> None:
        for st in list(f.statuses):
            f.statuses[st] -= 1
            if f.statuses[st] <= 0:
                del f.statuses[st]
        for k in list(f.cooldowns):
            f.cooldowns[k] = max(0, f.cooldowns[k] - 1)

    def _check_phase(self, f: Fighter, log: list[str]) -> None:
        if not f.phases or not f.alive:
            return
        pct = f.hp * 100 / f.max_hp
        while f.phase_idx + 1 < len(f.phases) and pct <= f.phases[f.phase_idx + 1]["hp_pct"]:
            f.phase_idx += 1
            ph = f.phases[f.phase_idx]
            f.atk_mult = ph.get("atk_mult", 1.0)
            log.append(f"💢 **{f.name}** tiến vào **{ph['name']}**! Sức mạnh ×{f.atk_mult}")

    def _damage(self, actor: Fighter, target: Fighter, power: float, element: str, rng: random.Random) -> tuple[int, bool]:
        atk = actor.atk * actor.atk_mult * (1 + actor.domain_pct / 100)
        df = target.df * (0.7 if "armor_break" in target.statuses else 1.0)
        mult = self.reg.element_mult(element, target.element)
        crit = rng.random() < 0.1 + min(0.25, actor.dao_luc / max(1, actor.atk) * 0.05)
        raw = atk * power * mult * (1.6 if crit else 1.0) + actor.dao_luc * 0.3
        dmg = int(max(raw * 0.08, raw - df * 0.6) * rng.uniform(0.9, 1.1))
        if target.shield:
            absorbed = min(target.shield, dmg)
            target.shield -= absorbed
            dmg -= absorbed
        return max(1, dmg), crit

    def _act(self, actor: Fighter, foes: list[Fighter], allies: list[Fighter], log: list[str], rng: random.Random, rnd: int) -> None:
        target = min(foes, key=lambda f: (f.hp, rng.random()))
        if "blind" in actor.statuses and rng.random() < 0.3:
            log.append(f"🌫️ {actor.name} ra đòn trượt.")
            return
        # Pháp tướng: một lần mỗi trận khi sinh lực < 50%
        if actor.phap_tuong and not actor.phap_tuong_used and actor.hp < actor.max_hp // 2:
            actor.phap_tuong_used = True
            dmg, _ = self._damage(actor, target, 3.0, actor.element, rng)
            target.hp -= dmg
            log.append(f"🌟 **{actor.name}** triệu hồi **Pháp Tướng**! Giáng xuống {target.name} **−{dmg}**")
            return
        usable = [s for s in actor.skills if actor.cooldowns.get(s["id"], 0) == 0 and actor.mp >= s["mp"]
                  and "silence" not in actor.statuses]
        heal = next((s for s in usable if s["kind"] == "heal"), None)
        shield = next((s for s in usable if s["kind"] == "shield"), None)
        if heal and actor.hp < actor.max_hp * 0.4:
            amt = int(actor.max_hp * 0.25)
            actor.hp = min(actor.max_hp, actor.hp + amt)
            actor.mp -= heal["mp"]
            actor.cooldowns[heal["id"]] = heal["cooldown"]
            log.append(f"💚 {actor.name} thi triển **{heal['name']}** hồi +{amt}")
            return
        if shield and actor.hp < actor.max_hp * 0.7 and not actor.shield:
            actor.shield = int(actor.max_hp * 0.2)
            actor.mp -= shield["mp"]
            actor.cooldowns[shield["id"]] = shield["cooldown"]
            log.append(f"🛡️ {actor.name} dựng **{shield['name']}** (khiên {actor.shield})")
            return
        attack = [s for s in usable if s["kind"] in ("damage", "stun", "debuff")]
        if attack:
            sk = max(attack, key=lambda s: s["power"])
            actor.mp -= sk["mp"]
            actor.cooldowns[sk["id"]] = sk["cooldown"]
            power = max(0.6, sk["power"]) * (1 + 0.05 * (sk.get("level", 1) - 1))
            dmg, crit = self._damage(actor, target, power, sk["element"], rng)
            target.hp -= dmg
            em = self.reg.elements.get(sk["element"], {}).get("emoji", "✨")
            log.append(f"{em} {actor.name} dùng **{sk['name']}** lên {target.name} **−{dmg}**{' (bạo kích)' if crit else ''}")
            st = sk.get("status")
            if st and rng.random() * 100 < sk.get("status_chance", 0) - target.res / 2:
                target.statuses[st] = 2
                log.append(f"   ↳ {target.name} bị **{STATUS_NAMES.get(st, st)}**")
        else:
            dmg, crit = self._damage(actor, target, 1.0, actor.element, rng)
            target.hp -= dmg
            actor.mp = min(actor.max_mp, actor.mp + actor.max_mp // 10)
            log.append(f"⚔️ {actor.name} tấn công {target.name} **−{dmg}**{' (bạo kích)' if crit else ''}")
        if actor.phases and actor.phases[actor.phase_idx].get("status") and rng.random() < 0.3 and target.alive:
            st = actor.phases[actor.phase_idx]["status"]
            target.statuses[st] = 1
            log.append(f"   ↳ Uy áp giai đoạn khiến {target.name} bị **{STATUS_NAMES.get(st, st)}**")
        if actor.beast and rnd % 2 == 0 and target.alive:
            b = actor.beast
            dmg = max(1, int(b["atk"] * self.reg.element_mult(b["element"], target.element) - target.df * 0.3))
            target.hp -= dmg
            log.append(f"🐾 Linh thú {b['name']} hỗ trợ **{b['skill']}** **−{dmg}**")

    # ---------------------------------------------------------------- phần thưởng & tác động sau trận
    async def after_battle(self, tx: Tx, pid: int, won: bool, tier: int, kind: str, rng: random.Random,
                           region_id: str | None = None, drop_mult: float = 1.0) -> list[str]:
        lines = []
        await tx.execute("UPDATE player_stats SET fatigue=MAX(0, fatigue-6) WHERE player_id=?", (pid,))
        await self.game.daos.record_action(tx, pid, "combat", 2)
        if not won:
            await tx.emit("BATTLE_LOST", {"player_id": pid, "kind": kind})
            return ["Thất bại — tu dưỡng rồi thử lại. Mệt mỏi đã giảm nhờ thay đổi hoạt động."]
        oc = self.reg.odds["combat"]
        stones = int(oc["stone_base"] * (oc["stone_growth"] ** tier) * drop_mult * rng.uniform(0.8, 1.2))
        await self.cur.add(tx, pid, "linh_thach", stones)
        lines.append(f"{self.em.get('currency.spirit_stone')} +{bignum.fmt(stones)} Linh Thạch")
        if region_id:
            reg = self.reg.regions[region_id]
            if rng.random() < oc["region_item_chance"] * drop_mult:
                item = rng.choice(reg["resources"])
                await self.inv.add(tx, pid, item, 1, origin=f"chiến đấu tại {reg['name']}")
                await tx.emit("ITEM_ACQUIRED", {"player_id": pid, "item": item, "count": 1, "source": kind})
                lines.append(f"{self.em.item(self.reg.items[item])} {self.reg.items[item]['name']} ×1")
        parts = self.material_pool(tier)
        if parts and rng.random() < oc["material_chance"] * drop_mult:
            p = rng.choice(parts)
            await self.inv.add(tx, pid, p["id"], 1, origin=kind)
            lines.append(f"{self.em.item(p)} {p['name']} ×1")
        lines += await self.roll_loot(tx, pid, kind, tier, rng, origin=kind)
        await tx.emit("BATTLE_WON", {"player_id": pid, "kind": kind, "tier": tier})
        return lines

    # ---------------------------------------------------------------- bảng rơi bổ sung (data/odds.json → loot_tables)
    def loot_base(self, table: dict) -> list[dict]:
        """Toàn bộ vật phẩm thuộc một bảng rơi (chưa lọc phẩm cấp)."""
        cache = self.__dict__.setdefault("_loot_base", {})
        if table["id"] in cache:
            return cache[table["id"]]
        f = table["filter"]
        res_items = {i for r in self.reg.region_list for i in r["resources"]}
        special = {t["scroll"] for t in self.reg.techniques.values() if t["special"]}
        out = []
        for it in self.reg.items.values():
            use = it.get("use") or {}
            if "category" in f and it["category"] != f["category"]:
                continue
            if "ids" in f and it["id"] not in f["ids"] or it["id"] in f.get("exclude_ids", ()):
                continue
            if "use_types" in f and use.get("type") not in f["use_types"]:
                continue
            if f.get("exclude_special_techniques") and it["id"] in special:
                continue
            if f.get("exclude_region_resources") and it["id"] in res_items:
                continue
            if f.get("exclude_name") and f["exclude_name"] in it["name"]:
                continue
            if f.get("exclude_prefix") and it["id"].startswith(f["exclude_prefix"]):
                continue
            if f.get("include_prefix") and not it["id"].startswith(f["include_prefix"]):
                continue
            out.append(it)
        cache[table["id"]] = out
        return out

    def loot_pool(self, table: dict, tier: int) -> list[dict]:
        """Vật phẩm có thể rơi từ bảng ở cấp quái `tier`: phẩm quanh tier // loot_grade_div (kẹp về phẩm cao nhất có trong bảng)."""
        base = self.loot_base(table)
        if not base:
            return []
        g = min(max(0, tier) // self.reg.odds["loot_grade_div"], max(i["grade"] for i in base))
        lo, hi = table["grade_window"]
        return [i for i in base if g - lo <= i["grade"] <= g + hi]

    async def roll_loot(self, tx: Tx, pid: int, source: str, tier: int, rng: random.Random, origin: str) -> list[str]:
        """Mỗi bảng rơi có nguồn này: 1 lượt quay độc lập."""
        lines = []
        for t in self.reg.odds["loot_tables"]:
            p = t["chance"].get(source)
            if not p or rng.random() >= p:
                continue
            pool = self.loot_pool(t, tier)
            if not pool:
                continue
            it = rng.choice(pool)
            await self.inv.add(tx, pid, it["id"], 1, origin=origin)
            await tx.emit("ITEM_ACQUIRED", {"player_id": pid, "item": it["id"], "count": 1, "source": source})
            lines.append(f"{self.em.item(it)} **{it['name']}** ×1 ({t['name'].lower()})")
        return lines

    def material_pool(self, tier: int) -> list[dict]:
        """Nguyên liệu yêu thú có thể rơi khi thắng quái cấp `tier`."""
        div = self.reg.odds["combat"]["material_grade_div"]
        return [i for i in self.reg.items.values() if i["category"] == "nguyen_lieu" and "Phẩm" in i["name"]
                and i["grade"] <= max(0, tier // div)]

    async def _guard_cooldown(self, tx: Tx, pid: int, key: str, seconds: int) -> None:
        t = now()
        last = await self.counters.get(tx, pid, f"cd:{key}")
        if t - last < seconds:
            raise OnCooldown(seconds - (t - last), "Khí huyết chưa hồi phục")
        await tx.execute("INSERT INTO player_counters(player_id, counter, value) VALUES (?,?,?) "
                         "ON CONFLICT(player_id, counter) DO UPDATE SET value=excluded.value", (pid, f"cd:{key}", t))

    # ---------------------------------------------------------------- PvE khu vực
    async def fight_region(self, pid: int, rng: random.Random | None = None) -> tuple[BattleResult, list[str], dict]:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            await self._guard_cooldown(tx, pid, "fight", FIGHT_COOLDOWN)
            ctx = await self.game.players.load(pid, tx)
            reg = self.reg.regions[ctx.player["current_region"]]
            enemy = self.reg.enemies[rng.choice(reg["enemies"])]
            mult = self.game.world.enemy_modifier(reg["id"])
            res = self.simulate([self.fighter_from_ctx(ctx)], [self.fighter_from_enemy(enemy, mult=mult)], rng)
            lines = await self.after_battle(tx, pid, res.winner == 0, enemy["tier"], "region", rng, reg["id"],
                                            self.game.world.drop_modifier(reg["id"]))
            return res, lines, enemy

    async def fight_boss(self, pid: int, boss_id: str, rng: random.Random | None = None) -> tuple[BattleResult, list[str], dict]:
        rng = rng or random.Random()
        boss = self.reg.bosses.get(boss_id)
        if not boss:
            raise GameError("Boss không tồn tại.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            if ctx.realm_idx < boss["realm_req"]:
                raise GameError(f"Cần đạt **{self.reg.realm(boss['realm_req'])['name']}** để khiêu chiến {boss['name']}.")
            await self._guard_cooldown(tx, pid, f"boss:{boss_id}", 600)
            res = self.simulate([self.fighter_from_ctx(ctx)], [self.fighter_from_enemy(boss)], rng, max_rounds=40)
            lines = await self.after_battle(tx, pid, res.winner == 0, boss["tier"], "boss", rng, ctx.player["current_region"],
                                            self.reg.odds["combat"]["mult"]["boss"])
            if res.winner == 0:
                lines += await self._boss_drops(tx, pid, boss, rng)
                await tx.emit("BOSS_DEFEATED", {"player_id": pid, "boss": boss_id})
            return res, lines, boss

    def boss_artifact_pool(self, grade: int) -> list[dict]:
        return [i for i in self.reg.items.values() if i["category"] == "phap_bao" and i["grade"] == grade and i["tradeable"]]

    async def _boss_drops(self, tx: Tx, pid: int, boss: dict, rng: random.Random) -> list[str]:
        lines = []
        for d in boss["drops"]:
            if rng.random() * 100 >= d["chance"]:
                continue
            if d["pool"] == "artifacts":
                pool = self.boss_artifact_pool(d["grade"])
                if pool:
                    it = rng.choice(pool)
                    await self.inv.add(tx, pid, it["id"], 1, origin=f"boss {boss['name']}")
                    lines.append(f"{self.em.item(it)} **{it['name']}** (pháp bảo)")
            elif d["pool"] == "realm_mats":
                iid = f"realm_mat_{d['idx']:02d}"
                await self.inv.add(tx, pid, iid, 1, origin=f"boss {boss['name']}")
                lines.append(f"{self.em.item(self.reg.items[iid])} {self.reg.items[iid]['name']} ×1")
        return lines

    # ---------------------------------------------------------------- thử thách cảnh giới
    async def realm_trial(self, pid: int, kind: str, rng: random.Random | None = None) -> tuple[BattleResult, bool]:
        """kind = 'guard' (Hộ Cảnh Linh) | 'trib' (Thiên Kiếp 3 đợt)."""
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            r = ctx.realm_idx
            reqs = [q["type"] for q in self.reg.realm(r)["requirements"]]
            need = "combat_guardian" if kind == "guard" else "tribulation"
            if need not in reqs:
                raise GameError("Cảnh giới hiện tại không yêu cầu thử thách này.")
            key = f"{kind}:{r}"
            if key in ctx.realm["trials_done"]:
                raise GameError("Đạo hữu đã vượt qua thử thách này.")
            if ctx.sub_stage < 3:
                raise GameError("Phải đạt **Đạo Mãn** mới có thể nghênh đón thử thách cảnh giới.")
            await self._guard_cooldown(tx, pid, f"trial:{kind}", 300)
            g = self.reg.guardians[f"guardian_{r:02d}"]
            me = self.fighter_from_ctx(ctx)
            if kind == "guard":
                foe = [self.fighter_from_enemy(g)]
                res = self.simulate([me], foe, rng)
            else:
                waves = []
                res = None
                for w in range(3):
                    lightning = {**g, "name": f"Lôi Kiếp đợt {w + 1}", "element": "loi"}
                    foe = [self.fighter_from_enemy(lightning, mult=0.55 + 0.15 * w)]
                    res = self.simulate([me], foe, rng, max_rounds=15)
                    waves.append(res)
                    if res.winner != 0:
                        break
                rounds = [r_ for wres in waves for r_ in wres.rounds]
                res = BattleResult(res.winner, rounds, res.fighters)
            ok = res.winner == 0
            if ok:
                done = ctx.realm["trials_done"] + [key]
                await tx.execute("UPDATE player_realms SET trials_done=? WHERE player_id=?", (json.dumps(done), pid))
                await tx.emit("BATTLE_WON", {"player_id": pid, "kind": kind, "tier": r})
            else:
                await tx.execute("UPDATE player_stats SET can_co=MAX(1, can_co-1) WHERE player_id=?", (pid,))
            return res, ok

    # ---------------------------------------------------------------- PvP tự nguyện
    async def pvp(self, a: int, b: int, rng: random.Random | None = None) -> BattleResult:
        if a == b:
            raise GameError("Không thể tự thách đấu chính mình.")
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ca = await self.game.players.load(a, tx)
            cb = await self.game.players.load(b, tx)
            await self._guard_cooldown(tx, a, "pvp", 60)
            res = self.simulate([self.fighter_from_ctx(ca, 0)], [self.fighter_from_ctx(cb, 1)], rng)
            winner = a if res.winner == 0 else b
            await self.cur.add(tx, winner, "danh_vong", 2)
            await tx.emit("PVP_DONE", {"player_id": a, "opponent": b, "winner": winner})
            await tx.emit("BATTLE_WON", {"player_id": winner, "kind": "pvp", "tier": 0})
            return res

    # ---------------------------------------------------------------- phó bản tổ đội
    async def dungeon(self, pids: list[int], dungeon_id: str, rng: random.Random | None = None) -> tuple[bool, list[list[str]], dict[int, list[str]]]:
        rng = rng or random.Random()
        d = self.reg.dungeons.get(dungeon_id)
        if not d:
            raise GameError("Phó bản không tồn tại.")
        if not 1 <= len(pids) <= d["max_party"]:
            raise GameError(f"Tổ đội 1–{d['max_party']} người.")
        async with self.db.tx() as tx:
            ctxs = [await self.game.players.load(p, tx) for p in pids]
            for c in ctxs:
                if c.realm_idx < d["realm_req"]:
                    raise GameError(f"{c.player['dao_hieu']} chưa đạt {self.reg.realm(d['realm_req'])['name']}.")
                await self._guard_cooldown(tx, c.pid, f"dungeon:{dungeon_id}", 1800)
            team = [self.fighter_from_ctx(c, 0) for c in ctxs]
            all_rounds = []
            won = True
            for w in range(d["waves"]):
                tier = d["enemy_tier"] + w
                pool = [e for e in self.reg.enemies.values() if e["tier"] == min(39, tier)]
                foes = [self.fighter_from_enemy(rng.choice(pool), mult=0.6 + 0.25 * len(team)) for _ in range(2)]
                if w == d["waves"] - 1:
                    boss = self.reg.bosses[d["boss"]]
                    foes = [self.fighter_from_enemy(boss, mult=0.35 + 0.2 * len(team))]
                res = self.simulate(team, foes, rng)
                all_rounds.append([f"__**Đợt {w + 1}**__"])
                all_rounds += res.rounds
                if res.winner != 0:
                    won = False
                    break
                for f in team:  # hồi phục giữa các đợt
                    f.hp = max(1, f.hp) if f.alive else f.max_hp // 4
                    f.hp = min(f.max_hp, f.hp + f.max_hp // 5)
            drops: dict[int, list[str]] = {}
            for c in ctxs:
                drops[c.pid] = await self.after_battle(tx, c.pid, won, d["enemy_tier"] + self.reg.odds["combat"]["tier_bonus"]["dungeon"],
                                                     "dungeon", rng, d["region"], self.reg.odds["combat"]["mult"]["dungeon"])
                if won:
                    await tx.emit("DUNGEON_CLEARED", {"player_id": c.pid, "dungeon": dungeon_id})
            return won, all_rounds, drops
