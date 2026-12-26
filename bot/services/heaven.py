"""Thiên Đạo sống: quan sát hoạt động toàn thế giới → tự chỉnh 4 thiên luật trong biên cân bằng, ý chí theo kỷ nguyên,
thiên mệnh hằng ngày, công đức, người khai sáng đầu tiên, dị tượng và Đạo Giới Biên Niên Sử."""
from __future__ import annotations

import json
import random

from ..core import bignum
from ..core.clock import day_key, now
from ..core.db import Tx
from ..core.errors import GameError
from ..core.events import Event, WORLD_EVENT_STARTED
from .base import Service


class HeavenService(Service):
    def __init__(self, game):
        super().__init__(game)
        self.state = self._default()

    def _default(self) -> dict:
        return {"epoch": 1, "epoch_start": 0, "will": "tich_mich", "laws": {k: 100 for k in self.reg.heaven["laws"]}, "last_adjust": 0}

    # ---------------------------------------------------------------- trạng thái
    async def load_state(self) -> None:
        raw = await self.db.fetchval("SELECT value FROM world_state WHERE key='thien_dao'")
        if raw:
            self.state = self._default() | json.loads(raw)
            self.state["laws"] = {k: int(self.state["laws"].get(k, 100)) for k in self.reg.heaven["laws"]}
            return
        self.state = self._default() | {"epoch_start": now(), "last_adjust": now()}
        async with self.db.tx() as tx:
            await self._store(tx, self.state)
            await self._backfill(tx)

    async def _store(self, tx: Tx, st: dict) -> None:
        await self.game.ws.set(tx, "thien_dao", json.dumps(st, ensure_ascii=False))

    async def _backfill(self, tx: Tx) -> None:
        """Lần đầu lên V1.1.0: ghi công người đã khai sáng trước khi có Thiên Đạo (không phát thưởng lại)."""
        for r in await tx.fetchall("SELECT d.dao_id, d.player_id, p.dao_hieu FROM player_daos d JOIN players p USING(player_id) "
                                   "WHERE d.level>0 ORDER BY p.created_at"):
            await tx.execute("INSERT OR IGNORE INTO heaven_firsts VALUES ('dao',?,?,?,?)", (r["dao_id"], r["player_id"], r["dao_hieu"], now()))
        for r in await tx.fetchall("SELECT r.highest_realm, r.player_id, p.dao_hieu FROM player_realms r JOIN players p USING(player_id) "
                                   "ORDER BY r.highest_realm DESC, r.last_breakthrough_ts"):
            for i in range(1, r["highest_realm"] + 1):
                await tx.execute("INSERT OR IGNORE INTO heaven_firsts VALUES ('realm',?,?,?,?)", (str(i), r["player_id"], r["dao_hieu"], now()))

    def law(self, key: str) -> float:
        return self.state["laws"][key] / 100

    def will(self) -> dict:
        return self.reg.heaven["wills"][self.state["will"]]

    def _law_of(self, event: str) -> str | None:
        return next((k for k, d in self.reg.heaven["laws"].items() if event in d["events"]), None)

    # ---------------------------------------------------------------- quan sát
    async def on_event(self, tx: Tx, ev: Event) -> None:
        law = self._law_of(ev.type)
        if law:
            await tx.execute("INSERT INTO heaven_metrics(law, value, epoch_value) VALUES (?,1,1) ON CONFLICT(law) DO UPDATE SET "
                             "value=value+1, epoch_value=epoch_value+1", (law,))
        pid = ev.player_id
        if not pid:
            return
        ids = [d["id"] for d in self.reg.heaven["destinies"] if d["event"] == ev.type]
        if ids:
            r = await tx.fetchone(f"SELECT * FROM heaven_quests WHERE user_id=? AND day_key=? AND status='active' AND destiny IN "
                                  f"({','.join('?' * len(ids))})", (pid, day_key(), *ids))
            if r:
                p = min(r["target"], r["progress"] + 1)
                await tx.execute("UPDATE heaven_quests SET progress=?, status=? WHERE id=?", (p, "done" if p >= r["target"] else "active", r["id"]))
        if ev.type == "DAO_AWAKENED":
            await self._first(tx, pid, "dao", ev.payload["dao"], "first_dao")
        elif ev.type == "REALM_ADVANCED" and ev.payload.get("major"):
            await self._first(tx, pid, "realm", str(ev.payload["realm"]), "first_realm")

    async def _first(self, tx: Tx, pid: int, kind: str, key: str, contrib: str) -> None:
        name = await tx.fetchval("SELECT dao_hieu FROM players WHERE player_id=?", (pid,))
        if not name:
            return
        c = await tx.execute("INSERT OR IGNORE INTO heaven_firsts VALUES (?,?,?,?,?)", (kind, key, pid, name, now()))
        if c.rowcount == 0:
            return
        ctx = await self.game.players.load(pid, tx)
        await self.contribute(tx, ctx, self.reg.heaven["contribution"][contrib])
        if kind == "dao":
            await self.record(tx, "khai_dao", f"{name} đầu tiên lĩnh ngộ {self.reg.daos[key]['name']}", pid)
            await self.game.karma.add(tx, pid, "khai_sang", "dao", key, 10)
        else:
            await self.omen(tx, f"{name} đầu tiên đặt chân {self.reg.realm(int(key))['name']}", pid)

    async def contribute(self, tx: Tx, ctx, points: int) -> int:
        points = int(points * (1 + self.game.professions.level(ctx, "thien_luat_su") / 100))
        await tx.execute("INSERT INTO heaven_contrib(user_id, epoch, points) VALUES (?,?,?) ON CONFLICT(user_id, epoch) DO UPDATE SET "
                         "points=points+excluded.points", (ctx.pid, self.state["epoch"], points))
        return points

    # ---------------------------------------------------------------- biên niên sử & dị tượng
    async def record(self, tx: Tx, kind: str, text: str, uid: int | None = None, **data) -> None:
        await tx.execute("INSERT INTO chronicle(kind, text, user_id, epoch, data, ts) VALUES (?,?,?,?,?,?)",
                         (kind, text, uid, self.state["epoch"], json.dumps(data, ensure_ascii=False), now()))

    async def omen(self, tx: Tx, text: str, uid: int | None = None) -> None:
        """Dị tượng: ghi sử + linh khí toàn thế giới tăng một thời gian (không chồng nhiều dị tượng)."""
        cfg = self.reg.heaven
        n = await tx.fetchval("SELECT COUNT(*) FROM chronicle WHERE kind='di_tuong'", (), 0)
        await self.record(tx, "di_tuong", text, uid, gif=n % cfg["omen_gifs"])
        ev = self.reg.world_events[cfg["omen_event"]]
        if not await tx.fetchval("SELECT 1 FROM world_events WHERE event_key=? AND end_ts>?", (ev["id"], now())):
            c = await tx.execute("INSERT INTO world_events(event_key, region_id, start_ts, end_ts, data) VALUES (?,?,?,?,'{}')",
                                 (ev["id"], None, now(), now() + ev["hours"] * 3600))
            await tx.emit(WORLD_EVENT_STARTED, {"event": ev["id"], "region": None, "id": c.lastrowid})

    async def history(self, kind: str | None = None, limit: int = 100) -> list[dict]:
        rows = await self.db.fetchall("SELECT * FROM chronicle WHERE (? IS NULL OR kind=?) ORDER BY id DESC LIMIT ?", (kind, kind, limit))
        return [dict(r) | {"data": json.loads(r["data"])} for r in rows]

    # ---------------------------------------------------------------- tự điều chỉnh
    async def tick(self, force: bool = False) -> dict:
        """Gọi định kỳ. Chỉnh luật mỗi `adjust_hours`; hết `epoch_days` thì chuyển kỷ nguyên."""
        cfg, t = self.reg.heaven, now()
        out = {"adjusted": False, "epoch": False}
        async with self.db.tx() as tx:
            st = json.loads(json.dumps(self.state))
            if force or t - st["last_adjust"] >= cfg["adjust_hours"] * 3600:
                rows = {r["law"]: r["value"] for r in await tx.fetchall("SELECT law, value FROM heaven_metrics")}
                total = sum(rows.values())
                for k, d in cfg["laws"].items():
                    v = st["laws"][k]
                    if total < cfg["min_events"]:
                        v += (v < 100) - (v > 100)
                    else:
                        ratio = rows.get(k, 0) / total / d["share"]
                        v += -1 if ratio > 1.25 else 1 if ratio < 0.75 else 0
                    st["laws"][k] = max(cfg["law_min"], min(cfg["law_max"], v))
                await tx.execute("UPDATE heaven_metrics SET value=value/2")
                await tx.execute("DELETE FROM usage_limits WHERE ts<?", (t - 40 * 86400,))
                st["last_adjust"] = t
                out["adjusted"] = True
            if t - st["epoch_start"] >= cfg["epoch_days"] * 86400:
                await self._new_epoch(tx, st, t)
                out["epoch"] = True
            await self.game.karma.sweep_promises(tx)
            await self._store(tx, st)
        self.state = st  # chỉ áp dụng sau khi commit thành công
        return out

    async def _new_epoch(self, tx: Tx, st: dict, t: int) -> None:
        cfg, old = self.reg.heaven, st["epoch"]
        ranks = await tx.fetchall("SELECT user_id, points FROM heaven_contrib WHERE epoch=? AND points>0 ORDER BY points DESC, user_id LIMIT 10", (old,))
        for i, r in enumerate(ranks, 1):
            rw = next(x["rewards"] for x in cfg["ranking_rewards"] if i <= x["top"])
            await self.game.mail.send(tx, recipient=r["user_id"], title=f"Công đức kỷ nguyên {old} · hạng {i}",
                                      body=f"Công đức: **{r['points']}**", attachments=rw)
        rows = {r["law"]: r["epoch_value"] for r in await tx.fetchall("SELECT law, epoch_value FROM heaven_metrics")}
        total = sum(rows.values())
        st["will"] = max(cfg["laws"], key=lambda k: rows.get(k, 0) / total / cfg["laws"][k]["share"]) if total >= cfg["min_events"] else "tich_mich"
        st["epoch"], st["epoch_start"] = old + 1, t
        await tx.execute("UPDATE heaven_metrics SET epoch_value=0")
        await self.record(tx, "ky_nguyen", f"Kỷ nguyên {old} khép lại · ý chí Thiên Đạo: {cfg['wills'][st['will']]['name']}")

    # ---------------------------------------------------------------- thiên mệnh
    async def destiny(self, q, uid: int) -> dict | None:
        r = await q.fetchone("SELECT * FROM heaven_quests WHERE user_id=? AND day_key=?", (uid, day_key()))
        if not r:
            return None
        return dict(r) | {"def": next(d for d in self.reg.heaven["destinies"] if d["id"] == r["destiny"])}

    async def take_destiny(self, uid: int, rng: random.Random | None = None) -> str:
        """Thiên Đạo ưu tiên giao việc thuộc luật đang thiếu người theo (luật đang cao)."""
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            if await self.destiny(tx, uid):
                raise GameError("Hôm nay đã nhận thiên mệnh.")
            ds = [d for d in self.reg.heaven["destinies"] if ctx.realm_idx <= d.get("max_realm", 99)]
            d = rng.choices(ds, weights=[max(1, self.state["laws"][x["law"]] - 85) for x in ds])[0]
            await tx.execute("INSERT INTO heaven_quests(user_id, day_key, destiny, target, created_at) VALUES (?,?,?,?,?)",
                             (uid, day_key(), d["id"], d["count"], now()))
            return f"Thiên mệnh: **{d['name']}** (0/{d['count']})"

    async def claim_destiny(self, uid: int) -> list[str]:
        cfg = self.reg.heaven
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(uid, tx)
            d = await self.destiny(tx, uid)
            if not d:
                raise GameError("Chưa nhận thiên mệnh hôm nay.")
            if d["status"] != "done":
                raise GameError("Đã nhận thưởng thiên mệnh." if d["status"] == "claimed" else f"Thiên mệnh {d['progress']}/{d['target']}.")
            luck = ctx.extra.get("luck", 0)
            mult = 100 + 2 * self.game.professions.level(ctx, "menh_van_su") + 4 * luck
            stones = int(cfg["destiny_rewards"]["stone_base"] * (ctx.realm_idx + 1) ** 2 * max(50, mult) / 100)
            rewards = [{"type": "currency", "key": "linh_thach", "amount": bignum.to_str(stones)}] + cfg["destiny_rewards"]["items"]
            lines = await self.game.rewards.grant(tx, uid, rewards, source="thien_menh", idem_key=f"destiny:{d['id']}")
            await tx.execute("UPDATE heaven_quests SET status='claimed' WHERE id=?", (d["id"],))
            pts = await self.contribute(tx, ctx, cfg["contribution"]["destiny"])
            await tx.emit("DESTINY_COMPLETED", {"player_id": uid, "destiny": d["destiny"]})
            return lines + [f"Công đức +{pts}"]

    async def ranking(self, limit: int = 10) -> list[dict]:
        rows = await self.db.fetchall(
            "SELECT c.user_id, c.points, COALESCE(p.dao_hieu, (SELECT dao_hieu FROM player_past_lives l WHERE l.user_id=c.user_id "
            "ORDER BY life_no DESC LIMIT 1), '—') AS name FROM heaven_contrib c LEFT JOIN players p ON p.player_id=c.user_id "
            "WHERE c.epoch=? AND c.points>0 ORDER BY c.points DESC, c.user_id LIMIT ?", (self.state["epoch"], limit))
        return [dict(r) for r in rows]

    async def firsts(self) -> dict[str, int]:
        return {r[0]: r[1] for r in await self.db.fetchall("SELECT kind, COUNT(*) FROM heaven_firsts GROUP BY kind")}
