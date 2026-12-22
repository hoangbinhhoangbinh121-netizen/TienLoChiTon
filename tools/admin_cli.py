"""Công cụ quản trị ngoại tuyến (chạy khi cần thao tác trực tiếp trên DB, ví dụ trên VPS/Termux).

    python -m tools.admin_cli backup                    # sao lưu nhất quán vào BACKUP_DIR
    python -m tools.admin_cli integrity                 # kiểm tra toàn vẹn + số dư âm
    python -m tools.admin_cli codes                     # liệt kê giftcode
    python -m tools.admin_cli code-stats THAISOV1       # thống kê một code
    python -m tools.admin_cli export-code THAISOV1 out.csv
    python -m tools.admin_cli comp-list                 # liệt kê gói đền bù
    python -m tools.admin_cli comp-publish <package_id> # phát hành gói (ghi audit admin_id=0)
    python -m tools.admin_cli audit                     # 20 thao tác quản trị gần nhất
    python -m tools.admin_cli outbox                    # event chưa xử lý / lỗi

Không chạy song song với bot cho các lệnh ghi (comp-publish) để tránh khóa DB kéo dài.
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.core import bignum  # noqa: E402
from bot.core.config import Config  # noqa: E402
from bot.services.game import Game  # noqa: E402


async def run(argv: list[str]) -> int:
    cfg = Config.from_env()
    g = Game(cfg)
    await g.start()
    try:
        cmd = argv[0]
        if cmd == "backup":
            dest = Path(cfg.backup_dir) / f"thaiso_{time.strftime('%Y%m%d_%H%M%S')}.db"
            await g.db.backup(str(dest))
            print(f"Đã sao lưu → {dest}")
        elif cmd == "integrity":
            probs = await g.db.integrity_check()
            neg = [dict(r) for r in await g.db.fetchall("SELECT player_id, currency, amount FROM player_currencies")
                   if bignum.to_int(r["amount"]) < 0]
            print(json.dumps({"integrity": probs or "ok", "negative_balances": neg}, ensure_ascii=False, indent=2))
            return 1 if probs or neg else 0
        elif cmd == "codes":
            for c in await g.giftcodes.list(limit=100):
                print(f"{c['code']:<20} {c['status']:<9} dùng {c['used_count']}/{c['total_limit'] or '∞'}  {c['name']}")
        elif cmd == "code-stats":
            print(json.dumps(await g.giftcodes.stats(argv[1]), ensure_ascii=False, indent=2, default=str))
        elif cmd == "export-code":
            Path(argv[2]).write_text(await g.giftcodes.export_csv(argv[1]), encoding="utf-8")
            print(f"Đã xuất → {argv[2]}")
        elif cmd == "comp-list":
            for p in await g.compensation.list_admin():
                print(f"{p['package_id']:<36} {p['status']:<9} legacy={p['legacy']} {p['name']}")
        elif cmd == "comp-publish":
            p = await g.compensation.publish(0, argv[1])
            print(f"Đã phát hành {p['package_id']}")
        elif cmd == "audit":
            for a in await g.audit.recent(20):
                print(f"{a['ts']} admin={a['admin_id']} {a['action']} {a['target']}")
        elif cmd == "outbox":
            rows = await g.db.fetchall("SELECT event_id, event_type, attempts, last_error FROM event_outbox WHERE dispatched=0 LIMIT 50")
            for r in rows:
                print(dict(r))
            print(f"{len(rows)} event chưa xử lý")
        else:
            print(__doc__)
            return 2
        return 0
    finally:
        await g.stop()


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(asyncio.run(run(sys.argv[1:])))


if __name__ == "__main__":
    main()
