"""Kiểm thử lớp Discord: nạp cog, đăng ký slash/prefix, tiền tố '.', gọi thật từng lệnh với Context giả."""
from __future__ import annotations

import inspect
import logging
import re

import discord
import pytest

from bot.core.errors import GameError
from bot.main import ThaiSoBot, unwrap

from .conftest import make_config, new_player
from .fakes import FakeGuild, FakeMessage, FakeUser


class FakeCtx:
    def __init__(self, bot, user_id=1, admin=False):
        self.bot = bot
        self.author = FakeUser(user_id, admin)
        self.guild = FakeGuild(1)
        self.interaction = None
        self.channel = None
        self.message = FakeMessage()
        self.sent: list[dict] = []
        self.prefix = "."

    async def send(self, content=None, **kw):
        self.sent.append({"content": content, **kw})
        return FakeMessage()

    async def defer(self, **kw):
        pass

    async def reply(self, content=None, **kw):
        return await self.send(content, **kw)


@pytest.fixture
async def bot(tmp_path):
    b = ThaiSoBot(make_config(tmp_path))
    await b.game.start()
    await b.load_extension("bot.cogs.player")
    await b.load_extension("bot.cogs.admin")
    yield b
    await b.game.stop()


async def test_prefixes_include_dot(bot):
    assert "?" in bot.config.prefixes and "." in bot.config.prefixes


async def test_core_commands_registered(bot):
    required = ["nhapdao", "hoso", "profile", "tuluyen", "bequan", "ngodao", "dotpha", "phahan", "linhcan", "thechat", "daochung",
                "daodao", "noicanh", "congphap", "thanthong", "tuido", "phapbao", "trangbi", "linhthu", "nghenghiep", "thegioi",
                "bando", "khampha", "npc", "daohuu", "thach", "phoban", "boss", "tongmon", "luanhoi", "chuyenthe", "cho", "giaodich",
                "cuahang", "nhiemvu", "code", "giftcode", "denbu", "denbucu", "lichsudenbu", "phucloi", "diemdanh", "thu", "thanhtuu",
                "admin"]
    for name in required:
        assert bot.get_command(name) is not None, name
    assert bot.get_command("tl").name == "tuluyen"
    assert bot.get_command("thach dau") is not None


async def test_slash_tree(bot):
    names = {c.name for c in bot.tree.get_commands()}
    for n in ("tuluyen", "giftcode", "denbu", "admin", "nhapdao"):
        assert n in names
    admin = bot.tree.get_command("admin")
    assert admin.default_permissions.administrator
    sub = {c.name: {x.name for x in getattr(c, "commands", [])} for c in admin.commands}
    assert {"create", "edit", "disable", "list", "stats"} <= sub["code"]
    assert {"create", "publish", "archive", "reopen", "import", "history", "preview"} <= sub["compensation"]
    for c in bot.tree.get_commands():
        c.to_dict(bot.tree)  # payload hợp lệ để đồng bộ


NEEDS_ARGS = {"didi", "dung", "khoa", "giaodich", "thachdau"}


async def test_invoke_every_prefix_command(bot, caplog):
    """Gọi callback thật của mọi lệnh người chơi (tham số mặc định). GameError = phản hồi hợp lệ; lỗi khác = FAIL."""
    caplog.set_level(logging.ERROR)
    await new_player(bot.game, 1)
    await bot.game.bus.dispatch_pending()
    called, game_errors = 0, 0
    for cmd in bot.walk_commands():
        if cmd.cog is None or cmd.qualified_name.startswith("admin") or cmd.name in NEEDS_ARGS:
            continue
        params = list(inspect.signature(cmd.callback).parameters.values())[2:]
        if any(p.default is inspect.Parameter.empty for p in params):
            continue
        ctx = FakeCtx(bot)
        kwargs = {p.name: (p.default.default if hasattr(p.default, "default") else p.default) for p in params}
        try:
            await cmd.callback(cmd.cog, ctx, **kwargs)
        except GameError:
            game_errors += 1
        except discord.ext.commands.CommandError as e:
            assert isinstance(unwrap(e), GameError), f"{cmd.qualified_name}: {e!r}"
        called += 1
    bad = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert not bad, [r.getMessage() for r in bad]
    assert called >= 45, called


async def test_dot_tuluyen_sends_screen(bot):
    await new_player(bot.game, 1)
    ctx = FakeCtx(bot)
    cmd = bot.get_command("tuluyen")
    await cmd.callback(cmd.cog, ctx)
    assert ctx.sent and ctx.sent[0]["embed"].title
    assert "Tu" in ctx.sent[0]["embed"].title


async def test_code_without_argument_shows_button(bot):
    await new_player(bot.game, 1)
    ctx = FakeCtx(bot)
    cmd = bot.get_command("code")
    await cmd.callback(cmd.cog, ctx)
    view = ctx.sent[0]["view"]
    labels = [c.label for c in view.children if isinstance(c, discord.ui.Button)]
    assert any("code" in (l or "").lower() or "mã" in (l or "").lower() for l in labels), labels


async def test_admin_cog_check(bot):
    cog = bot.get_cog("Quản trị") or next(c for c in bot.cogs.values() if "admin" in type(c).__name__.lower())
    ctx = FakeCtx(bot, user_id=5)
    with pytest.raises(Exception) as ei:
        await cog.cog_check(ctx)
    assert "quyền" in str(ei.value).lower() or isinstance(unwrap(ei.value), GameError)
    ctx = FakeCtx(bot, user_id=999)
    assert await cog.cog_check(ctx)


async def test_health_server(tmp_path):
    import aiohttp
    b = ThaiSoBot(make_config(tmp_path))
    await b.start_health_server(0)  # cổng 0 = hệ điều hành chọn cổng trống
    port = b._health_runner.addresses[0][1]
    async with aiohttp.ClientSession() as s, s.get(f"http://127.0.0.1:{port}/health") as r:
        assert r.status == 200 and (await r.json())["status"] in ("ok", "starting")
    await b._health_runner.cleanup()


def test_root_main_entrypoint_runs(tmp_path):
    import subprocess
    import sys
    from .conftest import ROOT
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "THAISO_ENV_DIR": str(tmp_path)}
    r = subprocess.run([sys.executable, str(ROOT / "main.py")], capture_output=True, text=True, env=env, cwd=tmp_path, timeout=60,
                       stdin=subprocess.DEVNULL)
    assert r.returncode == 1 and "DISCORD_TOKEN" in r.stdout  # hosting (không có bàn phím): tạo .env rồi báo cần điền token
    created = (tmp_path / ".env").read_text(encoding="utf-8")
    assert "DISCORD_TOKEN=\n" in created and re.search(r"LEGACY_IMPORT_SECRET=[0-9a-f]{64}", created)
