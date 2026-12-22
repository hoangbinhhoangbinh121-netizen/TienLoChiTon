"""Tiện ích test: đưa nhân vật đến trạng thái đủ điều kiện đột phá đại cảnh giới."""
from __future__ import annotations

from bot.core import bignum


async def make_breakthrough_ready(game, pid: int) -> None:
    """Thiết lập trực tiếp (chỉ dùng trong test) mọi điều kiện cho đột phá đại cảnh giới hiện tại."""
    ctx = await game.players.load(pid)
    r = ctx.realm_idx
    rd = game.reg.realm(r)
    req = game.stats.tu_vi_req(r, 3)
    async with game.db.tx() as tx:
        await tx.execute("UPDATE player_realms SET sub_stage=3 WHERE player_id=?", (pid,))
        await tx.execute("UPDATE player_cultivation SET tu_vi=? WHERE player_id=?", (bignum.to_str(req * 2), pid))
        await tx.execute("UPDATE player_stats SET can_co=?, dao_tam=?, cam_ngo=?, impurity=0 WHERE player_id=?",
                         (rd["foundation_req"] + 200, rd["dao_tam_req"] + 200, rd["cam_ngo_req"] + 10, pid))
        await tx.execute("UPDATE player_meridians SET level=MAX(level, 1) WHERE player_id=?", (pid,))
        for res in rd["resources"]:
            if "item" in res:
                await game.inventory.add(tx, pid, res["item"], res["qty"], origin="test")
            else:
                await game.currency.add(tx, pid, res["currency"], bignum.to_int(res["amount"]))
        done = []
        for rq in rd["requirements"]:
            if rq["type"] == "combat_guardian":
                done.append(f"guard:{r}")
            if rq["type"] == "tribulation":
                done.append(f"trib:{r}")
        if done:
            import json
            await tx.execute("UPDATE player_realms SET trials_done=? WHERE player_id=?", (json.dumps(done), pid))


class FixedRng:
    """random.Random giả: randint luôn trả về giá trị nhỏ nhất (đột phá chắc chắn thành công)."""

    def __init__(self, base):
        self._b = base

    def randint(self, a, b):
        return a

    def __getattr__(self, name):
        return getattr(self._b, name)
