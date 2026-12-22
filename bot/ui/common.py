"""Bộ UI dùng chung: embed chuẩn, View chỉ chủ giao diện thao tác (timeout, refresh, quay lại), phân trang, modal."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Awaitable, Callable

import discord

from ..core.config import CODENAME, VERSION
from ..core.errors import GameError
from ..core.locks import UserLocks
from ..core.text import clip

log = logging.getLogger("thaiso.ui")
BUTTON_LOCKS = UserLocks()  # chống spam button: mỗi người một thao tác giao diện tại một thời điểm
FOOTER = f"Thái Sơ Đạo Giới V{VERSION} · {CODENAME}"
COLOR_OK = 0x43A047
COLOR_ERR = 0xE53935
COLOR_INFO = 0x5C6BC0


@dataclass
class Screen:
    embed: discord.Embed
    view: discord.ui.View | None = None
    files: list[discord.File] = field(default_factory=list)


ScreenFn = Callable[[], Awaitable[Screen]]


def embed(game, title: str, emoji_key: str | None = None, *, desc: str = "", color: int = COLOR_INFO) -> discord.Embed:
    em = game.emoji.get(emoji_key) + " " if emoji_key else ""
    e = discord.Embed(title=clip(f"{em}{title}", 256), description=clip(desc, 4000), color=color)
    e.set_footer(text=FOOTER)
    return e


def add_field(e: discord.Embed, name: str, value: str, inline: bool = False) -> None:
    if len(e.fields) >= 25:
        return
    e.add_field(name=clip(name, 256) or "\u200b", value=clip(value, 1024) or "\u200b", inline=inline)


def error_embed(game, err: GameError) -> discord.Embed:
    e = embed(game, "Không thể thực hiện", "status.failed", desc=err.message, color=COLOR_ERR)
    if err.hint:
        add_field(e, "Gợi ý", err.hint)
    return e


def banner_file(game, rel: str | None) -> discord.File | None:
    if not rel:
        return None
    p = Path(game.config.assets_dir) / rel
    if not p.exists():
        return None
    return discord.File(p, filename=p.name)


def attach_banner(game, scr: Screen, rel: str | None, settings: dict | None = None) -> Screen:
    if settings is not None and not settings.get("banners", True):
        return scr
    f = banner_file(game, rel)
    if f:
        scr.files.append(f)
        scr.embed.set_image(url=f"attachment://{f.filename}")
    return scr


def lines_block(lines: list[str], limit: int = 3900) -> str:
    out, total = [], 0
    for ln in lines:
        if total + len(ln) + 1 > limit:
            out.append(f"… và {len(lines) - len(out)} dòng nữa")
            break
        out.append(ln)
        total += len(ln) + 1
    return "\n".join(out) or "—"


async def reply_error(interaction: discord.Interaction, game, err: GameError) -> None:
    try:
        if interaction.response.is_done():
            await interaction.followup.send(embed=error_embed(game, err), ephemeral=True)
        else:
            await interaction.response.send_message(embed=error_embed(game, err), ephemeral=True)
    except discord.HTTPException:  # interaction hết hạn
        pass


class OwnedView(discord.ui.View):
    """View chỉ cho chủ giao diện thao tác. Có nút Làm mới / Menu, tự vô hiệu khi hết hạn."""

    def __init__(self, game, owner_id: int, *, refresh: ScreenFn | None = None, back: bool = True, timeout: float = 180):
        super().__init__(timeout=timeout)
        self.game = game
        self.owner_id = owner_id
        self.message: discord.Message | None = None
        self.refresh_fn = refresh
        if refresh:
            self.button("Làm mới", self._refresh, emoji="🔄", style=discord.ButtonStyle.secondary, row=4)
        if back:
            self.button("Menu", self._back, emoji="🏠", style=discord.ButtonStyle.secondary, row=4)

    def button(self, label: str, callback, *, emoji: str | None = None, style=discord.ButtonStyle.primary, row: int | None = None,
               disabled: bool = False) -> discord.ui.Button:
        b = discord.ui.Button(label=clip(label, 80), emoji=self.game.emoji.button(emoji), style=style, row=row, disabled=disabled)

        async def cb(interaction: discord.Interaction, _b=b):
            await self._guarded(interaction, callback)

        b.callback = cb
        self.add_item(b)
        return b

    def select(self, placeholder: str, options: list[discord.SelectOption], callback, *, row: int | None = None,
               min_values: int = 1, max_values: int = 1) -> discord.ui.Select | None:
        if not options:
            return None
        s = discord.ui.Select(placeholder=clip(placeholder, 150), options=options[:25], row=row, min_values=min_values,
                              max_values=min(max_values, len(options[:25])))

        async def cb(interaction: discord.Interaction, _s=s):
            await self._guarded(interaction, lambda it: callback(it, _s.values))

        s.callback = cb
        self.add_item(s)
        return s

    async def _guarded(self, interaction: discord.Interaction, fn) -> None:
        try:
            async with BUTTON_LOCKS.hold(interaction.user.id):
                await fn(interaction)
        except GameError as e:
            await reply_error(interaction, self.game, e)
        except discord.NotFound:
            pass
        except Exception:
            log.exception("view callback error")
            await reply_error(interaction, self.game, GameError("Đã xảy ra lỗi hệ thống, thao tác đã được hủy an toàn."))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Đây là giao diện của người khác. Hãy mở giao diện của riêng mình.", ephemeral=True)
            return False
        return True

    async def on_timeout(self) -> None:
        for item in self.children:
            if hasattr(item, "disabled"):
                item.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass

    async def _refresh(self, interaction: discord.Interaction) -> None:
        if self.refresh_fn:
            await show(interaction, await self.refresh_fn())

    async def _back(self, interaction: discord.Interaction) -> None:
        from .screens import main_menu
        await show(interaction, await main_menu(self.game, interaction.user, interaction.guild_id))


async def show(interaction: discord.Interaction, scr: Screen) -> None:
    """Thay nội dung tin nhắn hiện tại bằng screen mới (giữ một luồng giao diện)."""
    kwargs = {"embed": scr.embed, "view": scr.view, "attachments": scr.files}
    if interaction.response.is_done():
        msg = await interaction.edit_original_response(**kwargs)
    else:
        await interaction.response.edit_message(**kwargs)
        msg = interaction.message
    if isinstance(scr.view, OwnedView):
        scr.view.message = msg


async def send_screen(ctx_or_inter, scr: Screen, *, ephemeral: bool = False):
    kwargs = {"embed": scr.embed, "files": scr.files}
    if scr.view is not None:
        kwargs["view"] = scr.view
    if isinstance(ctx_or_inter, discord.Interaction):
        if ctx_or_inter.response.is_done():
            msg = await ctx_or_inter.followup.send(ephemeral=ephemeral, wait=True, **kwargs)
        else:
            await ctx_or_inter.response.send_message(ephemeral=ephemeral, **kwargs)
            msg = await ctx_or_inter.original_response()
    else:  # commands.Context (prefix hoặc hybrid slash)
        msg = await ctx_or_inter.send(ephemeral=ephemeral, **kwargs)
    if isinstance(scr.view, OwnedView):
        scr.view.message = msg
    return msg


class Paginator(OwnedView):
    """Phân trang danh sách embed; nút Trang trước/Trang sau đồng bộ."""

    def __init__(self, game, owner_id: int, pages: list[discord.Embed], *, start: int = 0, back: bool = True, extra=None):
        super().__init__(game, owner_id, back=back)
        self.pages = pages or [embed(game, "Trống", desc="Không có dữ liệu.")]
        self.idx = max(0, min(start, len(self.pages) - 1))
        self.prev_btn = self.button("Trang trước", self._prev, emoji="◀️", style=discord.ButtonStyle.secondary, row=3)
        self.next_btn = self.button("Trang sau", self._next, emoji="▶️", style=discord.ButtonStyle.secondary, row=3)
        self._sync()
        if extra:
            extra(self)

    def _sync(self) -> None:
        self.prev_btn.disabled = self.idx == 0
        self.next_btn.disabled = self.idx >= len(self.pages) - 1
        for i, p in enumerate(self.pages):
            p.set_footer(text=f"{FOOTER} · Trang {i + 1}/{len(self.pages)}")

    @property
    def current(self) -> discord.Embed:
        return self.pages[self.idx]

    async def _prev(self, interaction):
        self.idx -= 1
        self._sync()
        await interaction.response.edit_message(embed=self.current, view=self)

    async def _next(self, interaction):
        self.idx += 1
        self._sync()
        await interaction.response.edit_message(embed=self.current, view=self)


class FormModal(discord.ui.Modal):
    """Modal tổng quát: fields = [(key, label, placeholder, default, required, long)]."""

    def __init__(self, game, title: str, fields: list[tuple], on_submit):
        super().__init__(title=clip(title, 45), timeout=300)
        self.game = game
        self._cb = on_submit
        self.inputs: dict[str, discord.ui.TextInput] = {}
        for key, label, placeholder, default, required, long in fields[:5]:
            ti = discord.ui.TextInput(label=clip(label, 45), placeholder=clip(placeholder or "", 100), default=default,
                                      required=required, style=discord.TextStyle.paragraph if long else discord.TextStyle.short,
                                      max_length=1800 if long else 200)
            self.inputs[key] = ti
            self.add_item(ti)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        values = {k: (v.value or "").strip() for k, v in self.inputs.items()}
        try:
            await self._cb(interaction, values)
        except GameError as e:
            await reply_error(interaction, self.game, e)
        except Exception:
            log.exception("modal error")
            await reply_error(interaction, self.game, GameError("Đã xảy ra lỗi hệ thống."))


def parse_int(value: str, name: str = "Giá trị", lo: int | None = None, hi: int | None = None) -> int:
    v = (value or "").replace(".", "").replace(",", "").replace("_", "").strip()
    if not v.lstrip("-").isdigit():
        raise GameError(f"{name} phải là số nguyên.")
    n = int(v)
    if lo is not None and n < lo or hi is not None and n > hi:
        raise GameError(f"{name} phải trong khoảng {lo}–{hi}.")
    return n
