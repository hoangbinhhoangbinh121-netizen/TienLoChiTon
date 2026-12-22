"""Tự tạo .env khi chạy lần đầu: tạo từ mẫu, sinh khóa bí mật, hỏi token (nhập ẩn), ưu tiên biến môi trường của hosting."""
from __future__ import annotations

import stat

import pytest

from bot.core.envsetup import ensure_env, read_env

TOKEN = ".".join(["x" * 26, "y" * 6, "z" * 38])  # token GIẢ, ghép lúc chạy (đúng dạng 3 phần, không phải token thật)
ADMIN = "123456789012345678"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for k in ("DISCORD_TOKEN", "ADMIN_IDS", "LEGACY_IMPORT_SECRET"):
        monkeypatch.delenv(k, raising=False)


def run(tmp_path, answers=(), secrets_=(), interactive=True):
    a, s, out = list(answers), list(secrets_), []
    ok = ensure_env(tmp_path, interactive=interactive, ask=lambda _p: a.pop(0), ask_secret=lambda _p: s.pop(0), out=out.append)
    return ok, "\n".join(out)


def test_hosting_creates_env_and_asks_to_fill(tmp_path):
    ok, text = run(tmp_path, interactive=False)
    assert not ok and "DISCORD_TOKEN" in text
    env = read_env(tmp_path / ".env")
    assert env["DISCORD_TOKEN"] == "" and len(env["LEGACY_IMPORT_SECRET"]) == 64
    assert "BACKUP_KEEP" in env  # lấy đầy đủ từ .env.example
    assert stat.S_IMODE((tmp_path / ".env").stat().st_mode) == 0o600
    secret = env["LEGACY_IMPORT_SECRET"]
    run(tmp_path, interactive=False)  # chạy lại không đổi khóa đã sinh
    assert read_env(tmp_path / ".env")["LEGACY_IMPORT_SECRET"] == secret


def test_terminal_prompts_and_saves(tmp_path):
    ok, text = run(tmp_path, answers=["abc", ADMIN], secrets_=["123456", f'  "Bot {TOKEN}" '])
    assert ok
    env = read_env(tmp_path / ".env")
    assert env["DISCORD_TOKEN"] == TOKEN and env["ADMIN_IDS"] == ADMIN
    assert TOKEN not in text  # token không bao giờ in ra
    assert "Không đúng dạng" in text and "17–20" in text
    ok, text = run(tmp_path)  # lần sau: không hỏi nữa
    assert ok and "Thiết lập" not in text


def test_admin_can_be_skipped(tmp_path):
    ok, _ = run(tmp_path, answers=[""], secrets_=[TOKEN])
    assert ok and read_env(tmp_path / ".env")["ADMIN_IDS"] == ""


def test_three_bad_tokens_stops(tmp_path):
    ok, text = run(tmp_path, answers=[""], secrets_=["x", "y", "z"])
    assert not ok and "Chưa có DISCORD_TOKEN" in text


def test_hosting_env_vars_win(tmp_path, monkeypatch):
    monkeypatch.setenv("DISCORD_TOKEN", TOKEN)
    monkeypatch.setenv("ADMIN_IDS", ADMIN)
    ok, text = run(tmp_path, interactive=False)
    assert ok
    assert read_env(tmp_path / ".env")["DISCORD_TOKEN"] == ""  # không chép token của hosting vào file


def test_existing_env_kept(tmp_path):
    (tmp_path / ".env").write_text(f"# ghi chu\nDISCORD_TOKEN={TOKEN}\nADMIN_IDS={ADMIN}\nCUSTOM=1\n")
    ok, _ = run(tmp_path, interactive=False)
    text = (tmp_path / ".env").read_text()
    assert ok and "# ghi chu" in text and "CUSTOM=1" in text and f"DISCORD_TOKEN={TOKEN}" in text
    assert len(read_env(tmp_path / ".env")["LEGACY_IMPORT_SECRET"]) == 64
