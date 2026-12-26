"""Kiểm thử bộ asset: manifest 1013 emoji, kích thước 128×128, nền trong suốt, GIF ≤256KB, banner 16:9, alias hợp lệ."""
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
            "ui": 40, "btn": 41, "status": 30, "gif": 36, "spirit": 40, "heaven": 20, "karma": 30, "prof": 40, "doctrine": 30, "timeline": 40, "item": 100, "omen": 24}


def test_manifest_counts():
    by = {}
    for m in MF["icons"].values():
        by[m["category"]] = by.get(m["category"], 0) + 1
    assert by == EXPECTED
    assert len(MF["icons"]) == 648 + 41 + 324  # 648 V1.0 + 41 icon nút + 324 V1.1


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
    reg = game.reg  # khóa ghép động của giao diện V1.1.0 phải có icon thật
    keys = [f"spirit.{k}_{i}" for k in reg.spirit_kinds for i in range(4)] + [f"karma.{k}_{i}" for k in reg.karma_kinds for i in range(3)]
    keys += [f"heaven.law_{k}" for k in reg.heaven["laws"]] + [f"heaven.will_{k}" for k in reg.heaven["wills"]] + ["heaven.main"]
    keys += [s["emoji"] for s in reg.creation["symbols"]] + [f"prof.{p}_{i}" for p in reg.professions for i in (0, 1)]
    keys += [f"karma.{k}" for k in ("main", "cut", "resolve", "promise", "luck", "past")] + [f"omen.{i:02d}" for i in range(24)]
    keys += [f"doctrine.level_{i}" for i in range(1, 11)] + [f"doctrine.group_{i:02d}" for i in range(12)]
    keys += [f"doctrine.{k}" for k in ("main", "debate", "technique", "heir", "recruit", "role_to_su", "role_ke_thua", "role_mon_do")]
    keys += [f"timeline.{t}_{x}" for t in reg.timelines for x in ("gate", "res_0", "res_1", "res_2", "end_thuan", "end_nghich", "end_trung", "node")]
    assert len(keys) == 224 and all(k in em.icons for k in keys), [k for k in keys if k not in em.icons]
