"""Sinh bộ asset Pixel Art thật cho Thái Sơ Đạo Giới (không phải file rỗng).

- 648 emoji 128×128 nền trong suốt, phong cách Donghua pixel (tools/pixel_engine.py: lưới 64×64 phóng 2×, đổ bóng 7 tông lệch sắc,
  viền chọn lọc, hào quang linh khí, tinh quang, tường vân; hình vẽ trong tools/emoji_art.py):
  36 đại cảnh giới · 18 tiểu cảnh giới/phá hạn · 60 tài nguyên · 80 công pháp · 100 pháp bảo · 80 linh dược · 60 linh thú ·
  108 đại đạo · 40 giao diện · 30 trạng thái · 36 GIF động (hào quang cảnh giới).
  + 41 icon nút + 324 icon V1.1.0 (tools/vandao_art.py) = 1013.
- Banner 16:9 (640×360, vẽ 160×90 rồi phóng 4×): 36 cảnh giới, 8 nội cảnh, 12 boss, 72 bí cảnh.
- assets/emoji_manifest.json: icons (file, tên Discord, unicode fallback, animated, category) + aliases (khóa nghiệp vụ → icon).

Phong cách: tiên hiệp phương Đông, bảng màu thống nhất theo nguyên tố/phẩm cấp, viền tối 1px, đổ bóng 2 tông.
Toàn bộ là đồ họa tự sinh bằng thuật toán — không dùng ảnh có bản quyền hay watermark.

    python tools/gen_assets.py
"""
from __future__ import annotations

import json
import math
import random
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
EMOJI_DIR = ASSETS / "emoji"
BANNER_DIR = ASSETS / "banners"
SEED = 20261221
S = 32          # lưới pixel
SCALE = 4       # 32 → 128

# ------------------------------------------------------------------ bảng màu thống nhất
ELEMENT_COL = {
    "kim": (232, 196, 92), "moc": (92, 186, 92), "thuy": (72, 140, 230), "hoa": (236, 92, 52), "tho": (176, 128, 72),
    "phong": (130, 220, 190), "loi": (170, 120, 250), "bang": (160, 220, 250), "quang": (255, 240, 160), "am": (110, 70, 150),
    "khong_gian": (90, 110, 220), "thoi_gian": (210, 170, 90), "sinh_menh": (120, 230, 120), "hu_vo": (150, 150, 170),
    "hon_don": (200, 80, 160),
}
GRADE_COL = [(170, 170, 170), (120, 200, 120), (80, 160, 230), (170, 110, 230), (240, 170, 60), (240, 90, 80), (250, 220, 120),
             (120, 230, 230), (255, 255, 255), (230, 120, 230), (255, 200, 80), (140, 120, 255)]
OUTLINE = (24, 18, 30, 255)
ERA_COL = [(120, 180, 120), (90, 150, 220), (180, 120, 220), (240, 180, 70), (230, 90, 90), (200, 200, 230)]


def rgba(c, a=255):
    return (int(c[0]), int(c[1]), int(c[2]), a)


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c[:3])


def slug(text: str) -> str:
    from unicodedata import normalize as un
    t = text.replace("đ", "d").replace("Đ", "D")
    t = "".join(ch for ch in un("NFD", t) if not (0x300 <= ord(ch) <= 0x36F))
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]", "_", t.lower())).strip("_")


# ------------------------------------------------------------------ bộ vẽ emoji (Donghua pixel)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from emoji_art import (draw_artifact, draw_bag, draw_beast, draw_coinstack, draw_dao, draw_gem, draw_herb,  # noqa: E402
                       draw_pill, draw_realm, draw_scroll, draw_status, draw_substage, draw_ui)
from button_art import GLYPHS, draw_badge  # noqa: E402
from pixel_engine import save_gif  # noqa: E402
from vandao_art import draw_all  # noqa: E402


# ------------------------------------------------------------------ banner 16:9
FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf"]


def _font(size):
    for p in FONT_PATHS:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return None


def banner(title: str, subtitle: str, palette: tuple, motif: str, seed: int) -> Image.Image:
    rng = random.Random(seed)
    W, H = 160, 90
    img = Image.new("RGB", (W, H))
    top, mid, low = palette
    for y in range(H):
        t = y / H
        c = tuple(int(top[i] * (1 - t) + low[i] * t) for i in range(3))
        for x in range(W):
            img.putpixel((x, y), c)
    d = ImageDraw.Draw(img)
    for _ in range(60):  # tinh tú
        x, y = rng.randrange(W), rng.randrange(H // 2)
        img.putpixel((x, y), (255, 255, 230) if rng.random() < 0.6 else shade(mid, 1.6))
    # mặt trăng / thiên tượng
    mx, my = rng.randint(20, 140), rng.randint(10, 25)
    d.ellipse([mx - 9, my - 9, mx + 9, my + 9], fill=shade(mid, 1.7))
    # núi nhiều lớp
    for layer in range(3):
        base_y = 55 + layer * 10
        col = shade(mid, 0.45 + layer * 0.18) if layer < 2 else shade(low, 0.5)
        pts = [(0, H)]
        x = 0
        while x <= W:
            pts.append((x, base_y - rng.randint(0, 22 - layer * 6)))
            x += rng.randint(8, 18)
        pts += [(W, H)]
        d.polygon(pts, fill=col)
        for _ in range(8):  # sương mù
            mxx, myy = rng.randrange(W), base_y + rng.randint(-3, 5)
            d.line([(mxx, myy), (mxx + rng.randint(6, 20), myy)], fill=shade(mid, 1.3))
    cx, cy = 80, 42
    if motif == "realm":  # pháp tướng / đạo văn trận
        for r in (24, 18, 12):
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=shade(mid, 1.8))
        for k in range(8):
            a = k * math.pi / 4
            d.line([(cx, cy), (cx + 24 * math.cos(a), cy + 24 * math.sin(a))], fill=shade(mid, 1.4))
        d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(255, 245, 220))
    elif motif == "boss":
        d.polygon([(cx - 22, cy + 25), (cx - 14, cy - 10), (cx - 6, cy - 22), (cx, cy - 14), (cx + 6, cy - 22), (cx + 14, cy - 10), (cx + 22, cy + 25)],
                  fill=(20, 10, 20))
        d.rectangle([cx - 7, cy - 6, cx - 4, cy - 4], fill=(255, 60, 40)); d.rectangle([cx + 4, cy - 6, cx + 7, cy - 4], fill=(255, 60, 40))
    elif motif == "inner":
        d.ellipse([cx - 30, cy + 2, cx + 30, cy + 18], fill=shade(mid, 0.6))
        d.polygon([(cx - 26, cy + 8), (cx, cy - 18), (cx + 26, cy + 8)], fill=shade((90, 170, 110), 1.0))
        d.rectangle([cx - 3, cy - 6, cx + 3, cy + 8], fill=(200, 60, 50))
        d.polygon([(cx - 6, cy - 6), (cx, cy - 12), (cx + 6, cy - 6)], fill=(240, 200, 90))
    else:  # bí cảnh: cổng đá
        d.rectangle([cx - 20, cy - 16, cx - 14, cy + 25], fill=(90, 80, 90))
        d.rectangle([cx + 14, cy - 16, cx + 20, cy + 25], fill=(90, 80, 90))
        d.rectangle([cx - 24, cy - 22, cx + 24, cy - 16], fill=(110, 100, 110))
        d.ellipse([cx - 13, cy - 13, cx + 13, cy + 25], fill=shade(mid, 1.5))
    for _ in range(40):  # linh khí
        x, y = rng.randrange(W), rng.randrange(H)
        img.putpixel((x, y), shade(mid, 1.9))
    big = img.resize((W * 4, H * 4), Image.NEAREST)
    f1, f2 = _font(30), _font(16)
    if f1:
        bd = ImageDraw.Draw(big)
        for dx, dy in ((2, 2), (-2, 2), (2, -2), (-2, -2)):
            bd.text((24 + dx, H * 4 - 76 + dy), title, font=f1, fill=(15, 10, 20))
        bd.text((24, H * 4 - 76), title, font=f1, fill=(255, 236, 190))
        bd.text((26, H * 4 - 38), subtitle, font=f2, fill=(230, 230, 240))
    return big.quantize(colors=96, method=Image.MEDIANCUT).convert("RGB")


# ------------------------------------------------------------------ sinh toàn bộ
def main() -> int:
    rng = random.Random(SEED)
    J = lambda n: json.loads((DATA / f"{n}.json").read_text(encoding="utf-8"))
    realms, daos, items, beasts, regions = J("realms"), J("daos"), J("items"), J("beasts"), J("regions")
    currencies, inner, enemies, profs, meta = J("currencies"), J("inner_world"), J("enemies"), J("professions"), J("meta")
    icons: dict[str, dict] = {}
    aliases: dict[str, str] = {}
    names_used: set[str] = set()

    def dname(prefix: str, key: str) -> str:
        base = ("ts" + prefix + "_" + slug(key))[:32].rstrip("_")
        n, i = base, 1
        while n in names_used:
            suffix = str(i)
            n = base[:32 - len(suffix)] + suffix
            i += 1
        names_used.add(n)
        return n

    def save(key: str, canvas_or_frames, category: str, unicode: str, prefix: str) -> None:
        cat_dir = EMOJI_DIR / category
        cat_dir.mkdir(parents=True, exist_ok=True)
        stem = slug(key.split(".", 1)[1])
        if isinstance(canvas_or_frames, list):
            path = cat_dir / f"{stem}.gif"
            save_gif([f.image(gif=True) for f in canvas_or_frames], path, duration=90)
            animated = True
        else:
            path = cat_dir / f"{stem}.png"
            canvas_or_frames.image().save(path, optimize=True)
            animated = False
        icons[key] = {"file": str(path.relative_to(ASSETS)).replace("\\", "/"), "name": dname(prefix, stem), "unicode": unicode,
                      "animated": animated, "category": category}

    # 1) 36 đại cảnh giới + 36 GIF
    for r in realms:
        save(r["emoji"], draw_realm(r["idx"]), "realm", "🏔️", "r")
        save(f"gif.realm_{r['idx']:02d}", [draw_realm(r["idx"], f) for f in range(8)], "gif", "🌟", "g")
    # 2) 18 tiểu cảnh giới & phá hạn
    for i in range(6):
        save(f"substage.stage_{i}", draw_substage(i, "stage", rng), "substage", "🔹", "s")
        save(f"substage.limit_{i}", draw_substage(i, "limit", rng), "substage", "🔺", "s")
        save(f"substage.progress_{i}", draw_substage(i, "progress", rng), "substage", "🔸", "s")
    # 3) 60 tài nguyên: 7 tiền tệ + túi linh thạch + khoáng thạch
    cur_shape = {"linh_thach": 0, "linh_tinh": 1, "dao_tinh": 2, "thien_co": 3, "cong_hien": 0, "danh_vong": 3, "ky_nguyen_an": 2}
    for i, c in enumerate(currencies):
        col = GRADE_COL[(i * 2) % 12]
        cv = draw_coinstack(col, rng) if c["id"] in ("cong_hien", "danh_vong") else draw_gem(col, rng, cur_shape.get(c["id"], i % 4))
        save(f"resource.{c['id']}", cv, "resource", "💠", "c")
        aliases[c["emoji"]] = f"resource.{c['id']}"
    res_items = [i for i in items if i["category"] == "linh_thach"] + [i for i in items if i["category"] == "khoang_thach"]
    for it in res_items[:60 - len(currencies)]:
        col = GRADE_COL[it["grade"] % 12] if it["category"] == "linh_thach" else ELEMENT_COL.get(it.get("element", ""), GRADE_COL[it["grade"] % 12])
        cv = draw_bag(col, rng) if it["category"] == "linh_thach" else draw_gem(col, rng, len(it["id"]) % 4)
        save(f"resource.{it['id']}", cv, "resource", "🪨", "c")
    # 4) 80 công pháp (bí kíp) theo nguyên tố × phẩm
    elements = list(ELEMENT_COL)
    for k in range(80):
        el = elements[k % 15]
        save(f"technique.t{k:02d}", draw_scroll(ELEMENT_COL[el], rng, k), "technique", "📜", "t")
    # 5) 100 pháp bảo
    arts = [i for i in items if i["category"] == "phap_bao"][:100]
    for k, it in enumerate(arts):
        col = ELEMENT_COL.get(it.get("element", "kim"), (200, 200, 200))
        save(f"artifact.{it['id']}", draw_artifact(it["slot"], col, GRADE_COL[it["grade"] % 12], rng, k), "artifact", "🗡️", "a")
    # 6) 80 linh dược: 60 linh dược + 20 đan dược
    herbs = [i for i in items if i["category"] == "linh_duoc"][:60]
    pills = [i for i in items if i["category"] == "dan_duoc"][:20]
    for k, it in enumerate(herbs):
        col = ELEMENT_COL.get(it.get("element", ""), GRADE_COL[(it["grade"] * 3 + k) % 12])
        save(f"herb.{it['id']}", draw_herb(col, rng, k), "herb", "🌿", "h")
    for k, it in enumerate(pills):
        save(f"herb.{it['id']}", draw_pill(GRADE_COL[(it["grade"] * 2 + k) % 12], rng, k), "herb", "💊", "h")
    # 7) 60 linh thú
    for k, b in enumerate(beasts[:60]):
        save(f"beast.{b['id']}", draw_beast(ELEMENT_COL[b["element"]], rng, k), "beast", "🐾", "b")
    # 8) 108 đại đạo
    groups = []
    for d in daos:
        if d["group"] not in groups:
            groups.append(d["group"])
        save(d["emoji"], draw_dao(ELEMENT_COL.get(d["element"], (200, 200, 200)), groups.index(d["group"]), rng, len(icons)), "dao", "☯️", "d")
    # 9) 40 giao diện
    ui_keys = ["menu", "profile", "stats", "title", "cultivate", "closed_door", "breakthrough", "limit_break", "enlighten", "dao", "dao_seed",
               "inner_world", "technique", "skill", "artifact", "beast", "profession", "world", "map", "explore", "sect", "inventory",
               "quest", "achievement", "welfare", "mail", "giftcode", "compensation", "legacy_reward", "shop", "market", "trade", "battle",
               "boss", "dungeon", "npc", "reincarnation", "settings", "spirit_root", "body"]
    assert len(ui_keys) == 40
    UNI = {"menu": "🏯", "profile": "📋", "cultivate": "🧘", "breakthrough": "⚡", "giftcode": "🎁", "compensation": "🛡️", "legacy_reward": "📦",
           "world": "🌏", "map": "🗺️", "explore": "🧭", "battle": "⚔️", "boss": "👹", "dungeon": "🏰", "mail": "✉️", "quest": "📜",
           "inventory": "🎒", "shop": "🏪", "market": "⚖️", "trade": "🤝", "settings": "⚙️", "npc": "🧙", "sect": "🏯", "beast": "🐾",
           "artifact": "🗡️", "technique": "📖", "skill": "✴️", "dao": "☯️", "dao_seed": "🌱", "inner_world": "🌌", "achievement": "🏆",
           "welfare": "🎊", "reincarnation": "♻️", "closed_door": "🚪", "limit_break": "💥", "enlighten": "👁️", "title": "🏷️", "stats": "📊",
           "profession": "⚒️", "spirit_root": "🌿", "body": "💪"}
    for k in ui_keys:
        save(f"ui.{k}", draw_badge(k) if k in GLYPHS else draw_ui(f"ui.{k}", rng), "ui", UNI.get(k, "🔸"), "u")
    # 9b) icon nút (huy hiệu) cho mọi nút Discord chưa có icon giao diện riêng
    BTN_UNI = {"prev": "◀️", "next": "▶️", "close": "✖️", "refresh": "🔄", "home": "🏠", "search": "🔍", "plus": "➕", "minus": "➖",
               "check": "✅", "star": "⭐", "edit": "✏️", "ban": "🚫", "stop": "⛔", "lock": "🔒", "hourglass": "⏳", "infinity": "♾️",
               "dna": "🧬", "martial": "🥋", "graduate": "🎓", "books": "📚", "scroll": "📜", "note": "📝", "calendar": "📅", "chat": "💬",
               "horn": "📯", "cabinet": "🗄️", "shield": "🛡️", "blood": "🩸", "storm": "🌩️", "inbox": "📥", "save": "💾", "cloud": "☁️", "gem": "💎", "medal": "🎖️",
               "bank": "🏦", "landscape": "🏞️", "tree": "🌳", "grain": "🌾", "vortex": "🌀", "event": "🎆", "spark": "✨"}
    for k in GLYPHS:
        if k not in ui_keys:
            save(f"btn.{k}", draw_badge(k), "btn", BTN_UNI.get(k, "🔹"), "n")
    aliases["ui.enter"] = "ui.menu"
    for p in profs:
        aliases[p["emoji"]] = "ui.profession"
    # 10) 30 trạng thái
    st_keys = ["success", "failed", "buff", "debuff", "meridian", "burn", "poison", "bleed", "freeze", "stun", "slow", "armor_break", "blind",
               "silence", "regen", "shield", "domain", "phap_tuong", "fatigue", "impurity", "locked", "unlocked", "sentient", "new",
               "hot", "cooldown", "ready", "warning", "info", "event"]
    assert len(st_keys) == 30
    SUNI = {"success": "✅", "failed": "❌", "buff": "🔺", "debuff": "🔻", "meridian": "🫀", "burn": "🔥", "poison": "☠️", "bleed": "🩸",
            "freeze": "❄️", "stun": "💫", "locked": "🔒", "unlocked": "🔓", "warning": "⚠️", "info": "ℹ️", "event": "🎆", "cooldown": "⏳"}
    for k in st_keys:
        save(f"status.{k}", draw_status(k, rng), "status", SUNI.get(k, "✨"), "x")

    # ---------------- aliases cho mọi vật phẩm / linh thú / cảnh giới phụ
    by_cat_icons = {}
    for key, meta_ in icons.items():
        by_cat_icons.setdefault(meta_["category"], []).append(key)
    tech_icons = sorted(k for k in icons if k.startswith("technique."))
    for it in items:
        ek = it.get("emoji") or f"item.{it['id']}"
        direct = next((p for p in (f"resource.{it['id']}", f"artifact.{it['id']}", f"herb.{it['id']}") if p in icons), None)
        if direct:
            aliases[ek] = direct
            continue
        h = sum(map(ord, it["id"]))
        cat = it["category"]
        if cat == "cong_phap" or cat == "truyen_thua":
            aliases[ek] = tech_icons[h % len(tech_icons)]
        elif cat == "phap_bao":
            aliases[ek] = by_cat_icons["artifact"][h % len(by_cat_icons["artifact"])]
        elif cat == "linh_duoc":
            pool = [k for k in by_cat_icons["herb"] if icons[k]["unicode"] == "🌿"]
            aliases[ek] = pool[h % len(pool)]
        elif cat == "dan_duoc":
            pool = [k for k in by_cat_icons["herb"] if icons[k]["unicode"] == "💊"]
            aliases[ek] = pool[(it["grade"] * 3 + h) % len(pool)]
        elif cat in ("khoang_thach", "nguyen_lieu", "linh_thach"):
            aliases[ek] = by_cat_icons["resource"][h % len(by_cat_icons["resource"])]
        elif cat == "dao_van":
            aliases[ek] = by_cat_icons["dao"][h % len(by_cat_icons["dao"])]
        elif cat == "cong_cu":
            aliases[ek] = "ui.profession"
        elif cat == "su_kien":
            aliases[ek] = "status.event"
        else:
            aliases[ek] = "ui.quest"
    for b in beasts[60:]:
        same_line = next((x for x in beasts[:60] if x["line"] == b["line"]), None) or beasts[sum(map(ord, b["id"])) % 60]
        aliases[b["emoji"]] = f"beast.{same_line['id']}"
    for i in range(6):
        aliases[f"substage.{i}"] = f"substage.stage_{i}"
    aliases["ui.refresh"] = "status.ready"
    for r in realms:  # khóa rút gọn: realm.khai_menh → realm.khai_menh_canh
        short = r["id"][:-5] if r["id"].endswith("_canh") else None
        if short and f"realm.{short}" not in icons:
            aliases[f"realm.{short}"] = f"realm.{r['id']}"

    # ---------------- 324 icon V1.1.0 (sau cùng: không đụng rng/bảng alias của icon cũ)
    for key, art, cat, uni, prefix in draw_all(items, profs, J("timelines")):
        save(key, art, cat, uni, prefix)
        aliases.pop(key, None)
    for p in profs:
        aliases[p["emoji"]] = f"prof.{p['id']}_0"

    # ---------------- banners
    BANNER_DIR.mkdir(parents=True, exist_ok=True)
    for r in realms:
        era = ERA_COL[r["era"]]
        pal = (shade(era, 0.25), era, shade(era, 0.15))
        banner(r["name"], f"Kỷ nguyên {r['era_name']} · {r['ability']}", pal, "realm", SEED + r["idx"]).save(ASSETS / r["banner"], optimize=True)
    for s in inner["stages"]:
        banner(s["name"], "Nội Cảnh Thế Giới", ((20, 20, 60), (120, 160, 230), (20, 40, 40)), "inner", SEED + 100 + s["idx"]).save(ASSETS / s["banner"], optimize=True)
    for b in enemies["bosses"]:
        col = ELEMENT_COL[b["element"]]
        banner(b["name"], f"Boss · {len(b['phases'])} giai đoạn · {b['phases'][-1]['name'].split('·')[-1].strip()}", (shade(col, 0.2), col, (15, 5, 10)), "boss",
               SEED + 200 + int(b["id"][-2:])).save(ASSETS / b["banner"], optimize=True)
    for reg in regions:
        col = ELEMENT_COL[reg["elements"][0]]
        sr = reg["secret_realm"]
        banner(sr["name"], f"{reg['layer_name']} · {reg['name']}", (shade(col, 0.22), col, shade(col, 0.12)), "secret",
               SEED + 300 + reg["idx"] + reg["layer"] * 12).save(ASSETS / sr["banner"], optimize=True)

    counts: dict[str, int] = {}
    for m in icons.values():
        counts[m["category"]] = counts.get(m["category"], 0) + 1
    manifest = {"version": meta["version"], "style": "pixel-art 32px ×4 = 128×128, tiên hiệp phương Đông, viền tối 1px",
                "counts": counts, "total": len(icons), "icons": icons, "aliases": aliases}
    (ASSETS / "emoji_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("icons:", len(icons), counts, "aliases:", len(aliases), "banners:", len(list(BANNER_DIR.glob('*.png'))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
