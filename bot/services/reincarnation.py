"""Reincarnation Service: luân hồi / chuyển thế tự nguyện.

Giữ lại: hồ sơ kiếp trước (snapshot), đạo quả (bonus tu luyện vĩnh viễn), thành tựu, danh hiệu, Danh Vọng & Kỷ Nguyên Ấn,
nhân quả (karma), 1 pháp bảo truyền kiếp được đánh dấu, công pháp chủ tu (ký ức truyền thừa).
Chống khai thác: quà tân thủ / nhiệm vụ một lần / giftcode / đền bù gắn theo tài khoản + idempotency key nên KHÔNG nhận lại.
"""
from __future__ import annotations

import json

from ..core.clock import now
from ..core.errors import GameError
from .base import Service

MIN_REALM = 6
COOLDOWN = 7 * 86400


class ReincarnationService(Service):
    async def preview(self, pid: int) -> dict:
        ctx = await self.game.players.load(pid)
        ach = await self.db.fetchval("SELECT COUNT(*) FROM player_achievements WHERE player_id=?", (pid,), 0)
        dao_qua = ctx.realm["highest_realm"] * 2 + ctx.realm["limit_breaks"] + ach // 5
        art = await self.db.fetchone("SELECT * FROM item_instances WHERE owner_id=? AND inheritable=1 AND destroyed=0", (pid,))
        curs = await self.cur.all(self.db, pid)
        listings = await self.db.fetchval("SELECT COUNT(*) FROM market_listings WHERE seller_id=? AND status='open'", (pid,), 0)
        last = await self.db.fetchval("SELECT MAX(ended_at) FROM player_past_lives WHERE user_id=?", (pid,), 0) or 0
        blockers = []
        if ctx.realm["highest_realm"] < MIN_REALM:
            blockers.append(f"Cần từng đạt **{self.reg.realm(MIN_REALM)['name']}**.")
        if listings:
            blockers.append("Hãy hủy các đơn đang bán trên chợ.")
        if ctx.sect and ctx.sect["role"] == "tong_chu":
            blockers.append("Tông chủ phải truyền vị trước khi luân hồi.")
        if now() - last < COOLDOWN:
            blockers.append("Mỗi 7 ngày chỉ luân hồi một lần.")
        mt = ctx.main_technique
        return {"ctx": ctx, "dao_qua": dao_qua, "total_dao_qua": ctx.dao_qua + dao_qua,
                "keep": {"titles": len(ctx.titles), "achievements": ach, "danh_vong": curs["danh_vong"], "ky_nguyen_an": curs["ky_nguyen_an"],
                         "karma": ctx.player["karma"], "artifact": dict(art) if art else None,
                         "technique": mt["technique_id"] if mt else None},
                "blockers": blockers}

    async def execute(self, pid: int) -> dict:
        pv = await self.preview(pid)
        if pv["blockers"]:
            raise GameError("Chưa thể luân hồi: " + " ".join(pv["blockers"]))
        ctx = pv["ctx"]
        async with self.db.tx() as tx:
            curs = await self.cur.all(tx, pid)
            snapshot = {
                "dao_hieu": ctx.player["dao_hieu"], "life_no": ctx.player["life_no"], "realm": ctx.realm_idx,
                "highest": ctx.realm["highest_realm"], "sub": ctx.sub_stage, "stats": {k: v for k, v in ctx.stats.items() if k != "player_id"},
                "daos": [{"dao": d["dao_id"], "level": d["level"]} for d in ctx.daos],
                "techniques": [t["technique_id"] for t in ctx.techniques], "seed": {"name": ctx.seed["name"], "stage": ctx.seed["stage"]},
                "root": ctx.talents["root_id"], "body": ctx.talents["body_id"], "inner_stage": ctx.inner["stage"],
                "currencies": {k: str(v) for k, v in curs.items()}, "created_at": ctx.player["created_at"],
                "titles": ctx.titles, "karma": ctx.player["karma"],
                "carry": {"currencies": {"danh_vong": str(curs["danh_vong"]), "ky_nguyen_an": str(curs["ky_nguyen_an"])},
                          "artifact": pv["keep"]["artifact"]["instance_id"] if pv["keep"]["artifact"] else None,
                          "technique": pv["keep"]["technique"], "karma": ctx.player["karma"], "titles": ctx.titles,
                          "past_name": ctx.player["dao_hieu"]},
            }
            await tx.execute("INSERT INTO player_past_lives(user_id, life_no, dao_hieu, snapshot, dao_qua, ended_at) VALUES (?,?,?,?,?,?)",
                             (pid, ctx.player["life_no"], ctx.player["dao_hieu"], json.dumps(snapshot, ensure_ascii=False), pv["dao_qua"], now()))
            keep_inst = snapshot["carry"]["artifact"]
            await tx.execute("DELETE FROM player_artifacts WHERE player_id=?", (pid,))
            await tx.execute("UPDATE item_instances SET owner_id=NULL, destroyed=1 WHERE owner_id=? AND instance_id<>?", (pid, keep_inst or ""))
            if keep_inst:
                await tx.execute("UPDATE item_instances SET owner_id=NULL WHERE instance_id=?", (keep_inst,))
            await tx.execute("DELETE FROM player_buffs WHERE player_id=?", (pid,))
            await tx.execute("DELETE FROM sect_applications WHERE player_id=?", (pid,))
            await tx.execute("DELETE FROM players WHERE player_id=?", (pid,))  # ON DELETE CASCADE dọn dữ liệu tiến trình
            await tx.execute("INSERT INTO transaction_logs(kind, player_id, data, ts) VALUES (?,?,?,?)",
                             ("reincarnation", pid, json.dumps({"life": ctx.player["life_no"], "dao_qua": pv["dao_qua"]}), now()))
        return {"dao_qua": pv["dao_qua"], "life_no": ctx.player["life_no"]}

    async def restore_titles(self, tx, pid: int, titles: list[str]) -> None:
        for t in titles:
            await tx.execute("INSERT OR IGNORE INTO player_titles(player_id, title_id, obtained_at) VALUES (?,?,?)", (pid, t, now()))

    async def past_lives(self, pid: int) -> list[dict]:
        rows = await self.db.fetchall("SELECT * FROM player_past_lives WHERE user_id=? ORDER BY life_no", (pid,))
        return [dict(r) | {"snapshot": json.loads(r["snapshot"])} for r in rows]
