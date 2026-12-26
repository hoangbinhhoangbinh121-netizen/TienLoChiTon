"""Vạn Vật Hữu Linh 2.0: 10 loại vật có thể khai linh, 7 giai đoạn, tính cách, ký ức, mục tiêu riêng.

Linh vật gắn theo tài khoản nên theo chủ qua các kiếp. Tối đa 3 linh vật đồng hành cùng lúc cho chỉ số.
"""
from __future__ import annotations

import json
import random

from ..core.clock import day_key, now
from ..core.db import Tx
from ..core.errors import GameError
from ..core.events import Event
from ..core.text import valid_name
from .base import Service


class SpiritService(Service):
    @property
    def cfg(self) -> dict:
        return self.reg.spirits

    # ---------------------------------------------------------------- đọc
    async def list(self, q, uid: int) -> list[dict]:
        rows = await q.fetchall("SELECT * FROM spirits WHERE owner_id=? ORDER BY active DESC, stage DESC, exp DESC", (uid,))
        return [dict(r) | {"memory": json.loads(r["memory"])} for r in rows]

    async def get(self, q, uid: int, sid: int) -> dict:
        r = await q.fetchone("SELECT * FROM spirits WHERE id=? AND owner_id=?", (sid, uid))
        if not r:
            raise GameError("Linh vật không tồn tại.")
        return dict(r) | {"memory": json.loads(r["memory"])}

    async def bonus(self, q, uid: int) -> dict[str, float]:
        out: dict[str, float] = {}
        for r in await q.fetchall("SELECT kind, stage FROM spirits WHERE owner_id=? AND active=1 AND stage>0", (uid,)):
            k = self.reg.spirit_kinds[r["kind"]]
            out[k["stat"]] = out.get(k["stat"], 0) + k["per_stage"] * r["stage"]
        return out

    def icon(self, sp: dict) -> str:
        form = 0 if sp["stage"] == 0 else 1 if sp["stage"] <= 2 else 2 if sp["stage"] <= 4 else 3
        return f"spirit.{sp['kind']}_{form}"

    def next_stage(self, sp: dict) -> dict | None:
        return self.cfg["stages"][sp["stage"] + 1] if sp["stage"] + 1 < len(self.cfg["stages"]) else None

    async def candidates(self, q, ctx, kind: str) -> list[tuple[str, str]]:
        """(ref, nhãn) những vật người chơi đang có thể gắn linh cho loại này."""
        k = self.reg.spirit_kinds.get(kind)
        if not k:
            raise GameError("Loại linh vật không hợp lệ.")
        b, out = k["bind"], []
        region = self.reg.regions[ctx.player["current_region"]]
        if b["type"] == "item":
            for r in await self.inv.list(q, ctx.pid):
                it = self.reg.items.get(r["item_id"])
                if it and r["qty"] >= b["qty"] and (it["category"] == b.get("category") or it["id"] in b.get("ids", [])):
                    out.append((it["id"], f"{it['name']} ×{b['qty']}"))
        elif b["type"] == "currency":
            out.append((b["currency"], f"{int(b['amount']):,} {self.reg.currencies[b['currency']]['name']}".replace(",", ".")))
        elif b["type"] == "technique":
            out = [(t["technique_id"], self.game.techniques.get_def(t["technique_id"])["name"]) for t in ctx.techniques
                   if self.game.techniques.get_def(t["technique_id"])]
        elif b["type"] == "region":
            if "terrains" not in b or region["terrain"] in b["terrains"]:
                out.append((region["id"], region["name"]))
        elif b["type"] == "secret":
            if ctx.realm_idx >= region["secret_realm"]["realm_req"]:
                out.append((region["secret_realm"]["id"], region["secret_realm"]["name"]))
        elif b["type"] == "sect" and ctx.sect:
            out.append((str(ctx.sect["sect_id"]), ctx.sect["name"]))
        elif b["type"] == "inner" and ctx.inner["stage"] >= b["stage"]:
            out.append((f"inner:{ctx.player['life_no']}", self.reg.inner_world["stages"][ctx.inner["stage"]]["name"]))
        owned = {r["ref"] for r in await q.fetchall("SELECT ref FROM spirits WHERE owner_id=? AND kind=?", (ctx.pid, kind))}
        return [x for x in out if x[0] not in owned][:25]

    # ---------------------------------------------------------------- hành động
    async def adopt(self, uid: int, kind: str, ref: str, rng: random.Random | None = None) -> str:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            label = dict(await self.candidates(tx, ctx, kind)).get(ref)
            if not label:
                raise GameError("Vật này chưa thể gắn linh.")
            if await tx.fetchval("SELECT COUNT(*) FROM spirits WHERE owner_id=?", (uid,), 0) >= self.cfg["max_owned"]:
                raise GameError(f"Chỉ giữ tối đa {self.cfg['max_owned']} linh vật.")
            b = self.reg.spirit_kinds[kind]["bind"]
            if b["type"] == "item":
                await self.inv.remove(tx, uid, ref, b["qty"])
            elif b["type"] == "currency":
                await self.cur.add(tx, uid, b["currency"], -int(b["amount"]))
            name = label.split(" ×")[0] if b["type"] != "currency" else self.reg.currencies[ref]["name"]
            goal = rng.choice(self.cfg["goals"])["id"]
            mem = [{"ts": now(), "text": f"Gặp {ctx.player['dao_hieu']}"}]
            await tx.execute("INSERT INTO spirits(owner_id, kind, ref, name, personality, goal, memory, created_at) VALUES (?,?,?,?,?,?,?,?)",
                             (uid, kind, ref, name, rng.choice(list(self.cfg["personalities"])), goal, json.dumps(mem, ensure_ascii=False), now()))
            await tx.emit("SPIRIT_ADOPTED", {"player_id": uid, "kind": kind})
            return f"Nhận **{name}** làm linh vật"

    async def _save(self, tx: Tx, sp: dict, memory: str | None = None) -> None:
        if memory:
            sp["memory"] = (sp["memory"] + [{"ts": now(), "text": memory}])[-12:]
        await tx.execute("UPDATE spirits SET name=?, stage=?, exp=?, mood=?, bond=?, goal=?, goal_progress=?, goals_done=?, evolve_bonus=?, active=?, "
                         "memory=?, last_talk_day=? WHERE id=?",
                         (sp["name"], sp["stage"], max(0, sp["exp"]), max(0, min(100, sp["mood"])), max(0, min(self.cfg["bond_max"], sp["bond"])),
                          sp["goal"], sp["goal_progress"], sp["goals_done"], sp["evolve_bonus"], sp["active"],
                          json.dumps(sp["memory"], ensure_ascii=False), sp["last_talk_day"], sp["id"]))

    def _likes(self, sp: dict, what: str) -> bool:
        return self.cfg["personalities"][sp["personality"]]["like"] == what

    async def talk(self, uid: int, sid: int, rng: random.Random | None = None) -> list[str]:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            sp = await self.get(tx, uid, sid)
            if sp["last_talk_day"] == day_key():
                raise GameError(f"Hôm nay đã trò chuyện với {sp['name']}.")
            sp["last_talk_day"] = day_key()
            like = 2 if self._likes(sp, "talk") else 1
            sp["bond"] += 2 * like
            sp["mood"] += 5 * like
            sp["exp"] += self.cfg["talk_exp"] * like
            old = [m for m in sp["memory"] if not m["text"].startswith("Trò chuyện")]
            if sp["stage"] == 0:
                lines = [f"**{sp['name']}** khẽ rung"]
            else:
                lines = [f"**{sp['name']}**: “{rng.choice(self.cfg['personalities'][sp['personality']]['lines'])}”"]
                if sp["stage"] >= 2 and old:
                    lines.append(f"Nhắc lại: *{rng.choice(old)['text']}*")
            lines.append(f"Linh tính +{self.cfg['talk_exp'] * like} · thân thiết {min(sp['bond'], 100)}")
            if sp["stage"] >= self.cfg["will_stage"]:  # tự có ý chí: chủ động tặng quà
                core = f"core_{sp['kind']}_{min(2, sp['stage'] - 4)}"
                await self.inv.add(tx, uid, core, 1, origin=f"linh vật {sp['name']}")
                lines.append(f"Tặng lại: {self.em.item(self.reg.items[core])} {self.reg.items[core]['name']} ×1")
            await self._save(tx, sp, f"Trò chuyện cùng {ctx.player['dao_hieu']}")
            await tx.emit("SPIRIT_TALKED", {"player_id": uid, "kind": sp["kind"]})
            return lines

    async def feed(self, uid: int, sid: int, item_id: str, qty: int = 1) -> list[str]:
        it = self.reg.item(item_id)
        if "spirit_exp" not in it:
            raise GameError("Chỉ nuôi được bằng linh tủy.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            sp = await self.get(tx, uid, sid)
            await self.inv.remove(tx, uid, item_id, qty)
            mult = self.cfg["match_mult"] if it["spirit_kind"] == sp["kind"] else 1.0
            mult *= 1 + self.game.professions.level(ctx, "dien_hoa_su") / 100
            gain = int(it["spirit_exp"] * qty * mult)
            sp["exp"] += gain
            sp["mood"] += 6 if self._likes(sp, "feed") else 3
            sp["bond"] += 1
            await self._save(tx, sp)
            return [f"**{sp['name']}** hấp thu {it['name']} ×{qty}: linh tính +{gain}"]

    def evolve_chance(self, ctx, sp: dict) -> int:
        nxt = self.next_stage(sp)
        return min(98, nxt["chance"] + sp["evolve_bonus"] + sp["bond"] // 10 + self.game.professions.level(ctx, "khai_linh_su") // 3)

    async def evolve(self, uid: int, sid: int, rng: random.Random | None = None) -> dict:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            sp = await self.get(tx, uid, sid)
            nxt = self.next_stage(sp)
            if not nxt:
                raise GameError("Đã đạt giai đoạn cao nhất.")
            if sp["exp"] < nxt["exp"]:
                raise GameError(f"Cần {nxt['exp']} linh tính (hiện {sp['exp']}).")
            if ctx.realm_idx < nxt["realm"]:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(nxt['realm'])['name']}**.")
            await self.inv.remove(tx, uid, self.cfg["essence_item"], nxt["essence"])
            chance = self.evolve_chance(ctx, sp)
            ok = rng.randint(1, 100) <= chance
            if ok:
                sp["stage"] += 1
                sp["exp"] -= nxt["exp"]
                sp["evolve_bonus"] = 0
                sp["mood"] += 20
                await self._save(tx, sp, f"Đạt {nxt['name']}")
                await tx.emit("SPIRIT_EVOLVED", {"player_id": uid, "kind": sp["kind"], "stage": sp["stage"]})
                if sp["stage"] == len(self.cfg["stages"]) - 1:
                    h = self.game.heaven
                    await h.contribute(tx, ctx, self.reg.heaven["contribution"]["spirit_dao"])
                    await h.omen(tx, f"{sp['name']} của {ctx.player['dao_hieu']} Vạn Vật Thành Đạo", uid)
                lines = [f"**{sp['name']}** đạt **{nxt['name']}**"]
            else:
                sp["exp"] -= sp["exp"] * self.cfg["fail_exp_loss_pct"] // 100
                sp["evolve_bonus"] += self.cfg["fail_bonus"]
                sp["mood"] -= 10
                await self._save(tx, sp, "Thức tỉnh thất bại")
                lines = [f"Thức tỉnh thất bại (tỉ lệ {chance}%) · lần sau +{self.cfg['fail_bonus']}%"]
            return {"ok": ok, "lines": lines, "spirit": sp}

    async def toggle_active(self, uid: int, sid: int) -> str:
        async with self.db.tx() as tx:
            await self.game.players.require(uid, tx)
            sp = await self.get(tx, uid, sid)
            if not sp["active"]:
                if sp["stage"] < 1:
                    raise GameError("Linh vật chưa có linh tính, chưa thể đồng hành.")
                n = await tx.fetchval("SELECT COUNT(*) FROM spirits WHERE owner_id=? AND active=1", (uid,), 0)
                if n >= self.cfg["max_active"]:
                    raise GameError(f"Tối đa {self.cfg['max_active']} linh vật đồng hành.")
            sp["active"] = 0 if sp["active"] else 1
            await self._save(tx, sp)
            return f"**{sp['name']}** {'đồng hành' if sp['active'] else 'nghỉ ngơi'}"

    async def rename(self, uid: int, sid: int, name: str) -> str:
        name = " ".join(name.split())
        if not valid_name(name):
            raise GameError("Tên 2–24 ký tự chữ/số.")
        async with self.db.tx() as tx:
            sp = await self.get(tx, uid, sid)
            old, sp["name"] = sp["name"], name
            await self._save(tx, sp, f"Đổi tên từ {old}")
            return f"Đổi tên thành **{name}**"

    async def release(self, uid: int, sid: int) -> str:
        async with self.db.tx() as tx:
            sp = await self.get(tx, uid, sid)
            await tx.execute("DELETE FROM spirits WHERE id=? AND owner_id=?", (sid, uid))
            return f"**{sp['name']}** trở về với thiên địa"

    async def apply_item(self, tx: Tx, ctx, use: dict, qty: int) -> list[str]:
        """Khai Linh Phù / Diễn Hóa Đan: tác dụng lên linh vật đồng hành (hoặc linh vật giai đoạn cao nhất)."""
        sps = await self.list(tx, ctx.pid)
        if not sps:
            raise GameError("Chưa có linh vật (?linhvat).")
        sp = sps[0]
        if use["type"] == "spirit_exp":
            sp["exp"] += use["value"] * qty
            line = f"**{sp['name']}** linh tính +{use['value'] * qty}"
        else:
            if not self.next_stage(sp) or sp["evolve_bonus"] >= 30:
                raise GameError("Linh vật này không nhận thêm tỉ lệ thức tỉnh được nữa.")
            sp["evolve_bonus"] = min(30, sp["evolve_bonus"] + use["value"] * qty)
            line = f"**{sp['name']}** tỉ lệ thức tỉnh lần tới +{sp['evolve_bonus']}%"
        await self._save(tx, sp)
        return [line]

    # ---------------------------------------------------------------- mục tiêu riêng (event)
    async def on_event(self, tx: Tx, ev: Event) -> None:
        goals = {g["id"]: g for g in self.cfg["goals"] if g["event"] == ev.type}
        if not goals or not ev.player_id:
            return
        for r in await tx.fetchall(f"SELECT * FROM spirits WHERE owner_id=? AND stage>=1 AND goal IN ({','.join('?' * len(goals))})",
                                   (ev.player_id, *goals)):
            sp = dict(r) | {"memory": json.loads(r["memory"])}
            g = goals[sp["goal"]]
            sp["goal_progress"] += 1
            memory = None
            if sp["goal_progress"] >= g["count"]:
                sp["goal_progress"] = 0
                sp["goals_done"] += 1
                sp["exp"] += g["exp"] * (2 if self._likes(sp, "goal") else 1) * (1 + sp["stage"])
                sp["bond"] += 3
                sp["mood"] += 10
                memory = f"Toại nguyện: {g['name']}"
                rest = [x["id"] for x in self.cfg["goals"] if x["id"] != g["id"]]
                sp["goal"] = rest[(sp["id"] + sp["goals_done"]) % len(rest)]
            await self._save(tx, sp, memory)
