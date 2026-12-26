"""Dòng thời gian song song: 5 thế giới giả lập, mỗi lượt 5 biến cố, 3 hướng đi, kết cục và phần thưởng riêng.

Chống nhân bản: tài nguyên bản địa chỉ nằm trong trạng thái của lượt đi, không chuyển được ra túi đồ hay sang dòng khác;
không mang gì vào; thưởng cố định theo kết cục và cấp đúng một lần theo mã lượt.
"""
from __future__ import annotations

import json
import random

from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError
from .base import Service
from .limits import daily_used, use_daily

MAX_RUNS_PER_DAY = 4
START_STABILITY = 60
FAIL_STABILITY = 20
STAT_NAMES = {"dao_tam": "đạo tâm", "the_chat": "thể chất", "than_hon": "thần hồn", "linh_luc": "linh lực", "khi_van": "khí vận", "ngo_tinh": "ngộ tính"}


class TimelineService(Service):
    async def active(self, q, uid: int) -> dict | None:
        r = await q.fetchone("SELECT * FROM timeline_runs WHERE user_id=? AND status='active'", (uid,))
        return dict(r) | {"state": json.loads(r["state"]), "def": self.reg.timelines[r["timeline_id"]]} if r else None

    async def tickets(self, q, uid: int) -> int:
        return await q.fetchval("SELECT count FROM usage_limits WHERE user_id=? AND key='timeline_ticket'", (uid,), 0)

    async def add_tickets(self, tx: Tx, uid: int, n: int) -> str:
        await tx.execute("INSERT INTO usage_limits(user_id, key, count, ts) VALUES (?,'timeline_ticket',?,?) ON CONFLICT(user_id, key) DO UPDATE SET "
                         "count=count+excluded.count", (uid, n, 1 << 40))  # ts lớn: không bị dọn định kỳ
        return f"Lượt vào dòng thời gian +{n}"

    async def endings(self, uid: int) -> dict[str, set[str]]:
        out: dict[str, set[str]] = {}
        for r in await self.db.fetchall("SELECT DISTINCT timeline_id, ending FROM timeline_runs WHERE user_id=? AND status='done'", (uid,)):
            out.setdefault(r[0], set()).add(r[1])
        return out

    async def quota(self, q, uid: int) -> tuple[int, int]:
        return await daily_used(q, uid, "timeline_run"), await self.tickets(q, uid)

    def chance(self, ctx, tl: dict, choice: dict) -> int:
        need = 15 + 12 * tl["realm_req"]
        if choice["stat"] == "linh_luc":
            need *= 5
        return max(20, min(95, int(40 + 30 * ctx.stats[choice["stat"]] / need)))

    async def start(self, uid: int, tid: str) -> str:
        tl = self.reg.timelines.get(tid)
        if not tl:
            raise GameError("Dòng thời gian không tồn tại.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            if ctx.realm_idx < tl["realm_req"]:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(tl['realm_req'])['name']}**.")
            if await self.active(tx, uid):
                raise GameError("Đang ở trong một dòng thời gian.")
            used = await use_daily(tx, uid, "timeline_run", MAX_RUNS_PER_DAY, f"Mỗi ngày tối đa {MAX_RUNS_PER_DAY} lượt.")
            if used > 1:
                c = await tx.execute("UPDATE usage_limits SET count=count-1 WHERE user_id=? AND key='timeline_ticket' AND count>0", (uid,))
                if c.rowcount == 0:
                    raise GameError("Hết lượt miễn phí hôm nay. Dùng Thời Không Toa để có thêm lượt.")
            st = {"stability": START_STABILITY + self.game.professions.level(ctx, "thoi_khong_su"), "res": [0, 0, 0],
                  "axis": {"thuan": 0, "nghich": 0, "trung": 0}, "log": []}
            await tx.execute("INSERT INTO timeline_runs(user_id, timeline_id, state, started_at) VALUES (?,?,?,?)",
                             (uid, tid, json.dumps(st, ensure_ascii=False), now()))
            return f"Bước vào **{tl['name']}**"

    async def choose(self, uid: int, step: int, idx: int, rng: random.Random | None = None) -> dict:
        """`step` là biến cố đang hiển thị: bấm lại nút cũ không được tính hai lần."""
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            run = await self.active(tx, uid)
            if not run:
                raise GameError("Không ở trong dòng thời gian nào.")
            if run["step"] != step:
                raise GameError("Biến cố này đã qua.")
            tl, st = run["def"], run["state"]
            node = tl["nodes"][step]
            if not 0 <= idx < len(node["choices"]):
                raise GameError("Lựa chọn không hợp lệ.")
            ch = node["choices"][idx]
            ok = rng.randint(1, 100) <= self.chance(ctx, tl, ch)
            if ok:
                n = rng.randint(1, 3)
                st["res"][ch["res"]] += n
                st["axis"][ch["axis"]] += 1
                line = f"✅ {ch['label']} · {tl['resources'][ch['res']]} +{n}"
            else:
                st["stability"] -= FAIL_STABILITY
                line = f"❌ {ch['label']} · ổn định −{FAIL_STABILITY}"
            st["log"].append(line)
            step += 1
            if st["stability"] > 0 and step < len(tl["nodes"]):
                await tx.execute("UPDATE timeline_runs SET step=?, state=? WHERE id=?", (step, json.dumps(st, ensure_ascii=False), run["id"]))
                return {"done": False, "lines": [line]}
            return {"done": True, "lines": [line] + await self._finish(tx, ctx, run, st, step)}

    async def _finish(self, tx: Tx, ctx, run: dict, st: dict, step: int) -> list[str]:
        tl = run["def"]
        if st["stability"] <= 0:
            await tx.execute("UPDATE timeline_runs SET status='failed', ending='tan_ra', step=?, state=?, finished_at=? WHERE id=?",
                             (step, json.dumps(st, ensure_ascii=False), now(), run["id"]))
            return ["Dòng thời gian tan rã — trở về tay trắng"]
        axis = max(st["axis"], key=lambda k: st["axis"][k])
        end = tl["endings"][axis]
        quest_ok = st["res"][tl["quest"]["res"]] >= tl["quest"]["qty"]
        stones = 2000 * (tl["realm_req"] + 1) ** 2 * (100 + 5 * sum(st["res"])) // 100
        rewards = [{"type": "currency", "key": "linh_thach", "amount": str(stones * 3 // 2 if quest_ok else stones)},
                   {"type": "item", "key": end["relic"], "qty": 1}]
        if quest_ok:
            rewards.append({"type": "item", "key": tl["token"], "qty": 1})
        lines = [f"Kết cục: **{end['name']}**" + (" · nhiệm vụ bản địa hoàn thành" if quest_ok else "")]
        lines += await self.game.rewards.grant(tx, ctx.pid, rewards, source=f"timeline:{tl['id']}", idem_key=f"timeline:{run['id']}")
        await tx.execute("UPDATE timeline_runs SET status='done', ending=?, step=?, state=?, finished_at=? WHERE id=?",
                         (axis, step, json.dumps(st, ensure_ascii=False), now(), run["id"]))
        if not await tx.fetchval("SELECT 1 FROM timeline_runs WHERE timeline_id=? AND ending=? AND status='done' AND id<>?", (tl["id"], axis, run["id"])):
            await self.game.heaven.record(tx, "thoi_khong", f"{ctx.player['dao_hieu']} mở kết cục {end['name']} ({tl['name']})", ctx.pid)
        await tx.emit("TIMELINE_FINISHED", {"player_id": ctx.pid, "timeline": tl["id"], "ending": axis})
        return lines

    async def abandon(self, uid: int) -> str:
        async with self.db.tx() as tx:
            run = await self.active(tx, uid)
            if not run:
                raise GameError("Không ở trong dòng thời gian nào.")
            await tx.execute("UPDATE timeline_runs SET status='failed', ending='roi_di', finished_at=? WHERE id=?", (now(), run["id"]))
            return f"Rời **{run['def']['name']}**, không nhận thưởng"
