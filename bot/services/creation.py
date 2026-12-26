"""Tự sáng tạo cảnh giới ngoài 36 cảnh chính: chọn tên, đại đạo, hướng, quy luật, điều kiện, biểu tượng → nghiên cứu → khảo nghiệm
→ Thiên Đạo công nhận → ghi sử, truyền thừa. Sức mạnh do hệ thống tính theo ngân sách nên không vượt cân bằng."""
from __future__ import annotations

import json
import random

from ..core import bignum
from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError, InsufficientResources
from ..core.text import normalize, valid_name
from .base import Service
from .limits import check_cooldown


class CreationService(Service):
    @property
    def cfg(self) -> dict:
        return self.reg.creation

    def pick(self, table: str, key: str) -> dict:
        x = next((x for x in self.cfg[table] if x["id"] == key), None)
        if not x:
            raise GameError("Lựa chọn không hợp lệ.")
        return x

    def power(self, base_realm: int, dao_id: str, direction: str, rule: str, condition: str) -> dict[str, float]:
        """% cộng ở cấp 9. Ngân sách theo cảnh giới người sáng tạo; điều kiện tu luyện càng khó ngân sách càng cao."""
        c = self.cfg
        budget = (c["budget_base"] + c["budget_per_realm"] * base_realm) * (1 + self.pick("conditions", condition)["bonus"])
        out: dict[str, float] = {}
        for k, w in self.pick("directions", direction)["weights"].items():
            out[k] = out.get(k, 0) + budget * w
        for k, v in self.pick("rules", rule)["bonus"].items():
            out[k] = out.get(k, 0) + v
        stat = self.reg.daos[dao_id]["passive"]["stat"]
        out[stat] = out.get(stat, 0) + 1
        return {k: round(v, 2) for k, v in out.items()}

    # ---------------------------------------------------------------- đọc
    async def requirements(self, q, ctx) -> list[tuple[str, bool, str]]:
        c, md = self.cfg, ctx.main_dao
        n = await q.fetchval("SELECT COUNT(*) FROM custom_realms WHERE creator_id=?", (ctx.pid,), 0)
        slots = min(c["max_per_user"], (ctx.realm["highest_realm"] + 1) // c["realm_per_slot"])
        out = [("Cảnh giới", ctx.realm_idx >= c["min_realm"], self.reg.realm(c["min_realm"])["name"]),
               ("Đại đạo chủ tu", bool(md) and md["level"] >= c["min_dao_level"], f"cấp {c['min_dao_level']}"),
               ("Phá hạn", ctx.realm["limit_breaks"] >= c["min_limit_breaks"], f"{ctx.realm['limit_breaks']}/{c['min_limit_breaks']}"),
               ("Cảm ngộ", ctx.stats["cam_ngo"] >= c["min_cam_ngo"], f"{ctx.stats['cam_ngo']}/{c['min_cam_ngo']}"),
               ("Số cảnh giới đã khai", n < slots, f"{n}/{slots}")]
        for cur, amt in c["found_cost"].items():
            have = await self.cur.get(q, ctx.pid, cur)
            out.append((self.reg.currencies[cur]["name"], have >= int(amt), f"{bignum.fmt(have, True)}/{bignum.fmt(amt, True)}"))
        return out

    def _row(self, r) -> dict:
        return dict(r) | {"power": json.loads(r["power"])}

    async def get(self, q, rid: int) -> dict:
        r = await q.fetchone("SELECT * FROM custom_realms WHERE id=?", (rid,))
        if not r:
            raise GameError("Cảnh giới không tồn tại.")
        return self._row(r)

    async def current_research(self, q, uid: int) -> dict | None:
        r = await q.fetchone("SELECT * FROM custom_realms WHERE creator_id=? AND status='research'", (uid,))
        return self._row(r) if r else None

    async def recognized(self, limit: int = 25) -> list[dict]:
        rows = await self.db.fetchall("SELECT c.*, (SELECT COUNT(*) FROM custom_realm_practice p WHERE p.realm_id=c.id) AS followers "
                                      "FROM custom_realms c WHERE status='recognized' ORDER BY followers DESC, id DESC LIMIT ?", (limit,))
        return [self._row(r) for r in rows]

    async def practices(self, q, uid: int) -> list[dict]:
        rows = await q.fetchall("SELECT p.level, p.exp, p.active, p.last_ts, c.* FROM custom_realm_practice p JOIN custom_realms c ON c.id=p.realm_id "
                                "WHERE p.user_id=? ORDER BY p.active DESC, p.level DESC", (uid,))
        return [self._row(r) for r in rows]

    async def active(self, q, uid: int) -> dict | None:
        r = await q.fetchone("SELECT p.level, p.exp, p.active, p.last_ts, c.* FROM custom_realm_practice p JOIN custom_realms c ON c.id=p.realm_id "
                             "WHERE p.user_id=? AND p.active=1", (uid,))
        return self._row(r) if r else None

    def bonus_of(self, p: dict | None) -> dict[str, float]:
        return {k: v * p["level"] / self.cfg["max_level"] for k, v in p["power"].items()} if p else {}

    def exp_need(self, level: int) -> int:
        return 3 * level

    # ---------------------------------------------------------------- sáng tạo
    async def create(self, uid: int, *, name: str, dao_id: str, direction: str, rule: str, condition: str, symbol: str) -> dict:
        name = " ".join(name.split())
        if not valid_name(name):
            raise GameError("Tên cảnh giới 2–24 ký tự chữ/số.")
        if normalize(name) in {normalize(r["name"]) for r in self.reg.realms}:
            raise GameError("Tên trùng với 36 cảnh giới chính.")
        self.pick("symbols", symbol)
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            miss = [f"{n} ({v})" for n, ok, v in await self.requirements(tx, ctx) if not ok]
            if miss:
                raise GameError("Chưa đủ điều kiện: " + ", ".join(miss))
            if await self.current_research(tx, uid):
                raise GameError("Đang nghiên cứu một cảnh giới khác.")
            if not any(d["dao_id"] == dao_id and d["level"] >= 1 for d in ctx.daos):
                raise GameError("Chưa lĩnh ngộ đại đạo này.")
            if await tx.fetchval("SELECT 1 FROM custom_realms WHERE name_norm=?", (normalize(name),)):
                raise GameError("Tên cảnh giới đã có người dùng.")
            power = self.power(ctx.realm_idx, dao_id, direction, rule, condition)
            await self.cur.spend_many(tx, uid, self.cfg["found_cost"])
            c = await tx.execute(
                "INSERT INTO custom_realms(creator_id, creator_name, name, name_norm, dao_id, direction, rule, condition, symbol, base_realm, power, "
                "created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (uid, ctx.player["dao_hieu"], name, normalize(name), dao_id, direction, rule, condition, symbol, ctx.realm_idx, json.dumps(power), now()))
            return await self.get(tx, c.lastrowid)

    async def research(self, uid: int, rng: random.Random | None = None) -> list[str]:
        rng = rng or random.Random()
        c = self.cfg
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            r = await self.current_research(tx, uid)
            if not r:
                raise GameError("Chưa có cảnh giới đang nghiên cứu.")
            if r["progress"] >= 100:
                raise GameError("Nghiên cứu đã xong, hãy vượt khảo nghiệm Thiên Đạo.")
            check_cooldown(r["last_research"], c["research_cooldown"], "Nghiên cứu cảnh giới")
            if ctx.stats["cam_ngo"] < c["research_cam_ngo"]:
                raise InsufficientResources(f"Cần {c['research_cam_ngo']} cảm ngộ.")
            await self.inv.remove(tx, uid, c["research_item"], 1)
            await tx.execute("UPDATE player_stats SET cam_ngo=cam_ngo-? WHERE player_id=?", (c["research_cam_ngo"], uid))
            md = ctx.main_dao
            gain = min(25, 8 + rng.randint(0, 4) + ctx.stats["ngo_tinh"] // 20 + (md["level"] if md else 0))
            prog = min(100, r["progress"] + gain)
            await tx.execute("UPDATE custom_realms SET progress=?, last_research=? WHERE id=?", (prog, now(), r["id"]))
            return [f"Nghiên cứu **{r['name']}** +{gain}% → {prog}%"]

    async def trial(self, uid: int, rng: random.Random | None = None) -> dict:
        """Khảo nghiệm Thiên Đạo: giao chiến với Hộ Cảnh Linh của cảnh giới hiện tại."""
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            r = await self.current_research(tx, uid)
            if not r or r["progress"] < 100:
                raise GameError("Nghiên cứu chưa đạt 100%.")
            cs, g = self.game.combat, self.reg.guardians[self.reg.realm(ctx.realm_idx)["guardian"]]
            res = cs.simulate([cs.fighter_from_ctx(ctx)], [cs.fighter_from_enemy(g, mult=self.cfg["trial_mult"], name="Ý Chí Thiên Đạo")], rng)
            if res.winner != 0:
                await tx.execute("UPDATE custom_realms SET progress=80 WHERE id=?", (r["id"],))
                return {"ok": False, "battle": res, "lines": ["Khảo nghiệm thất bại · nghiên cứu còn 80%"]}
            await tx.execute("UPDATE custom_realms SET status='recognized', recognized_at=? WHERE id=?", (now(), r["id"]))
            await tx.execute("UPDATE custom_realm_practice SET active=0 WHERE user_id=?", (uid,))
            await tx.execute("INSERT INTO custom_realm_practice(user_id, realm_id, active) VALUES (?,?,1)", (uid, r["id"]))
            h = self.game.heaven
            await h.record(tx, "canh_gioi", f"{r['creator_name']} khai sáng {r['name']}", uid, realm=r["id"])
            await h.omen(tx, f"{r['name']} được Thiên Đạo công nhận", uid)
            pts = await h.contribute(tx, ctx, self.reg.heaven["contribution"]["custom_realm"])
            await self.game.karma.add(tx, uid, "khai_sang", "realm", str(r["id"]), 20)
            await tx.emit("CUSTOM_REALM_RECOGNIZED", {"player_id": uid, "realm_id": r["id"]})
            return {"ok": True, "battle": res, "lines": [f"Thiên Đạo công nhận **{r['name']}**", f"Công đức +{pts}"]}

    async def abandon(self, uid: int) -> str:
        async with self.db.tx() as tx:
            r = await self.current_research(tx, uid)
            if not r:
                raise GameError("Không có cảnh giới đang nghiên cứu.")
            await tx.execute("DELETE FROM custom_realms WHERE id=? AND status='research'", (r["id"],))
            return f"Hủy nghiên cứu **{r['name']}** (không hoàn phí)"

    async def toggle_open(self, uid: int, rid: int) -> str:
        async with self.db.tx() as tx:
            r = await self.get(tx, rid)
            if r["creator_id"] != uid:
                raise GameError("Chỉ người khai sáng được đổi.")
            await tx.execute("UPDATE custom_realms SET is_open=1-is_open WHERE id=?", (rid,))
            return f"**{r['name']}** {'ngừng' if r['is_open'] else 'mở'} truyền thừa"

    # ---------------------------------------------------------------- tu luyện
    async def inherit(self, uid: int, rid: int) -> str:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            r = await self.get(tx, rid)
            if r["status"] != "recognized" or not (r["is_open"] or r["creator_id"] == uid):
                raise GameError("Cảnh giới này chưa mở truyền thừa.")
            if await tx.fetchval("SELECT 1 FROM custom_realm_practice WHERE user_id=? AND realm_id=?", (uid, rid)):
                raise GameError("Đã nhận truyền thừa này.")
            need = max(0, r["base_realm"] - 3)
            if ctx.realm_idx < need:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(need)['name']}**.")
            await self._check_condition(tx, ctx, r)
            first = not await self.active(tx, uid)
            await tx.execute("INSERT INTO custom_realm_practice(user_id, realm_id, active) VALUES (?,?,?)", (uid, rid, int(first)))
            if r["creator_id"] != uid:
                await self.game.karma.add(tx, uid, "truyen_thua", "player", str(r["creator_id"]), 10)
                await self.game.karma.add(tx, r["creator_id"], "truyen_thua", "player", str(uid), 5)
            return f"Nhận truyền thừa **{r['name']}** của {r['creator_name']}"

    async def _check_condition(self, tx: Tx, ctx, r: dict) -> None:
        cond = self.pick("conditions", r["condition"])
        if cond["req"]:
            ok, cur, _n, _l = await self.game.stats.check_req(ctx, cond["req"], tx)
            if not ok:
                raise GameError(f"Điều kiện tu luyện: {cond['name']} (hiện {cur}).")

    async def set_active(self, uid: int, rid: int) -> str:
        async with self.db.tx() as tx:
            r = await self.get(tx, rid)
            if not await tx.fetchval("SELECT 1 FROM custom_realm_practice WHERE user_id=? AND realm_id=?", (uid, rid)):
                raise GameError("Chưa nhận truyền thừa này.")
            await tx.execute("UPDATE custom_realm_practice SET active=(realm_id=?) WHERE user_id=?", (rid, uid))
            return f"Đang vận chuyển **{r['name']}**"

    async def practice(self, uid: int) -> list[str]:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            p = await self.active(tx, uid)
            if not p:
                raise GameError("Chưa tu cảnh giới tự sáng nào.")
            if p["level"] >= self.cfg["max_level"]:
                raise GameError("Đã viên mãn cảnh giới này.")
            check_cooldown(p["last_ts"], self.cfg["practice_cooldown"], "Tu cảnh giới tự sáng")
            await self._check_condition(tx, ctx, p)
            cost = self.game.stats.tu_vi_req(ctx.realm_idx, min(ctx.sub_stage, 3)) // 5
            if ctx.tu_vi < cost:
                raise InsufficientResources(f"Cần {bignum.fmt(cost, True)} tu vi (hiện {bignum.fmt(ctx.tu_vi, True)}).")
            await tx.execute("UPDATE player_cultivation SET tu_vi=? WHERE player_id=?", (bignum.to_str(ctx.tu_vi - cost), uid))
            exp, level = p["exp"] + 1, p["level"]
            if exp >= self.exp_need(level):
                exp, level = 0, level + 1
            await tx.execute("UPDATE custom_realm_practice SET exp=?, level=?, last_ts=? WHERE user_id=? AND realm_id=?", (exp, level, now(), uid, p["id"]))
            await tx.emit("CUSTOM_REALM_PRACTICED", {"player_id": uid, "level": level})
            return [f"**{p['name']}** cấp {level} · {exp}/{self.exp_need(level)} · hao {bignum.fmt(cost, True)} tu vi"]
