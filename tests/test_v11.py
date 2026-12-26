"""V1.1.0 Vạn Vật Khai Đạo: linh vật, Thiên Đạo, sáng đạo, đạo thống, dòng thời gian, nhân quả, Đạo Tàng, nghề mới, nâng cấp DB."""
from __future__ import annotations

import json
import logging
import random
import re
import sqlite3

import discord
import pytest

from bot.core.errors import GameError
from bot.services.game import Game
from bot.ui import vandao as uv

from .conftest import ROOT, make_config, new_player
from .fakes import FakeInteraction, FakeUser

KEYS = ["linhvat", "thiendao", "bienniensu", "sangdao", "sangtaocanhgioi", "daothong", "thoikhong", "nhanqua", "catnhanqua", "daotang"]


class Fixed(random.Random):
    """RNG cho kết quả cố định: hi=True → tỉ lệ luôn thất bại; hi=False → luôn thành công."""

    def __init__(self, hi):
        super().__init__(1)
        self.hi = hi

    def randint(self, a, b):
        return b if self.hi else a

    def random(self):
        return 0.999 if self.hi else 0.0


async def strong(game, pid=1, name="Lam Phong", realm=20):
    await new_player(game, pid, name, seed=pid)
    async with game.db.tx() as tx:
        for cur in game.reg.currencies:
            await game.currency.add(tx, pid, cur, 10**8)
        await tx.execute("UPDATE player_realms SET realm_idx=?, highest_realm=?, limit_breaks=2 WHERE player_id=?", (realm, realm, pid))
        await tx.execute("UPDATE player_stats SET cam_ngo=5000, the_chat=5000, than_hon=5000, khi_van=5000, ngo_tinh=5000, dao_tam=5000, linh_luc=90000 "
                         "WHERE player_id=?", (pid,))
        await tx.execute("UPDATE player_cultivation SET tu_vi=? WHERE player_id=?", ("9" * 60, pid))
        for i, d in enumerate(list(game.reg.daos)[:6]):
            await tx.execute("INSERT INTO player_daos(player_id, dao_id, level, is_main) VALUES (?,?,5,?) ON CONFLICT(player_id, dao_id) DO UPDATE SET level=5, is_main=excluded.is_main",
                             (pid, d, int(i == 0)))
        await tx.execute("UPDATE player_techniques SET stage=2 WHERE player_id=?", (pid,))
        for it in ("khai_linh_tinh_hoa", "nhan_qua_thach", "ngo_dao_thach", "core_linh_thach_2", "core_cong_phap_0"):
            await game.inventory.add(tx, pid, it, 200)
        for it in [i for i in game.reg.items.values() if i["category"] in ("dan_duoc", "linh_duoc")][:3]:
            await game.inventory.add(tx, pid, it["id"], 20)
    await game.bus.dispatch_pending()


# ---------------------------------------------------------------- dữ liệu
def test_events_in_data_are_emitted_by_source(game):
    src = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "bot").rglob("*.py"))
    r = game.reg
    used = {d["event"] for d in r.heaven["destinies"]} | {e for lw in r.heaven["laws"].values() for e in lw["events"]}
    used |= {g["event"] for g in r.spirits["goals"]} | set(r.karma["events"])
    used |= {o["event"] for q in json.loads((ROOT / "data/quests.json").read_text(encoding="utf-8")) for o in q["objectives"] if q["category"] == "van_dao"}
    for ev in used:
        assert re.search(rf'emit\(\s*(?:"{ev}"|{ev}\b)', src), ev


def test_new_items_have_source_and_icon(game):
    drops, other = game.odds.item_sources(), game.odds.other_sources()
    new = [i for i in game.reg.items.values() if i["category"] in ("linh_vat", "di_vat", "dao_khi")]
    assert len(new) == 76
    for it in new:
        assert it["id"] in drops or other.get(it["id"]), it["id"]
        assert game.emoji.icons[game.emoji.resolve(it["emoji"])]["category"] == "item"


# ---------------------------------------------------------------- linh vật
async def test_spirit_full_path(game):
    await strong(game)
    sv = game.spirits
    before = await game.currency.get(game.db, 1, "linh_thach")
    await sv.adopt(1, "linh_thach", "linh_thach", random.Random(1))
    assert await game.currency.get(game.db, 1, "linh_thach") == before - 100000
    with pytest.raises(GameError):
        await sv.adopt(1, "linh_thach", "linh_thach")
    sid = (await sv.list(game.db, 1))[0]["id"]
    with pytest.raises(GameError):
        await sv.toggle_active(1, sid)  # Vô Linh chưa đồng hành được
    await sv.talk(1, sid)
    with pytest.raises(GameError):
        await sv.talk(1, sid)
    await sv.feed(1, sid, "core_linh_thach_2", 150)
    ess = await game.inventory.count(game.db, 1, "khai_linh_tinh_hoa")
    assert not (await sv.evolve(1, sid, Fixed(True)))["ok"]
    assert await game.inventory.count(game.db, 1, "khai_linh_tinh_hoa") == ess - 1
    base = game.stats.bonus_pct(await game.players.load(1))
    for stage in range(1, 7):
        assert (await sv.evolve(1, sid, Fixed(False)))["spirit"]["stage"] == stage
    with pytest.raises(GameError):
        await sv.evolve(1, sid)
    await sv.toggle_active(1, sid)
    after = game.stats.bonus_pct(await game.players.load(1))
    assert after["drop_pct"] == pytest.approx(base.get("drop_pct", 0) + 4.8)
    assert await game.db.fetchval("SELECT COUNT(*) FROM chronicle WHERE kind='di_tuong'") >= 1
    assert await game.db.fetchval("SELECT COUNT(*) FROM world_events WHERE event_key='di_tuong'") == 1


async def test_spirit_goal_by_events_and_cannot_touch_others(game):
    await strong(game)
    await strong(game, 2, "Van Hac")
    await game.spirits.adopt(1, "cong_phap", (await game.spirits.candidates(game.db, await game.players.load(1), "cong_phap"))[0][0])
    sid = (await game.spirits.list(game.db, 1))[0]["id"]
    async with game.db.tx() as tx:
        await tx.execute("UPDATE spirits SET stage=1, goal='che_tac', goal_progress=5 WHERE id=?", (sid,))
        await tx.emit("CRAFT_DONE", {"player_id": 1, "profession": "x"})
    await game.bus.dispatch_pending()
    sp = await game.spirits.get(game.db, 1, sid)
    assert sp["goals_done"] == 1 and sp["exp"] > 0 and sp["goal"] != "che_tac"
    for fn in (game.spirits.talk, game.spirits.evolve, game.spirits.toggle_active, game.spirits.release):
        with pytest.raises(GameError):
            await fn(2, sid)


# ---------------------------------------------------------------- Thiên Đạo
async def test_heaven_laws_adjust_within_bounds(game):
    async with game.db.tx() as tx:
        await tx.execute("INSERT INTO heaven_metrics VALUES ('tu_luyen', 100000000, 100000000)")
    for _ in range(15):
        await game.heaven.tick(force=True)
    laws = game.heaven.state["laws"]
    assert laws["tu_luyen"] == 90 and laws["roi_do"] == 110
    assert game.world.drop_modifier("thanh_van_tran") == pytest.approx(1.1)
    await new_player(game)
    assert game.stats.cultivation_factors(await game.players.load(1))["Thiên Đạo"] == pytest.approx(0.9)
    saved = dict(game.heaven.state)
    await game.heaven.load_state()
    assert game.heaven.state == saved


async def test_destiny_daily_and_epoch_reward(game):
    await strong(game)
    h = game.heaven
    await h.take_destiny(1)
    with pytest.raises(GameError):
        await h.take_destiny(1)
    with pytest.raises(GameError):
        await h.claim_destiny(1)
    d = await h.destiny(game.db, 1)
    async with game.db.tx() as tx:
        for _ in range(d["target"]):
            await tx.emit(d["def"]["event"], {"player_id": 1, "npc": "x"})
    await game.bus.dispatch_pending()
    await h.claim_destiny(1)
    with pytest.raises(GameError):
        await h.claim_destiny(1)
    assert (await h.ranking())[0]["points"] >= 10
    ep = h.state["epoch"]
    h.state["epoch_start"] -= 31 * 86400
    assert (await h.tick())["epoch"] and h.state["epoch"] == ep + 1
    assert not (await h.tick())["epoch"]
    assert await game.db.fetchval("SELECT COUNT(*) FROM mail WHERE recipient_id=1 AND title LIKE 'Công đức%'") == 1


async def test_first_enlighten_only_once(game):
    await strong(game)
    await strong(game, 2, "Van Hac")
    dao = list(game.reg.daos)[50]
    async with game.db.tx() as tx:
        await tx.emit("DAO_AWAKENED", {"player_id": 2, "dao": dao})
        await tx.emit("DAO_AWAKENED", {"player_id": 1, "dao": dao})
    await game.bus.dispatch_pending()
    rows = await game.db.fetchall("SELECT user_id FROM heaven_firsts WHERE kind='dao' AND key=?", (dao,))
    assert [r[0] for r in rows] == [2]


# ---------------------------------------------------------------- sáng đạo
async def make_realm(game, uid=1, name="Thanh Minh Canh"):
    c = game.creation
    await c.create(uid, name=name, dao_id=list(game.reg.daos)[0], direction="sat_phat", rule="cuong_bao", condition="khong", symbol="s03")
    for _ in range(20):
        async with game.db.tx() as tx:
            await tx.execute("UPDATE custom_realms SET last_research=0")
        await c.research(uid)
        if (await c.current_research(game.db, uid))["progress"] >= 100:
            break
    return (await c.current_research(game.db, uid))["id"]


async def test_creation_requirements(game):
    await new_player(game)
    with pytest.raises(GameError):
        await game.creation.create(1, name="Abc Canh", dao_id=list(game.reg.daos)[0], direction="sat_phat", rule="can_bang", condition="khong", symbol="s00")


async def test_creation_trial_inherit_and_balance(game, monkeypatch):
    await strong(game)
    await strong(game, 2, "Van Hac")
    c = game.creation
    with pytest.raises(GameError):
        await c.create(1, name=game.reg.realms[0]["name"], dao_id=list(game.reg.daos)[0], direction="sat_phat", rule="can_bang", condition="khong", symbol="s00")
    rid = await make_realm(game)
    with pytest.raises(GameError):
        await c.inherit(2, rid)  # chưa được công nhận
    real = game.combat.simulate

    def rigged(winner):
        def f(a, b, rng=None, max_rounds=30):
            r = real(a, b, rng, max_rounds)
            r.winner = winner
            return r
        return f
    monkeypatch.setattr(game.combat, "simulate", rigged(1))
    assert not (await c.trial(1))["ok"] and (await c.current_research(game.db, 1))["progress"] == 80
    async with game.db.tx() as tx:
        await tx.execute("UPDATE custom_realms SET progress=100")
    monkeypatch.setattr(game.combat, "simulate", rigged(0))
    assert (await c.trial(1))["ok"]
    await c.inherit(2, rid)
    for uid in (1, 2):
        async with game.db.tx() as tx:
            await tx.execute("UPDATE custom_realm_practice SET last_ts=0")
        await c.practice(uid)
        with pytest.raises(GameError):
            await c.practice(uid)
    b1 = c.bonus_of(await c.active(game.db, 1))
    assert (await game.players.load(1)).extra["bonus"]["atk"] >= b1["atk"] > 0
    for base in range(36):  # mọi tổ hợp đều nằm trong ngân sách cân bằng
        for d in game.reg.creation["directions"]:
            for r in game.reg.creation["rules"]:
                for cond in game.reg.creation["conditions"]:
                    assert sum(max(0, v) for v in c.power(base, list(game.reg.daos)[0], d["id"], r["id"], cond["id"]).values()) <= 26
    await c.toggle_open(1, rid)
    with pytest.raises(GameError):
        await c.toggle_open(2, rid)


# ---------------------------------------------------------------- đạo thống
async def test_doctrine_life_cycle_survives_reincarnation(game):
    await strong(game)
    await strong(game, 2, "Van Hac")
    await strong(game, 3, "Mac Tu")
    d = game.doctrines
    await d.found(1, "Thanh Dao", "Đạo tại tự nhiên, thuận theo trời đất")
    did = (await d.mine(game.db, 1))["id"]
    await d.join(2, did)
    await d.found(3, "Huyen Dao", "Nghịch thiên cải mệnh mới là đạo")
    with pytest.raises(GameError):
        await d.toggle_recruit(2)
    for _ in range(3):
        await d.debate_npc(2, Fixed(False))
    with pytest.raises(GameError):
        await d.debate_npc(2)
    with pytest.raises(GameError):
        await d.debate_player(1, 2)
    await d.debate_player(1, 3, random.Random(3))
    with pytest.raises(GameError):
        await d.debate_player(3, 1)
    tid = (await game.players.load(1)).techniques[0]["technique_id"]
    await d.submit_technique(1, tid)
    async with game.db.tx() as tx:
        await tx.execute("DELETE FROM player_techniques WHERE player_id=2")
    await d.learn_technique(2, tid)
    assert (await game.players.load(2)).extra["bonus"]["cultivation_pct"] > 0
    await d.set_heir(1, 2)
    await game.spirits.adopt(1, "linh_thach", "linh_thach")
    async with game.db.tx() as tx:
        await game.karma.add(tx, 1, "an_tinh", "npc", list(game.reg.npcs)[0], 40)
    await game.reincarnation.execute(1)  # luân hồi thật
    assert (await d.mine(game.db, 1))["role"] == "to_su" and len(await game.spirits.list(game.db, 1)) == 1
    assert len(await d.members(did)) == 2
    assert await game.db.fetchval("SELECT COUNT(*) FROM karma_seals WHERE user_id=1 AND status='open'") >= 1
    await new_player(game, 1, "Lam Phong Hai")
    kv = await game.karma.view(1)
    assert any(x["life_no"] < kv["life_no"] for x in kv["seals"])
    assert (await game.players.load(1)).extra["bonus"]["cultivation_pct"] > 0
    await d.leave(1)
    assert (await d.mine(game.db, 2))["role"] == "to_su"
    await d.leave(2)
    assert (await d.get(game.db, did))["status"] == "dormant"
    await d.join(2, did)
    assert (await d.mine(game.db, 2))["role"] == "to_su"


# ---------------------------------------------------------------- dòng thời gian
@pytest.mark.parametrize("axis,name", [(0, "thuan"), (1, "nghich"), (2, "trung")])
async def test_timeline_endings(game, axis, name):
    await strong(game)
    t = game.timelines
    for tid, tl in game.reg.timelines.items():
        async with game.db.tx() as tx:
            await tx.execute("DELETE FROM usage_limits")
        inv = {r["item_id"]: r["qty"] for r in await game.inventory.list(game.db, 1)}
        await t.start(1, tid)
        for s in range(5):
            res = await t.choose(1, s, axis, Fixed(False))
            with pytest.raises(GameError):
                await t.choose(1, s, axis)  # bấm lại nút cũ
        assert res["done"]
        now_inv = {r["item_id"]: r["qty"] for r in await game.inventory.list(game.db, 1)}
        gained = {k: v - inv.get(k, 0) for k, v in now_inv.items() if v != inv.get(k, 0)}
        assert gained.pop(tl["endings"][name]["relic"]) == 1
        assert set(gained) <= {tl["token"]}  # không có tài nguyên bản địa nào lọt ra ngoài


async def test_timeline_limits_and_collapse(game):
    await strong(game)
    t = game.timelines
    await t.start(1, "mat_phap")
    with pytest.raises(GameError):
        await t.start(1, "mat_phap")
    inv = len(await game.inventory.list(game.db, 1))
    for s in range(3):
        res = await t.choose(1, s, 0, Fixed(True))
    assert res["done"] and len(await game.inventory.list(game.db, 1)) == inv
    with pytest.raises(GameError):
        await t.start(1, "mat_phap")
    async with game.db.tx() as tx:
        await t.add_tickets(tx, 1, 9)
    for _ in range(3):
        await t.start(1, "mat_phap")
        await t.abandon(1)
    with pytest.raises(GameError):  # trần 4 lượt/ngày dù còn vé
        await t.start(1, "mat_phap")
    assert (await t.quota(game.db, 1))[1] == 6


# ---------------------------------------------------------------- nhân quả
async def test_karma_seals_resolve_cut_and_past_life(game):
    await strong(game)
    k = game.karma
    npc = list(game.reg.npcs)[0]
    async with game.db.tx() as tx:
        for _ in range(60):
            await k.add(tx, 1, "an_tinh", "npc", npc, 3)
        await k.add(tx, 1, "tong_mon", "sect", "1", 40)
        await k.add(tx, 1, "giao_dich", "player", "2", 5)
    v = await k.view(1)
    assert max(s["weight"] for s in v["seals"]) == 100 and 0 < v["luck"] <= 5
    a, b, c = (next(s["id"] for s in v["seals"] if s["kind"] == x) for x in ("an_tinh", "tong_mon", "giao_dich"))
    with pytest.raises(GameError):
        await k.resolve(1, c)
    async with game.db.tx() as tx:
        await tx.execute("UPDATE players SET life_no=2 WHERE player_id=1")
    assert any("kiếp trước" in x for x in await k.resolve(1, a))
    with pytest.raises(GameError):
        await k.resolve(1, b)  # 1 lần/ngày
    with pytest.raises(GameError):
        await k.cut(2, b)
    n = await game.inventory.count(game.db, 1, "nhan_qua_thach")
    await k.cut(1, b)
    assert await game.inventory.count(game.db, 1, "nhan_qua_thach") == n - 3
    with pytest.raises(GameError):
        await k.cut(1, b)


async def test_karma_promise_kept_and_broken(game):
    await strong(game)
    k = game.karma
    a, b = list(game.reg.npcs)[:2]
    await k.promise(1, a)
    await k.promise(1, b)
    with pytest.raises(GameError):
        await k.promise(1, a)
    async with game.db.tx() as tx:
        await tx.emit("NPC_INTERACTED", {"player_id": 1, "npc": a, "kind": "quest"})
    await game.bus.dispatch_pending()
    async with game.db.tx() as tx:
        await tx.execute("UPDATE karma_seals SET due=1 WHERE due>0")
    v = await k.view(1)
    w = {s["other_id"]: s["weight"] for s in v["seals"] if s["kind"] == "loi_hua"}
    assert w == {a: 20, b: -15} and v["karma"] == -2


# ---------------------------------------------------------------- Đạo Tàng
async def test_library_flow(game):
    await strong(game)
    await strong(game, 2, "Van Hac")
    lib = game.library
    ctx = await game.players.load(1)
    tid, name = (await lib.refs(game.db, ctx, "cong_phap"))[0]
    with pytest.raises(GameError):
        await lib.publish(1, "cong_phap", tid, name, "xem tại https://example.com nhé")
    with pytest.raises(GameError):
        await lib.publish(1, "cong_phap", "khong_co", name, "nội dung đủ dài đây")
    await lib.publish(1, "cong_phap", tid, name, "Vận khí ba vòng rồi mới dẫn vào @everyone đan điền")
    with pytest.raises(GameError):
        await lib.publish(1, "cong_phap", tid, name, "nội dung đủ dài đây")
    e = (await lib.list())[0]
    assert "@everyone" not in e["body"]
    for fn in (lib.vote, lib.study):
        with pytest.raises(GameError):
            await fn(1, e["id"])
        await fn(2, e["id"])
        with pytest.raises(GameError):
            await fn(2, e["id"])
    pts = (await lib.points(game.db, 1))[0]
    assert pts == 13
    with pytest.raises(GameError):
        await lib.exchange(1, "ngo_dao_thach")
    async with game.db.tx() as tx:
        await lib.add_points(tx, 1, 100)
        await tx.execute("UPDATE players SET life_no=2 WHERE player_id=1")
        await tx.execute("DELETE FROM player_techniques WHERE player_id=1")
    await lib.exchange(1, "ngo_dao_thach")
    await lib.inherit(1, e["id"])
    assert (await lib.points(game.db, 1))[0] == pts + 100 - 20 - 30
    await lib.hide(999, e["id"])
    assert await lib.list() == []


# ---------------------------------------------------------------- nghề, vật phẩm, giftcode
async def test_new_professions_craft_and_use_products(game):
    await strong(game)
    await game.spirits.adopt(1, "linh_thach", "linh_thach")
    await game.doctrines.found(1, "Thanh Dao", "Đạo tại tự nhiên, thuận theo trời đất")
    new = [p for p in game.reg.professions if f"vp_{p}_0" in game.reg.items]
    assert len(new) == 8
    async with game.db.tx() as tx:
        for i, p in enumerate(new):
            await tx.execute("INSERT INTO player_professions(player_id, profession_id, level) VALUES (1,?,40)", (p,))
        for r in game.reg.recipes.values():
            if r["profession"] in new:
                for i in r["inputs"]:
                    await game.inventory.add(tx, 1, i["item"], i["qty"])
    for r in [r for r in game.reg.recipes.values() if r["profession"] in new]:
        await game.professions.craft(1, r["id"], 1)
    async with game.db.tx() as tx:
        for p in new:
            for lv in (0, 1):
                await game.inventory.add(tx, 1, f"vp_{p}_{lv}", 1)
        for t in game.reg.timelines:
            for i in range(4):
                await game.inventory.add(tx, 1, f"relic_{t}_{i}", 1)
    for iid in [i for i in game.reg.items if i.startswith(("vp_", "relic_"))]:
        assert await game.items.use(1, iid, 1), iid


async def test_giftcode_and_compensation_v110(game):
    await new_player(game)
    await game.giftcodes.redeem(1, "VANVATKHAIDAO")
    with pytest.raises(GameError):
        await game.giftcodes.redeem(1, "VANVATKHAIDAO")
    for it, n in (("ngo_dao_thach", 50), ("khai_linh_tinh_hoa", 20), ("nhan_qua_thach", 10)):
        assert await game.inventory.count(game.db, 1, it) == n
    pkg = await game.compensation.create(999, name="V1.1.0", kind="cap_nhat", template="cap_nhat_v110", retroactive=True)
    await game.compensation.publish(999, pkg)


# ---------------------------------------------------------------- nâng cấp database cũ
async def test_upgrade_from_v100_database_keeps_everything(tmp_path):
    cfg = make_config(tmp_path, "old.db")
    g = Game(cfg)
    await g.start()
    await strong(g)
    await g.giftcodes.redeem(1, "THAISOV1")
    await g.bus.dispatch_pending()
    before = [dict(r) for r in await g.db.fetchall("SELECT * FROM player_currencies WHERE player_id=1")]
    claims = await g.db.fetchval("SELECT COUNT(*) FROM reward_transactions")
    await g.stop()
    con = sqlite3.connect(cfg.db_path)  # hạ về lược đồ 1.0.0
    con.execute("PRAGMA foreign_keys=OFF")
    for t in re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", (ROOT / "migrations/002_van_vat_khai_dao.sql").read_text(encoding="utf-8")):
        con.execute(f"DROP TABLE {t}")
    con.execute("DELETE FROM world_state WHERE key='thien_dao'")
    col = [r[1] for r in con.execute("PRAGMA table_info(schema_migrations)")][0]
    n = con.execute(f"DELETE FROM schema_migrations WHERE CAST({col} AS TEXT) LIKE '%2%' AND CAST({col} AS TEXT) NOT LIKE '%001%'").rowcount
    con.commit()
    con.close()
    assert n == 1
    g = Game(cfg)
    await g.start()
    try:
        assert [dict(r) for r in await g.db.fetchall("SELECT * FROM player_currencies WHERE player_id=1")] == before
        assert await g.db.fetchval("SELECT COUNT(*) FROM reward_transactions") == claims
        with pytest.raises(GameError):
            await g.giftcodes.redeem(1, "THAISOV1")
        assert await g.db.fetchval("SELECT COUNT(*) FROM heaven_firsts WHERE kind='dao'") == 6  # ghi công người khai sáng cũ
        assert await g.db.integrity_check() == []
    finally:
        await g.stop()


# ---------------------------------------------------------------- giao diện với dữ liệu đầy đủ
@pytest.mark.parametrize("key", KEYS)
async def test_ui_every_component_with_full_data(game, caplog, monkeypatch, key):
    caplog.set_level(logging.ERROR)
    await strong(game)
    await strong(game, 2, "Van Hac")
    await game.spirits.adopt(1, "linh_thach", "linh_thach")
    rid = await make_realm(game)
    if key in ("sangdao", "bienniensu"):
        async with game.db.tx() as tx:
            await tx.execute("UPDATE custom_realms SET status='recognized'")
            await tx.execute("INSERT INTO custom_realm_practice(user_id, realm_id, active) VALUES (1,?,1)", (rid,))
            await game.heaven.omen(tx, "Dị tượng thử", 1)
    await game.doctrines.found(1, "Thanh Dao", "Đạo tại tự nhiên, thuận theo trời đất")
    await game.doctrines.join(2, 1)
    tid = (await game.players.load(1)).techniques[0]["technique_id"]
    await game.library.publish(1, "cong_phap", tid, "Ghi chép", "Nội dung ghi chép dài")
    if key == "thoikhong":
        await game.timelines.start(1, "mat_phap")
    async with game.db.tx() as tx:
        await game.karma.add(tx, 1, "cuu_tro", "npc", list(game.reg.npcs)[0], 50)
    fn, pressed = uv.__dict__[key + "_screen"], 0
    for uid in (1, 2):
        user = FakeUser(uid)
        n = len((await fn(game, user, 1)).view.children)
        for i in range(n):
            scr = await fn(game, user, 1)
            assert len(scr.embed) <= 6000
            rows = {}
            for c in scr.view.children:
                rows[c.row] = rows.get(c.row, 0) + (5 if isinstance(c, discord.ui.Select) else 1)
            assert all(w <= 5 for w in rows.values()), rows
            if i >= len(scr.view.children):
                break
            c = scr.view.children[i]
            if c.disabled:
                continue
            it = FakeInteraction(game, user_id=uid)
            if isinstance(c, discord.ui.Select):
                c._values = [c.options[0].value]
            await c.callback(it)
            if it.modal:
                for inp in it.modal.children:
                    inp._value = {"Gõ THẢ để xác nhận": "THẢ", "Biểu tượng": "Long"}.get(inp._underlying.label, inp.default or "Noi dung thu nghiem")
                await it.modal.on_submit(FakeInteraction(game, user_id=uid))
            pressed += 1
            bad = [r.getMessage() + str(r.exc_text) for r in caplog.records if r.levelno >= logging.ERROR]
            assert not bad, bad
    assert pressed >= 4
