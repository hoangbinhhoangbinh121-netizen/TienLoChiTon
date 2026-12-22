"""Đồng bộ emoji pixel lên Discord (Application Emoji, hoặc emoji máy chủ nếu đặt EMOJI_GUILD_ID).

    python -m tools.sync_emoji            # báo cáo + upload phần thiếu
    python -m tools.sync_emoji --report   # chỉ báo cáo asset, không đăng nhập Discord
    python -m tools.sync_emoji --no-upload  # chỉ khớp ID emoji đã có (không tải lên)

Không tạo ID giả: ID chỉ được ghi khi Discord trả về emoji thật.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import discord  # noqa: E402

from bot.core.config import Config  # noqa: E402
from bot.core.db import Database  # noqa: E402
from bot.core.migrations import run_migrations  # noqa: E402
from bot.core.registry import Registry  # noqa: E402
from bot.emoji_manager import EmojiManager  # noqa: E402


async def run(args) -> int:
    cfg = Config.from_env()
    em = EmojiManager(cfg.assets_dir, Registry(cfg.data_dir))
    rep = em.report()
    print(json.dumps({k: (v if not isinstance(v, list) else v[:20]) for k, v in rep.items()}, ensure_ascii=False, indent=2))
    if args.report:
        return 1 if rep["missing_files"] or rep["broken_aliases"] else 0
    if not cfg.token:
        print("Thiếu DISCORD_TOKEN trong .env", file=sys.stderr)
        return 2
    db = Database(cfg.db_path)
    await db.connect()
    await run_migrations(db)
    client = discord.Client(intents=discord.Intents.default())
    result: dict = {}

    @client.event
    async def on_ready():
        nonlocal result
        try:
            guild = client.get_guild(cfg.emoji_guild_id) if (cfg.emoji_guild_id and args.guild) else None
            result = await em.sync(client, db, upload=not args.no_upload, guild=guild)
        finally:
            await client.close()

    try:
        await client.start(cfg.token)
    finally:
        await db.close()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not result.get("errors") else 1


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--report", action="store_true", help="chỉ báo cáo asset")
    ap.add_argument("--no-upload", action="store_true", help="không tải emoji mới lên")
    ap.add_argument("--guild", action="store_true", help="dùng emoji máy chủ EMOJI_GUILD_ID thay vì application emoji")
    sys.exit(asyncio.run(run(ap.parse_args())))


if __name__ == "__main__":
    main()
