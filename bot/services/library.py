"""Đạo Tàng: thư viện tri thức cộng đồng. Chỉ ghi được điều nhân vật thực sự biết; điểm tri thức đổi vật phẩm hoặc học lại
công pháp chính mình ghi ở kiếp trước."""
from __future__ import annotations

from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError
from .base import Service
from .limits import clean_text, use_daily


class LibraryService(Service):
    @property
    def cfg(self) -> dict:
        return self.reg.library

    async def refs(self, q, ctx, category: str) -> list[tuple[str, str]]:
        """(ref, tên) chủ đề người chơi đủ hiểu biết để ghi chép."""
        r, pid = self.reg, ctx.pid
        if category == "cong_phap":
            out = [(t["technique_id"], self.game.techniques.get_def(t["technique_id"])["name"]) for t in ctx.techniques
                   if t["stage"] >= 1 and self.game.techniques.get_def(t["technique_id"])]
        elif category == "lich_su":
            out = [(str(x["id"]), x["text"]) for x in await q.fetchall("SELECT id, text FROM chronicle ORDER BY id DESC LIMIT 25")]
        elif category == "linh_duoc":
            out = [(i["item_id"], r.items[i["item_id"]]["name"]) for i in await self.inv.list(q, pid)
                   if r.items.get(i["item_id"], {}).get("category") == "linh_duoc"]
        elif category == "quy_luat":
            out = [(d["dao_id"], r.daos[d["dao_id"]]["name"]) for d in ctx.daos if d["level"] > 0]
        elif category == "bi_mat":
            out = [(x["region_id"], r.regions[x["region_id"]]["name"]) for x in await q.fetchall(
                "SELECT region_id FROM player_regions WHERE player_id=? AND explore_count>=5", (pid,)) if x["region_id"] in r.regions]
        elif category == "hoc_thuyet":
            m = await self.game.doctrines.mine(q, pid)
            out = [(str(m["id"]), m["name"])] if m else []
        else:
            raise GameError("Loại ghi chép không hợp lệ.")
        done = {x[0] for x in await q.fetchall("SELECT ref FROM library_entries WHERE author_id=? AND category=?", (pid, category))}
        return [x for x in out if x[0] not in done][:25]

    async def add_points(self, tx: Tx, uid: int, n: int) -> str:
        await tx.execute("INSERT INTO knowledge(user_id, points, total) VALUES (?,?,?) ON CONFLICT(user_id) DO UPDATE SET points=points+excluded.points, "
                         "total=total+excluded.total", (uid, n, n))
        return f"Điểm tri thức +{n}"

    async def points(self, q, uid: int) -> tuple[int, int]:
        r = await q.fetchone("SELECT points, total FROM knowledge WHERE user_id=?", (uid,))
        return (r["points"], r["total"]) if r else (0, 0)

    async def _spend(self, tx: Tx, uid: int, n: int) -> None:
        c = await tx.execute("UPDATE knowledge SET points=points-? WHERE user_id=? AND points>=?", (n, uid, n))
        if c.rowcount == 0:
            raise GameError(f"Cần {n} điểm tri thức (hiện {(await self.points(tx, uid))[0]}).")

    async def publish(self, uid: int, category: str, ref: str, title: str, body: str) -> list[str]:
        c = self.cfg
        title = clean_text(title, 3, 80, "Tiêu đề")
        body = clean_text(body, c["body_min"], c["body_max"], "Nội dung")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            if ref not in dict(await self.refs(tx, ctx, category)):
                raise GameError("Chưa đủ hiểu biết, hoặc đã ghi chép chủ đề này.")
            await use_daily(tx, uid, "library_publish", c["publish_per_day"], f"Mỗi ngày công bố tối đa {c['publish_per_day']} ghi chép.")
            cur = await tx.execute("INSERT INTO library_entries(author_id, author_name, life_no, category, ref, title, body, created_at) VALUES (?,?,?,?,?,?,?,?)",
                                   (uid, ctx.player["dao_hieu"], ctx.player["life_no"], category, ref, title, body, now()))
            pts = c["publish_points"] + self.game.professions.level(ctx, "su_dao_su") // 5
            line = await self.add_points(tx, uid, pts)
            await self.game.heaven.contribute(tx, ctx, self.reg.heaven["contribution"]["library"])
            await tx.emit("LIBRARY_PUBLISHED", {"player_id": uid, "category": category, "entry": cur.lastrowid})
            return [f"Công bố **{title}**", line]

    async def list(self, category: str | None = None, author: int | None = None, limit: int = 25) -> list[dict]:
        rows = await self.db.fetchall("SELECT * FROM library_entries WHERE status='published' AND (? IS NULL OR category=?) AND (? IS NULL OR author_id=?) "
                                      "ORDER BY votes DESC, id DESC LIMIT ?", (category, category, author, author, limit))
        return [dict(r) for r in rows]

    async def get(self, q, eid: int) -> dict:
        r = await q.fetchone("SELECT * FROM library_entries WHERE id=? AND status='published'", (eid,))
        if not r:
            raise GameError("Ghi chép không tồn tại.")
        return dict(r)

    async def vote(self, uid: int, eid: int) -> str:
        async with self.db.tx() as tx:
            await self.game.players.require(uid, tx)
            e = await self.get(tx, eid)
            if e["author_id"] == uid:
                raise GameError("Không thể tự tán thưởng.")
            c = await tx.execute("INSERT OR IGNORE INTO library_votes(entry_id, user_id) VALUES (?,?)", (eid, uid))
            if c.rowcount == 0:
                raise GameError("Đã tán thưởng ghi chép này.")
            await tx.execute("UPDATE library_entries SET votes=votes+1 WHERE id=?", (eid,))
            await self.add_points(tx, e["author_id"], self.cfg["vote_points"])
            return f"Tán thưởng **{e['title']}**"

    async def study(self, uid: int, eid: int) -> str:
        async with self.db.tx() as tx:
            await self.game.players.require(uid, tx)
            e = await self.get(tx, eid)
            if e["author_id"] == uid:
                raise GameError("Không thể tham ngộ ghi chép của mình.")
            await use_daily(tx, uid, f"study:{eid}", 1, "Hôm nay đã tham ngộ ghi chép này.")
            await use_daily(tx, uid, "library_study", self.cfg["study_per_day"], f"Mỗi ngày tham ngộ tối đa {self.cfg['study_per_day']} ghi chép.")
            await tx.execute("UPDATE player_stats SET cam_ngo=cam_ngo+? WHERE player_id=?", (self.cfg["study_cam_ngo"], uid))
            await tx.execute("UPDATE library_entries SET studies=studies+1 WHERE id=?", (eid,))
            await self.add_points(tx, e["author_id"], self.cfg["study_author_points"])
            await tx.emit("LIBRARY_STUDIED", {"player_id": uid, "entry": eid, "author": e["author_id"]})
            return f"Tham ngộ **{e['title']}** · cảm ngộ +{self.cfg['study_cam_ngo']}"

    async def exchange(self, uid: int, item_id: str) -> list[str]:
        x = next((x for x in self.cfg["exchange"] if x["id"] == item_id), None)
        if not x:
            raise GameError("Vật phẩm không có trong danh mục đổi.")
        async with self.db.tx() as tx:
            await self.game.players.require(uid, tx)
            await self._spend(tx, uid, x["cost"])
            await self.inv.add(tx, uid, item_id, x["qty"], origin="Đạo Tàng")
            await tx.emit("ITEM_ACQUIRED", {"player_id": uid, "item": item_id, "count": x["qty"], "source": "library"})
            it = self.reg.items[item_id]
            return [f"Đổi {self.em.item(it)} **{it['name']}** ×{x['qty']}"]

    async def heritage(self, q, ctx) -> list[dict]:
        """Công pháp chính mình ghi ở các kiếp trước, kiếp này chưa học."""
        known = {t["technique_id"] for t in ctx.techniques}
        rows = await q.fetchall("SELECT * FROM library_entries WHERE author_id=? AND category='cong_phap' AND life_no<? AND status='published'",
                                (ctx.pid, ctx.player["life_no"]))
        return [dict(r) for r in rows if r["ref"] not in known and self.game.techniques.get_def(r["ref"])]

    async def inherit(self, uid: int, eid: int) -> list[str]:
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            e = next((x for x in await self.heritage(tx, ctx) if x["id"] == eid), None)
            if not e:
                raise GameError("Không có truyền thừa này.")
            await self._spend(tx, uid, self.cfg["inherit_cost"])
            return [await self.game.techniques.learn(tx, uid, e["ref"], ctx)]

    async def hide(self, admin_id: int, eid: int) -> str:
        """Quản trị: ẩn ghi chép vi phạm (không xóa dữ liệu)."""
        async with self.db.tx() as tx:
            e = await self.get(tx, eid)
            await tx.execute("UPDATE library_entries SET status='hidden' WHERE id=?", (eid,))
            await self.game.audit.log(tx, admin_id, "library.hide", str(eid), {"title": e["title"], "author": e["author_id"]})
            return f"Đã ẩn ghi chép #{eid}"
