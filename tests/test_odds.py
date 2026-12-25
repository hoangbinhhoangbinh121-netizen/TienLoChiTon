"""Bảng tỉ lệ rơi & tư chất: số liệu khớp với gameplay thật, giao diện mọi mục hoạt động."""
from __future__ import annotations

import random
from collections import Counter

import discord
import pytest

from bot.services.odds import pct
from bot.ui import odds as uo

from .conftest import new_player
from .fakes import FakeInteraction
from .test_ui_smoke import components, errors, fill_modal  # noqa: F401


def test_explore_outcomes_sum_to_one(game):
    for reg in game.reg.region_list:
        assert abs(sum(p for _, p in game.odds.explore_outcomes(reg["id"])) - 1) < 1e-9


def test_probabilities_in_range(game):
    for iid, src in game.odds.item_sources().items():
        assert iid in game.reg.items
        for _, _, p in src:
            assert 0 < p <= 1, (iid, p)


def test_root_table_matches_real_rolls(game):
    """Quay linh căn thật 20 000 lần (đúng hàm khi nhập đạo) — tần suất theo phẩm khớp bảng ±1%."""
    for origin in (None, "thien_dia_di_linh"):
        table = {s["grade"]["id"]: s["chance"] for s in game.odds.root_grade_summary(origin)}
        assert abs(sum(table.values()) - 1) < 1e-9
        rng = random.Random(7)
        n = 20000
        got = Counter(game.odds.root_grade(game.reg.roots[game.players.roll_root(rng, origin or "pham_nhan")[0]])["id"]
                      for _ in range(n))
        for g, p in table.items():
            assert abs(got[g] / n - p) < 0.01, (origin, g, got[g] / n, p)
    assert game.odds.root_grade_summary("thien_dia_di_linh")[0]["chance"] > game.odds.root_grade_summary(None)[0]["chance"]


def test_body_table_matches_real_rolls(game):
    rows = {r["id"]: r["chance"] for r in game.odds.body_table("co_toc_hau_due")}
    rng = random.Random(3)
    n = 20000
    got = Counter(game.players.roll_body(rng, "co_toc_hau_due") for _ in range(n))
    for b, p in rows.items():
        assert abs(got[b] / n - p) < 0.01


async def test_explore_matches_simulation(game, player):
    """Khám phá thật 1500 lần: tần suất từng loại kết quả và tài nguyên thường khớp bảng (±3%)."""
    from bot.core import clock
    reg = game.reg.regions["thanh_van_tran"]
    rng = random.Random(11)
    n = 1500
    kinds, res_hits = Counter(), Counter()
    target = reg["resources"][0]
    expected = dict(game.odds.explore_outcomes(reg["id"]))
    for _ in range(n):
        clock.advance(31)
        expected_now = dict(game.odds.explore_outcomes(reg["id"]))  # thời tiết có thể đổi theo thời gian
        out = await game.world.explore(player, rng)
        kinds[out["kind"]] += 1
        if out["kind"] == "resource" and any(game.reg.items[target]["name"] in ln and "Thu thập" in ln for ln in out["lines"]):
            res_hits[target] += 1
        assert abs(sum(expected_now.values()) - 1) < 1e-9
    for k, p in expected.items():
        assert abs(kinds[k] / n - p) < 0.03, (k, kinds[k] / n, p)
    common = game.reg.odds["explore"]["common_slots"]
    assert abs(res_hits[target] / max(1, kinds["resource"]) - 1 / common) < 0.05


def test_boss_and_other_sources(game):
    b = next(iter(game.reg.bosses.values()))
    rows = game.odds.boss_drops(b)
    assert rows and all(abs(sum(r["items"].values()) - r["chance"]) < 1e-9 for r in rows)
    other = game.odds.other_sources()
    assert "Cửa hàng" in other["tu_linh_dan"]
    # mọi vật phẩm có ít nhất 1 nguồn được liệt kê (rơi hoặc cố định) hoặc nằm trong mục "khác"
    assert len(game.odds.item_sources()) + len(game.odds.unobtainable_by_drop()) == len(game.reg.items)


def test_pct_format():
    assert pct(0.35) == "35%" and pct(0.048) == "4.80%" and pct(0.0024) == "0.24%" and pct(1e-6) == "<0.01%" and pct(1) == "100%"


def test_find_items(game):
    assert uo.find_items(game, "tu linh dan")[0]["id"] == "tu_linh_dan"
    assert len(uo.find_items(game, "Yêu Đan")) > 1


def _embed_ok(e: discord.Embed):
    assert len(e) <= 6000 and len(e.fields) <= 25
    for f in e.fields:
        assert len(f.value) <= 1024


@pytest.mark.parametrize("section", list(uo.DROP_SECTIONS))
async def test_drop_screen_sections(game, errors, section):
    user = type("U", (), {"id": 5})()  # chưa nhập đạo vẫn xem được
    scr = await uo.drop_screen(game, user, 1, section, "thanh_van_tran", 0)
    _embed_ok(scr.embed)
    for c in components(scr.view):
        i = FakeInteraction(game, user_id=5)
        if isinstance(c, discord.ui.Select):
            c._values = [c.options[-1].value]
        await c.callback(i)
        if i.modal:
            fill_modal(i.modal)
            await i.modal.on_submit(FakeInteraction(game, user_id=5))
        if i.last_edit and i.last_edit.get("embed"):
            _embed_ok(i.last_edit["embed"])
    errors(f"drop {section}")


async def test_all_pages_fit_discord_limits(game):
    user = type("U", (), {"id": 5})()
    for section in ("tatca", "khac", "boss"):
        page = 0
        while True:
            scr = await uo.drop_screen(game, user, 1, section, None, page)
            _embed_ok(scr.embed)
            nxt = [c for c in components(scr.view) if getattr(c, "label", "") == "Trang sau"]
            if not nxt or nxt[0].disabled:
                break
            page += 1
        assert page >= 1 or section == "boss"


@pytest.mark.parametrize("section", list(uo.APT_SECTIONS))
async def test_aptitude_sections(game, errors, section):
    await new_player(game, 1)
    user = type("U", (), {"id": 1})()
    scr = await uo.aptitude_screen(game, user, 1, section)
    _embed_ok(scr.embed)
    assert "Phàm Nhân" in scr.embed.description or "Xuất thân" in scr.embed.description
    for c in components(scr.view):
        i = FakeInteraction(game, user_id=1)
        if isinstance(c, discord.ui.Select):
            c._values = [c.options[-1].value]
        await c.callback(i)
    errors(f"aptitude {section}")


async def test_item_search_modal(game, errors):
    m = uo.item_search_modal(game)
    m.inputs["q"]._value = "Tụ Linh Đan"
    i = FakeInteraction(game, user_id=5)
    await m.on_submit(i)
    e = i.response.sent[0]["embed"]
    assert "Tụ Linh Đan" in e.title and any("Cửa hàng" in f.value for f in e.fields)
    m.inputs["q"]._value = "Yêu Đan"
    i = FakeInteraction(game, user_id=5)
    await m.on_submit(i)
    assert isinstance(i.response.sent[0]["view"].children[0], discord.ui.Select)
    m.inputs["q"]._value = "khongcotrongame"
    i = FakeInteraction(game, user_id=5)
    await m.on_submit(i)
    assert "Không tìm thấy" in i.response.sent[0]["embed"].description
    errors("search")


async def test_search_nonexistent_name_suggests(game, errors):
    """“Tụ Linh Thạch” không tồn tại → gợi ý Tụ Linh Đan / Linh Thạch thay vì báo lỗi trơn."""
    m = uo.item_search_modal(game)
    m.inputs["q"]._value = "tụ linh thạch"
    i = FakeInteraction(game, user_id=5)
    await m.on_submit(i)
    sent = i.response.sent[0]
    assert "Có phải bạn tìm" in sent["embed"].description
    vals = [o.value for o in sent["view"].children[0].options]
    assert "cur:linh_thach" in vals and "tu_linh_dan" in vals
    # chọn tiền tệ trong gợi ý
    sel = sent["view"].children[0]
    sel._values = ["cur:linh_thach"]
    j = FakeInteraction(game, user_id=5)
    await sel.callback(j)
    errors("suggest")


async def test_search_currency(game, errors):
    m = uo.item_search_modal(game)
    m.inputs["q"]._value = "Linh Thạch"
    i = FakeInteraction(game, user_id=5)
    await m.on_submit(i)
    e = i.response.sent[0]["embed"]
    assert "tiền tệ" in e.description and any("trận thắng" in f.value for f in e.fields)
    errors("currency")


def test_every_item_has_a_source(game):
    """Không còn vật phẩm nào 'chết': mọi vật phẩm đều rơi ngẫu nhiên hoặc có nguồn cố định."""
    src, other = game.odds.item_sources(), game.odds.other_sources()
    missing = [i["name"] for i in game.reg.items.values() if i["id"] not in src and i["id"] not in other]
    assert missing == []


def test_breakthrough_stones_reachable(game):
    """Đạo Tinh Thạch của mỗi cảnh giới rơi được từ quái không cao hơn cảnh giới đó quá 2 cấp."""
    t = next(t for t in game.reg.odds["loot_tables"] if t["id"] == "dao_tinh_thach")
    for r in game.reg.realms:
        sp = r["special_resource"]
        ok = any(sp in {i["id"] for i in game.combat.loot_pool(t, tier)} for tier in range(0, r["idx"] + 3))
        assert ok, r["name"]


async def test_roll_loot_matches_table(game, player):
    """Quay bảng rơi thật 6000 lần (nguồn boss, cấp 9): tần suất theo bảng khớp ±1.5%."""
    rng = random.Random(5)
    n, got = 6000, Counter()
    async with game.db.tx() as tx:
        for _ in range(n):
            for ln in await game.combat.roll_loot(tx, player, "boss", 9, rng, origin="test"):
                got[ln.rsplit("(", 1)[1].rstrip(")")] += 1
    for t in game.reg.odds["loot_tables"]:
        if t["chance"].get("boss") and game.combat.loot_pool(t, 9):
            assert abs(got[t["name"].lower()] / n - t["chance"]["boss"]) < 0.015, t["id"]
    expected = game.odds.loot_drops("boss", 9)
    assert abs(sum(expected.values()) - sum(t["chance"].get("boss", 0) for t in game.reg.odds["loot_tables"] if game.combat.loot_pool(t, 9))) < 1e-9


async def test_world_event_gives_event_item(game, player):
    """Tham gia sự kiện thế giới nhận thêm 1 vật phẩm sự kiện (Lồng Đèn, Bánh Chưng Tiên…)."""
    here = await game.db.fetchval("SELECT current_region FROM players WHERE player_id=?", (player,))
    for seed in range(200):
        await game.world.maybe_start_event(random.Random(seed), force=True)
        if game.world._events_in(here):
            break
    lines = await game.world.join_event(player)
    names = [i["name"] for i in game.world.event_item_pool()]
    assert any(n in lines[0] for n in names)
    inv = await game.db.fetchall("SELECT item_id FROM player_inventory WHERE player_id=?", (player,))
    assert {r["item_id"] for r in inv} & {i["id"] for i in game.world.event_item_pool()}
