"""Các tình huống kiểm thử BẮT BUỘC theo đặc tả (mục XXXIII)."""
from __future__ import annotations

import asyncio
import json
import random
import sqlite3

import pytest

from bot.core import bignum, clock
from bot.core.errors import AlreadyClaimed, GameError
from bot.services.compensation import sign_payload
from bot.services.game import Game

from .conftest import make_config, new_player
from .helpers import FixedRng, make_breakthrough_ready


async def balance(game, pid, cur="linh_thach"):
    return await game.currency.get(game.db, pid, cur)


# 1. Hai interaction nhập cùng một giftcode đồng thời
async def test_concurrent_giftcode_same_player(game, player):
    before = await balance(game, player)
    results = await asyncio.gather(*[game.giftcodes.redeem(player, "THAISOV1") for _ in range(5)], return_exceptions=True)
    ok = [r for r in results if isinstance(r, dict)]
    dup = [r for r in results if isinstance(r, AlreadyClaimed)]
    assert len(ok) == 1 and len(dup) == 4
    assert await balance(game, player) - before == 50000
    assert await game.db.fetchval("SELECT COUNT(*) FROM giftcode_redemptions") == 1


async def test_concurrent_giftcode_total_limit(game):
    for pid in range(10, 16):
        await new_player(game, pid, f"Dao Huu {pid}")
    await game.giftcodes.create(999, "GIOIHAN3", "Giới hạn", [{"type": "currency", "key": "linh_thach", "amount": "100"}],
                                kind="gioi_han", total_limit=3)
    res = await asyncio.gather(*[game.giftcodes.redeem(pid, "gioihan3") for pid in range(10, 16)], return_exceptions=True)
    assert sum(isinstance(r, dict) for r in res) == 3
    assert await game.db.fetchval("SELECT used_count FROM giftcodes WHERE code='GIOIHAN3'") == 3


async def test_giftcode_normalization_and_validation(game, player):
    r = await game.giftcodes.redeem(player, "  thai so v1 ")
    assert r["code"] == "THAISOV1"
    with pytest.raises(GameError):
        await game.giftcodes.redeem(player, "KHONGTONTAI")
    await game.giftcodes.create(999, "HETHAN", "x", [{"type": "currency", "key": "linh_thach", "amount": "1"}], end_ts=clock.now() + 10)
    clock.advance(20)
    with pytest.raises(GameError, match="hết hạn"):
        await game.giftcodes.redeem(player, "HETHAN")


# 2. Nhận cùng một gói đền bù bằng nhiều command (denbu, denbucu, claim_all)
async def test_compensation_multi_command(game, player):
    pkg = await game.compensation.create(999, name="Bảo trì", kind="bao_tri", template="bao_tri_lon", retroactive=True)
    with pytest.raises(GameError):  # bản nháp chưa publish → không nhận được
        await game.compensation.claim(player, pkg)
    await game.compensation.publish(999, pkg)
    before = await balance(game, player)
    res = await asyncio.gather(
        game.compensation.claim(player, pkg),
        game.compensation.claim_all(player, current_only=True),
        game.compensation.claim_all(player),
        return_exceptions=True)
    assert await balance(game, player) - before == 300000
    assert await game.db.fetchval("SELECT COUNT(*) FROM compensation_claims WHERE package_id=?", (pkg,)) == 1
    with pytest.raises(AlreadyClaimed):
        await game.compensation.claim(player, pkg)
    assert any(isinstance(r, dict) or (isinstance(r, tuple) and r[0]) for r in res)


# 3. Nhận tất cả đền bù cũ
async def test_claim_all_legacy(game, player):
    ids = []
    for i in range(3):
        p = await game.compensation.create(999, name=f"Cũ {i}", kind="cap_nhat",
                                           rewards=[{"type": "currency", "key": "linh_tinh", "amount": "10"}], retroactive=True)
        await game.compensation.publish(999, p)
        await game.compensation.archive(999, p)
        ids.append(p)
    tabs = await game.compensation.player_view(player, legacy_only=True)
    assert len(tabs["unclaimed"]) == 3
    done, errors = await game.compensation.claim_all(player, legacy_only=True)
    assert len(done) == 3 and not errors
    assert await balance(game, player, "linh_tinh") >= 30
    tabs = await game.compensation.player_view(player, legacy_only=True)
    assert len(tabs["claimed"]) == 3 and not tabs["unclaimed"]
    done, _ = await game.compensation.claim_all(player, legacy_only=True)
    assert done == []


# 4. Nhận đền bù đã hết hạn
async def test_expired_compensation(game, player):
    p = await game.compensation.create(999, name="Ngắn hạn", kind="bao_tri", template="bao_tri_lon", retroactive=True,
                                       expires_at=clock.now() + 60)
    await game.compensation.publish(999, p)
    clock.advance(120)
    tabs = await game.compensation.player_view(player)
    assert [x["package_id"] for x in tabs["expired"]] == [p]
    with pytest.raises(GameError, match="hết hạn"):
        await game.compensation.claim(player, p)


async def test_non_retroactive_not_for_new_players(game, player):
    p = await game.compensation.create(999, name="Sự cố", kind="loi_database", template="bao_tri_lon")
    await game.compensation.publish(999, p)
    # người chơi cũ (first_seen trước cutoff) nhận được
    async with game.db.tx() as tx:
        await tx.execute("UPDATE accounts SET first_seen=first_seen-1000 WHERE user_id=?", (player,))
    await game.compensation.claim(player, p)
    clock.advance(100)
    await new_player(game, 2, "Tan Thu Moi")
    tabs = await game.compensation.player_view(2)
    assert p in [x["package_id"] for x in tabs["ineligible"]]


# 5. Migration lịch sử nhận thưởng + 8. vật phẩm cũ không còn tồn tại
def signed(payload, secret="test-secret"):
    payload = dict(payload)
    payload["signature"] = sign_payload(payload, secret)
    return payload


async def test_legacy_import_history_and_mapping(game, player):
    await new_player(game, 2, "Nguoi Thu Hai")
    payload = signed({
        "source": "botcu",
        "packages": [
            {"package_id": "p1", "name": "Đền bù v0.9", "rewards": [{"type": "currency", "key": "linh_thach", "amount": "1000"}],
             "retroactive": True, "permanent": True, "released_at": 1000},
            {"package_id": "p2", "name": "Đền bù kiếm cũ", "rewards": [{"old_key": "kiem_go_cu", "qty": 2}], "retroactive": True},
        ],
        "claims": [{"package_id": "p1", "user_id": "1"}, {"package_id": "khong_co", "user_id": "1"},
                   {"package_id": "p1", "user_id": "abc"}],
    })
    s = await game.compensation.import_legacy(999, payload, "test-secret")
    assert s["packages"] == 2 and s["claims"] == 1 and s["packages_pending_mapping"] == 1
    assert s["reconciliation"] >= 3  # claim không rõ gói, user không hợp lệ, thiếu ánh xạ
    # import lại cùng lô → bị từ chối
    with pytest.raises(GameError):
        await game.compensation.import_legacy(999, payload, "test-secret")
    # sai chữ ký → bị từ chối
    bad = dict(payload, source="khac")
    with pytest.raises(GameError, match="Chữ ký"):
        await game.compensation.import_legacy(999, bad, "test-secret")
    # player 1 đã nhận p1 ở bot cũ → không nhận lại
    with pytest.raises(AlreadyClaimed):
        await game.compensation.claim(1, "legacy_botcu_p1")
    # player 2 chưa nhận → nhận được (gói hồi tố)
    await game.compensation.claim(2, "legacy_botcu_p1")
    # không tự đánh dấu đã nhận cho người không có trong dữ liệu
    assert await game.db.fetchval("SELECT COUNT(*) FROM compensation_claims WHERE source='legacy_import'") == 1
    # p2: vật phẩm cũ chưa ánh xạ → chưa nhận được, chưa publish
    tabs = await game.compensation.player_view(2, legacy_only=True)
    assert "legacy_botcu_p2" not in [x["package_id"] for x in tabs["unclaimed"]]
    with pytest.raises(GameError):
        await game.compensation.claim(2, "legacy_botcu_p2")
    with pytest.raises(GameError, match="ánh xạ"):
        await game.compensation.publish(999, "legacy_botcu_p2")
    # admin xác nhận ánh xạ → publish → nhận được vật phẩm tương đương
    await game.compensation.set_mapping(999, "kiem_go_cu", {"type": "item", "key": "tu_linh_dan", "qty": 3})
    await game.compensation.publish(999, "legacy_botcu_p2")
    r = await game.compensation.claim(2, "legacy_botcu_p2")
    assert await game.inventory.count(game.db, 2, "tu_linh_dan") >= 6
    assert r["lines"]


async def test_legacy_import_requires_secret(game):
    with pytest.raises(GameError):
        await game.compensation.import_legacy(999, {"packages": []}, "")


# 6. Restart trong lúc cấp phần thưởng (event outbox + idempotency)
async def test_restart_mid_dispatch(tmp_path):
    cfg = make_config(tmp_path)
    g = Game(cfg)
    await g.start()
    await new_player(g, 1)
    await g.giftcodes.redeem(1, "THAISOV1")
    pending = await g.db.fetchval("SELECT COUNT(*) FROM event_outbox WHERE dispatched=0")
    assert pending > 0
    # Giả lập crash: một handler đã chạy xong một nửa, tiến trình dừng trước khi dispatch xong
    g.bus.closed = True
    await g.stop()
    g2 = Game(cfg)
    await g2.start()  # start() xử lý lại event còn tồn
    assert await g2.db.fetchval("SELECT COUNT(*) FROM event_outbox WHERE dispatched=0") == 0
    dup = await g2.db.fetchval("SELECT COUNT(*) FROM (SELECT event_id, handler, COUNT(*) c FROM event_handled GROUP BY 1,2 HAVING c>1)")
    assert dup == 0
    # phần thưởng không bị cấp lại
    assert await g2.currency.get(g2.db, 1, "linh_thach") >= 50000
    assert await g2.db.fetchval("SELECT COUNT(*) FROM reward_transactions WHERE source='giftcode:THAISOV1'") == 1
    with pytest.raises(AlreadyClaimed):
        await g2.giftcodes.redeem(1, "THAISOV1")
    await g2.stop()


async def test_handler_idempotent_on_replay(game, player):
    await game.giftcodes.redeem(player, "THAISOV1")
    await game.bus.dispatch_pending()
    n_handled = await game.db.fetchval("SELECT COUNT(*) FROM event_handled")
    async with game.db.tx() as tx:  # giả lập outbox chưa kịp đánh dấu dispatched
        await tx.execute("UPDATE event_outbox SET dispatched=0")
    await game.bus.dispatch_pending()
    assert await game.db.fetchval("SELECT COUNT(*) FROM event_handled") == n_handled


# 7. Rollback giao dịch
async def test_rollback_no_partial_rewards(game, player):
    before = await balance(game, player)
    bad = [{"type": "currency", "key": "linh_thach", "amount": "777"}, {"type": "item", "key": "khong_ton_tai", "qty": 1}]
    with pytest.raises(GameError):
        async with game.db.tx() as tx:
            await game.rewards.grant(tx, player, bad, source="test", idem_key="t1")
    assert await balance(game, player) == before

    class Boom(Exception):
        pass

    with pytest.raises(Boom):
        async with game.db.tx() as tx:
            await game.rewards.grant(tx, player, [{"type": "currency", "key": "linh_thach", "amount": "777"}], source="t", idem_key="t2")
            raise Boom()
    assert await balance(game, player) == before
    assert not await game.db.fetchval("SELECT 1 FROM reward_transactions WHERE idempotency_key='t2'")


async def test_no_negative_balance(game, player):
    with pytest.raises(GameError):
        async with game.db.tx() as tx:
            await game.currency.add(tx, player, "linh_thach", -10**12)
    assert await balance(game, player) >= 0


# 9. Emoji bị xóa khỏi Discord → đồng bộ lại
class FakeEmoji:
    def __init__(self, name, id_, animated=False):
        self.name, self.id, self.animated = name, id_, animated


class FakeBot:
    def __init__(self):
        self.app: dict[str, FakeEmoji] = {}
        self.next_id = 10**17
        self.uploads = 0

    async def fetch_application_emojis(self):
        return list(self.app.values())

    async def create_application_emoji(self, *, name, image):
        assert image[:4] in (b"\x89PNG", b"GIF8")
        self.next_id += 1
        self.uploads += 1
        e = FakeEmoji(name, self.next_id)
        self.app[name] = e
        return e


async def test_emoji_sync_and_deleted_emoji(game):
    em = game.emoji
    keys = list(em.icons)[:5]
    em.icons = {k: em.icons[k] for k in keys}  # giới hạn để test nhanh
    bot = FakeBot()
    r = await em.sync(bot, game.db)
    assert r["uploaded"] == 5 and r["mode"] == "application"
    assert em.get(keys[0]).startswith("<")
    # chạy lại: không upload trùng
    r = await em.sync(bot, game.db)
    assert r["matched"] == 5 and r["uploaded"] == 0 and bot.uploads == 5
    # emoji bị xóa trên Discord → upload lại, ID mới
    old_id = em.ids[keys[0]]
    del bot.app[em.icons[keys[0]]["name"]]
    r = await em.sync(bot, game.db)
    assert r["reuploaded"] == 1 and em.ids[keys[0]] != old_id
    # bị xóa và không cho upload → fallback unicode, không crash
    del bot.app[em.icons[keys[1]]["name"]]
    await em.sync(bot, game.db, upload=False)
    assert not em.get(keys[1]).startswith("<:")


async def test_emoji_sync_respects_limit(game):
    em = game.emoji
    em.icons = {k: em.icons[k] for k in list(em.icons)[:6]}
    bot = FakeBot()
    r = await em.sync(bot, game.db, limit=2)
    assert r["uploaded"] == 2 and r["skipped_limit"] == 4


# 10. Người chơi không đủ quyền thao tác (button của người khác, admin)
async def test_owned_view_rejects_other_user(game, player):
    from tests.fakes import FakeInteraction, FakeUser
    from bot.ui import screens

    sc = await screens.main_menu(game, FakeUser(player), 1)
    view = sc.view
    other = FakeInteraction(game, user_id=2)
    assert await view.interaction_check(other) is False
    assert other.response.sent and other.response.sent[-1].get("ephemeral")
    assert await view.interaction_check(FakeInteraction(game, user_id=player)) is True


async def test_admin_permission_required(game):
    from bot.ui.admin import require_super
    from bot.core.errors import PermissionDenied
    with pytest.raises(PermissionDenied):
        require_super(game, 12345)
    require_super(game, 999)


# 11. Cảnh giới thay đổi đồng bộ với nhiệm vụ
async def test_realm_advance_syncs_quests(game, player):
    await make_breakthrough_ready(game, player)
    res = await game.realms.attempt(player, FixedRng(random.Random(1)))
    assert res["ok"] and res.get("new_realm") == 1, res
    await game.bus.dispatch_pending()
    st = await game.db.fetchval("SELECT status FROM player_quests WHERE player_id=? AND quest_id='cot_truyen_1'", (player,))
    assert st == "completed"
    # mốc cảnh giới gửi thư + nhận thưởng nhiệm vụ đúng 1 lần
    lines = await game.quests.claim(player, "cot_truyen_1")
    assert lines
    with pytest.raises(AlreadyClaimed):
        await game.quests.claim(player, "cot_truyen_1")
    ctx = await game.players.load(player)
    assert ctx.realm_idx == 1 and ctx.sub_stage == 0


async def test_breakthrough_preview_missing(game, player):
    async with game.db.tx() as tx:
        await tx.execute("UPDATE player_realms SET sub_stage=3 WHERE player_id=?", (player,))
    res = await game.realms.attempt(player, random.Random(1))
    assert res["blocked"] and res["missing"]
    assert any(c.label == "Tu vi" for c in res["missing"])


# 12. Tu luyện ngoại tuyến (bế quan theo timestamp)
async def test_offline_closed_door(game, player):
    await game.cultivation.closed_start(player, "tinh_tam", 4)
    with pytest.raises(GameError):
        await game.cultivation.cultivate(player, random.Random(1))
    clock.advance(2 * 3600)
    st = await game.cultivation.closed_status(player)
    assert st is not None
    clock.advance(3 * 3600)  # vượt thời hạn → chỉ tính tối đa số giờ đã đăng ký
    before = (await game.players.load(player)).tu_vi
    out = await game.cultivation.closed_finish(player, random.Random(1))
    after = (await game.players.load(player)).tu_vi
    assert after > before
    assert out


async def test_cultivation_fatigue_reduces_efficiency(game, player):
    rng = random.Random(3)
    gains = []
    for _ in range(8):
        r = await game.cultivation.cultivate(player, rng)
        gains.append(r.gain)
        clock.advance(61)
    assert gains[-1] < gains[0]


# 13. NPC hoạt động sau restart
async def test_npc_after_restart(tmp_path):
    cfg = make_config(tmp_path)
    g = Game(cfg)
    await g.start()
    await g.npcs.tick(random.Random(1))
    snap = {r["npc_id"]: r["last_tick"] for r in await g.db.fetchall("SELECT npc_id, last_tick FROM npcs")}
    await g.stop()
    clock.advance(3 * 3600)  # bot tắt 3 giờ
    g2 = Game(cfg)
    await g2.start()
    assert await g2.db.fetchval("SELECT COUNT(*) FROM npcs") >= 100  # không seed lại / không mất NPC
    res = await g2.npcs.tick(random.Random(2))
    after = {r["npc_id"]: r["last_tick"] for r in await g2.db.fetchall("SELECT npc_id, last_tick FROM npcs")}
    assert sum(1 for k in snap if after[k] > snap[k]) > 0
    assert res
    await g2.stop()


# 14. Database bị khóa tạm thời
async def test_database_locked_retry(game, player):
    other = sqlite3.connect(game.db.path, timeout=0.1, isolation_level=None)
    other.execute("BEGIN IMMEDIATE")

    async def release():
        await asyncio.sleep(0.4)
        other.execute("COMMIT")

    import bot.core.db as dbmod
    task = asyncio.create_task(release())
    old = dbmod.LOCK_RETRIES
    try:
        await game.giftcodes.redeem(player, "THAISOV1")  # phải chờ & thử lại, không lỗi
    finally:
        dbmod.LOCK_RETRIES = old
        await task
        other.close()
    assert await balance(game, player) >= 50000


# 15. Tài nguyên vượt giới hạn số nguyên thông thường
async def test_big_numbers(game, player):
    huge = 10**30
    async with game.db.tx() as tx:
        await game.currency.add(tx, player, "linh_thach", huge)
        await game.currency.add(tx, player, "linh_thach", huge)
    v = await balance(game, player)
    assert v >= 2 * huge
    assert isinstance(await game.db.fetchval("SELECT amount FROM player_currencies WHERE player_id=? AND currency='linh_thach'",
                                             (player,)), str)
    async with game.db.tx() as tx:
        await game.rewards.grant(tx, player, [{"type": "currency", "key": "linh_thach", "amount": str(10**25)}],
                                 source="t", idem_key="big")
    assert await balance(game, player) == v + 10**25
    assert bignum.fmt(10**30)
