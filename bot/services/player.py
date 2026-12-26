"""Player Service: nhập đạo, nạp ngữ cảnh người chơi (PlayerCtx), hồ sơ."""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field

from ..core import bignum
from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError, NotRegistered
from ..core.events import PLAYER_CREATED, REGION_DISCOVERED
from ..core.text import normalize, valid_name
from .base import Service


@dataclass
class PlayerCtx:
    pid: int
    player: dict
    stats: dict
    realm: dict
    cult: dict
    talents: dict
    seed: dict
    daos: list[dict]
    techniques: list[dict]
    skills: list[dict]
    artifacts: list[dict]
    beasts: list[dict]
    inner: dict
    buildings: dict[str, int]
    professions: dict[str, dict]
    buffs: list[dict]
    titles: list[str]
    meridians: list[dict]
    sect: dict | None
    regions_discovered: int
    dao_qua: int
    fragments_combined: int
    extra: dict = field(default_factory=dict)

    @property
    def realm_idx(self) -> int:
        return self.realm["realm_idx"]

    @property
    def sub_stage(self) -> int:
        return self.realm["sub_stage"]

    @property
    def tu_vi(self) -> int:
        return bignum.to_int(self.cult["tu_vi"])

    @property
    def main_technique(self) -> dict | None:
        return next((t for t in self.techniques if t["is_main"]), None)

    @property
    def main_dao(self) -> dict | None:
        return next((d for d in self.daos if d["is_main"]), None)

    @property
    def active_beast(self) -> dict | None:
        return next((b for b in self.beasts if b["active"]), None)

    def buff_pct(self, key: str) -> int:
        vals = [b["pct"] for b in self.buffs if b["buff_key"] == key]
        return max(vals) if vals else 0


class PlayerService(Service):
    async def exists(self, pid: int, q=None) -> bool:
        q = q or self.db
        return bool(await q.fetchval("SELECT 1 FROM players WHERE player_id=?", (pid,)))

    async def require(self, pid: int, q=None) -> None:
        if not await self.exists(pid, q):
            raise NotRegistered()

    def start_regions(self) -> list[dict]:
        return [r for r in self.reg.region_list if r["layer"] == 0 and r["unlock"]["realm"] == 0]

    def roll_root(self, rng: random.Random, origin: str) -> tuple[str, int]:
        roots, weights = self.root_weights(origin)
        root = rng.choices(roots, weights=weights)[0]
        oa = self.reg.odds["aptitude"]
        purity = rng.randint(*oa["purity"]) + (oa["special_purity_bonus"] if root["special"] else 0)
        return root["id"], min(100, purity)

    def root_weights(self, origin: str | None) -> tuple[list[dict], list[float]]:
        """Trọng số linh căn khi khai mở (theo xuất thân) — dùng chung cho việc quay và bảng ?tuchat."""
        oa = self.reg.odds["aptitude"]
        roots = list(self.reg.roots.values())
        boost = oa["special_origin_mult"] if origin in oa["special_origins"] else 1
        return roots, [r["weight"] * (boost if r["special"] else 1) for r in roots]

    def body_weights(self, origin: str | None) -> tuple[list[dict], list[float]]:
        ob = self.reg.odds["aptitude"]["body_origin_bonus"].get(origin or "", {})
        bodies = [b for b in self.reg.bodies.values() if b["tier"] <= 1]
        return bodies, [b["weight"] * (ob.get("mult", 1) if b["tier"] == ob.get("tier") else 1) for b in bodies]

    def roll_body(self, rng: random.Random, origin: str) -> str:
        bodies, weights = self.body_weights(origin)
        return rng.choices(bodies, weights=weights)[0]["id"]

    async def create(self, pid: int, dao_hieu: str, origin: str, region: str, orientation: str,
                     guild_id: int | None = None, rng: random.Random | None = None, tx: Tx | None = None) -> dict:
        rng = rng or random.Random()
        dao_hieu = " ".join(dao_hieu.split())
        if not valid_name(dao_hieu):
            raise GameError("Đạo hiệu không hợp lệ (2–24 ký tự chữ/số/khoảng trắng).")
        if origin not in self.reg.origins:
            raise GameError("Xuất thân không hợp lệ.")
        if orientation not in self.reg.orientations:
            raise GameError("Thiên hướng không hợp lệ.")
        if region not in {r["id"] for r in self.start_regions()}:
            raise GameError("Khu vực khởi đầu không hợp lệ.")
        if tx is None:
            async with self.db.tx() as t:
                return await self._create(t, pid, dao_hieu, origin, region, orientation, guild_id, rng)
        return await self._create(tx, pid, dao_hieu, origin, region, orientation, guild_id, rng)

    async def _create(self, tx: Tx, pid, dao_hieu, origin, region, orientation, guild_id, rng) -> dict:
        if await tx.fetchval("SELECT 1 FROM players WHERE player_id=?", (pid,)):
            raise GameError("Đạo hữu đã nhập đạo rồi.")
        if await tx.fetchval("SELECT 1 FROM players WHERE dao_hieu_norm=?", (normalize(dao_hieu),)):
            raise GameError("Đạo hiệu này đã có người sử dụng.")
        t = now()
        await tx.execute("INSERT OR IGNORE INTO accounts(user_id, first_seen) VALUES (?,?)", (pid, t))
        acc = await tx.fetchone("SELECT * FROM accounts WHERE user_id=?", (pid,))
        life_no = acc["lives"] + 1
        await tx.execute("UPDATE accounts SET lives=? WHERE user_id=?", (life_no, pid))
        inheritance = await self._inheritance(tx, pid)
        await tx.execute(
            "INSERT INTO players(player_id, dao_hieu, dao_hieu_norm, origin, orientation, start_region, current_region, "
            "life_no, karma, created_at, last_active, home_guild, inheritance) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (pid, dao_hieu, normalize(dao_hieu), origin, orientation, region, region, life_no,
             inheritance.get("karma", 0), t, t, guild_id, json.dumps(inheritance, ensure_ascii=False)))
        o = self.reg.origins[origin]
        base = {"linh_luc": 50, "than_hon": 10, "the_chat": 10, "ngo_tinh": 5, "khi_van": 5, "dao_tam": 10}
        for k, v in {**o["bonus"]}.items():
            base[k] = base.get(k, 0) + v
        for k, v in o["penalty"].items():
            base[k] = max(1, base.get(k, 0) + v)
        await tx.execute(
            "INSERT INTO player_stats(player_id, linh_luc, than_hon, the_chat, ngo_tinh, khi_van, dao_tam, fatigue_ts) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (pid, base["linh_luc"], base["than_hon"], base["the_chat"], base["ngo_tinh"], base["khi_van"], base["dao_tam"], t))
        await tx.execute("INSERT INTO player_realms(player_id) VALUES (?)", (pid,))
        await tx.execute("INSERT INTO player_cultivation(player_id) VALUES (?)", (pid,))
        root, purity = self.roll_root(rng, origin)
        body = self.roll_body(rng, origin)
        await tx.execute("INSERT INTO player_talents(player_id, root_id, root_purity, body_id, last_change_ts, history) VALUES (?,?,?,?,?,?)",
                         (pid, root, purity, body, t, json.dumps([{"ts": t, "event": "Khai mở linh căn"}], ensure_ascii=False)))
        branches = {b["id"]: 0 for b in self.reg.dao_seed["branches"]}
        await tx.execute("INSERT INTO player_dao_seeds(player_id, name, branches, history) VALUES (?,?,?,?)",
                         (pid, f"{dao_hieu} Đạo Chủng", json.dumps(branches),
                          json.dumps([{"ts": t, "event": "Bản mệnh đạo chủng hình thành"}], ensure_ascii=False)))
        await tx.execute("INSERT INTO inner_worlds(player_id, last_harvest_ts) VALUES (?,?)", (pid, t))
        await tx.executemany("INSERT INTO player_meridians(player_id, meridian_idx) VALUES (?,?)",
                             [(pid, m["idx"]) for m in self.reg.meridians])
        els = self.reg.roots[root]["elements"]
        techs = sorted(self.reg.techniques.values(), key=lambda x: (x["grade"], x["special"]))
        start_tech = next((x for x in techs if x["element"] in els and not x["special"]), techs[0])
        await tx.execute("INSERT INTO player_techniques(player_id, technique_id, is_main, learned_at) VALUES (?,?,1,?)",
                         (pid, start_tech["id"], t))
        sks = sorted(self.reg.skills.values(), key=lambda x: x["grade"])
        start_skill = next((s for s in sks if s["element"] in els and s["kind"] == "damage"), sks[0])
        await tx.execute("INSERT INTO player_skills(player_id, skill_id, slot) VALUES (?,?,0)", (pid, start_skill["id"]))
        await self.cur.add(tx, pid, "linh_thach", 500)
        for cur, amt in inheritance.get("currencies", {}).items():
            await self.cur.add(tx, pid, cur, bignum.to_int(amt))
        if inheritance.get("artifact"):
            await tx.execute("UPDATE item_instances SET owner_id=?, inheritable=0 WHERE instance_id=?", (pid, inheritance["artifact"]))
        if inheritance.get("technique") and inheritance["technique"] != start_tech["id"]:
            await tx.execute("INSERT OR IGNORE INTO player_techniques(player_id, technique_id, learned_at) VALUES (?,?,?)",
                             (pid, inheritance["technique"], t))
        for title in inheritance.get("titles", []):
            await tx.execute("INSERT OR IGNORE INTO player_titles(player_id, title_id, obtained_at) VALUES (?,?,?)", (pid, title, t))
        await tx.execute("INSERT INTO player_regions(player_id, region_id, discovered_at) VALUES (?,?,?)", (pid, region, t))
        starter = self.reg.rewards_config["welfare"].get("starter_kit")
        if starter and not await self.game.rewards.already(tx, f"starter:{pid}"):  # một lần mỗi tài khoản
            await self.game.rewards.grant(tx, pid, starter, source="starter_kit", idem_key=f"starter:{pid}")
        if inheritance:
            await tx.emit("REINCARNATED", {"player_id": pid, "life_no": life_no, "past": inheritance.get("past_name")})
        await tx.emit(PLAYER_CREATED, {"player_id": pid, "origin": origin, "life_no": life_no})
        await tx.emit(REGION_DISCOVERED, {"player_id": pid, "region": region})
        return {"root": root, "purity": purity, "body": body, "technique": start_tech["id"], "skill": start_skill["id"],
                "life_no": life_no, "inheritance": inheritance}

    async def _inheritance(self, tx: Tx, pid: int) -> dict:
        row = await tx.fetchone("SELECT * FROM player_past_lives WHERE user_id=? ORDER BY life_no DESC LIMIT 1", (pid,))
        if not row:
            return {}
        snap = json.loads(row["snapshot"])
        return snap.get("carry", {})

    # ------------------------------------------------------------------ nạp ngữ cảnh
    async def load(self, pid: int, q=None) -> PlayerCtx:
        q = q or self.db
        p = await q.fetchone("SELECT * FROM players WHERE player_id=?", (pid,))
        if not p:
            raise NotRegistered()
        one = lambda sql: q.fetchone(sql, (pid,))
        allr = lambda sql: q.fetchall(sql, (pid,))
        stats = dict(await one("SELECT * FROM player_stats WHERE player_id=?"))
        realm = dict(await one("SELECT * FROM player_realms WHERE player_id=?"))
        realm["trials_done"] = json.loads(realm["trials_done"])
        cult = dict(await one("SELECT * FROM player_cultivation WHERE player_id=?"))
        talents = dict(await one("SELECT * FROM player_talents WHERE player_id=?"))
        seed = dict(await one("SELECT * FROM player_dao_seeds WHERE player_id=?"))
        seed["branches"] = json.loads(seed["branches"])
        daos = [dict(r) for r in await allr("SELECT * FROM player_daos WHERE player_id=? ORDER BY is_main DESC, level DESC")]
        techs = [dict(r) for r in await allr("SELECT * FROM player_techniques WHERE player_id=? ORDER BY is_main DESC, learned_at")]
        skills = [dict(r) for r in await allr("SELECT * FROM player_skills WHERE player_id=? ORDER BY slot IS NULL, slot")]
        arts = [dict(r) for r in await allr(
            "SELECT a.slot, i.* FROM player_artifacts a JOIN item_instances i ON i.instance_id=a.instance_id WHERE a.player_id=?")]
        beasts = [dict(r) for r in await allr("SELECT * FROM player_beasts WHERE player_id=? ORDER BY active DESC, level DESC")]
        inner = dict(await one("SELECT * FROM inner_worlds WHERE player_id=?"))
        buildings = {r["building_id"]: r["level"] for r in await allr("SELECT * FROM inner_world_buildings WHERE player_id=?")}
        profs = {r["profession_id"]: dict(r) for r in await allr("SELECT * FROM player_professions WHERE player_id=?")}
        buffs = [dict(r) for r in await q.fetchall("SELECT * FROM player_buffs WHERE player_id=? AND expires_at>?", (pid, now()))]
        titles = [r[0] for r in await allr("SELECT title_id FROM player_titles WHERE player_id=?")]
        mer = [dict(r) for r in await allr("SELECT * FROM player_meridians WHERE player_id=? ORDER BY meridian_idx")]
        sect = await one("SELECT m.*, s.name, s.linh_mach, s.level AS sect_level, s.buildings FROM sect_members m "
                         "JOIN sects s ON s.sect_id=m.sect_id WHERE m.player_id=? AND s.disbanded=0")
        regions = await q.fetchval("SELECT COUNT(*) FROM player_regions WHERE player_id=?", (pid,), 0)
        dao_qua = await q.fetchval("SELECT COALESCE(SUM(dao_qua),0) FROM player_past_lives WHERE user_id=?", (pid,), 0)
        comb = await q.fetchval("SELECT COALESCE(SUM(combined_total),0) FROM player_dao_fragments WHERE player_id=?", (pid,), 0)
        ctx = PlayerCtx(pid, dict(p), stats, realm, cult, talents, seed, daos, techs, skills, arts, beasts, inner, buildings,
                         profs, buffs, titles, mer, dict(sect) if sect else None, regions, dao_qua, comb)
        ctx.extra = await self.game.load_extra(ctx, q)
        return ctx

    async def touch(self, tx: Tx, pid: int) -> None:
        await tx.execute("UPDATE players SET last_active=? WHERE player_id=?", (now(), pid))

    async def set_title(self, pid: int, title_id: str | None) -> None:
        async with self.db.tx() as tx:
            if title_id and not await tx.fetchval("SELECT 1 FROM player_titles WHERE player_id=? AND title_id=?", (pid, title_id)):
                raise GameError("Đạo hữu chưa sở hữu danh hiệu này.")
            await tx.execute("UPDATE players SET active_title=? WHERE player_id=?", (title_id, pid))

    async def update_settings(self, pid: int, **kw) -> dict:
        async with self.db.tx() as tx:
            s = json.loads(await tx.fetchval("SELECT settings FROM players WHERE player_id=?", (pid,), "{}"))
            s.update(kw)
            await tx.execute("UPDATE players SET settings=? WHERE player_id=?", (json.dumps(s), pid))
            return s
