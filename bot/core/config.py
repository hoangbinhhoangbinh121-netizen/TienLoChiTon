"""Cấu hình đọc từ biến môi trường (.env). Không lưu token trong source."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

try:  # python-dotenv là tùy chọn
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except Exception:  # pragma: no cover
    pass

VERSION = "1.0.0"
CODENAME = "Kỷ Nguyên Khai Đạo"


def _ids(value: str) -> set[int]:
    return {int(x) for x in value.replace(" ", "").split(",") if x.strip().isdigit()}


@dataclass
class Config:
    token: str = ""
    db_path: str = str(ROOT / "thaiso.db")
    prefixes: list[str] = field(default_factory=lambda: ["?", "."])
    admin_ids: set[int] = field(default_factory=set)
    dev_guild_id: int | None = None
    emoji_guild_id: int | None = None
    auto_sync_emoji: bool = True
    backup_dir: str = str(ROOT / "backups")
    backup_interval_min: int = 360
    backup_keep: int = 14
    npc_tick_min: int = 10
    world_event_check_min: int = 30
    legacy_import_secret: str = ""
    log_level: str = "INFO"
    log_json: bool = True
    port: int = 0  # >0: mở cổng HTTP kiểm tra sức khỏe (hosting kiểu web service: Render, Koyeb, Railway…)
    data_dir: str = str(ROOT / "data")
    assets_dir: str = str(ROOT / "assets")

    @classmethod
    def from_env(cls) -> "Config":
        c = cls()
        tok = os.getenv("DISCORD_TOKEN", "").strip().strip('"').strip("'").strip()
        if tok.lower().startswith("bot "):
            tok = tok[4:].strip()
        c.token = tok
        c.db_path = os.getenv("DB_PATH", c.db_path)
        pf = os.getenv("BOT_PREFIXES")
        if pf:
            c.prefixes = [p for p in pf.split(",") if p]
        c.admin_ids = _ids(os.getenv("ADMIN_IDS", ""))
        g = os.getenv("DEV_GUILD_ID", "")
        c.dev_guild_id = int(g) if g.isdigit() else None
        eg = os.getenv("EMOJI_GUILD_ID", "")
        c.emoji_guild_id = int(eg) if eg.isdigit() else None
        c.auto_sync_emoji = os.getenv("AUTO_SYNC_EMOJI", "1") not in ("0", "false", "False")
        c.backup_dir = os.getenv("BACKUP_DIR", c.backup_dir)
        c.backup_interval_min = int(os.getenv("BACKUP_INTERVAL_MIN", c.backup_interval_min))
        c.backup_keep = int(os.getenv("BACKUP_KEEP", c.backup_keep))
        c.npc_tick_min = int(os.getenv("NPC_TICK_MIN", c.npc_tick_min))
        c.legacy_import_secret = os.getenv("LEGACY_IMPORT_SECRET", "")
        c.log_level = os.getenv("LOG_LEVEL", c.log_level)
        port = os.getenv("PORT", "").strip()
        c.port = int(port) if port.isdigit() else 0
        c.log_json = os.getenv("LOG_JSON", "1") not in ("0", "false", "False")
        return c
