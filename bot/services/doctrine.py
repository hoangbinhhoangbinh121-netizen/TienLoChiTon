"""Đạo thống — trăm nhà tranh minh: lập trường phái, học thuyết, thu nhận, luận đạo NPC / người chơi (tự nguyện), kho công pháp riêng.

Thành viên gắn theo tài khoản: chuyển thế không mất. Hết người thì đạo thống ngủ yên, người sau có thể phục hưng.
"""
from __future__ import annotations

import random

from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError
from ..core.text import normalize, valid_name
from .base import Service
from .limits import clean_text, use_daily

ROLES = {"to_su": "Chưởng đạo", "ke_thua": "Người kế thừa", "mon_do": "Môn đồ"}


class DoctrineService(Service):
    @property
    def cfg(self) -> dict:
        return self.reg.doctrine

    def level(self, d: dict) -> int:
        lv = 1
        while lv < self.cfg["max_level"] and d["prestige"] >= self.cfg["level_base"] * lv * lv:
            lv += 1
        return lv

    def capacity(self, d: dict) -> int:
        return self.cfg["capacity_base"] + self.cfg["capacity_per_level"] * self.level(d)

    async def get(self, q, did: int) -> dict:
        r = await q.fetchone("SELECT * FROM doctrines WHERE id=?", (did,))
        if not r:
            raise GameError("Đạo thống không tồn tại.")
        return dict(r)

    async def mine(self, q, uid: int) -> dict | None:
        r = await q.fetchone("SELECT d.*, m.role, m.contribution FROM doctrine_members m JOIN doctrines d ON d.id=m.doctrine_id WHERE m.user_id=?", (uid,))
        return dict(r) if r else None

    async def _mine(self, tx: Tx, uid: int, roles: tuple = ()) -> dict:
        m = await self.mine(tx, uid)
        if not m:
            raise GameError("Chưa vào đạo thống nào (?daothong).")
        if roles and m["role"] not in roles:
            raise GameError("Chức vị không đủ.")
        return m

    async def list(self, limit: int = 25) -> list[dict]:
        rows = await self.db.fetchall("SELECT d.*, (SELECT COUNT(*) FROM doctrine_members m WHERE m.doctrine_id=d.id) AS members FROM doctrines d "
                                      "ORDER BY prestige DESC, id LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    async def members(self, did: int) -> list[dict]:
        rows = await self.db.fetchall(
            "SELECT m.*, p.dao_hieu, (SELECT dao_hieu FROM player_past_lives l WHERE l.user_id=m.user_id ORDER BY life_no DESC LIMIT 1) AS past "
            "FROM doctrine_members m LEFT JOIN players p ON p.player_id=m.user_id WHERE doctrine_id=? "
            "ORDER BY CASE role WHEN 'to_su' THEN 0 WHEN 'ke_thua' THEN 1 ELSE 2 END, contribution DESC", (did,))
        return [dict(r) | {"name": r["dao_hieu"] or f"{r['past'] or '—'} (đang chuyển thế)"} for r in rows]

    async def techniques(self, did: int) -> list[str]:
        return [r[0] for r in await self.db.fetchall("SELECT technique_id FROM doctrine_techniques WHERE doctrine_id=? ORDER BY ts", (did,))]

    async def bonus(self, q, uid: int) -> dict[str, float]:
        m = await self.mine(q, uid)
        if not m:
            return {}
        lv, out = self.level(m), {}
        out["cultivation_pct"] = self.cfg["cultivation_per_level"] * lv
        s = self.reg.daos[m["dao_id"]]["passive"]["stat"]
        out[s] = out.get(s, 0) + self.cfg["dao_per_level"] * lv
        return out

    # ---------------------------------------------------------------- lập & gia nhập
    async def found(self, uid: int, name: str, thesis: str, dao_id: str | None = None) -> str:
        name = " ".join(name.split())
        if not valid_name(name):
            raise GameError("Tên đạo thống 2–24 ký tự chữ/số.")
        thesis = clean_text(thesis, 10, 300, "Học thuyết")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            if await self.mine(tx, uid):
                raise GameError("Đã ở trong một đạo thống.")
            if ctx.realm_idx < self.cfg["min_realm"]:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(self.cfg['min_realm'])['name']}**.")
            dao_id = dao_id or (ctx.main_dao or {}).get("dao_id")
            if not any(d["dao_id"] == dao_id and d["level"] >= self.cfg["min_dao_level"] for d in ctx.daos):
                raise GameError(f"Cần đại đạo chủ tu cấp {self.cfg['min_dao_level']}.")
            if await tx.fetchval("SELECT 1 FROM doctrines WHERE name_norm=?", (normalize(name),)):
                raise GameError("Tên đạo thống đã tồn tại.")
            await self.cur.spend_many(tx, uid, self.cfg["cost"])
            c = await tx.execute("INSERT INTO doctrines(name, name_norm, founder_id, founder_name, dao_id, thesis, created_at) VALUES (?,?,?,?,?,?,?)",
                                 (name, normalize(name), uid, ctx.player["dao_hieu"], dao_id, thesis, now()))
            await tx.execute("INSERT INTO doctrine_members(user_id, doctrine_id, role, joined_at) VALUES (?,?,'to_su',?)", (uid, c.lastrowid, now()))
            h = self.game.heaven
            await h.record(tx, "dao_thong", f"{ctx.player['dao_hieu']} lập đạo thống {name}", uid, doctrine=c.lastrowid)
            await h.contribute(tx, ctx, self.reg.heaven["contribution"]["doctrine"])
            await tx.emit("DOCTRINE_FOUNDED", {"player_id": uid, "doctrine_id": c.lastrowid})
            return f"Lập đạo thống **{name}**"

    async def join(self, uid: int, did: int) -> str:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            if await self.mine(tx, uid):
                raise GameError("Đã ở trong một đạo thống.")
            d = await self.get(tx, did)
            n = await tx.fetchval("SELECT COUNT(*) FROM doctrine_members WHERE doctrine_id=?", (did,), 0)
            revive = n == 0
            if revive and (ctx.realm_idx < self.cfg["min_realm"]):
                raise GameError(f"Phục hưng đạo thống cần cảnh giới **{self.reg.realm(self.cfg['min_realm'])['name']}**.")
            if not revive and not d["recruiting"]:
                raise GameError("Đạo thống không thu nhận.")
            if n >= self.capacity(d):
                raise GameError("Đạo thống đã đủ người.")
            await tx.execute("INSERT INTO doctrine_members(user_id, doctrine_id, role, joined_at) VALUES (?,?,?,?)",
                             (uid, did, "to_su" if revive else "mon_do", now()))
            if revive:
                await tx.execute("UPDATE doctrines SET status='active', recruiting=1 WHERE id=?", (did,))
                await self.game.heaven.record(tx, "dao_thong", f"{ctx.player['dao_hieu']} phục hưng đạo thống {d['name']}", uid, doctrine=did)
            await tx.emit("DOCTRINE_JOINED", {"player_id": uid, "doctrine": did})
            return f"{'Phục hưng' if revive else 'Vào'} đạo thống **{d['name']}**"

    async def leave(self, uid: int) -> str:
        async with self.db.tx() as tx:
            m = await self._mine(tx, uid)
            await tx.execute("DELETE FROM doctrine_members WHERE user_id=?", (uid,))
            msg = f"Rời đạo thống **{m['name']}**"
            if m["role"] == "to_su":
                nxt = await tx.fetchval("SELECT user_id FROM doctrine_members WHERE doctrine_id=? ORDER BY role='ke_thua' DESC, contribution DESC, "
                                        "joined_at LIMIT 1", (m["id"],))
                if nxt:
                    await tx.execute("UPDATE doctrine_members SET role='to_su' WHERE user_id=?", (nxt,))
                    await self.game.mail.send(tx, recipient=nxt, title="Kế thừa đạo thống", body=f"Nay chưởng quản **{m['name']}**.")
                else:
                    await tx.execute("UPDATE doctrines SET status='dormant' WHERE id=?", (m["id"],))
            return msg

    async def set_heir(self, uid: int, target: int) -> str:
        async with self.db.tx() as tx:
            m = await self._mine(tx, uid, ("to_su",))
            t = await self.mine(tx, target)
            if not t or t["id"] != m["id"] or target == uid:
                raise GameError("Người này không thuộc đạo thống.")
            await tx.execute("UPDATE doctrine_members SET role='mon_do' WHERE doctrine_id=? AND role='ke_thua'", (m["id"],))
            await tx.execute("UPDATE doctrine_members SET role='ke_thua' WHERE user_id=?", (target,))
            await self.game.karma.add(tx, uid, "truyen_thua", "player", str(target), 10)
            return "Đã chọn người kế thừa"

    async def toggle_recruit(self, uid: int) -> str:
        async with self.db.tx() as tx:
            m = await self._mine(tx, uid, ("to_su", "ke_thua"))
            await tx.execute("UPDATE doctrines SET recruiting=1-recruiting WHERE id=?", (m["id"],))
            return f"{'Ngừng' if m['recruiting'] else 'Mở'} thu nhận"

    # ---------------------------------------------------------------- uy vọng
    async def _gain(self, tx: Tx, ctx, m: dict, prestige: int, contribution: int) -> int:
        prestige = int(prestige * (1 + self.game.professions.level(ctx, "dao_thong_su") / 100))
        await tx.execute("UPDATE doctrines SET prestige=prestige+? WHERE id=?", (prestige, m["id"]))
        await tx.execute("UPDATE doctrine_members SET contribution=contribution+? WHERE user_id=?", (contribution, ctx.pid))
        new = m | {"prestige": m["prestige"] + prestige}
        if self.level(new) > self.level(m):
            await self.game.heaven.record(tx, "dao_thong", f"Đạo thống {m['name']} đạt cấp {self.level(new)}", None, doctrine=m["id"])
        return prestige

    async def add_prestige_for(self, tx: Tx, ctx, n: int) -> str:
        m = await self._mine(tx, ctx.pid)
        return f"Uy vọng **{m['name']}** +{await self._gain(tx, ctx, m, n, n // 2)}"

    def _score(self, ctx, m: dict) -> int:
        thesis = next((d["level"] for d in ctx.daos if d["dao_id"] == m["dao_id"]), 0)
        return sum(d["level"] for d in ctx.daos) + 3 * thesis + ctx.realm_idx + ctx.stats["ngo_tinh"] // 3 + self.level(m)

    async def debate_npc(self, uid: int, rng: random.Random | None = None) -> list[str]:
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            m = await self._mine(tx, uid)
            npc = await tx.fetchone("SELECT * FROM npcs WHERE region_id=? ORDER BY RANDOM() LIMIT 1", (ctx.player["current_region"],))
            if not npc:
                raise GameError("Khu vực này không có NPC để luận đạo.")
            await use_daily(tx, uid, "doctrine_npc", self.cfg["npc_debates_per_day"], "Hôm nay đã hết lượt luận đạo với NPC.")
            d = self.reg.npcs[npc["npc_id"]]
            my, their = self._score(ctx, m), npc["realm_idx"] * 2 + d["traits"]["diligence"] // 20
            rel = self.reg.daos[m["dao_id"]]
            if rel["counters"] == d["teaches_dao"]:
                my = int(my * 1.2)
            win = rng.random() < my / max(1, my + their)
            g = await self._gain(tx, ctx, m, self.cfg["win_prestige"] if win else self.cfg["lose_prestige"], 5 if win else 2)
            await tx.emit("DOCTRINE_DEBATED", {"player_id": uid, "win": win, "npc": d["id"]})
            return [f"Luận đạo với **{d['name']}**: {'thắng' if win else 'thua'} · uy vọng +{g}"]

    async def check_debate(self, a: int, b: int) -> None:
        if a == b:
            raise GameError("Không thể luận đạo với chính mình.")
        ma, mb = await self.mine(self.db, a), await self.mine(self.db, b)
        if not ma or not mb:
            raise GameError("Cả hai phải thuộc một đạo thống.")
        if ma["id"] == mb["id"]:
            raise GameError("Hai người cùng một đạo thống.")

    async def debate_player(self, a: int, b: int, rng: random.Random | None = None) -> list[str]:
        """Chỉ gọi sau khi người được mời đã bấm đồng ý. Người thua không mất gì."""
        rng = rng or random.Random()
        await self.check_debate(a, b)
        async with self.db.tx() as tx:
            ca, cb = await self.game.players.load(a, tx), await self.game.players.load(b, tx)
            ma, mb = await self._mine(tx, a), await self._mine(tx, b)
            pair = f"doctrine_pvp:{min(a, b)}:{max(a, b)}"
            await use_daily(tx, min(a, b), pair, 1, "Hai người đã luận đạo hôm nay.")
            sa, sb = self._score(ca, ma), self._score(cb, mb)
            rel = self.game.daos.relation(ma["dao_id"], mb["dao_id"])
            if rel == "tương khắc":
                sa = int(sa * 1.15)
            wins = [0, 0]
            lines = []
            for i in range(1, 6):
                w = 0 if rng.random() < sa / max(1, sa + sb) else 1
                wins[w] += 1
                lines.append(f"Hiệp {i}: **{(ca, cb)[w].player['dao_hieu']}** thắng lý")
                if max(wins) == 3:
                    break
            w = 0 if wins[0] > wins[1] else 1
            for i, (c, m) in enumerate(((ca, ma), (cb, mb))):
                g = await self._gain(tx, c, m, self.cfg["win_prestige"] * 2 if i == w else self.cfg["lose_prestige"], 8 if i == w else 3)
                lines.append(f"**{m['name']}** uy vọng +{g}")
                await tx.emit("DOCTRINE_DEBATED", {"player_id": c.pid, "win": i == w})
            await self.game.heaven.record(tx, "dao_tranh", f"{(ma, mb)[w]['name']} thắng {(mb, ma)[w]['name']} {max(wins)}–{min(wins)}")
            return lines

    # ---------------------------------------------------------------- công pháp
    async def submit_technique(self, uid: int, tid: str) -> str:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            m = await self._mine(tx, uid)
            if not any(t["technique_id"] == tid and t["stage"] >= 1 for t in ctx.techniques):
                raise GameError("Cần tu công pháp này đến Tiểu Thành.")
            if await tx.fetchval("SELECT COUNT(*) FROM doctrine_techniques WHERE doctrine_id=?", (m["id"],), 0) >= self.cfg["max_techniques"]:
                raise GameError("Kho công pháp đã đầy.")
            c = await tx.execute("INSERT OR IGNORE INTO doctrine_techniques(doctrine_id, technique_id, added_by, ts) VALUES (?,?,?,?)", (m["id"], tid, uid, now()))
            if c.rowcount == 0:
                raise GameError("Kho đã có công pháp này.")
            g = await self._gain(tx, ctx, m, self.cfg["submit_prestige"], self.cfg["submit_contribution"])
            return f"Truyền **{self.game.techniques.get_def(tid)['name']}** vào đạo thống · uy vọng +{g}"

    async def learn_technique(self, uid: int, tid: str) -> list[str]:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            m = await self._mine(tx, uid)
            by = await tx.fetchval("SELECT added_by FROM doctrine_techniques WHERE doctrine_id=? AND technique_id=?", (m["id"], tid))
            if by is None:
                raise GameError("Kho không có công pháp này.")
            if m["contribution"] < self.cfg["learn_cost"]:
                raise GameError(f"Cần {self.cfg['learn_cost']} cống hiến đạo thống (hiện {m['contribution']}).")
            msg = await self.game.techniques.learn(tx, uid, tid, ctx)
            await tx.execute("UPDATE doctrine_members SET contribution=contribution-? WHERE user_id=?", (self.cfg["learn_cost"], uid))
            if by != uid:
                await self.game.karma.add(tx, uid, "truyen_thua", "player", str(by), 5)
            return [msg]
