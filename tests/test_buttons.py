"""Nút dùng icon pixel: mọi emoji Unicode trên nút đều có icon pixel; đồng bộ thay ảnh khi icon được vẽ lại."""
import re
from pathlib import Path

import discord

from bot.emoji_manager import BUTTON_MAP

ROOT = Path(__file__).resolve().parent.parent


def test_every_button_emoji_has_pixel_icon(game):
    used = set()
    for f in (ROOT / "bot").rglob("*.py"):
        for line in f.read_text(encoding="utf-8").splitlines():
            if "emoji=" in line and ".button(" in line or "self.button(" in line:
                used |= {m for m in re.findall(r'"([^"\x00-\x7F]+)"', line)}
    missing = sorted(u for u in used if u not in BUTTON_MAP)
    assert not missing, f"emoji nút chưa có icon pixel: {missing}"
    for key in BUTTON_MAP.values():
        assert game.emoji.resolve(key) in game.emoji.icons, key


def test_button_uses_pixel_after_sync(game):
    em = game.emoji
    assert em.button("◀️") == "◀️"  # chưa đồng bộ → giữ Unicode
    em.ids["btn.prev"] = 123456789012345678
    pe = em.button("◀️")
    assert isinstance(pe, discord.PartialEmoji) and pe.id == 123456789012345678


class _E:
    def __init__(self, name, i):
        self.name, self.id, self.animated, self.deleted = name, i, False, False

    async def delete(self):
        self.deleted = True


class _Bot:
    def __init__(self):
        self.emojis, self.n = [], 0

    async def fetch_application_emojis(self):
        return list(self.emojis)

    async def create_application_emoji(self, name, image):
        self.n += 1
        e = _E(name, 10 ** 17 + self.n)
        self.emojis.append(e)
        return e


async def test_sync_replaces_redrawn_icon(game, tmp_path):
    em = game.emoji
    bot = _Bot()
    r1 = await em.sync(bot, game.db, upload=True)
    assert r1["uploaded"] == len(em.icons) and await em.pending(game.db) == 0
    key = "btn.prev"
    path = em.assets / em.icons[key]["file"]
    original = path.read_bytes()
    try:
        from PIL import Image
        Image.new("RGBA", (128, 128), (255, 0, 0, 255)).save(path)  # "họa sĩ vẽ lại"
        assert await em.pending(game.db) == 1
        old = next(e for e in bot.emojis if e.name == em.icons[key]["name"])
        r2 = await em.sync(bot, game.db, upload=True)
        assert r2["replaced"] == 1 and r2["reuploaded"] == 1 and old.deleted
        assert em.ids[key] != old.id and await em.pending(game.db) == 0
    finally:
        path.write_bytes(original)
