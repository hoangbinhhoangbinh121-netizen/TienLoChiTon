"""Kiểm thử giao diện: dựng MỌI màn hình đã đăng ký, bấm MỌI button / chọn MỌI select / gửi MỌI modal.

Mục tiêu: chứng minh không có button nào thiếu callback hoặc callback lỗi runtime.
Lỗi nghiệp vụ (GameError → embed báo lỗi) là hợp lệ; exception hệ thống bị log 'view callback error'/'modal error' → FAIL.
"""
from __future__ import annotations

import logging
import random

import discord
import pytest

from bot.core.errors import GameError

from bot.ui.common import FormModal, OwnedView
from bot.ui.registry import SCREENS, load_all

from .conftest import new_player
from .fakes import FakeInteraction, FakeUser

load_all()
PRESSED: dict[str, int] = {}

MENU_KEYS = ["hoso", "tuluyen", "ngodao", "dotpha", "daodao", "noicanh", "congphap", "phapbao", "linhthu", "nghenghiep",
             "thegioi", "tongmon", "tuido", "nhiemvu", "phucloi", "code", "denbu", "denbucu", "caidat"]


async def rich_player(game, pid=1):
    """Nhân vật có đủ dữ liệu để mọi màn hình hiển thị đầy đủ nút."""
    await new_player(game, pid)
    await game.giftcodes.redeem(pid, "THAISOV1")
    await game.giftcodes.redeem(pid, "KHAIDAOKYNGUYEN")
    async with game.db.tx() as tx:
        await game.currency.add(tx, pid, "linh_thach", 10**9)
        for cur in game.reg.currencies:
            await game.currency.add(tx, pid, cur, 10**6)
    rng = random.Random(5)
    for _ in range(4):
        try:
            await game.world.explore(pid, rng)
        except Exception:
            pass
    pkg = await game.compensation.create(999, name="Bảo trì", kind="bao_tri", template="bao_tri_lon", retroactive=True)
    await game.compensation.publish(999, pkg)
    old = await game.compensation.create(999, name="Cũ", kind="cap_nhat", template="bao_tri_lon", retroactive=True)
    await game.compensation.publish(999, old)
    await game.compensation.archive(999, old)
    async with game.db.tx() as tx:
        await game.mail.send(tx, recipient=pid, title="Thư test", body="Nội dung",
                             attachments=[{"type": "currency", "key": "linh_thach", "amount": "10"}])
    sp = next(iter(game.reg.beasts))
    async with game.db.tx() as tx:
        await tx.execute("UPDATE player_realms SET realm_idx=6, highest_realm=6 WHERE player_id=?", (pid,))
        await tx.execute("INSERT INTO player_beasts(player_id, species_id, personality, obtained_at, active) VALUES (?,?,?,?,1)",
                         (pid, sp, game.reg.meta["personalities"][0], 0))
    await game.sects.create(pid, "Thanh Van Tong", "Tông môn test")
    await game.professions.learn(pid, next(iter(game.reg.professions)))
    await game.bus.dispatch_pending()


def fill_modal(modal: discord.ui.Modal) -> None:
    for item in modal.children:
        if isinstance(item, discord.ui.TextInput):
            label = item._underlying.label or ""
            item._value = item.default or ("1" if "số" in label.lower() else "Thanh Van")


@pytest.fixture
def errors(caplog):
    caplog.set_level(logging.ERROR)

    def check(where):
        bad = [r for r in caplog.records if r.levelno >= logging.ERROR]
        caplog.clear()
        assert not bad, f"{where}: " + "; ".join(f"{r.getMessage()} {r.exc_text or ''}" for r in bad)
    return check


def test_menu_keys_registered():
    for k in MENU_KEYS:
        assert k in SCREENS, k


def components(view: discord.ui.View):
    return [c for c in view.children if isinstance(c, (discord.ui.Button, discord.ui.Select)) and not getattr(c, "url", None)]


async def press(game, comp, user_id=1):
    inter = FakeInteraction(game, user_id=user_id)
    if isinstance(comp, discord.ui.Select):
        comp._values = [comp.options[0].value] if comp.options else []
    await comp.callback(inter)
    if isinstance(inter.modal, FormModal):
        fill_modal(inter.modal)
        await inter.modal.on_submit(FakeInteraction(game, user_id=user_id))
    return inter


@pytest.mark.parametrize("key", sorted(SCREENS))
async def test_every_screen_every_component(game, errors, key):
    await rich_player(game)
    builder = SCREENS[key]
    user = FakeUser(1)
    try:
        scr = await builder(game, user, 1)
    except GameError as e:  # màn hình hành động (khám phá, bí cảnh...) bị chặn hợp lệ bởi điều kiện/hồi chiêu
        assert e.message
        return
    assert scr.embed is not None and len(scr.embed) <= 6000
    errors(f"build {key}")
    if scr.view is None:
        return
    n = len(components(scr.view))
    pressed = 0
    for i in range(n):
        try:
            scr = await builder(game, user, 1)  # dựng lại để mỗi thao tác bắt đầu từ trạng thái sạch
        except GameError:
            break
        comps = components(scr.view)
        if i >= len(comps):
            break
        c = comps[i]
        if getattr(c, "disabled", False):
            continue
        assert c.callback is not None
        inter = await press(game, c)
        errors(f"{key}#{i} {getattr(c, 'label', None) or getattr(c, 'placeholder', '')}")
        pressed += 1
        # cấp 2: bấm tiếp các nút của màn hình vừa mở (nếu có)
        nxt = (inter.last_edit or {}).get("view")
        if isinstance(nxt, OwnedView) and nxt is not scr.view:
            for c2 in components(nxt)[:12]:
                if getattr(c2, "disabled", False):
                    continue
                await press(game, c2)
                pressed += 1
                errors(f"{key}#{i}→{getattr(c2, 'label', None) or getattr(c2, 'placeholder', '')}")
    PRESSED[key] = pressed


async def test_unregistered_user_gets_nhapdao(game, errors):
    from bot.ui.screens import main_menu, nhapdao_screen
    scr = await main_menu(game, FakeUser(77), 1)
    assert scr.view is not None
    scr = await nhapdao_screen(game, FakeUser(77), 1)
    for c in components(scr.view):
        await press(game, c, user_id=77)
        errors("nhapdao")
    # sau khi điền modal Khai mở linh căn → đã tạo nhân vật
    assert await game.players.exists(77)


def test_zz_report_pressed():
    """In số thao tác đã kiểm thử cho từng màn hình (chạy sau cùng)."""
    total = sum(PRESSED.values())
    print(f"\nUI components pressed: {total} across {len(PRESSED)} screens: {PRESSED}")
    assert total > 100
