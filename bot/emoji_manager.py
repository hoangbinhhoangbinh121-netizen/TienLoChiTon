"""Emoji Manager — mọi module lấy emoji qua đây.

- Đọc manifest (assets/emoji_manifest.json): icons (file thật) + aliases (key nghiệp vụ → icon).
- Kiểm tra file tồn tại, báo cáo asset thiếu.
- Đồng bộ ID thật với Discord: ưu tiên Application Emoji (discord.py ≥ 2.5), hỗ trợ emoji máy chủ.
- Không upload trùng (so tên), tự upload lại khi emoji bị xóa khỏi Discord, không vượt giới hạn.
- Cache trong bộ nhớ + bảng emoji_registry; fallback Unicode khi chưa có ID.
"""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path

from .core.clock import now

log = logging.getLogger("thaiso.emoji")

APP_EMOJI_LIMIT = 2000
DEFAULTS = {
    "realm": "🏔️", "substage": "🔹", "currency": "💠", "resource": "🪨", "technique": "📜", "artifact": "🗡️", "herb": "🌿",
    "beast": "🐾", "dao": "☯️", "ui": "🔸", "status": "✨", "gif": "🌟", "item": "📦",
}
CATEGORY_FALLBACK = {"linh_thach": "💎", "linh_duoc": "🌿", "dan_duoc": "💊", "khoang_thach": "🪨", "nguyen_lieu": "🧪", "cong_phap": "📜",
                     "phap_bao": "🗡️", "dao_van": "🔯", "truyen_thua": "📿", "nhiem_vu": "📌", "su_kien": "🎁", "cong_cu": "🛠️",
                     "linh_vat": "🔮", "di_vat": "🏺", "dao_khi": "🪄"}
# Emoji Unicode trên nút → icon pixel tương ứng (nút nào truyền emoji Unicode đều được đổi sang pixel khi đã đồng bộ)
BUTTON_MAP = {
    "◀️": "btn.prev", "▶️": "btn.next", "✖️": "btn.close", "🔄": "btn.refresh", "🏠": "btn.home", "🔍": "btn.search", "➕": "btn.plus",
    "➖": "btn.minus", "✅": "btn.check", "⭐": "btn.star", "✏️": "btn.edit", "🚫": "btn.ban", "⛔": "btn.stop", "🔒": "btn.lock",
    "⏳": "btn.hourglass", "♾️": "btn.infinity", "🧬": "btn.dna", "🥋": "btn.martial", "🎓": "btn.graduate", "📚": "btn.books",
    "📜": "btn.scroll", "📝": "btn.note", "📅": "btn.calendar", "💬": "btn.chat", "📯": "btn.horn", "🗄️": "btn.cabinet",
    "🛡️": "btn.shield", "🩸": "btn.blood", "🌩️": "btn.storm", "📥": "btn.inbox", "💎": "btn.gem", "🎖️": "btn.medal", "🏦": "btn.bank",
    "🏞️": "btn.landscape", "🌳": "btn.tree", "🌾": "btn.grain", "🌀": "btn.vortex", "🎆": "btn.event", "✨": "btn.spark",
    "🎁": "ui.giftcode", "⚔️": "ui.battle", "🧭": "ui.explore", "🤝": "ui.trade", "🚪": "ui.closed_door", "📦": "ui.legacy_reward",
    "🏷️": "ui.title", "🌏": "ui.world", "☯️": "ui.dao", "🧙": "ui.npc", "🐾": "ui.beast", "🏯": "ui.sect", "🗺️": "ui.map",
    "🏆": "ui.achievement", "🌱": "ui.dao_seed", "🌌": "ui.inner_world", "⚖️": "ui.market", "♻️": "ui.reincarnation",
    "👁️": "ui.enlighten", "💪": "ui.body", "💥": "ui.limit_break", "📋": "ui.profile", "✉️": "ui.mail", "📖": "ui.technique",
    "🔨": "ui.profession", "⚡": "ui.breakthrough", "🧘": "ui.cultivate", "⚙️": "ui.settings",
    "💾": "btn.save", "☁️": "btn.cloud", "❌": "btn.close",
}

UI_UNICODE = {
    "ui.cultivate": "🧘", "ui.breakthrough": "⚡", "ui.giftcode": "🎁", "ui.compensation": "🛡️", "ui.legacy_reward": "📦",
    "ui.profile": "📋", "ui.title": "🏷️", "status.success": "✅", "status.failed": "❌", "status.buff": "🔺",
    "status.meridian": "🫀", "currency.spirit_stone": "💎", "currency.spirit_crystal": "🔷", "currency.dao_crystal": "🔮",
    "currency.heaven_point": "🧭", "currency.contribution": "🏯", "currency.reputation": "🎖️", "currency.era_seal": "🀄",
}


class EmojiManager:
    def __init__(self, assets_dir: str | Path, registry=None):
        self.assets = Path(assets_dir)
        self.reg = registry
        self.icons: dict[str, dict] = {}
        self.aliases: dict[str, str] = {}
        self.cache: dict[str, str] = {}  # icon_key -> "<:name:id>"
        self.ids: dict[str, int] = {}
        self.load_manifest()

    def load_manifest(self) -> None:
        mf = self.assets / "emoji_manifest.json"
        if mf.exists():
            data = json.loads(mf.read_text(encoding="utf-8"))
            self.icons = data.get("icons", {})
            self.aliases = data.get("aliases", {})

    # ---------------------------------------------------------------- tra cứu
    def resolve(self, key: str) -> str:
        seen = 0
        while key in self.aliases and seen < 5:
            key = self.aliases[key]
            seen += 1
        return key

    def unicode(self, key: str) -> str:
        icon = self.resolve(key)
        if icon in self.icons and self.icons[icon].get("unicode"):
            return self.icons[icon]["unicode"]
        if key in UI_UNICODE:
            return UI_UNICODE[key]
        return DEFAULTS.get(key.split(".")[0], "▫️")

    def get(self, key: str) -> str:
        icon = self.resolve(key)
        if icon in self.cache:
            return self.cache[icon]
        return self.unicode(key)

    def item(self, it: dict) -> str:
        key = it.get("emoji") or f"item.{it['id']}"
        icon = self.resolve(key)
        if icon in self.cache:
            return self.cache[icon]
        if icon in self.icons:
            return self.icons[icon].get("unicode") or CATEGORY_FALLBACK.get(it.get("category"), "📦")
        return CATEGORY_FALLBACK.get(it.get("category"), "📦")

    def button(self, emoji):
        """Emoji cho nút: chuỗi Unicode có icon pixel tương ứng → PartialEmoji pixel (nếu đã đồng bộ), ngược lại giữ nguyên."""
        if isinstance(emoji, str) and emoji in BUTTON_MAP:
            key = BUTTON_MAP[emoji]
            if self.resolve(key) in self.ids:
                return self.partial(key)
        return emoji

    def partial(self, key: str):
        """discord.PartialEmoji cho Button/Select (None nếu chỉ có unicode)."""
        import discord

        icon = self.resolve(key)
        if icon in self.ids:
            meta = self.icons.get(icon, {})
            return discord.PartialEmoji(name=meta.get("name", "e"), id=self.ids[icon], animated=bool(meta.get("animated")))
        return discord.PartialEmoji.from_str(self.unicode(key))

    def file_path(self, icon_key: str) -> Path | None:
        meta = self.icons.get(icon_key)
        return self.assets / meta["file"] if meta else None

    # ---------------------------------------------------------------- báo cáo
    def report(self) -> dict:
        missing = [k for k, m in self.icons.items() if not (self.assets / m["file"]).exists()]
        bad_alias = [k for k, v in self.aliases.items() if self.resolve(k) not in self.icons]
        by_cat: dict[str, int] = {}
        for m in self.icons.values():
            by_cat[m["category"]] = by_cat.get(m["category"], 0) + 1
        return {"icons": len(self.icons), "aliases": len(self.aliases), "missing_files": missing, "broken_aliases": bad_alias,
                "synced": len(self.ids), "by_category": by_cat}

    async def load_cache(self, db) -> None:
        rows = await db.fetchall("SELECT key, name, discord_id, animated FROM emoji_registry WHERE discord_id IS NOT NULL")
        self.cache.clear()
        self.ids.clear()
        for r in rows:
            if r["key"] in self.icons:
                self.ids[r["key"]] = r["discord_id"]
                self.cache[r["key"]] = f"<{'a' if r['animated'] else ''}:{r['name']}:{r['discord_id']}>"

    async def pending(self, db) -> int:
        """Số emoji cần đồng bộ: chưa có trên Discord hoặc ảnh đã đổi so với lần tải lên trước."""
        known = {r["key"]: r for r in await db.fetchall("SELECT key, discord_id, file_hash FROM emoji_registry")}
        n = 0
        for key, meta in self.icons.items():
            r = known.get(key)
            if not r or not r["discord_id"]:
                n += 1
                continue
            p = self.assets / meta["file"]
            if r["file_hash"] and p.exists() and hashlib.sha1(p.read_bytes()).hexdigest() != r["file_hash"]:
                n += 1
        return n

    # ---------------------------------------------------------------- đồng bộ Discord
    async def sync(self, bot, db, *, upload: bool = True, guild=None, limit: int | None = None) -> dict:
        """Đồng bộ: lấy emoji hiện có → khớp theo tên → upload phần thiếu (không trùng, không vượt giới hạn)."""
        result = {"matched": 0, "uploaded": 0, "reuploaded": 0, "replaced": 0, "missing_file": 0, "skipped_limit": 0, "errors": 0, "mode": ""}
        existing: dict[str, object] = {}
        mode = "application"
        try:
            if guild is not None:
                raise AttributeError
            emojis = await bot.fetch_application_emojis()
            cap = APP_EMOJI_LIMIT
        except (AttributeError, Exception) as e:  # discord.py cũ hoặc dùng emoji máy chủ
            if guild is None:
                log.warning("application emoji không khả dụng (%r) và không có EMOJI_GUILD_ID", e)
                result["mode"] = "unavailable"
                return result
            mode = "guild"
            emojis = list(guild.emojis)
            cap = guild.emoji_limit * 2  # tĩnh + động
        result["mode"] = mode
        for e in emojis:
            existing[e.name] = e
        known = {r["key"]: dict(r) for r in await db.fetchall("SELECT * FROM emoji_registry")}
        budget = (limit if limit is not None else cap) - len(existing)
        for key, meta in self.icons.items():
            name = meta["name"]
            path = self.assets / meta["file"]
            e = existing.get(name)
            if e is not None:
                old_hash = known.get(key, {}).get("file_hash")
                cur_hash = hashlib.sha1(path.read_bytes()).hexdigest() if (old_hash and upload and path.exists()) else None
                if cur_hash and cur_hash != old_hash:  # ảnh đã được vẽ lại → thay emoji trên Discord
                    try:
                        await e.delete()
                        existing.pop(name, None)
                        budget += 1
                        result["replaced"] += 1
                    except Exception:
                        log.exception("không xóa được emoji cũ %s để thay ảnh mới", key)
                        await self._save(db, key, name, e.id, bool(getattr(e, "animated", False)), mode, None)
                        result["matched"] += 1
                        continue
                else:
                    await self._save(db, key, name, e.id, bool(getattr(e, "animated", False)), mode, None)
                    result["matched"] += 1
                    continue
            was_known = key in known and known[key]["discord_id"]
            if was_known:
                await self._save(db, key, name, None, bool(meta.get("animated")), mode, known[key]["file_hash"])  # bị xóa khỏi Discord
            if not upload:
                continue
            if not path.exists():
                result["missing_file"] += 1
                continue
            if budget <= 0:
                result["skipped_limit"] += 1
                continue
            data = path.read_bytes()
            if len(data) > 256 * 1024:
                result["errors"] += 1
                log.warning("emoji %s vượt 256KB", key)
                continue
            try:
                if mode == "application":
                    created = await bot.create_application_emoji(name=name, image=data)
                else:
                    created = await guild.create_custom_emoji(name=name, image=data, reason="Thái Sơ Đạo Giới emoji sync")
                budget -= 1
                existing[name] = created
                await self._save(db, key, name, created.id, bool(meta.get("animated")), mode, hashlib.sha1(data).hexdigest())
                result["reuploaded" if was_known else "uploaded"] += 1
            except Exception:
                log.exception("upload emoji %s thất bại", key)
                result["errors"] += 1
        await self.load_cache(db)
        return result

    async def _save(self, db, key, name, discord_id, animated, source, file_hash) -> None:
        async with db.tx() as tx:
            await tx.execute("INSERT INTO emoji_registry(key, name, discord_id, animated, source, file_hash, synced_at) VALUES (?,?,?,?,?,?,?) "
                             "ON CONFLICT(key) DO UPDATE SET name=excluded.name, discord_id=excluded.discord_id, animated=excluded.animated, "
                             "source=excluded.source, file_hash=COALESCE(excluded.file_hash, emoji_registry.file_hash), synced_at=excluded.synced_at",
                             (key, name, discord_id, int(animated), source, file_hash, now()))
