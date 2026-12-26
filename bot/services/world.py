"""World Service: bản đồ 72 khu vực / 6 tầng, di chuyển, khám phá, thời tiết chu kỳ, sự kiện thế giới,
tiến độ cộng đồng, bí cảnh."""
from __future__ import annotations

import hashlib
import json
import random

from ..core import bignum
from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError, OnCooldown
from ..core.events import ITEM_ACQUIRED, REGION_DISCOVERED, WORLD_EVENT_STARTED
from .base import Service

EXPLORE_COOLDOWN = 30
WEATHER_EFFECT = {"Linh khí triều": 1.3, "Mưa linh": 1.1, "Lôi bạo": 0.9, "Sương mù": 0.95, "Nhật thực": 0.85,
                  "Tinh vũ": 1.15, "Quang đãng": 1.0, "Tuyết rơi": 1.0}
DEV_STEP = 200  # tiến độ cộng đồng mỗi cấp khai phá


class WorldService(Service):
    def __init__(self, game):
        super().__init__(game)
        self.active_events: list[dict] = []
        self.development: dict[str, int] = {}

    async def refresh_events(self) -> None:
        rows = await self.db.fetchall("SELECT * FROM world_events WHERE end_ts>? ORDER BY start_ts", (now(),))
        self.active_events = [dict(r) | {"data": json.loads(r["data"])} for r in rows]
        dev = await self.db.fetchall("SELECT region_id, development FROM world_regions")
        self.development = {r[0]: r[1] for r in dev}

    def _events_in(self, region_id: str) -> list[dict]:
        t = now()
        return [e for e in self.active_events if e["end_ts"] > t and e["start_ts"] <= t and (e["region_id"] in (None, region_id))]

    def _effect(self, region_id: str, key: str, default: float) -> float:
        v = default
        for e in self._events_in(region_id):
            eff = self.reg.world_events[e["event_key"]]["effect"]
            if key in eff:
                v = v * eff[key] if isinstance(default, float) else v + eff[key]
        return v

    def weather(self, region_id: str, t: int | None = None) -> str:
        t = t or now()
        reg = self.reg.regions[region_id]
        slot = t // 10800  # đổi thời tiết mỗi 3 giờ
        h = int(hashlib.md5(f"{region_id}:{slot}".encode()).hexdigest(), 16)
        return reg["weather_pool"][h % len(reg["weather_pool"])]

    def qi_modifier(self, region_id: str) -> float:
        dev = self.development.get(region_id, 0)
        return WEATHER_EFFECT.get(self.weather(region_id), 1.0) * self._effect(region_id, "spirit_qi_mult", 1.0) * (1 + min(0.3, dev * 0.02))

    def enemy_modifier(self, region_id: str) -> float:
        return self._effect(region_id, "enemy_mult", 1.0)

    def explore_weights(self, region_id: str) -> dict[str, int]:
        """Trọng số kết quả khám phá tại khu vực (có tính thời tiết hiện tại)."""
        ox = self.reg.odds["explore"]
        w = dict(ox["weights"])
        for k, v in ox["weather_bonus"].get(self.weather(region_id), {}).items():
            w[k] = w.get(k, 0) + v
        return w

    def legacy_pool(self, reg: dict) -> list[dict]:
        o = self.reg.odds["secret_realm"]
        cap = reg["layer"] * o["legacy_grade_per_layer"] + o["legacy_grade_base"]
        return [i for i in self.reg.items.values() if i["category"] == "truyen_thua" and i["grade"] <= cap]

    def drop_modifier(self, region_id: str) -> float:
        return self._effect(region_id, "drop_mult", 1.0) * self.game.heaven.law("roi_do")

    def fragment_modifier(self, region_id: str) -> float:
        return self._effect(region_id, "fragment_mult", 1.0) * self.game.heaven.law("dao_ngo")

    def breakthrough_bonus(self, region_id: str) -> int:
        return int(self._effect(region_id, "breakthrough_bonus", 0)) + round((self.game.heaven.law("dot_pha") - 1) * 50)

    def shop_discount(self) -> float:
        return min([self.reg.world_events[e["event_key"]]["effect"].get("shop_discount", 1.0) for e in self._events_in("")] or [1.0])

    # ---------------------------------------------------------------- bản đồ
    def can_enter(self, realm_idx: int, region: dict) -> bool:
        return realm_idx >= region["unlock"]["realm"]

    async def travel(self, pid: int, region_id: str) -> list[str]:
        reg = self.reg.regions.get(region_id) or self.reg.find_by_name(self.reg.regions, region_id)
        if not reg:
            raise GameError("Khu vực không tồn tại. Xem `?bando`.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            if ctx.player["current_region"] == reg["id"]:
                raise GameError("Đạo hữu đang ở khu vực này.")
            if not self.can_enter(ctx.realm_idx, reg):
                raise GameError(f"Cần cảnh giới **{self.reg.realm(reg['unlock']['realm'])['name']}** để tiến vào {reg['name']}.")
            cur_layer = self.reg.regions[ctx.player["current_region"]]["layer"]
            cost = 50 * (1 + abs(reg["layer"] - cur_layer)) * (1 + reg["layer"]) ** 2
            await self.cur.add(tx, pid, "linh_thach", -cost)
            await tx.execute("UPDATE players SET current_region=? WHERE player_id=?", (reg["id"], pid))
            lines = [f"Ngự không bay đến **{reg['name']}** ({reg['layer_name']}) — lộ phí {bignum.fmt(cost)} Linh Thạch"]
            lines += await self.discover(tx, pid, reg["id"])
            await self.game.daos.record_action(tx, pid, "travel", 3)
            return lines

    async def discover(self, tx: Tx, pid: int, region_id: str) -> list[str]:
        c = await tx.execute("INSERT OR IGNORE INTO player_regions(player_id, region_id, discovered_at) VALUES (?,?,?)",
                             (pid, region_id, now()))
        if c.rowcount:
            await tx.emit(REGION_DISCOVERED, {"player_id": pid, "region": region_id})
            return [f"🗺️ Phát hiện khu vực mới: **{self.reg.regions[region_id]['name']}**"]
        return []

    async def add_community(self, tx: Tx, key: str, amount: int) -> None:
        cur = await tx.fetchval("SELECT value FROM world_state WHERE key=?", (key,), "0")
        await tx.execute("INSERT INTO world_state(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                         (key, bignum.to_str(bignum.to_int(cur) + amount)))

    # ---------------------------------------------------------------- khám phá
    async def explore(self, pid: int, rng: random.Random | None = None) -> dict:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            t = now()
            if t - ctx.cult["last_explore_ts"] < EXPLORE_COOLDOWN:
                raise OnCooldown(EXPLORE_COOLDOWN - (t - ctx.cult["last_explore_ts"]), "Thân pháp chưa hồi")
            if ctx.cult["closed_mode"]:
                raise GameError("Đang bế quan, không thể khám phá.")
            await tx.execute("UPDATE player_cultivation SET last_explore_ts=? WHERE player_id=?", (t, pid))
            await tx.execute("UPDATE player_stats SET fatigue=MAX(0, fatigue-5) WHERE player_id=?", (pid,))
            reg = self.reg.regions[ctx.player["current_region"]]
            await tx.execute("INSERT INTO world_regions(region_id, community_progress) VALUES (?, '1') "
                             "ON CONFLICT(region_id) DO UPDATE SET community_progress=CAST(CAST(community_progress AS INTEGER)+1 AS TEXT)",
                             (reg["id"],))
            prog = bignum.to_int(await tx.fetchval("SELECT community_progress FROM world_regions WHERE region_id=?", (reg["id"],)))
            dev_lines = []
            if prog % DEV_STEP == 0:
                await tx.execute("UPDATE world_regions SET development=development+1 WHERE region_id=?", (reg["id"],))
                self.development[reg["id"]] = self.development.get(reg["id"], 0) + 1
                dev_lines.append(f"🌏 Cộng đồng khai phá **{reg['name']}** lên cấp {self.development[reg['id']]} — linh khí khu vực tăng!")
            await tx.execute("UPDATE player_regions SET explore_count=explore_count+1 WHERE player_id=? AND region_id=?", (pid, reg["id"]))
            drop = self.drop_modifier(reg["id"]) * (1 + self.game.stats.bonus_pct(ctx).get("drop_pct", 0) / 100
                                                     + self.game.beasts.support_bonus(ctx.active_beast, "explore"))
            ox = self.reg.odds["explore"]
            weights = self.explore_weights(reg["id"])
            kind = rng.choices(list(weights), weights=list(weights.values()))[0]
            out = {"kind": kind, "region": reg, "lines": dev_lines[:], "encounter": None}
            lines = out["lines"]
            if kind == "resource":
                item = rng.choice(reg["resources"][:ox["common_slots"]])
                qty = max(1, int(rng.randint(*ox["resource_qty"]) * drop + 0.5))
                await self.inv.add(tx, pid, item, qty, origin=f"khám phá {reg['name']}")
                await tx.emit(ITEM_ACQUIRED, {"player_id": pid, "item": item, "count": qty, "source": "explore"})
                lines.append(f"{self.em.item(self.reg.items[item])} Thu thập **{self.reg.items[item]['name']}** ×{qty}")
                if rng.random() < ox["rare_chance"]:
                    rm = rng.choice(reg["resources"][ox["common_slots"]:])
                    await self.inv.add(tx, pid, rm, 1, origin=f"khám phá {reg['name']}")
                    lines.append(f"✨ Cơ duyên: **{self.reg.items[rm]['name']}** ×1")
            elif kind == "fragment":
                lines.append(await self.game.daos.gain_fragment(tx, ctx, rng, element=rng.choice(reg["elements"]), source="đạo vận khu vực"))
            elif kind == "enemy":
                e = self.reg.enemies[rng.choice(reg["enemies"])]
                cs = self.game.combat
                res = cs.simulate([cs.fighter_from_ctx(ctx)], [cs.fighter_from_enemy(e, mult=self.enemy_modifier(reg["id"]))], rng)
                won = res.winner == 0
                lines.append(f"⚔️ Gặp **{e['name']}** — {'chiến thắng' if won else 'thất bại, tháo chạy'} sau {len(res.rounds)} hiệp")
                lines += await cs.after_battle(tx, pid, won, e["tier"], "explore", rng, reg["id"], drop)
                out["battle"] = res
            elif kind == "beast":
                pool = [b for b in reg["beasts"] if self.reg.beasts[b]["stage"] == 0] or reg["beasts"]
                sp = self.reg.beasts[rng.choice(pool)]
                token = hashlib.sha1(f"{pid}:{t}:{sp['id']}:{rng.random()}".encode()).hexdigest()[:16]
                out["encounter"] = {"species": sp["id"], "token": token}
                lines.append(f"🐾 Bắt gặp **{sp['name']}** ({self.reg.elements[sp['element']]['name']}) — có thể kết duyên!")
            elif kind == "npc":
                npcs = [n for n in reg["npcs"]] or list(self.reg.npcs)[:12]
                nid = rng.choice(npcs)
                lines += await self.game.npcs.chance_meeting(tx, ctx, nid, rng)
            elif kind == "stones":
                amt = int(80 * (1.6 ** reg["layer"]) * (1 + reg["idx"] % 12 / 10) * drop * rng.uniform(0.8, 1.5))
                await self.cur.add(tx, pid, "linh_thach", amt)
                lines.append(f"{self.em.get('currency.spirit_stone')} Nhặt được túi linh thạch: **{bignum.fmt(amt)}**")
            else:
                relic = rng.choice(ox["relics"])
                await self.inv.add(tx, pid, relic, 1, origin=f"di tích {reg['name']}")
                lines.append(f"🏺 Phát hiện di tích: **{self.reg.items[relic]['name']}**")
                if relic == "ban_do_co":
                    hidden = [r for r in self.reg.region_list if r["layer"] == reg["layer"] and self.can_enter(ctx.realm_idx, r)]
                    if hidden:
                        lines += await self.discover(tx, pid, rng.choice(hidden)["id"])
            lines += await self.game.combat.roll_loot(tx, pid, "explore_any", self.region_tier(reg), rng, origin=f"khám phá {reg['name']}")
            await self.game.daos.record_action(tx, pid, "explore", 2)
            await self.game.players.touch(tx, pid)
            await tx.emit("EXPLORE_DONE", {"player_id": pid, "region": reg["id"], "kind": kind})
            return out

    def region_tier(self, reg: dict) -> int:
        """Cấp đại diện của khu vực cho bảng rơi khi khám phá: cấp yêu thú cao nhất ở đó."""
        return max((self.reg.enemies[e]["tier"] for e in reg["enemies"]), default=0)

    def event_item_pool(self) -> list[dict]:
        cat = self.reg.odds["world_event_items"]["category"]
        return [i for i in self.reg.items.values() if i["category"] == cat]

    # ---------------------------------------------------------------- bí cảnh
    async def secret_realm(self, pid: int, rng: random.Random | None = None) -> dict:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            reg = self.reg.regions[ctx.player["current_region"]]
            sr = reg["secret_realm"]
            if ctx.realm_idx < sr["realm_req"]:
                raise GameError(f"Bí cảnh yêu cầu **{self.reg.realm(sr['realm_req'])['name']}**.")
            from ..core.clock import day_key
            free_key = f"secret:{sr['id']}:{day_key()}"
            c = await tx.execute("INSERT OR IGNORE INTO welfare_claims(player_id, claim_key, claimed_at) VALUES (?,?,?)",
                                 (pid, free_key, now()))
            used_key = False
            if c.rowcount == 0:
                await self.inv.remove(tx, pid, "chia_khoa_bi_canh", 1)
                used_key = True
            cs = self.game.combat
            me = cs.fighter_from_ctx(ctx)
            rounds = []
            won = True
            for w in range(3):
                tier = min(39, sr["enemy_tier"] + w)
                pool = [e for e in self.reg.enemies.values() if e["tier"] == tier]
                res = cs.simulate([me], [cs.fighter_from_enemy(rng.choice(pool), mult=0.9 + 0.1 * w)], rng)
                rounds.append([f"__**Tầng {w + 1}**__"])
                rounds += res.rounds
                if res.winner != 0:
                    won = False
                    break
                me.hp = min(me.max_hp, me.hp + me.max_hp // 4)
            osr = self.reg.odds["secret_realm"]
            mult = self._effect(reg["id"], "secret_drop_mult", 1.0) * osr["drop_mult"]
            lines = await cs.after_battle(tx, pid, won, sr["enemy_tier"] + 1, "secret_realm", rng, reg["id"], mult)
            if won:
                lines.append(await self.game.daos.gain_fragment(tx, ctx, rng, element=rng.choice(reg["elements"]), source="bí cảnh"))
                if rng.random() < osr["legacy_chance"]:
                    leg = self.legacy_pool(reg)
                    if leg:
                        it = rng.choice(leg)
                        await self.inv.add(tx, pid, it["id"], 1, origin=sr["name"])
                        lines.append(f"📜 Truyền thừa: **{it['name']}**")
                await tx.emit("SECRET_REALM_CLEARED", {"player_id": pid, "secret": sr["id"]})
            return {"won": won, "rounds": rounds, "lines": lines, "secret": sr, "used_key": used_key}

    # ---------------------------------------------------------------- sự kiện thế giới (scheduler)
    async def maybe_start_event(self, rng: random.Random | None = None, force: bool = False) -> dict | None:
        rng = rng or random.Random()
        await self.refresh_events()
        if len(self.active_events) >= 3 and not force:
            return None
        defs = list(self.reg.world_events.values())
        ev = rng.choices(defs, weights=[d["weight"] for d in defs])[0]
        region = None if ev["id"] == "thuong_hoi_dai_hoi" else rng.choice(self.reg.region_list)["id"]
        t = now()
        async with self.db.tx() as tx:
            cur = await tx.execute("INSERT INTO world_events(event_key, region_id, start_ts, end_ts, data) VALUES (?,?,?,?,?)",
                                   (ev["id"], region, t, t + ev["hours"] * 3600, json.dumps({})))
            await tx.emit(WORLD_EVENT_STARTED, {"event": ev["id"], "region": region, "id": cur.lastrowid})
        await self.refresh_events()
        return {"event": ev, "region": region}

    async def join_event(self, pid: int) -> list[str]:
        """Tham gia sự kiện thế giới tại khu vực hiện tại (1 lần/sự kiện)."""
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            evs = self._events_in(ctx.player["current_region"])
            if not evs:
                raise GameError("Không có sự kiện thế giới ở khu vực này. Xem `?thegioi`.")
            ev = evs[0]
            c = await tx.execute("INSERT OR IGNORE INTO welfare_claims(player_id, claim_key, claimed_at) VALUES (?,?,?)",
                                 (pid, f"world_event:{ev['id']}", now()))
            if c.rowcount == 0:
                raise GameError("Đã tham gia sự kiện này.")
            d = self.reg.world_events[ev["event_key"]]
            amt = 500 * (1 + ctx.realm_idx) ** 2
            await self.cur.add(tx, pid, "linh_thach", amt)
            await self.inv.add(tx, pid, "phao_hoa_khai_gioi", 1, origin=d["name"])
            gift = random.choice(self.event_item_pool())
            gq = random.randint(*self.reg.odds["world_event_items"]["qty"])
            await self.inv.add(tx, pid, gift["id"], gq, origin=d["name"])
            await tx.emit("WORLD_EVENT_JOINED", {"player_id": pid, "event": ev["event_key"]})
            return [f"Tham gia **{d['name']}**: +{bignum.fmt(amt)} Linh Thạch, Pháo Hoa Khai Giới ×1, {gift['name']} ×{gq}"]
