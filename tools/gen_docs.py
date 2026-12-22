import asyncio, os, tempfile, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bot.core.config import Config
from bot.main import ThaiSoBot
from discord.ext import commands

async def main():
    d = tempfile.mkdtemp()
    cfg = Config(); cfg.db_path = os.path.join(d, "t.db")
    bot = ThaiSoBot(cfg)
    await bot.game.start()
    await bot.load_extension("bot.cogs.player")
    await bot.load_extension("bot.cogs.admin")
    out = ["# Danh sách lệnh — Thái Sơ Đạo Giới v1.0.0", "",
           "> Tự sinh từ mã nguồn (`tools/gen_docs.py`). Mọi lệnh người chơi dùng được với tiền tố `?` hoặc `.` (VD `?tuluyen`, `.tuluyen`) và dạng slash `/` khi có.",
           "> Lệnh có giao diện nút/menu: chỉ người mở mới bấm được; tự vô hiệu sau 3 phút không thao tác.", ""]
    for cog_name, cog in bot.cogs.items():
        out += [f"## {cog_name}", "", "| Lệnh | Bí danh | Slash | Mô tả |", "|---|---|---|---|"]
        for c in cog.walk_commands():
            slash = "✔" if isinstance(c, (commands.HybridCommand, commands.HybridGroup)) else "—"
            params = " ".join(f"<{p}>" if v.required else f"[{p}]" for p, v in c.clean_params.items())
            out.append(f"| `?{c.qualified_name}{(' ' + params) if params else ''}` | {', '.join('?' + a for a in c.aliases) or '—'} | {slash} | {(c.description or c.help or '').replace('|', '/')} |")
        out.append("")
    open(sys.argv[1] if len(sys.argv) > 1 else "docs/COMMANDS.md", "w", encoding="utf-8").write("\n".join(out))
    await bot.game.stop()
asyncio.run(main())
