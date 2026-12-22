"""Tự tạo / bổ sung file .env khi chạy bot lần đầu.

- Chưa có .env → tạo từ .env.example (quyền 600), tự sinh LEGACY_IMPORT_SECRET.
- Thiếu DISCORD_TOKEN / ADMIN_IDS:
  * chạy trong terminal (Termux, VPS) → hỏi trực tiếp, token nhập ẩn, lưu vào .env;
  * chạy trên hosting không có bàn phím → báo cần điền .env hoặc biến môi trường rồi dừng.
- Biến môi trường do hosting đặt luôn được ưu tiên, không bị ghi đè. Không bao giờ in token ra màn hình.
"""
from __future__ import annotations

import os
import re
import secrets
import sys
from pathlib import Path

TOKEN_RE = re.compile(r"^[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{4,}\.[A-Za-z0-9_\-]{20,}$")

MINIMAL = """# ===== Thái Sơ Đạo Giới — cấu hình (KHÔNG chia sẻ / commit file này) =====
DISCORD_TOKEN=
ADMIN_IDS=
BOT_PREFIXES=?,.
DEV_GUILD_ID=
AUTO_SYNC_EMOJI=1
LEGACY_IMPORT_SECRET=
LOG_LEVEL=INFO
LOG_JSON=1
"""


def read_env(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def set_keys(path: Path, values: dict[str, str]) -> None:
    """Đặt giá trị cho các khóa: thay dòng `KEY=` có sẵn (kể cả dòng `# KEY=`), không có thì thêm cuối file."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    left = dict(values)
    for i, line in enumerate(lines):
        m = re.match(r"^\s*#?\s*([A-Z_][A-Z0-9_]*)\s*=", line)
        if m and m.group(1) in left:
            lines[i] = f"{m.group(1)}={left.pop(m.group(1))}"
    lines += [f"{k}={v}" for k, v in left.items()]
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:  # pragma: no cover  (hệ thống tệp không hỗ trợ chmod)
        pass
    tmp.replace(path)


def clean_token(raw: str) -> str:
    t = raw.strip().strip('"').strip("'").strip()
    if t.lower().startswith("bot "):
        t = t[4:].strip()
    return t


def valid_ids(raw: str) -> str | None:
    ids = [x for x in re.split(r"[,\s]+", raw.strip()) if x]
    if ids and all(x.isdigit() and 15 <= len(x) <= 21 for x in ids):
        return ",".join(ids)
    return None


def ensure_env(root: Path, *, interactive: bool | None = None, ask=input, ask_secret=None, out=print) -> bool:
    """Chuẩn bị .env. Trả về True nếu đã đủ để chạy bot, False nếu người dùng cần điền thêm rồi chạy lại."""
    if interactive is None:
        interactive = bool(getattr(sys.stdin, "isatty", lambda: False)())
    if ask_secret is None:
        import getpass
        ask_secret = getpass.getpass
    env_path = root / ".env"
    created = False
    if not env_path.exists():
        example = Path(__file__).resolve().parent.parent.parent / ".env.example"
        env_path.write_text(example.read_text(encoding="utf-8") if example.exists() else MINIMAL, encoding="utf-8")
        try:
            os.chmod(env_path, 0o600)
        except OSError:  # pragma: no cover
            pass
        created = True
        out(f"✔ Đã tạo file cấu hình {env_path}")

    cur = read_env(env_path)
    have = lambda k: bool(os.environ.get(k, "").strip() or cur.get(k, "").strip())  # noqa: E731
    updates: dict[str, str] = {}
    if not have("LEGACY_IMPORT_SECRET"):
        updates["LEGACY_IMPORT_SECRET"] = secrets.token_hex(32)

    need_token, need_admin = not have("DISCORD_TOKEN"), not have("ADMIN_IDS")
    if (need_token or need_admin) and interactive:
        out("— Thiết lập lần đầu (chỉ hỏi một lần, lưu vào .env) —")
        if need_token:
            out("Token bot: Developer Portal → ứng dụng của bạn → Bot → Reset Token → Copy. (Nhập ẩn, không hiện ký tự)")
            for _ in range(3):
                tok = clean_token(ask_secret("DISCORD_TOKEN: "))
                if TOKEN_RE.match(tok):
                    updates["DISCORD_TOKEN"] = tok
                    need_token = False
                    break
                out("✘ Không đúng dạng token bot (3 phần ngăn bởi dấu chấm). Có thể bạn dán nhầm Application ID / Client Secret.")
        if need_admin:
            out("ID Discord của bạn: Cài đặt → Nâng cao → bật Chế độ nhà phát triển → nhấn giữ tên mình → Sao chép ID.")
            for _ in range(3):
                raw = ask("ADMIN_IDS (nhiều ID cách nhau dấu phẩy, Enter để bỏ qua): ").strip()
                if not raw:
                    break
                ids = valid_ids(raw)
                if ids:
                    updates["ADMIN_IDS"] = ids
                    break
                out("✘ ID Discord là dãy 17–20 chữ số.")
            if "ADMIN_IDS" not in updates:
                out("Bỏ qua ADMIN_IDS: chưa có quản trị viên (thêm vào .env sau, rồi khởi động lại).")

    if updates:
        set_keys(env_path, updates)
        for k in updates:
            if k == "DISCORD_TOKEN":
                out("✔ Đã lưu DISCORD_TOKEN vào .env")
            elif k == "LEGACY_IMPORT_SECRET":
                out("✔ Đã tự tạo LEGACY_IMPORT_SECRET")
            else:
                out(f"✔ Đã lưu {k}={updates[k]}")

    if need_token:
        where = "vừa được tạo" if created else "đã có"
        out(f"✘ Chưa có DISCORD_TOKEN. File {env_path} {where}: mở file, điền DISCORD_TOKEN= (và ADMIN_IDS=) rồi chạy lại.\n"
            "  Trên hosting: có thể điền ở mục Variables / Environment / Startup thay cho file .env.")
        return False
    return True
