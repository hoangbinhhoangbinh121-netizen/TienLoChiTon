"""Giao diện & lệnh sao lưu / khôi phục / cài file: bấm từng nút, phân quyền, gửi file riêng tư."""
from __future__ import annotations

import logging

import discord
import pytest

from bot.ui import backup as ub

from .conftest import new_player
from .fakes import FakeInteraction
from .test_bot_commands import FakeCtx, bot  # noqa: F401  (fixture)
from .test_ui_smoke import components, errors, fill_modal  # noqa: F401  (fixture)

ADMIN = 999


def btn(view, label):
    return next(c for c in components(view) if getattr(c, "label", None) == label)


def last_screen(inter):
    kw = inter.last_edit or {}
    return kw.get("embed"), kw.get("view")


async def test_backup_screen_buttons(game, errors):
    await new_player(game, 1)
    scr = await ub.backup_screen(game, type("U", (), {"id": ADMIN})())
    labels = [getattr(c, "label", None) for c in components(scr.view)]
    assert {"Sao lưu ngay", "Sao lưu & tải về", "Cài file / ghi đè"} <= set(labels)

    i = FakeInteraction(game, user_id=ADMIN)
    await btn(scr.view, "Sao lưu ngay").callback(i)
    e, v = last_screen(i)
    assert "Đã sao lưu" in e.description and len(game.backups.list()) == 1

    i = FakeInteraction(game, user_id=ADMIN)
    await btn(v, "Sao lưu & tải về").callback(i)
    sent = i.followup.sent[0]
    assert isinstance(sent["file"], discord.File) and sent["ephemeral"] and sent["file"].filename.endswith(".zip")
    assert not list((game.backups.dir / "_send").glob("*"))  # file nén tạm đã dọn

    i = FakeInteraction(game, user_id=ADMIN)
    await btn(v, "Cài file / ghi đè").callback(i)
    assert i.modal is not None
    fill_modal(i.modal)  # url = "Thanh Van" → lỗi nghiệp vụ, không phải lỗi hệ thống
    i2 = FakeInteraction(game, user_id=ADMIN)
    await i.modal.on_submit(i2)
    assert "https" in i2.followup.sent[0]["embed"].description
    errors("backup screen")


async def test_restore_flow_through_buttons(game, errors):
    await new_player(game, 1)
    snap = await game.backups.create("manual")
    await new_player(game, 2, name="Bach Van")
    scr = await ub.backup_screen(game, type("U", (), {"id": ADMIN})())
    sel = next(c for c in components(scr.view) if isinstance(c, discord.ui.Select))
    sel._values = [snap.name]
    i = FakeInteraction(game, user_id=ADMIN)
    await sel.callback(i)
    _, detail = last_screen(i)
    i = FakeInteraction(game, user_id=ADMIN)
    await btn(detail, "Khôi phục bản này").callback(i)
    _, confirm = last_screen(i)
    i = FakeInteraction(game, user_id=ADMIN)
    await btn(confirm, "Xác nhận ghi đè").callback(i)
    e, _ = last_screen(i)
    assert e.title.endswith("Hoàn tất")
    assert await game.db.fetchval("SELECT COUNT(*) FROM players") == 1
    errors("restore flow")


async def test_non_admin_cannot_use_buttons(game):
    await new_player(game, 1)
    scr = await ub.backup_screen(game, type("U", (), {"id": 1})())  # người thường tự mở được view (đã bị chặn ở lệnh)
    i = FakeInteraction(game, user_id=1)
    await btn(scr.view, "Sao lưu ngay").callback(i)
    assert not game.backups.list()
    assert "ADMIN_IDS" in i.response.sent[0]["embed"].description


async def test_result_restart_button(game):
    scr = ub.result_screen(game, type("U", (), {"id": ADMIN})(), {"kind": "update", "written": 3, "backup": "x.zip", "needs_restart": True})
    called = []
    i = FakeInteraction(game, user_id=ADMIN)

    async def restart():
        called.append(1)
    i.client.restart = restart
    await btn(scr.view, "Khởi động lại bot").callback(i)
    assert called


async def test_commands_registered_and_admin_only(bot, caplog):  # noqa: F811
    for name in ("backupdb", "saoluu", "khoiphuc", "caifile", "dungbackup", "khoidonglai"):
        assert bot.get_command(name) is not None, name
        slash = bot.tree.get_command(name)
        assert slash is not None and slash.default_permissions.administrator, name
    caifile = bot.tree.get_command("caifile")
    assert {p.name for p in caifile.parameters} == {"loai", "link", "tep"}
    assert [c.value for c in next(p for p in caifile.parameters if p.name == "loai").choices] == ["db", "assets", "data", "update"]
    # người thường: bị từ chối ở cog_check
    cog = bot.get_command("saoluu").cog
    with pytest.raises(Exception):
        await cog.cog_check(FakeCtx(bot, user_id=5))


async def test_backupdb_prefix_sends_dm(bot):  # noqa: F811
    await new_player(bot.game, 1)
    ctx = FakeCtx(bot, user_id=ADMIN)
    dms = []

    async def send(content=None, **kw):
        dms.append({"content": content, **kw})
    ctx.author.send = send
    cmd = bot.get_command("backupdb")
    await cmd.callback(cmd.cog, ctx)
    assert dms and isinstance(dms[0]["file"], discord.File)  # file chỉ gửi vào tin nhắn riêng
    assert all("file" not in m for m in ctx.sent)               # không lộ ra kênh
    assert "Sao lưu hoàn tất" in ctx.sent[0]["embed"].title


async def test_caifile_without_args_shows_help(bot, caplog):  # noqa: F811
    caplog.set_level(logging.ERROR)
    ctx = FakeCtx(bot, user_id=ADMIN)
    dms = []

    async def send(content=None, **kw):
        dms.append({"content": content, **kw})
        from .fakes import FakeMessage
        return FakeMessage()
    ctx.author.send = send
    cmd = bot.get_command("caifile")
    await cmd.callback(cmd.cog, ctx)
    assert "Google Drive" in dms[0]["embed"].description
    labels = [c.label for c in dms[0]["view"].children]
    assert "Nhập link" in labels
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


async def test_dungbackup_uses_backupdb_file(bot, caplog):  # noqa: F811
    """File nhận từ ?backupdb → ?dungbackup kèm file → màn hình xác nhận khôi phục; xác nhận → dữ liệu trở lại."""
    from .test_backup import FakeAttachment
    caplog.set_level(logging.ERROR)
    game = bot.game
    await new_player(game, 1)
    p = await game.backups.create("manual", ADMIN)                     # chính file ?backupdb gửi cho admin
    await new_player(game, 2, name="Bach Van")                        # dữ liệu phát sinh sau khi sao lưu
    ctx = FakeCtx(bot, user_id=ADMIN)
    dms = []

    async def send(content=None, **kw):
        dms.append({"content": content, **kw})
        from .fakes import FakeMessage
        return FakeMessage()
    ctx.author.send = send
    cmd = bot.get_command("dungbackup")
    assert {"napdb", "loaddb"} <= set(cmd.aliases)
    await cmd.callback(cmd.cog, ctx, FakeAttachment(p))
    e, v = dms[-1]["embed"], dms[-1]["view"]
    assert "Database" in e.title or "database" in (e.description or "").lower() or e.fields
    ok = next(c for c in v.children if "Xác nhận" in (c.label or ""))
    from .fakes import FakeInteraction
    i = FakeInteraction(game, user_id=ADMIN)
    await ok.callback(i)
    assert await game.db.fetchval("SELECT COUNT(*) FROM players WHERE player_id=2", (), 0) == 0
    assert await game.db.fetchval("SELECT COUNT(*) FROM players WHERE player_id=1", (), 0) == 1
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]
    # không có file → hiện hướng dẫn
    await cmd.callback(cmd.cog, ctx)
    assert "Google Drive" in dms[-1]["embed"].description
