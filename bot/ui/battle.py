"""Hiển thị battle log: trang tổng kết + xem diễn biến từng lượt."""
from __future__ import annotations

import discord

from .common import COLOR_ERR, COLOR_OK, Paginator, Screen, add_field, embed, lines_block

ROUNDS_PER_PAGE = 4


def battle_screen(game, owner_id: int, title: str, won: bool, rounds: list[list[str]], result_lines: list[str],
                  summary: str = "", compact: bool = False, banner_url: str | None = None) -> Screen:
    head = embed(game, title, "status.success" if won else "status.failed", color=COLOR_OK if won else COLOR_ERR,
                 desc=("**Chiến thắng!**" if won else "**Thất bại.**") + (f"\n{summary}" if summary else ""))
    add_field(head, "Số hiệp", str(len([r for r in rounds if r and not r[0].startswith("__")])), True)
    add_field(head, "Kết quả", lines_block(result_lines, 1000) if result_lines else "—")
    if rounds:
        last = [ln for r in rounds[-2:] for ln in r]
        add_field(head, "Diễn biến cuối", lines_block(last, 1000))
    if banner_url:
        head.set_image(url=banner_url)
    pages = [head]
    if not compact:
        chunk: list[str] = []
        count = 0
        for i, rnd in enumerate(rounds):
            chunk += rnd + [""]
            count += 1
            if count >= ROUNDS_PER_PAGE or i == len(rounds) - 1:
                p = embed(game, f"{title} — Nhật ký chiến đấu", "ui.battle", desc=lines_block(chunk))
                pages.append(p)
                chunk, count = [], 0
    v = Paginator(game, owner_id, pages)
    return Screen(v.current, v)


def discord_file_url(f: discord.File | None) -> str | None:
    return f"attachment://{f.filename}" if f else None
