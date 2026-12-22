"""Chuẩn bị & ký dữ liệu đền bù từ bot/phiên bản cũ để import qua `/admin compensation import`.

Định dạng nguồn (JSON):
{
  "source": "botcu",                       # tên nguồn, dùng làm tiền tố package_id
  "packages": [{"package_id": "p1", "name": "...", "version": "0.9", "reason": "...", "released_at": 1700000000,
                "retroactive": false, "permanent": false, "expires_at": 0,
                "rewards": [{"type": "currency", "key": "linh_thach", "amount": "1000"},
                            {"old_key": "kiem_go_cu", "qty": 2}]}],     # old_key = vật phẩm cũ, cần admin ánh xạ
  "claims":   [{"package_id": "p1", "user_id": "123456789", "claimed_at": 1700000100}],
  "eligible": [{"package_id": "p1", "user_id": "123456789"}]
}

    python -m tools.import_legacy check  nguon.json          # kiểm tra cấu trúc, liệt kê vật phẩm cũ cần ánh xạ
    python -m tools.import_legacy sign   nguon.json out.json # thêm chữ ký HMAC (LEGACY_IMPORT_SECRET trong .env)
    python -m tools.import_legacy apply  out.json            # import trực tiếp vào DB (khi bot đang tắt), ghi audit admin_id=0

Bản ghi không xác định được (gói/người chơi) KHÔNG được đoán: chúng vào danh sách đối soát (`/admin compensation reconcile`).
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.core.config import Config  # noqa: E402
from bot.core.registry import Registry  # noqa: E402
from bot.services.compensation import sign_payload  # noqa: E402


def check(payload: dict, reg: Registry) -> list[str]:
    problems = []
    if not isinstance(payload.get("packages", []), list):
        problems.append("packages phải là danh sách")
    old_keys = set()
    ids = set()
    for p in payload.get("packages", []):
        pid = str(p.get("package_id", "")).strip()
        if not pid or not p.get("name") or not isinstance(p.get("rewards"), list):
            problems.append(f"package thiếu trường bắt buộc: {p!r:.120}")
            continue
        if pid in ids:
            problems.append(f"package_id trùng: {pid}")
        ids.add(pid)
        for rw in p["rewards"]:
            if "old_key" in rw:
                old_keys.add(rw["old_key"])
            else:
                problems += reg.validate_reward(rw, pid)
    for cl in payload.get("claims", []):
        if str(cl.get("package_id")) not in ids or not str(cl.get("user_id", "")).isdigit():
            problems.append(f"claim sẽ vào danh sách đối soát: {cl!r:.120}")
    if old_keys:
        problems.append("Vật phẩm cũ cần ánh xạ (/admin compensation map): " + ", ".join(sorted(old_keys)))
    return problems


async def apply(payload: dict, cfg: Config) -> dict:
    from bot.services.game import Game
    g = Game(cfg)
    await g.start()
    try:
        return await g.compensation.import_legacy(0, payload, cfg.legacy_import_secret)
    finally:
        await g.stop()


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[1] not in ("check", "sign", "apply"):
        print(__doc__)
        sys.exit(2)
    cfg = Config.from_env()
    payload = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    cmd = sys.argv[1]
    if cmd == "check":
        probs = check(payload, Registry(cfg.data_dir))
        print("\n".join(probs) if probs else "OK — không phát hiện vấn đề.")
        return
    if not cfg.legacy_import_secret:
        print("Thiếu LEGACY_IMPORT_SECRET trong .env", file=sys.stderr)
        sys.exit(2)
    if cmd == "sign":
        payload["signature"] = sign_payload(payload, cfg.legacy_import_secret)
        out = Path(sys.argv[3] if len(sys.argv) > 3 else "legacy_signed.json")
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Đã ký → {out}")
    else:
        print(json.dumps(asyncio.run(apply(payload, cfg)), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
