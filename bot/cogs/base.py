"""Tiện ích chung cho cog: chạy screen, gửi phản hồi cho cả prefix (?/.) lẫn slash."""
from __future__ import annotations

import discord
from discord.ext import commands

from ..core.errors import GameError
from ..ui.common import Screen, send_screen


class GameCheckFailure(commands.CheckFailure):
    """Bọc GameError phát sinh trong check (chống spam, phân quyền) để discord.py định tuyến về on_command_error."""

    def __init__(self, original: GameError):
        super().__init__(original.message)
        self.original = original


class GameCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.game = bot.game

    async def show(self, ctx: commands.Context, builder, *args, ephemeral: bool = False, **kwargs) -> None:
        """Dựng Screen rồi gửi. Lỗi GameError được bộ xử lý lỗi toàn cục hiển thị."""
        if ctx.interaction and not ctx.interaction.response.is_done():
            await ctx.defer(ephemeral=ephemeral)
        scr: Screen = await builder(self.game, ctx.author, ctx.guild.id if ctx.guild else None, *args, **kwargs)
        await send_screen(ctx, scr, ephemeral=ephemeral)

    async def send_embed(self, ctx: commands.Context, embed: discord.Embed, view: discord.ui.View | None = None, **kw):
        kwargs = {"embed": embed} | kw
        if view is not None:
            kwargs["view"] = view
        msg = await ctx.send(**kwargs)
        if view is not None and hasattr(view, "message"):
            view.message = msg
        return msg
