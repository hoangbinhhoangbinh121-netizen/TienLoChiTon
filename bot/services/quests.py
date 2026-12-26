"""Quest & Achievement Service — tiến độ tự cập nhật qua Event Bus (không cần command đồng bộ)."""
from __future__ import annotations

import json

from ..core.clock import now, period_key
from ..core.db import Tx
from ..core.errors import AlreadyClaimed, GameError
from ..core.events import Event, QUEST_COMPLETED
from .base import Service

CATEGORY_NAMES = {"tan_thu": "Tân thủ", "hang_ngay": "Hằng ngày", "hang_tuan": "Hằng tuần", "hang_thang": "Hằng tháng",
                  "cot_truyen": "Cốt truyện", "nghe_nghiep": "Nghề nghiệp", "tong_mon": "Tông môn", "npc": "NPC",
                  "dai_dao": "Đại đạo", "noi_canh": "Nội cảnh", "the_gioi": "Thế giới", "van_dao": "Vạn đạo", "an": "Thành tựu ẩn"}


def match(flt: dict, payload: dict) -> bool:
    for k, v in flt.items():
        if k == "realm_gte":
            if payload.get("realm", -1) < v:
                return False
        elif k == "min_favor":
            if payload.get("favor", 0) < v:
                return False
        elif payload.get(k) != v:
            return False
    return True


class QuestService(Service):
    async def sync_definitions(self) -> None:
        async with self.db.tx() as tx:
            for q in self.reg.quests.values():
                await tx.execute("INSERT INTO quests(quest_id, category, data) VALUES (?,?,?) ON CONFLICT(quest_id) DO UPDATE SET "
                                 "category=excluded.category, data=excluded.data", (q["id"], q["category"], json.dumps(q, ensure_ascii=False)))
            for a in self.reg.achievements.values():
                await tx.execute("INSERT INTO achievements(achievement_id, data) VALUES (?,?) ON CONFLICT(achievement_id) DO UPDATE SET "
                                 "data=excluded.data", (a["id"], json.dumps(a, ensure_ascii=False)))

    async def _prereq_done(self, q, pid: int, quest: dict) -> bool:
        prev = quest.get("prev")
        if not prev:
            return True
        st = await q.fetchval("SELECT status FROM player_quests WHERE player_id=? AND quest_id=? AND period_key='once'", (pid, prev))
        return st in ("completed", "claimed")

    async def on_event(self, tx: Tx, ev: Event) -> None:
        pid = ev.player_id
        if not pid or not await tx.fetchval("SELECT 1 FROM players WHERE player_id=?", (pid,)):
            return
        for quest in self.reg.quests.values():
            objs = quest["objectives"]
            if not any(o["event"] == ev.type for o in objs):
                continue
            pk = period_key(quest.get("period"))
            row = await tx.fetchone("SELECT * FROM player_quests WHERE player_id=? AND quest_id=? AND period_key=?", (pid, quest["id"], pk))
            if row and row["status"] != "active":
                continue
            if not await self._prereq_done(tx, pid, quest):
                continue
            prog = json.loads(row["progress"]) if row else [0] * len(objs)
            changed = False
            for i, o in enumerate(objs):
                if o["event"] == ev.type and match(o["filter"], ev.payload) and prog[i] < o["count"]:
                    prog[i] = min(o["count"], prog[i] + int(ev.payload.get("count", 1) if ev.type == "ITEM_ACQUIRED" else 1))
                    changed = True
            if not changed:
                continue
            done = all(prog[i] >= o["count"] for i, o in enumerate(objs))
            status = "completed" if done else "active"
            await tx.execute("INSERT INTO player_quests(player_id, quest_id, period_key, progress, status, updated_at) VALUES (?,?,?,?,?,?) "
                             "ON CONFLICT(player_id, quest_id, period_key) DO UPDATE SET progress=excluded.progress, status=excluded.status, "
                             "updated_at=excluded.updated_at", (pid, quest["id"], pk, json.dumps(prog), status, now()))
            if done:
                await tx.emit(QUEST_COMPLETED, {"player_id": pid, "quest": quest["id"], "period": pk})

    async def board(self, pid: int, category: str | None = None) -> list[dict]:
        out = []
        for quest in self.reg.quests.values():
            if category and quest["category"] != category:
                continue
            pk = period_key(quest.get("period"))
            row = await self.db.fetchone("SELECT * FROM player_quests WHERE player_id=? AND quest_id=? AND period_key=?", (pid, quest["id"], pk))
            status = row["status"] if row else "active"
            prog = json.loads(row["progress"]) if row else [0] * len(quest["objectives"])
            if quest.get("hidden") and status == "active":
                continue
            if not await self._prereq_done(self.db, pid, quest) and status == "active":
                continue
            if quest["category"] in ("tan_thu", "cot_truyen") and status == "claimed" and category is None:
                continue
            out.append({"quest": quest, "status": status, "progress": prog, "period": pk})
        return out

    async def claim(self, pid: int, quest_id: str) -> list[str]:
        quest = self.reg.quests.get(quest_id)
        if not quest:
            raise GameError("Nhiệm vụ không tồn tại.")
        pk = period_key(quest.get("period"))
        async with self.db.tx() as tx:
            row = await tx.fetchone("SELECT status FROM player_quests WHERE player_id=? AND quest_id=? AND period_key=?", (pid, quest_id, pk))
            if not row or row["status"] == "active":
                raise GameError("Nhiệm vụ chưa hoàn thành.")
            if row["status"] == "claimed":
                raise AlreadyClaimed("Đã nhận thưởng nhiệm vụ này.")
            lines = await self.game.rewards.grant(tx, pid, quest["rewards"], source=f"quest:{quest_id}",
                                                  idem_key=f"quest:{quest_id}:{pk}:{pid}")
            await tx.execute("UPDATE player_quests SET status='claimed', updated_at=? WHERE player_id=? AND quest_id=? AND period_key=?",
                             (now(), pid, quest_id, pk))
            return lines

    async def claim_all(self, pid: int) -> list[str]:
        lines = []
        for entry in await self.board(pid):
            if entry["status"] == "completed":
                try:
                    lines += await self.claim(pid, entry["quest"]["id"])
                except AlreadyClaimed:
                    continue
                except GameError:
                    continue
        return lines

    # ---------------------------------------------------------------- thành tựu
    async def on_achievement_event(self, tx: Tx, ev: Event) -> None:
        pid = ev.player_id
        if not pid or not await tx.fetchval("SELECT 1 FROM players WHERE player_id=?", (pid,)):
            return
        relevant = [a for a in self.reg.achievements.values() if a["event"] == ev.type]
        if not relevant:
            return
        counts: dict[str, int] = {}
        for a in relevant:
            key = f"ach:{a['id']}"
            if await tx.fetchval("SELECT 1 FROM player_achievements WHERE player_id=? AND achievement_id=?", (pid, a["id"])):
                continue
            if not match(a["filter"], ev.payload):
                continue
            inc = int(ev.payload.get("count", 1)) if ev.type == "ITEM_ACQUIRED" else 1
            counts[key] = await self.counters.incr(tx, pid, key, inc)
            if counts[key] >= a["count"]:
                life = await tx.fetchval("SELECT life_no FROM players WHERE player_id=?", (pid,), 1)
                await tx.execute("INSERT OR IGNORE INTO player_achievements(player_id, achievement_id, obtained_at, life_no) VALUES (?,?,?,?)",
                                 (pid, a["id"], now(), life))
                try:
                    await self.game.rewards.grant(tx, pid, a["rewards"], source=f"achievement:{a['id']}", idem_key=f"ach:{a['id']}:{pid}")
                except AlreadyClaimed:
                    pass
                await tx.emit("ACHIEVEMENT_UNLOCKED", {"player_id": pid, "achievement": a["id"]})

    async def achievements(self, pid: int) -> tuple[list[dict], set[str]]:
        rows = await self.db.fetchall("SELECT achievement_id FROM player_achievements WHERE player_id=?", (pid,))
        got = {r[0] for r in rows}
        progress = {}
        for a in self.reg.achievements.values():
            progress[a["id"]] = await self.counters.get(self.db, pid, f"ach:{a['id']}")
        out = [{"def": a, "progress": progress[a["id"]], "done": a["id"] in got} for a in self.reg.achievements.values()
               if not a["hidden"] or a["id"] in got]
        return out, got
