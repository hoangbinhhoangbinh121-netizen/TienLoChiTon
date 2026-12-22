"""NPC Service: 100 NPC sống — state machine + rule engine + utility scoring, ký ức, quan hệ, lịch trình.

NPC tự tu luyện, giao dịch, di chuyển, kết giao theo thời gian. Mô phỏng chạy theo tick; khi bot
restart, tick bù (catch-up) dựa trên timestamp last_tick (giới hạn để không quá tải).
"""
from __future__ import annotations

import json
import random

from ..core import bignum
from ..core.clock import day_key, now, vn_dt
from ..core.db import Tx
from ..core.errors import GameError
from ..core.events import NPC_INTERACTED
from .base import Service

TICK_SECONDS = 600
MAX_CATCHUP = 48
ACTIONS = ["tu_luyen", "giao_dich", "kham_pha", "ket_giao", "luyen_che"]
ACTION_NAMES = {"tu_luyen": "đang tu luyện", "giao_dich": "đang giao dịch", "kham_pha": "đang du ngoạn",
                "ket_giao": "đang kết giao", "luyen_che": "đang luyện chế", "idle": "nghỉ ngơi"}


class NpcService(Service):
    async def seed(self) -> int:
        n = 0
        async with self.db.tx() as tx:
            for npc in self.reg.npcs.values():
                c = await tx.execute(
                    "INSERT OR IGNORE INTO npcs(npc_id, realm_idx, region_id, goal, last_tick, wealth) VALUES (?,?,?,?,?,?)",
                    (npc["id"], npc["realm"], npc["home"], npc["goal"], now(), str(1000 * (npc["realm"] + 1) ** 2)))
                n += c.rowcount
        return n

    # ---------------------------------------------------------------- utility AI
    def utility(self, npc_def: dict, state: dict, hour: int) -> dict[str, float]:
        tr = npc_def["traits"]
        u = {
            "tu_luyen": tr["diligence"] * 0.8 + (30 if state["goal"] == "dot_pha" else 0),
            "giao_dich": tr["greed"] * 0.7 + (30 if state["goal"] == "kiem_tien" else 0),
            "kham_pha": 25 + (35 if state["goal"] in ("kham_pha", "tim_bao") else 0),
            "ket_giao": tr["sociability"] * 0.7 + (30 if state["goal"] == "ket_giao" else 0),
            "luyen_che": 20 + (35 if state["goal"] == "luyen_dan" else 0),
        }
        sched = [s for s in npc_def["schedule"] if s["hour_from"] <= hour]
        if sched:
            act = {"tu_luyen": "tu_luyen", "giao_dich": "giao_dich", "kham_pha": "kham_pha", "ket_giao": "ket_giao",
                   "luyen_che": "luyen_che"}.get(sched[-1]["activity"])
            if act:
                u[act] += 30
        if state["mood"] < 30:
            u["tu_luyen"] -= 15
            u["ket_giao"] += 15
        return u

    async def tick(self, rng: random.Random | None = None, max_steps: int = MAX_CATCHUP) -> dict:
        t = now()
        stats = {"npcs": 0, "steps": 0, "breakthroughs": 0}
        async with self.db.tx() as tx:
            rows = [dict(r) for r in await tx.fetchall("SELECT * FROM npcs")]
            by_region: dict[str, list[dict]] = {}
            for r in rows:
                by_region.setdefault(r["region_id"], []).append(r)
            for st in rows:
                steps = min(max_steps, (t - st["last_tick"]) // TICK_SECONDS)
                if steps <= 0:
                    continue
                d = self.reg.npcs.get(st["npc_id"])
                if not d:
                    continue
                r = rng or random.Random(f"{st['npc_id']}:{st['last_tick']}")
                log = json.loads(st["log"])
                for k in range(steps):
                    hour = vn_dt(st["last_tick"] + (k + 1) * TICK_SECONDS).hour
                    u = self.utility(d, st, hour)
                    acts = list(u)
                    weights = [max(1.0, v) for v in u.values()]
                    act = r.choices(acts, weights=weights)[0]
                    st["state"] = act
                    st["mood"] = max(0, min(100, st["mood"] + r.randint(-4, 4)))
                    if act == "tu_luyen":
                        st["progress"] += int(d["traits"]["diligence"] / 10 * (1 + st["realm_idx"] * 0.05))
                        cap = min(35, self.reg.regions[d["home"]]["layer"] * 6 + 9)
                        need = 100 * (st["realm_idx"] + 1)
                        if st["progress"] >= need and st["realm_idx"] < cap:
                            st["progress"] -= need
                            st["realm_idx"] += 1
                            stats["breakthroughs"] += 1
                            log.append({"ts": t, "text": f"đột phá {self.reg.realm(st['realm_idx'])['name']}"})
                    elif act == "giao_dich":
                        delta = int(r.randint(-60, 160) * (d["traits"]["greed"] + 20) / 60)
                        st["wealth"] = str(max(0, bignum.to_int(st["wealth"]) + delta))
                    elif act == "kham_pha":
                        layer = self.reg.regions[st["region_id"]]["layer"]
                        options = [x for x in self.reg.region_list if x["layer"] == layer and x["unlock"]["realm"] <= st["realm_idx"]]
                        if options:
                            new = r.choice(options)["id"]
                            if new != st["region_id"]:
                                by_region.setdefault(st["region_id"], [])
                                if st in by_region[st["region_id"]]:
                                    by_region[st["region_id"]].remove(st)
                                st["region_id"] = new
                                by_region.setdefault(new, []).append(st)
                                log.append({"ts": t, "text": f"du ngoạn đến {self.reg.regions[new]['name']}"})
                    elif act == "ket_giao":
                        others = [o for o in by_region.get(st["region_id"], []) if o["npc_id"] != st["npc_id"]]
                        if others:
                            o = r.choice(others)
                            delta = 1 + d["traits"]["sociability"] // 40 - (2 if d["personality"] in ("Kiêu ngạo", "Cô độc") else 0)
                            await tx.execute(
                                "INSERT INTO npc_relationships(npc_id, other_kind, other_id, favor, last_interaction) VALUES (?, 'npc', ?, ?, ?) "
                                "ON CONFLICT(npc_id, other_kind, other_id) DO UPDATE SET favor=MAX(-100, MIN(100, favor+excluded.favor)), "
                                "last_interaction=excluded.last_interaction", (st["npc_id"], o["npc_id"], delta, t))
                    elif act == "luyen_che":
                        st["wealth"] = str(bignum.to_int(st["wealth"]) + r.randint(10, 80))
                    stats["steps"] += 1
                st["last_tick"] = st["last_tick"] + steps * TICK_SECONDS
                await tx.execute("UPDATE npcs SET realm_idx=?, region_id=?, state=?, mood=?, wealth=?, progress=?, last_tick=?, log=? "
                                 "WHERE npc_id=?", (st["realm_idx"], st["region_id"], st["state"], st["mood"], st["wealth"],
                                                    st["progress"], st["last_tick"], json.dumps(log[-10:], ensure_ascii=False), st["npc_id"]))
                stats["npcs"] += 1
        return stats

    # ---------------------------------------------------------------- dữ liệu cho UI
    async def get(self, npc_id: str) -> dict:
        d = self.reg.npcs.get(npc_id) or self.reg.find_by_name(self.reg.npcs, npc_id)
        if not d:
            raise GameError("NPC không tồn tại.")
        st = await self.db.fetchone("SELECT * FROM npcs WHERE npc_id=?", (d["id"],))
        return {"def": d, "state": dict(st) if st else None}

    async def favor(self, q, npc_id: str, pid: int) -> int:
        return await q.fetchval("SELECT favor FROM npc_relationships WHERE npc_id=? AND other_kind='player' AND other_id=?",
                                (npc_id, str(pid)), 0)

    async def memories(self, npc_id: str, pid: int, limit: int = 5) -> list[dict]:
        rows = await self.db.fetchall("SELECT * FROM npc_memories WHERE npc_id=? AND player_id=? ORDER BY id DESC LIMIT ?",
                                      (npc_id, pid, limit))
        return [dict(r) for r in rows]

    async def friends(self, pid: int) -> list[dict]:
        rows = await self.db.fetchall("SELECT npc_id, favor FROM npc_relationships WHERE other_kind='player' AND other_id=? "
                                      "ORDER BY favor DESC LIMIT 25", (str(pid),))
        return [dict(r) for r in rows]

    async def in_region(self, region_id: str) -> list[dict]:
        rows = await self.db.fetchall("SELECT * FROM npcs WHERE region_id=?", (region_id,))
        return [dict(r) for r in rows]

    # ---------------------------------------------------------------- tương tác người chơi
    async def _change_favor(self, tx: Tx, npc_id: str, pid: int, delta: int) -> int:
        before = await self.favor(tx, npc_id, pid)
        await tx.execute(
            "INSERT INTO npc_relationships(npc_id, other_kind, other_id, favor, last_interaction) VALUES (?, 'player', ?, ?, ?) "
            "ON CONFLICT(npc_id, other_kind, other_id) DO UPDATE SET favor=MAX(-100, MIN(100, favor+excluded.favor)), "
            "last_interaction=excluded.last_interaction", (npc_id, str(pid), delta, now()))
        after = await self.favor(tx, npc_id, pid)
        if before < 50 <= after:
            await tx.emit("NPC_FAVOR_REACHED", {"player_id": pid, "npc": npc_id, "favor": after})
        return after

    async def _remember(self, tx: Tx, npc_id: str, pid: int, kind: str, content: str) -> None:
        await tx.execute("INSERT INTO npc_memories(npc_id, player_id, kind, content, ts) VALUES (?,?,?,?,?)",
                         (npc_id, pid, kind, content, now()))

    async def _same_region(self, tx: Tx, npc_id: str, pid: int) -> dict:
        st = await tx.fetchone("SELECT * FROM npcs WHERE npc_id=?", (npc_id,))
        region = await tx.fetchval("SELECT current_region FROM players WHERE player_id=?", (pid,))
        if not st:
            raise GameError("NPC không tồn tại.")
        if st["region_id"] != region:
            raise GameError(f"{self.reg.npcs[npc_id]['name']} đang ở **{self.reg.regions[st['region_id']]['name']}**, không cùng khu vực.")
        return dict(st)

    def _perk(self, ctx) -> float:
        return 1 + self.game.stats.bonus_pct(ctx).get("npc_favor_pct", 0) / 100

    async def talk(self, pid: int, npc_id: str, rng: random.Random | None = None) -> list[str]:
        rng = rng or random.Random()
        d = self.reg.npcs[npc_id]
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            await self._same_region(tx, npc_id, pid)
            c = await tx.execute("INSERT OR IGNORE INTO welfare_claims(player_id, claim_key, claimed_at) VALUES (?,?,?)",
                                 (pid, f"npc_talk:{npc_id}:{day_key()}", now()))
            if c.rowcount == 0:
                raise GameError(f"Hôm nay đạo hữu đã trò chuyện với {d['name']}.")
            fav0 = await self.favor(tx, npc_id, pid)
            mems = await tx.fetchval("SELECT COUNT(*) FROM npc_memories WHERE npc_id=? AND player_id=?", (npc_id, pid), 0)
            delta = int((2 + d["traits"]["sociability"] // 40) * self._perk(ctx))
            fav = await self._change_favor(tx, npc_id, pid, delta)
            greet = d["dialogue"]["friendly"] if fav0 >= 20 else d["dialogue"]["hostile"] if fav0 < -10 else d["dialogue"]["greet"]
            lines = [greet]
            if mems:
                lines.append(f"*{d['name']} vẫn nhớ {mems} lần gặp gỡ trước với đạo hữu.*")
            lines.append(f"Hảo cảm **{fav}** ({delta:+d})")
            if fav >= 10 and rng.random() < 0.4:
                group = d["teaches_dao"]
                pool = [x for x in self.reg.dao_list if x["group"] == group]
                lines.append(await self.game.daos.gain_fragment(tx, ctx, rng, dao_id=rng.choice(pool)["id"], source=f"lời chỉ điểm của {d['name']}"))
            await self._remember(tx, npc_id, pid, "talk", f"Trò chuyện với {ctx.player['dao_hieu']}")
            await self.game.daos.record_action(tx, pid, "npc_talk", 2)
            await tx.emit(NPC_INTERACTED, {"player_id": pid, "npc": npc_id, "kind": "talk"})
            return lines

    async def gift(self, pid: int, npc_id: str, item_id: str, qty: int = 1) -> list[str]:
        d = self.reg.npcs[npc_id]
        it = self.reg.item(item_id)
        if not it["tradeable"]:
            raise GameError("Vật phẩm này không thể tặng.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            await self._same_region(tx, npc_id, pid)
            await self.inv.remove(tx, pid, item_id, qty)
            value = it["value"] * qty
            import math
            delta = max(1, int(math.log10(1 + value) * 2 * (1 + d["traits"]["greed"] / 100) * self._perk(ctx)))
            if d["personality"] == "Kiêu ngạo" and it["grade"] < self.reg.regions[d["home"]]["layer"]:
                delta = max(1, delta // 3)
            fav = await self._change_favor(tx, npc_id, pid, min(15, delta))
            await self._remember(tx, npc_id, pid, "gift", f"Được tặng {it['name']} ×{qty}")
            await tx.emit("NPC_GIFTED", {"player_id": pid, "npc": npc_id, "item": item_id})
            await tx.emit(NPC_INTERACTED, {"player_id": pid, "npc": npc_id, "kind": "gift"})
            return [f"{d['name']} nhận {it['name']} ×{qty}. Hảo cảm **{fav}** (+{min(15, delta)})"]

    async def debate(self, pid: int, npc_id: str, rng: random.Random | None = None) -> list[str]:
        rng = rng or random.Random()
        d = self.reg.npcs[npc_id]
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            st = await self._same_region(tx, npc_id, pid)
            fav = await self.favor(tx, npc_id, pid)
            if fav < 20:
                raise GameError(f"{d['name']} chưa đủ tin tưởng để luận đạo (cần hảo cảm ≥ 20, hiện {fav}).")
            c = await tx.execute("INSERT OR IGNORE INTO welfare_claims(player_id, claim_key, claimed_at) VALUES (?,?,?)",
                                 (pid, f"npc_debate:{npc_id}:{day_key()}", now()))
            if c.rowcount == 0:
                raise GameError("Mỗi ngày chỉ luận đạo một lần với mỗi người.")
            my = sum(x["level"] for x in ctx.daos) + ctx.realm_idx + ctx.stats["ngo_tinh"] // 3
            their = st["realm_idx"] * 2 + d["traits"]["diligence"] // 20
            win = rng.random() < my / max(1, my + their)
            group = [x for x in self.reg.dao_list if x["group"] == d["teaches_dao"]]
            lines = [f"Luận đạo với **{d['name']}** ({self.reg.realm(st['realm_idx'])['name']})"]
            n = 2 if win else 1
            for _ in range(n):
                lines.append(await self.game.daos.gain_fragment(tx, ctx, rng, dao_id=rng.choice(group)["id"], source="luận đạo"))
            cam = 3 + st["realm_idx"] // 3 if win else 2
            await tx.execute("UPDATE player_stats SET cam_ngo=cam_ngo+?, dao_tam=dao_tam+? WHERE player_id=?", (cam, 1 if win else 0, pid))
            lines.append(f"{'Thắng thế' if win else 'Học hỏi được nhiều'} — cảm ngộ +{cam}")
            await self._change_favor(tx, npc_id, pid, 3 if win else 2)
            await self._remember(tx, npc_id, pid, "debate", f"Luận đạo {'thua' if win else 'thắng'} {ctx.player['dao_hieu']}")
            await tx.emit("NPC_DEBATED", {"player_id": pid, "npc": npc_id, "win": win})
            await tx.emit(NPC_INTERACTED, {"player_id": pid, "npc": npc_id, "kind": "debate"})
            return lines

    def npc_stock(self, npc_id: str) -> list[dict]:
        d = self.reg.npcs[npc_id]
        herbs = [i for i in self.reg.items.values() if i["category"] == "linh_duoc"]
        out = []
        for idx in d["inventory_seed"]:
            it = herbs[idx % len(herbs)]
            out.append({"item": it["id"], "price": max(30, it["value"] * 3)})
        return out

    async def buy(self, pid: int, npc_id: str, item_id: str, qty: int = 1) -> str:
        stock = {s["item"]: s for s in self.npc_stock(npc_id)}
        if item_id not in stock:
            raise GameError("NPC không bán vật phẩm này.")
        if not 1 <= qty <= 20:
            raise GameError("Số lượng 1–20.")
        async with self.db.tx() as tx:
            await self._same_region(tx, npc_id, pid)
            fav = await self.favor(tx, npc_id, pid)
            disc = max(0.6, 1 - max(0, fav) / 250)
            price = int(stock[item_id]["price"] * disc) * qty
            await self.cur.add(tx, pid, "linh_thach", -price)
            await self.inv.add(tx, pid, item_id, qty, origin=f"mua của {self.reg.npcs[npc_id]['name']}")
            await tx.execute("UPDATE npcs SET wealth=CAST(CAST(wealth AS INTEGER)+? AS TEXT) WHERE npc_id=?", (price, npc_id))
            await tx.emit("SHOP_BOUGHT", {"player_id": pid, "item": item_id, "npc": npc_id})
            await tx.emit(NPC_INTERACTED, {"player_id": pid, "npc": npc_id, "kind": "trade"})
            return f"Mua {self.reg.items[item_id]['name']} ×{qty} giá {bignum.fmt(price)} Linh Thạch (giảm {int((1 - disc) * 100)}%)"

    def npc_request(self, npc_id: str) -> dict:
        d = self.reg.npcs[npc_id]
        reg = self.reg.regions[d["home"]]
        item = reg["resources"][int(npc_id[-3:]) % 3]
        return {"item": item, "qty": 3, "reward": 400 * (reg["layer"] + 1) ** 2}

    async def deliver(self, pid: int, npc_id: str) -> list[str]:
        req = self.npc_request(npc_id)
        d = self.reg.npcs[npc_id]
        async with self.db.tx() as tx:
            await self._same_region(tx, npc_id, pid)
            c = await tx.execute("INSERT OR IGNORE INTO welfare_claims(player_id, claim_key, claimed_at) VALUES (?,?,?)",
                                 (pid, f"npc_quest:{npc_id}:{day_key()}", now()))
            if c.rowcount == 0:
                raise GameError("Hôm nay đã hoàn thành nhờ vả của NPC này.")
            await self.inv.remove(tx, pid, req["item"], req["qty"])
            await self.cur.add(tx, pid, "linh_thach", req["reward"])
            await self.cur.add(tx, pid, "danh_vong", 1)
            fav = await self._change_favor(tx, npc_id, pid, 5)
            await self._remember(tx, npc_id, pid, "quest", "Hoàn thành lời nhờ vả")
            await tx.emit(NPC_INTERACTED, {"player_id": pid, "npc": npc_id, "kind": "quest"})
            return [f"{d['name']} cảm kích: +{bignum.fmt(req['reward'])} Linh Thạch, +1 Danh Vọng, hảo cảm {fav}"]

    async def chance_meeting(self, tx: Tx, ctx, npc_id: str, rng: random.Random) -> list[str]:
        d = self.reg.npcs[npc_id]
        fav = await self._change_favor(tx, npc_id, ctx.pid, 1)
        await self._remember(tx, npc_id, ctx.pid, "meet", "Tình cờ gặp gỡ khi du ngoạn")
        await tx.emit(NPC_INTERACTED, {"player_id": ctx.pid, "npc": npc_id, "kind": "meet"})
        lines = [f"👤 Tình cờ gặp **{d['name']}** ({d['personality']}) — hảo cảm {fav}"]
        if rng.random() < 0.3:
            amt = 100 * (ctx.realm_idx + 1)
            await self.cur.add(tx, ctx.pid, "linh_thach", amt)
            lines.append(f"{d['name']} tặng {bignum.fmt(amt)} Linh Thạch làm quà gặp mặt.")
        return lines
