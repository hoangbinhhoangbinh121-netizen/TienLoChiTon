"""Điểm khởi chạy bot Thái Sơ Đạo Giới.

    python -m bot.main

Tiền tố lệnh mặc định: `?` và `.` (VD `?tuluyen`, `.tuluyen`) + slash `/`.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
import random
import time
from pathlib import Path

import discord
from discord.ext import commands, tasks

from .cogs.base import GameCheckFailure
from .core.config import ROOT, Config
from .core.errors import GameError, OnCooldown
from .core.locks import Cooldowns
from .core.logging_setup import setup_logging
from .services.game import Game
from .ui.common import error_embed

log = logging.getLogger("thaiso.bot")
COMMAND_COOLDOWN = 1.5  # giây giữa hai lệnh của cùng một người (chống spam)


def unwrap(error: BaseException) -> BaseException:
    seen = 0
    while seen < 6:
        nxt = getattr(error, "original", None) or getattr(error, "__cause__", None)
        if nxt is None or nxt is error:
            break
        error = nxt
        seen += 1
    return error


class ThaiSoBot(commands.Bot):
    def __init__(self, config: Config):
        intents = discord.Intents.default()
        intents.message_content = True  # cần cho lệnh tiền tố ?/.
        intents.members = False
        super().__init__(command_prefix=commands.when_mentioned_or(*config.prefixes), intents=intents, help_command=None,
                         case_insensitive=True, strip_after_prefix=True,
                         allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=True))
        self.config = config
        self.game = Game(config)
        self.restart_requested = False
        self.cooldowns = Cooldowns()
        self.add_check(self._anti_spam)

    async def _anti_spam(self, ctx: commands.Context) -> bool:
        if ctx.author.bot:
            return False
        try:
            self.cooldowns.check(ctx.author.id, "command", COMMAND_COOLDOWN, "Lệnh")
        except OnCooldown as e:
            raise GameCheckFailure(e) from e
        return True

    async def setup_hook(self) -> None:
        await self.game.start()
        await self.load_extension("bot.cogs.player")
        await self.load_extension("bot.cogs.admin")
        self.tree.on_error = self.on_app_command_error
        if self.config.dev_guild_id:
            guild = discord.Object(id=self.config.dev_guild_id)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
        else:
            synced = await self.tree.sync()
        log.info("đồng bộ %d slash command", len(synced))
        for loop in (self.npc_loop, self.world_loop, self.backup_loop, self.economy_loop, self.outbox_loop):
            loop.start()
        if self.config.port:
            await self.start_health_server(self.config.port)

    async def start_health_server(self, port: int) -> None:
        """Cổng HTTP nhỏ cho hosting yêu cầu web service (trả 200 khi bot sống). Không lộ dữ liệu."""
        from aiohttp import web

        async def health(request):
            ready = self.is_ready()
            return web.json_response({"status": "ok" if ready else "starting", "guilds": len(self.guilds) if ready else 0},
                                     status=200)

        app = web.Application()
        app.add_routes([web.get("/", health), web.get("/health", health)])
        self._health_runner = web.AppRunner(app, access_log=None)
        await self._health_runner.setup()
        await web.TCPSite(self._health_runner, "0.0.0.0", port).start()
        log.info("health check http://0.0.0.0:%d/health", port)

    async def on_ready(self) -> None:
        log.info("đăng nhập %s (%s) — %d máy chủ", self.user, self.user.id if self.user else "?", len(self.guilds))
        em = self.game.emoji
        if self.config.auto_sync_emoji and not getattr(self, "_emoji_sync_started", False):
            self._emoji_sync_started = True
            if await em.pending(self.game.db):
                self.loop.create_task(self._auto_sync_emoji())

    async def _auto_sync_emoji(self) -> None:
        """Lần đầu chạy: tự tải 1013 emoji pixel lên Discord (Application Emoji) để nút/embed hiện hình pixel thay emoji mặc định."""
        em = self.game.emoji
        log.info("bắt đầu đồng bộ emoji pixel: %d/%d đã có trên Discord (chạy nền, có thể mất vài phút)", len(em.ids), len(em.icons))
        try:
            guild = self.get_guild(self.config.emoji_guild_id) if self.config.emoji_guild_id else None
            res = await em.sync(self, self.game.db, upload=True, guild=guild)
            log.info("đồng bộ emoji xong: %s — mở lại giao diện để thấy emoji mới", res)
        except Exception:
            log.exception("đồng bộ emoji thất bại (bot vẫn dùng emoji Unicode dự phòng)")

    async def restart(self) -> None:
        """Tắt sạch (đóng DB, dừng tác vụ) rồi chạy lại tiến trình bot (os.execv) để áp dụng code/dữ liệu mới."""
        self.restart_requested = True
        await self.close()

    async def close(self) -> None:
        for loop in (self.npc_loop, self.world_loop, self.backup_loop, self.economy_loop, self.outbox_loop):
            loop.cancel()
        if getattr(self, "_health_runner", None) is not None:
            await self._health_runner.cleanup()
            self._health_runner = None
        try:
            await self.game.stop()
        finally:
            await super().close()

    # ------------------------------------------------------------------ xử lý lỗi thống nhất
    async def on_command_error(self, ctx: commands.Context, error: Exception) -> None:
        err = unwrap(error)
        if isinstance(err, (commands.CommandNotFound, commands.CheckFailure)):
            return  # lệnh lạ hoặc check thất bại im lặng (bot khác, tin nhắn bot)
        if isinstance(err, GameError):
            await self._reply(ctx, error_embed(self.game, err))
            return
        if isinstance(err, (commands.MissingRequiredArgument, commands.BadArgument, commands.TooManyArguments)):
            usage = f"{ctx.clean_prefix}{ctx.command.qualified_name} {ctx.command.signature}" if ctx.command else ""
            await self._reply(ctx, error_embed(self.game, GameError(f"Tham số không hợp lệ: {err}", hint=f"Cú pháp: `{usage}`")))
            return
        if isinstance(err, discord.NotFound):
            return  # interaction hết hạn
        log.exception("lỗi lệnh %s", ctx.command, exc_info=err)
        await self._reply(ctx, error_embed(self.game, GameError("Đã xảy ra lỗi hệ thống, thao tác được hủy an toàn (không mất dữ liệu).")))

    async def on_app_command_error(self, interaction: discord.Interaction, error: Exception) -> None:
        err = unwrap(error)
        if isinstance(err, GameError):
            emb = error_embed(self.game, err)
        else:
            log.exception("lỗi slash", exc_info=err)
            emb = error_embed(self.game, GameError("Đã xảy ra lỗi hệ thống."))
        try:
            if interaction.response.is_done():
                await interaction.followup.send(embed=emb, ephemeral=True)
            else:
                await interaction.response.send_message(embed=emb, ephemeral=True)
        except discord.HTTPException:
            pass

    async def _reply(self, ctx: commands.Context, emb: discord.Embed) -> None:
        try:
            await ctx.send(embed=emb, ephemeral=True)
        except discord.HTTPException:
            pass

    # ------------------------------------------------------------------ tác vụ nền (dùng timestamp, không task riêng mỗi người chơi)
    @tasks.loop(minutes=1)
    async def npc_loop(self):
        await self.game.npcs.tick()

    @tasks.loop(minutes=30)
    async def world_loop(self):
        await self.game.heaven.tick()
        if random.random() < 0.35:
            await self.game.world.maybe_start_event()
        else:
            await self.game.world.refresh_events()

    @tasks.loop(minutes=60)
    async def backup_loop(self):
        cfg = self.config
        autos = [r for r in self.game.backups.list() if r["kind"] == "auto"]
        if autos and time.time() - autos[0]["mtime"] < cfg.backup_interval_min * 60:
            return
        dest = await self.game.backups.create("auto")
        errs = await self.game.db.integrity_check()
        if errs:
            log.error("integrity_check phát hiện lỗi: %s", errs[:5])
        self.game.backups.prune(cfg.backup_keep)
        log.info("sao lưu %s", dest.name)

    @tasks.loop(minutes=15)
    async def economy_loop(self):
        await self.game.economy.recompute_price_index()

    @tasks.loop(seconds=30)
    async def outbox_loop(self):
        await self.game.bus.dispatch_pending()  # khôi phục event lỗi/treo (idempotent)

    @npc_loop.error
    @world_loop.error
    @backup_loop.error
    @economy_loop.error
    @outbox_loop.error
    async def _loop_error(self, error):  # pragma: no cover
        log.exception("tác vụ nền lỗi", exc_info=error)


def main() -> None:
    from .core.envsetup import ensure_env
    env_dir = Path(os.getenv("THAISO_ENV_DIR") or ROOT)  # thư mục chứa .env (mặc định: thư mục bot)
    if not ensure_env(env_dir):
        raise SystemExit(1)
    try:  # nạp lại .env vừa tạo / bổ sung (biến môi trường của hosting vẫn được ưu tiên)
        from dotenv import load_dotenv
        load_dotenv(env_dir / ".env")
    except ImportError:  # pragma: no cover
        pass
    config = Config.from_env()
    setup_logging(config.log_level, config.log_json)
    if not config.token:
        raise SystemExit("Thiếu DISCORD_TOKEN trong .env (xem .env.example).")
    if config.token.count(".") != 2:
        raise SystemExit("DISCORD_TOKEN không đúng dạng token bot (phải có 3 phần ngăn bởi dấu chấm). Có thể bạn đã dán nhầm "
                         "Application ID hoặc Client Secret. Lấy token tại Developer Portal → Bot → Reset Token.")
    bot = ThaiSoBot(config)
    try:
        asyncio.run(_run(bot))
        if bot.restart_requested:
            log.info("khởi động lại bot…")
            os.chdir(ROOT)
            os.execv(sys.executable, [sys.executable, "-m", "bot.main"])
    except discord.LoginFailure:
        raise SystemExit("Discord từ chối token (401 Unauthorized). Token sai, đã bị reset, hoặc dán thừa ký tự. "
                         "Vào Developer Portal → Bot → Reset Token, dán token mới vào DISCORD_TOKEN trong .env rồi chạy lại.")
    except discord.PrivilegedIntentsRequired:
        raise SystemExit("Chưa bật Message Content Intent: Developer Portal → Bot → Privileged Gateway Intents → bật "
                         "MESSAGE CONTENT INTENT (và SERVER MEMBERS INTENT nếu có), lưu lại rồi chạy lại.")


async def _run(bot: ThaiSoBot) -> None:
    async with bot:
        await bot.start(bot.config.token)


if __name__ == "__main__":
    main()
