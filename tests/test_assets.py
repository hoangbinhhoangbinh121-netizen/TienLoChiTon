"""Kiểm thử bộ asset: manifest 648 emoji, kích thước 128×128, nền trong suốt, GIF ≤256KB, banner 16:9, alias hợp lệ."""
from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image

from bot.emoji_manager import EmojiManager

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
MF = json.loads((ASSETS / "emoji_manifest.json").read_text(encoding="utf-8"))

EXPECTED = {"realm": 36, "substage": 18, "resource": 60, "technique": 80, "artifact": 100, "herb": 80, "beast": 60, "dao": 108,
            "ui": 40, "btn": 41, "status": 30, "gif": 36}


def test_manifest_counts():
    by = {}
    for m in MF["icons"].values():
        by[m["category"]] = by.get(m["category"], 0) + 1
    assert by == EXPECTED
    assert len(MF["icons"]) == 648 + 41  # 648 theo đặc tả + 41 icon nút


def test_icon_files_real_images():
    names = set()
    for key, m in MF["icons"].items():
        p = ASSETS / m["file"]
        assert p.exists(), key
        assert re.fullmatch(r"[a-z0-9_]{2,32}", m["name"]), m["name"]
        assert m["name"] not in names
        names.add(m["name"])
        im = Image.open(p)
        assert im.size == (128, 128), key
        if m.get("animated"):
            assert p.suffix == ".gif" and getattr(im, "n_frames", 1) > 1
            assert p.stat().st_size <= 256 * 1024
        else:
            rgba = im.convert("RGBA")
            alpha = rgba.getchannel("A")
            lo, hi = alpha.getextrema()
            assert lo == 0 and hi == 255, f"{key} thiếu nền trong suốt"
            assert len(set(rgba.getdata())) >= 3, f"{key} ảnh rỗng"


def test_banners_16_9():
    files = list((ASSETS / "banners").glob("*.png"))
    assert len(files) >= 36 + 20
    for f in files:
        w, h = Image.open(f).size
        assert w * 9 == h * 16


def test_registry_banners_exist(game):
    for r in game.reg.realms:
        assert (ASSETS / r["banner"]).exists(), r["banner"]
    for b in game.reg.bosses.values():
        assert (ASSETS / b["banner"]).exists()


def test_emoji_manager_report_and_keys(game):
    em = EmojiManager(ASSETS, game.reg)
    rep = em.report()
    assert rep["missing_files"] == [] and rep["broken_aliases"] == []
    for k in ("currency.spirit_stone", "realm.khai_menh", "item.ngo_dao_thach", "ui.cultivate", "ui.breakthrough", "ui.giftcode",
              "ui.compensation", "ui.legacy_reward", "status.success", "status.failed"):
        assert em.resolve(k) in em.icons, k
        assert em.get(k)  # fallback unicode khi chưa đồng bộ
    used = set()
    for f in (ROOT / "bot").rglob("*.py"):
        used |= set(re.findall(r'["\']((?:ui|btn|status|gif|currency)\.[a-z0-9_]+)["\']', f.read_text(encoding="utf-8")))
    missing = [k for k in used if em.resolve(k) not in em.icons]
    assert not missing, missing
    for it in game.reg.items.values():
        assert em.item(it)
