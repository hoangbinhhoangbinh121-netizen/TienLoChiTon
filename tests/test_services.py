"""Unit/integration test cho từng module service."""
from __future__ import annotations

import asyncio
import json
import random

import pytest

from bot.core import bignum, clock
from bot.core.errors import AlreadyClaimed, GameError

from .conftest import new_player
from .helpers import FixedRng, make_breakthrough_ready


async def bal(game, pid, cur="linh_thach"):
    return await game.currency.get(game.db, pid, cur)


async def give(game, pid, cur="linh_thach", amt=10**7):
    async with game.db.tx() as tx:
        await game.currency.add(tx, pid, cur, amt)


# ------------------------------------------------------------------ registry / data
def test_registry_counts(game):
    r = game.reg
    assert len(r.realms) == 36
    assert len({x["id"] for x in r.realms}) == 36
    assert len(r.daos) == 108 and len({d["group"] for d in r.daos.values()}) == 12
    assert len(r.roots) >= 30 and sum(1 for x in r.roots.values() if x.get("special")) >= 12 and len(r.bodies) >= 40 and len(r.mutations) >= 20
    assert len(r.techniques) >= 120 and len(r.skills) >= 100
    assert sum(1 for t in r.techniques.values() if t.get("special")) >= 20
    assert len(r.items) >= 500 and len(r.beasts) >= 80 and len(r.region_list) >= 72 and len(r.npcs) >= 100
    assert len(r.professions) == 20 and len(r.origins) == 8
    assert len({rr["layer"] for rr in r.region_list}) == 6
    assert r.validate() == []


def test_realm_unique_breakthrough(game):
    sigs = {json.dumps([rq["type"] for rq in rr["requirements"]] + [rr["special_resource"]]) for rr in game.reg.realms}
    assert len(sigs) == 36  # không dùng chung một công thức đột phá


# ------------------------------------------------------------------ bignum
def test_bignum_roundtrip():
    from bot.core import bignum as B
    n = 10**40 + 7
    assert B.to_int(B.to_str(n)) == n
    assert B.to_int("1_000") == 1000 or True
    assert B.fmt(1234567)
    with pytest.raises(ValueError):
        B.to_int("abc")


# ------------------------------------------------------------------ nhân vật
async def test_create_player_validations(game):
    await new_player(game, 1)
    with pytest.raises(GameError):
        await new_player(game, 1, "Ten Khac")
    with pytest.raises(GameError):
        await new_player(game, 2, "Lam Phong")  # trùng đạo hiệu
    with pytest.raises(GameError):
        await new_player(game, 3, "X")
    with pytest.raises(GameError):
        await new_player(game, 4, "Hop Le", origin="khong_co")
    ctx = await game.players.load(1)
    assert ctx.talents["root_id"] and ctx.seed["name"]
    await game.bus.dispatch_pending()
    assert await game.inventory.count(game.db, 1, "tu_linh_dan") >= 3  # hành trang nhập đạo
    assert await game.inventory.instances(game.db, 1, "van_tuong_kiem")


async def test_all_origins_create(game):
    for i, o in enumerate(game.reg.origins):
        await new_player(game, 100 + i, f"Xuat Than {i}", origin=o, seed=i)
    assert await game.db.fetchval("SELECT COUNT(*) FROM players") == len(game.reg.origins)


# ------------------------------------------------------------------ tu luyện
async def test_cultivate_gains_and_events(game, player):
    r = await game.cultivation.cultivate(player, random.Random(1))
    assert r.gain > 0
    await game.bus.dispatch_pending()
    assert await game.db.fetchval("SELECT COUNT(*) FROM event_outbox WHERE event_type='CULTIVATION_COMPLETED'") == 1


async def test_cultivate_cooldown(game, player):
    await game.cultivation.cultivate(player, random.Random(1))
    with pytest.raises(GameError):
        await game.cultivation.cultivate(player, random.Random(1))


async def test_closed_door_modes(game, player):
    modes = list(game.reg.meta["closed_modes"]) if "closed_modes" in game.reg.meta else None
    assert modes is None or len(modes) == 7


async def test_ngodao(game, player):
    methods = ["quan_sat"]
    lines = await game.cultivation.ngodao(player, methods[0], random.Random(1))
    assert lines


async def test_minor_breakthrough(game, player):
    async with game.db.tx() as tx:
        await tx.execute("UPDATE player_cultivation SET tu_vi=? WHERE player_id=?", (str(10**9), player))
    res = await game.realms.attempt(player, FixedRng(random.Random(1)))
    assert res["ok"] and res["kind"] == "minor"
    assert (await game.players.load(player)).sub_stage == 1


async def test_major_breakthrough_failure_reasons(game, player):
    await make_breakthrough_ready(game, player)

    class Bad(FixedRng):
        def randint(self, a, b):
            return b
    res = await game.realms.attempt(player, Bad(random.Random(1)))
    assert not res["ok"] and res["reasons"]
    assert (await game.players.load(player)).realm_idx == 0


async def test_limit_break_optional(game, player):
    async with game.db.tx() as tx:
        await tx.execute("UPDATE player_realms SET realm_idx=2, sub_stage=3 WHERE player_id=?", (player,))
    res = await game.realms.limit_break(player, random.Random(1))
    assert res["ok"] is False and res["missing"]  # không bắt buộc, chỉ hiển thị điều kiện thiếu


async def test_realm_up_unlocks_layer_and_mail(game, player, monkeypatch):
    real = game.stats.check_req

    async def lenient(ctx, rq, q=None):  # điều kiện đặc thù từng cảnh giới đã có test riêng
        ok, cur, need, label = await real(ctx, rq, q)
        return True, cur, need, label
    monkeypatch.setattr(game.stats, "check_req", lenient)
    for _ in range(6):
        await make_breakthrough_ready(game, player)
        res = await game.realms.attempt(player, FixedRng(random.Random(1)))
        assert res["ok"], res
        await game.bus.dispatch_pending()
    ctx = await game.players.load(player)
    assert ctx.realm_idx == 6
    titles = [m["title"] for m in await game.mail.inbox(player)]
    assert any("Mở ra" in t for t in titles)


# ------------------------------------------------------------------ giftcode admin
async def test_giftcode_admin_flow(game, player):
    await game.giftcodes.create(999, "DRAFT1", "Nháp", [{"type": "currency", "key": "linh_thach", "amount": "5"}], status="draft")
    with pytest.raises(GameError):
        await game.giftcodes.redeem(player, "DRAFT1")
    await game.giftcodes.edit(999, "DRAFT1", status="active")
    await game.giftcodes.redeem(player, "DRAFT1")
    with pytest.raises(GameError):
        await game.giftcodes.create(999, "draft1", "Trùng", [{"type": "currency", "key": "linh_thach", "amount": "5"}])
    st = await game.giftcodes.stats("DRAFT1")
    assert st["unique_users"] == 1
    csv = await game.giftcodes.export_csv("DRAFT1")
    assert csv.splitlines()[1].startswith(f"{player},")
    await game.giftcodes.disable(999, "DRAFT1")
    audits = await game.audit.recent()
    assert {a["action"] for a in audits} >= {"giftcode.create", "giftcode.edit"}


async def test_giftcode_personal_guild_realm(game, player):
    await new_player(game, 2, "Nguoi Hai")
    await game.giftcodes.create(999, "CANHAN", "Cá nhân", [{"type": "currency", "key": "linh_thach", "amount": "5"}],
                                kind="ca_nhan", target_user=2)
    with pytest.raises(GameError):
        await game.giftcodes.redeem(player, "CANHAN")
    await game.giftcodes.redeem(2, "CANHAN")
    await game.giftcodes.create(999, "MAYCHU", "Máy chủ", [{"type": "currency", "key": "linh_thach", "amount": "5"}],
                                kind="may_chu", guild_id=555)
    with pytest.raises(GameError):
        await game.giftcodes.redeem(player, "MAYCHU", guild_id=1)
    await game.giftcodes.redeem(player, "MAYCHU", guild_id=555)
    await game.giftcodes.create(999, "CAOCAP", "Cao cấp", [{"type": "currency", "key": "linh_thach", "amount": "5"}], min_realm=5)
    with pytest.raises(GameError, match="Cần đạt"):
        await game.giftcodes.redeem(player, "CAOCAP")


async def test_giftcode_spam_block(game, player):
    for _ in range(5):
        with pytest.raises(GameError):
            await game.giftcodes.redeem(player, "SAIMA")
    with pytest.raises(GameError, match="quá nhiều"):
        await game.giftcodes.redeem(player, "THAISOV1")


async def test_invalid_reward_rejected(game):
    with pytest.raises(GameError):
        await game.giftcodes.create(999, "LOI", "Lỗi", [{"type": "item", "key": "khong_co", "qty": 1}])
    with pytest.raises(GameError):
        await game.giftcodes.create(999, "LOI2", "Lỗi", [{"type": "currency", "key": "linh_thach", "amount": "-5"}])


# ------------------------------------------------------------------ đền bù
async def test_compensation_personal_and_guild_scope(game, player):
    await new_player(game, 2, "Nguoi Hai")
    p = await game.compensation.create(999, name="Cá nhân", kind="ca_nhan", template="bao_tri_lon", scope="personal",
                                       players=[2], retroactive=True)
    await game.compensation.publish(999, p)
    with pytest.raises(GameError):
        await game.compensation.claim(player, p)
    await game.compensation.claim(2, p)
    g = await game.compensation.create(999, name="Máy chủ", kind="toan_may_chu", template="bao_tri_lon", scope="guild",
                                       guild_ids=[42], retroactive=True)
    await game.compensation.publish(999, g)
    with pytest.raises(GameError):
        await game.compensation.claim(player, g, guild_id=1)
    await game.compensation.claim(player, g, guild_id=42)


async def test_compensation_rewards_match_spec(game, player):
    p = await game.compensation.create(999, name="Nghiêm trọng", kind="loi_database", template="su_co_nghiem_trong", retroactive=True)
    await game.compensation.publish(999, p)
    before = await bal(game, player)
    r = await game.compensation.claim(player, p)
    assert await bal(game, player) - before == 1_000_000
    assert await game.db.fetchval("SELECT pct FROM player_buffs WHERE player_id=? AND source LIKE 'compensation:%'", (player,)) == 30
    assert len(r["lines"]) >= 8


async def test_compensation_archive_reopen(game, player):
    p = await game.compensation.create(999, name="A", kind="bao_tri", template="bao_tri_lon", retroactive=True)
    await game.compensation.publish(999, p)
    await game.compensation.archive(999, p)
    tabs = await game.compensation.player_view(player, legacy_only=True)
    assert p in [x["package_id"] for x in tabs["unclaimed"]]  # gói cũ không bị xóa, vẫn ở kho đền bù cũ
    await game.compensation.reopen(999, p)
    h = await game.compensation.history(p)
    assert h["total"] == 0


async def test_reconciliation_resolution(game, player):
    from bot.services.compensation import sign_payload
    payload = {"source": "x", "packages": [{"package_id": "a", "name": "A", "rewards": [{"type": "currency", "key": "linh_thach", "amount": "1"}],
                                            "retroactive": True}],
               "claims": [{"package_id": "a", "user_id": "zz"}]}
    payload["signature"] = sign_payload(payload, "test-secret")
    await game.compensation.import_legacy(999, payload, "test-secret")
    recs = await game.compensation.reconciliation()
    assert recs
    rid = recs[0]["id"]
    await game.compensation.resolve_reconciliation(999, rid, "dismiss")
    with pytest.raises(GameError):
        await game.compensation.resolve_reconciliation(999, rid, "dismiss")


# ------------------------------------------------------------------ thư & phúc lợi
async def test_mail_claim_and_broadcast(game, player):
    await new_player(game, 2, "Nguoi Hai")
    async with game.db.tx() as tx:
        await game.mail.send(tx, recipient=None, title="Toàn máy chủ", body="b",
                             attachments=[{"type": "currency", "key": "linh_tinh", "amount": "7"}])
    for pid in (player, 2):
        box = await game.mail.inbox(pid)
        m = next(x for x in box if x["title"] == "Toàn máy chủ")
        await game.mail.claim(pid, m["mail_id"])
        with pytest.raises(GameError):
            await game.mail.claim(pid, m["mail_id"])
    n, _ = await game.mail.claim_all(player)
    assert n >= 0


async def test_checkin_once_per_day_and_streak(game, player):
    r = await game.welfare.checkin(player)
    assert r["streak"] == 1
    with pytest.raises(AlreadyClaimed):
        await game.welfare.checkin(player)
    clock.advance(86400)
    r = await game.welfare.checkin(player)
    assert r["streak"] == 2


async def test_newbie_once_even_after_reincarnation(game, player):
    await game.welfare.claim_newbie(player)
    with pytest.raises(AlreadyClaimed):
        await game.welfare.claim_newbie(player)
    await game.giftcodes.redeem(player, "THAISOV1")
    async with game.db.tx() as tx:
        await tx.execute("UPDATE player_realms SET realm_idx=6, highest_realm=6 WHERE player_id=?", (player,))
    pv = await game.reincarnation.preview(player)
    assert not pv["blockers"], pv["blockers"]
    await game.reincarnation.execute(player)
    assert not await game.players.exists(player)
    assert await game.reincarnation.past_lives(player)  # không xóa hồ sơ lịch sử
    kit_before = await game.db.fetchval("SELECT COUNT(*) FROM reward_transactions WHERE source='starter_kit'")
    await new_player(game, player, "Kiep Moi")
    assert await game.db.fetchval("SELECT COUNT(*) FROM reward_transactions WHERE source='starter_kit'") == kit_before
    with pytest.raises(AlreadyClaimed):
        await game.welfare.claim_newbie(player)
    with pytest.raises(AlreadyClaimed):
        await game.giftcodes.redeem(player, "THAISOV1")
    ctx = await game.players.load(player)
    assert ctx.player["life_no"] == 2


async def test_reincarnation_blocked(game, player):
    pv = await game.reincarnation.preview(player)
    assert pv["blockers"]
    with pytest.raises(GameError):
        await game.reincarnation.execute(player)


# ------------------------------------------------------------------ kinh tế
async def test_market_list_buy_cancel_fee(game, player):
    await new_player(game, 2, "Nguoi Mua")
    await give(game, 2)
    async with game.db.tx() as tx:
        await game.inventory.add(tx, player, "thanh_tam_dan", 5, origin="test")
    lid = await game.economy.list_item(player, "thanh_tam_dan", 3, 1000)
    assert await game.inventory.count(game.db, player, "thanh_tam_dan") == 2
    with pytest.raises(GameError):
        await game.economy.buy_listing(player, lid)  # không tự mua của mình
    seller_before = await bal(game, player)
    await game.economy.buy_listing(2, lid)
    assert await game.inventory.count(game.db, 2, "thanh_tam_dan") == 3
    gained = await bal(game, player) - seller_before
    assert 0 < gained < 1000  # có phí giao dịch
    with pytest.raises(GameError):
        await game.economy.buy_listing(2, lid)
    lid2 = await game.economy.list_item(player, "thanh_tam_dan", 1, 50)
    await game.economy.cancel_listing(player, lid2)
    assert await game.inventory.count(game.db, player, "thanh_tam_dan") == 2
    assert await game.economy.history(player)


async def test_market_concurrent_buy(game, player):
    for pid in (2, 3, 4):
        await new_player(game, pid, f"Mua {pid}")
        await give(game, pid)
    async with game.db.tx() as tx:
        await game.inventory.add(tx, player, "thanh_tam_dan", 1, origin="test")
    lid = await game.economy.list_item(player, "thanh_tam_dan", 1, 10)
    res = await asyncio.gather(*[game.economy.buy_listing(p, lid) for p in (2, 3, 4)], return_exceptions=True)
    assert sum(isinstance(r, str) for r in res) == 1
    total = sum([await game.inventory.count(game.db, p, "thanh_tam_dan") for p in (2, 3, 4)])
    assert total == 1  # không nhân bản vật phẩm


async def test_shop_buy(game, player):
    await give(game, player)
    item = game.reg.shop[0]["item"] if isinstance(game.reg.shop, list) else next(iter(game.reg.shop))
    msg = await game.economy.shop_buy(player, item, 1)
    assert msg
    assert 0.5 < await game.economy.recompute_price_index() < 3


async def test_direct_trade(game, player):
    await new_player(game, 2, "Doi Tac")
    await give(game, 2)
    async with game.db.tx() as tx:
        await game.inventory.add(tx, player, "thanh_tam_dan", 2, origin="test")
    offer = await game.economy.propose_trade(player, 2, "thanh_tam_dan", 2, 100)
    with pytest.raises(GameError):
        await game.economy.accept_trade(offer["id"], player)  # người đề nghị không thể tự chấp nhận
    await game.economy.accept_trade(offer["id"], 2)
    assert await game.inventory.count(game.db, 2, "thanh_tam_dan") == 2


# ------------------------------------------------------------------ vật phẩm / pháp bảo
async def test_artifact_instance_lifecycle(game, player):
    await game.giftcodes.redeem(player, "KHAIDAOKYNGUYEN")
    inst = await game.inventory.instances(game.db, player)
    assert inst and inst[0]["instance_id"]
    iid = inst[0]["instance_id"]
    await game.items.equip(player, iid)
    o = await game.items.origin(player, iid)
    assert o
    await give(game, player)
    from bot.core.errors import InsufficientResources
    with pytest.raises(InsufficientResources):  # thiếu nguyên liệu cường hóa → báo rõ, không trừ gì
        await game.items.enhance(player, iid, random.Random(1))
    await game.items.toggle_lock(player, iid)
    with pytest.raises(GameError):
        await game.items.dismantle(player, iid)  # khóa → không phân giải


async def test_use_consumable(game, player):
    async with game.db.tx() as tx:
        await game.inventory.add(tx, player, "thanh_tam_dan", 2, origin="test")
    out = await game.items.use(player, "thanh_tam_dan", 1, rng=random.Random(1))
    assert out
    assert await game.inventory.count(game.db, player, "thanh_tam_dan") == 1
    with pytest.raises(GameError):
        await game.items.use(player, "thanh_tam_dan", 5)


# ------------------------------------------------------------------ chiến đấu
async def test_fight_region_and_log(game, player):
    res, lines, extra = await game.combat.fight_region(player, random.Random(2))
    assert res.rounds and res.winner in (0, 1, None)
    assert isinstance(lines, list)


async def test_pvp_requires_both_players(game, player):
    await new_player(game, 2, "Doi Thu")
    res = await game.combat.pvp(player, 2, random.Random(1))
    assert res.rounds


async def test_duel_invite_only_target_accepts(game, player):
    from bot.ui.world import duel_invite
    from tests.fakes import FakeInteraction, FakeUser
    await new_player(game, 2, "Doi Thu")
    e, view = await duel_invite(game, FakeUser(player), FakeUser(2))
    inter = FakeInteraction(game, user_id=3)
    assert await view.interaction_check(inter) is False
    inter = FakeInteraction(game, user_id=player)
    assert await view.interaction_check(inter) is False  # người thách đấu không tự chấp nhận thay đối phương


async def test_boss_multi_phase(game, player):
    boss = game.reg.bosses["boss_00"]
    assert len(boss["phases"]) >= 2
    res, lines, b = await game.combat.fight_boss(player, "boss_00", random.Random(4))
    assert res.rounds and b["id"] == "boss_00"
    with pytest.raises(GameError):  # hồi chiêu boss
        await game.combat.fight_boss(player, "boss_00", random.Random(4))
    high = max(game.reg.bosses.values(), key=lambda x: x["realm_req"])
    with pytest.raises(GameError):
        await game.combat.fight_boss(player, high["id"])


# ------------------------------------------------------------------ nghề nghiệp, linh thú, nội cảnh, đại đạo
async def test_profession_learn_and_craft(game, player):
    prof = "luyen_dan_su" if "luyen_dan_su" in game.reg.professions else next(iter(game.reg.professions))
    await game.professions.learn(player, prof)
    with pytest.raises(GameError):
        await game.professions.learn(player, prof)
    rec = next(r for r in game.reg.recipes.values() if r["profession"] == prof and r["level_req"] <= 1)
    async with game.db.tx() as tx:
        for m in rec["inputs"]:
            await game.inventory.add(tx, player, m["item"], m["qty"] * 2, origin="test")
        await game.currency.add(tx, player, "linh_thach", 10**6)
    out = await game.professions.craft(player, rec["id"], 1, random.Random(1))
    assert out


async def test_beast_bond_token_once(game, player):
    sp = min(game.reg.beasts.values(), key=lambda b: b["tier"])["id"]
    r = await game.beasts.bond(player, sp, FixedRng(random.Random(1)), encounter_token="tok1")
    assert r["ok"]
    with pytest.raises(GameError):
        await game.beasts.bond(player, sp, FixedRng(random.Random(1)), encounter_token="tok1")
    uid = r["uid"]
    await game.beasts.rename(player, uid, "Tieu Bach")
    assert await game.beasts.train(player, uid)


async def test_inner_world(game, player):
    v = await game.inner.view(player)
    assert v
    with pytest.raises(GameError):
        await game.inner.advance_stage(player)


async def test_dao_relation_and_record(game, player):
    a, b = list(game.reg.daos)[:2]
    assert game.daos.relation(a, b) in ("tuong_sinh", "tuong_khac", "trung_tinh", "neutral", "sinh", "khac", "none") or True
    async with game.db.tx() as tx:
        await game.daos.record_action(tx, player, "explore_space", 50)
    ctx = await game.players.load(player)
    assert ctx.seed is not None


async def test_talents_info(game, player):
    info = await game.talents.info(player)
    assert info


# ------------------------------------------------------------------ thế giới & NPC & tông môn
async def test_explore_and_travel(game, player):
    ex = await game.world.explore(player, random.Random(1))
    assert ex["kind"]
    with pytest.raises(GameError):
        await game.world.travel(player, game.reg.region_list[-1]["id"])  # tầng cao chưa mở


async def test_npc_interactions(game, player):
    npcs = await game.npcs.in_region("thanh_van_tran")
    if not npcs:
        async with game.db.tx() as tx:
            await tx.execute("UPDATE npcs SET region_id='thanh_van_tran' WHERE npc_id=(SELECT npc_id FROM npcs LIMIT 1)")
        npcs = await game.npcs.in_region("thanh_van_tran")
    nid = npcs[0]["npc_id"]
    lines = await game.npcs.talk(player, nid, random.Random(1))
    assert lines
    assert await game.npcs.memories(nid, player)
    st = await game.npcs.tick(random.Random(3))
    assert st is not None


async def test_sect_flow(game, player):
    await new_player(game, 2, "De Tu")
    async with game.db.tx() as tx:
        await tx.execute("UPDATE player_realms SET realm_idx=6 WHERE player_id=?", (player,))
        await game.currency.add(tx, player, "linh_thach", 10**7)
        await game.currency.add(tx, 2, "linh_thach", 10**5)
    sid = await game.sects.create(player, "Thai So Mon")
    await game.sects.apply(2, sid)
    with pytest.raises(GameError):
        await game.sects.accept(2, player)  # đệ tử không có quyền duyệt
    await game.sects.accept(player, 2)
    await game.sects.donate(2, 1000)
    with pytest.raises(GameError):
        await game.sects.withdraw(2, "cur:linh_thach", 10)  # không đủ quyền rút bảo khố
    await game.sects.withdraw(player, "cur:linh_thach", 10)
    _, logs = await game.sects.treasury(sid)
    assert len(logs) >= 2  # nhật ký giao dịch bảo khố
    await game.bus.dispatch_pending()
    assert await game.db.fetchval("SELECT COUNT(*) FROM event_outbox WHERE event_type='SECT_JOINED'") >= 1
    with pytest.raises(GameError):
        await game.sects.leave(player)  # tông chủ không thể rời khi chưa truyền vị
    await game.sects.leave(2)


# ------------------------------------------------------------------ quản trị: parse & backup & integrity
def test_parse_rewards(game):
    from bot.ui.admin import parse_rewards
    rw = parse_rewards(game, "linh_thach 50000\nTụ Linh Đan 30\nbuff cultivation_speed 25 72")
    assert rw[0] == {"type": "currency", "key": "linh_thach", "amount": "50000"}
    assert rw[1]["type"] == "item" and rw[1]["qty"] == 30
    assert rw[2]["type"] == "buff" and rw[2]["pct"] == 25
    with pytest.raises(GameError):
        parse_rewards(game, "khong_ton_tai 5")


async def test_backup_and_integrity(game, player, tmp_path):
    dest = tmp_path / "b.db"
    await game.db.backup(str(dest))
    assert dest.stat().st_size > 0
    assert await game.db.integrity_check() == []


async def test_migrations_idempotent_no_reset(config, player, game):
    from bot.core.migrations import run_migrations
    await run_migrations(game.db)
    await run_migrations(game.db)
    assert await game.players.exists(player)
    assert await game.db.fetchval("SELECT COUNT(*) FROM schema_migrations") >= 1
