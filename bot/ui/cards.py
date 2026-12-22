"""Thẻ ảnh giao diện (Pillow): khung tiên hiệp pixel cho tu luyện, hồ sơ, đột phá.

Nền và khung vẽ ở nửa độ phân giải rồi phóng ×2 NEAREST (giữ chất pixel); chữ vẽ ở độ phân giải đầy đủ cho sắc nét.
Dùng font đi kèm trong assets/fonts (DejaVu, giấy phép tự do) để chạy giống nhau trên VPS và Termux.
"""
from __future__ import annotations

import io
import math
import random
from functools import lru_cache
from pathlib import Path

import discord
from PIL import Image, ImageDraw, ImageFont

from ..core import bignum

W, H = 960, 400
GOLD = (242, 200, 96)
GOLD_D = (150, 104, 40)
JADE = (96, 214, 168)
INK = (20, 14, 30)
WHITE = (250, 246, 236)
MUTED = (196, 190, 210)
RED = (232, 92, 80)
GREEN = (110, 220, 130)


def _rgb(color: int) -> tuple[int, int, int]:
    return (color >> 16) & 255, (color >> 8) & 255, color & 255


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


@lru_cache(maxsize=32)
def _font(assets: str, name: str, size: int):
    for p in (Path(assets) / "fonts" / name, Path("/usr/share/fonts/truetype/dejavu") / name, Path("/system/fonts/Roboto-Regular.ttf")):
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


@lru_cache(maxsize=64)
def _icon(path: str, size: int, mtime: float = 0) -> Image.Image | None:  # mtime: ảnh được ghi đè → nạp lại
    p = Path(path)
    if not p.exists():
        return None
    im = Image.open(p)
    im.seek(0)
    return im.convert("RGBA").resize((size, size), Image.NEAREST)


@lru_cache(maxsize=48)
def _background(color: tuple[int, int, int], seed: int) -> Image.Image:
    """Nền trời đêm + tinh tú + tường vân + khung vàng góc lượn, vẽ 480×200 rồi phóng ×2."""
    w, h = W // 2, H // 2
    rng = random.Random(seed)
    top, bot = _mix(color, (10, 6, 22), 0.80), _mix(color, (6, 4, 12), 0.93)
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            t = y / h + (((x + y) % 2) * 0.012)
            px[x, y] = _mix(top, bot, min(1, t))
    d = ImageDraw.Draw(im)
    # vầng linh khí sau biểu tượng
    for r, a in ((78, 0.10), (62, 0.16), (46, 0.22)):
        d.ellipse([98 - r, 98 - r, 98 + r, 98 + r], fill=_mix(bot, color, a))
    # vòng phù văn
    for r in (70, 56):
        d.ellipse([98 - r, 98 - r, 98 + r, 98 + r], outline=_mix(bot, _mix(color, GOLD, 0.4), 0.45))
        for k in range(12 if r < 60 else 0):
            a = k * math.pi / 6 + r
            x, y = 98 + r * math.cos(a), 98 + r * math.sin(a)
            d.rectangle([x - 1, y - 1, x, y], fill=GOLD)
    # tinh tú
    for _ in range(70):
        x, y = rng.randrange(w), rng.randrange(h)
        c = _mix(WHITE, color, rng.random() * 0.5)
        d.point((x, y), fill=_mix(top, c, 0.4 + rng.random() * 0.6))
    for _ in range(6):
        x, y = rng.randrange(200, w - 10), rng.randrange(8, h // 2)
        d.point([(x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)], fill=WHITE)
    # tường vân đáy
    cl = _mix(color, (255, 255, 255), 0.25)
    for i in range(9):
        cx = 20 + i * 56 + rng.randint(-8, 8)
        for k, (dx, rr) in enumerate(((-9, 7), (0, 10), (10, 7))):
            d.ellipse([cx + dx - rr, h - 6 - rr, cx + dx + rr, h - 6 + rr], fill=_mix(bot, cl, 0.18 + 0.05 * k))
    # khung vàng
    d.rectangle([2, 2, w - 3, h - 3], outline=GOLD_D)
    d.rectangle([4, 4, w - 5, h - 5], outline=_mix(GOLD_D, color, 0.5))
    for (x, y, sx, sy) in ((2, 2, 1, 1), (w - 3, 2, -1, 1), (2, h - 3, 1, -1), (w - 3, h - 3, -1, -1)):
        for k in range(10):
            d.point([(x + sx * k, y), (x, y + sy * k)], fill=GOLD)
        xs, ys = sorted((x + sx * 3, x + sx * 5)), sorted((y + sy * 3, y + sy * 5))
        d.rectangle([xs[0], ys[0], xs[1], ys[1]], fill=GOLD)
    return im.resize((W, H), Image.NEAREST)


class Card:
    def __init__(self, game, color: int, seed: int = 0):
        self.assets = str(game.config.assets_dir)
        self.game = game
        self.col = _rgb(color)
        self.im = _background(self.col, seed).copy().convert("RGBA")
        self.d = ImageDraw.Draw(self.im)

    def font(self, size: int, bold: bool = False, serif: bool = False):
        name = "DejaVuSerif-Bold.ttf" if serif else ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
        return _font(self.assets, name, size)

    def icon(self, key: str, x: int, y: int, size: int) -> None:
        path = self.game.emoji.file_path(self.game.emoji.resolve(key))
        ic = _icon(str(path), size, path.stat().st_mtime if path and path.exists() else 0) if path else None
        if ic is not None:
            self.im.alpha_composite(ic, (x, y))

    def text(self, xy, s: str, size: int, fill=WHITE, bold=False, serif=False, anchor="la", shadow=True) -> int:
        f = self.font(size, bold, serif)
        if shadow:
            self.d.text((xy[0] + 2, xy[1] + 2), s, font=f, fill=INK, anchor=anchor)
        self.d.text(xy, s, font=f, fill=fill, anchor=anchor)
        return int(f.getlength(s))

    def fit(self, s: str, size: int, max_w: int, **kw) -> str:
        f = self.font(size, kw.get("bold", False), kw.get("serif", False))
        while s and f.getlength(s) > max_w:
            s = s[:-2] + "…"
        return s

    def bar(self, x, y, w, h, frac: float, fill=JADE, label: str = "") -> None:
        """Thanh ngọc phân đốt, khung vàng."""
        frac = max(0.0, min(1.0, frac))
        self.d.rectangle([x - 3, y - 3, x + w + 2, y + h + 2], fill=GOLD_D)
        self.d.rectangle([x - 1, y - 1, x + w, y + h], fill=(18, 12, 26))
        fw = int(w * frac)
        if fw > 0:
            self.d.rectangle([x, y, x + fw - 1, y + h - 1], fill=fill)
            self.d.rectangle([x, y, x + fw - 1, y + max(2, h // 3)], fill=_mix(fill, WHITE, 0.45))
            self.d.rectangle([x, y + h - 3, x + fw - 1, y + h - 1], fill=_mix(fill, INK, 0.45))
        for k in range(1, 20):
            sx = x + w * k // 20
            self.d.line([(sx, y), (sx, y + h - 1)], fill=(18, 12, 26, 160) if sx < x + fw else (40, 32, 52))
        if label:
            self.text((x + w // 2, y + h // 2), label, max(14, h - 8), WHITE, bold=True, anchor="mm")

    def chip(self, x, y, label: str, value: str, color=None) -> int:
        color = color or self.col
        f1, f2 = self.font(15), self.font(19, bold=True)
        w = int(max(f1.getlength(label), f2.getlength(value))) + 24
        self.d.rounded_rectangle([x, y, x + w, y + 52], 8, fill=(*_mix(color, INK, 0.72), 230), outline=_mix(color, GOLD, 0.35), width=2)
        self.d.text((x + 12, y + 6), label, font=f1, fill=MUTED)
        self.d.text((x + 12, y + 25), value, font=f2, fill=WHITE)
        return w

    def header(self, ctx, title: str | None = None) -> None:
        reg = self.game.reg
        rd = reg.realm(ctx.realm_idx)
        self.icon(rd["emoji"], 36, 36, 160)
        sub = rd["substages"][ctx.sub_stage] if ctx.sub_stage < len(rd["substages"]) else ""
        name = self.fit(ctx.player["dao_hieu"], 40, W - 232 - 36, serif=True)
        self.text((232, 30), name, 40, GOLD, serif=True)
        t = reg.titles.get(ctx.player.get("active_title") or "", {}).get("name")
        tag = title or (f"「{t}」" if t else f"Kỷ nguyên {rd['era_name']}")
        tag = self.fit(tag, 18, 280)
        tw = self.text((W - 36, 92), tag, 18, MUTED, anchor="ra")
        line2 = self.fit(f"{rd['name']} · {sub}", 24, W - 232 - 36 - tw - 24, bold=True)
        self.text((234, 86), line2, 24, _mix(self.col, WHITE, 0.55), bold=True)

    def stamp(self, s: str, color) -> None:
        """Ấn triện kết quả ở góc dưới phải."""
        f = self.font(30, serif=True)
        w = int(f.getlength(s)) + 36
        x1, y1 = W - 36 - w, H - 84
        self.d.rounded_rectangle([x1, y1, W - 36, H - 30], 6, fill=(*_mix(color, INK, 0.55), 235), outline=color, width=3)
        self.text(((x1 + W - 36) // 2, (y1 + H - 30) // 2), s, 30, _mix(color, WHITE, 0.35), serif=True, anchor="mm")

    def tu_vi(self, ctx, y: int) -> None:
        req = self.game.stats.tu_vi_req(ctx.realm_idx, min(ctx.sub_stage, 3))
        cur = min(ctx.tu_vi, req) if req else 0
        frac = cur / req if req else 1
        self.text((234, y - 30), "Tu vi", 18, MUTED, bold=True)
        self.text((W - 36, y - 30), f"{bignum.fmt(ctx.tu_vi, True)} / {bignum.fmt(req, True)}  ({int(frac * 100)}%)", 18, WHITE, anchor="ra")
        self.bar(236, y, W - 272, 26, frac, JADE if frac < 1 else GOLD)

    def file(self, name: str) -> discord.File:
        buf = io.BytesIO()
        self.im.convert("RGB").save(buf, "PNG", optimize=True)
        buf.seek(0)
        return discord.File(buf, filename=name)


def cultivation_card(game, ctx, result=None) -> discord.File:
    c = Card(game, game.reg.realm(ctx.realm_idx)["color"], seed=ctx.realm_idx)
    c.header(ctx)
    c.tu_vi(ctx, 166)
    fat = result.fatigue if result is not None else game.stats.current_fatigue(ctx)
    y = 222
    if result is not None:
        c.text((300, 128), f"+{bignum.fmt(result.gain, True)}", 26, GOLD, serif=True)
        nums = []
        for s in result.steps[:6]:
            head, _, rest = s.partition(":")
            val = rest.split("(")[0].replace("*", "").strip()
            nums.append((head.split()[0] + " " + head.split()[1] if len(head.split()) > 1 else head, val or "—"))
        x = 36
        for i, (lab, val) in enumerate(nums):
            w = c.chip(x, y, lab, c.fit(val, 19, 120, bold=True))
            if i < len(nums) - 1:
                c.text((x + w + 4, y + 16), "›", 22, GOLD, bold=True)
            x += w + 20
            if x > W - 140:
                break
    else:
        f = game.stats.cultivation_factors(ctx)
        x = 36
        for k, v in list(f.items())[:7]:
            w = c.chip(x, y, k, f"×{v:.2f}", GREEN if v > 1.001 else (RED if v < 0.999 else None))
            x += w + 10
            if x > W - 150:
                break
    c.text((36, 300), "Mệt mỏi", 18, MUTED, bold=True)
    c.text((W - 36, 300), f"{fat}/200", 18, WHITE, anchor="ra")
    c.bar(38, 330, W - 76, 18, fat / 200, _mix(RED, GOLD, max(0.0, 1 - fat / 120)))
    c.text((36, 364), "Luân phiên khám phá, chiến đấu, bế quan để hồi phục hiệu suất.", 15, MUTED, shadow=False)
    return c.file("tuluyen.png")


def profile_card(game, ctx) -> discord.File:
    c = Card(game, game.reg.realm(ctx.realm_idx)["color"], seed=100 + ctx.realm_idx)
    c.header(ctx)
    c.tu_vi(ctx, 166)
    st = ctx.stats
    cs = game.stats.combat_stats(ctx)
    attrs = (("Căn cơ", st["can_co"]), ("Linh lực", st["linh_luc"]), ("Thần hồn", st["than_hon"]), ("Thể chất", st["the_chat"]),
             ("Ngộ tính", st["ngo_tinh"]), ("Khí vận", st["khi_van"]), ("Đạo tâm", st["dao_tam"]))
    x = 36
    for lab, v in attrs:
        x += c.chip(x, 218, lab, bignum.fmt(v, True)) + 10
    x = 36
    for lab, k, col in (("Sinh lực", "hp", RED), ("Linh lực", "mp", (110, 160, 250)), ("Công", "atk", (250, 160, 80)),
                        ("Thủ", "def", (170, 180, 200)), ("Tốc", "spd", JADE), ("Kháng", "res", (190, 130, 240)), ("Đạo lực", "dao_luc", GOLD)):
        x += c.chip(x, 290, lab, bignum.fmt(int(cs[k]), True), col) + 10
    seed = ctx.seed
    c.text((36, 360), c.fit(f"Đạo chủng: {seed['name']} · Tông môn: {ctx.sect['name'] if ctx.sect else 'Tán tu'} · Kiếp {ctx.player['life_no']}",
                            15, W - 72), 15, MUTED, shadow=False)
    return c.file("hoso.png")


def breakthrough_card(game, ctx, pv, result: dict | None = None) -> discord.File:
    ok = bool(result and result.get("ok"))
    c = Card(game, game.reg.realm(ctx.realm_idx)["color"], seed=200 + ctx.realm_idx)
    c.header(ctx, f"→ {pv.target}")
    if result is not None and not result.get("blocked"):
        c.stamp("ĐỘT PHÁ THÀNH CÔNG" if ok else "ĐỘT PHÁ THẤT BẠI", GREEN if ok else RED)
    c.text((234, 136), "Tỉ lệ thành công", 18, MUTED, bold=True)
    c.text((W - 36, 136), f"{pv.chance}%", 18, WHITE, anchor="ra")
    c.bar(236, 166, W - 272, 26, pv.chance / 100, GREEN if pv.chance >= 60 else (GOLD if pv.chance >= 30 else RED))
    y, x = 218, 36
    for ch in pv.checks[:8]:
        w = c.chip(x, y, c.fit(ch.label, 15, 190), c.fit(f"{ch.current}/{ch.need}", 19, 190, bold=True), GREEN if ch.ok else RED)
        c.icon("status.success" if ch.ok else "status.failed", x + w - 22, y - 8, 28)
        x += w + 12
        if x > W - 200:
            x, y = 36, y + 66
            if y > 300 - (60 if result is not None and not result.get("blocked") else 0):
                break
    return c.file("dotpha.png")


def attach_card(scr, file: discord.File, settings: dict | None = None):
    """Gắn thẻ ảnh vào embed (tôn trọng cài đặt tắt ảnh của người chơi)."""
    if settings is not None and not settings.get("banners", True):
        return scr
    scr.files.append(file)
    scr.embed.set_image(url=f"attachment://{file.filename}")
    return scr
