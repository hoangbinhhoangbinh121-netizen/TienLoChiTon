"""Bộ vẽ emoji phong cách Donghua pixel (dùng pixel_engine): cảnh giới, tài nguyên, bí kíp, pháp bảo, linh dược, đan dược,
linh thú, đại đạo, giao diện, trạng thái, tiểu cảnh giới."""
from __future__ import annotations

import math
import random

from pixel_engine import Canvas, mix, shade, star

ELEMENT_COL = {
    "kim": (232, 196, 92), "moc": (92, 186, 92), "thuy": (72, 140, 230), "hoa": (236, 92, 52), "tho": (176, 128, 72),
    "phong": (130, 220, 190), "loi": (170, 120, 250), "bang": (160, 220, 250), "quang": (255, 240, 160), "am": (110, 70, 150),
    "khong_gian": (90, 110, 220), "thoi_gian": (210, 170, 90), "sinh_menh": (120, 230, 120), "hu_vo": (150, 150, 170),
    "hon_don": (200, 80, 160),
}
GRADE_COL = [(170, 170, 170), (120, 200, 120), (80, 160, 230), (170, 110, 230), (240, 170, 60), (240, 90, 80), (250, 220, 120),
             (120, 230, 230), (255, 255, 255), (230, 120, 230), (255, 200, 80), (140, 120, 255)]
ERA_COL = [(110, 200, 150), (90, 150, 230), (180, 120, 230), (245, 180, 60), (235, 85, 85), (190, 170, 255)]
GOLD = (242, 196, 84)
JADE = (96, 204, 160)
CINNABAR = (214, 58, 48)
INK = (52, 40, 70)
PAPER = (240, 226, 186)
WHITE = (255, 252, 238)


def petal(c: Canvas, cx, cy, ang, length, width, col, vein=True):
    """Cánh sen bầu, mũi nhọn, có gân sáng giữa."""
    dx, dy = math.cos(ang), math.sin(ang)
    px, py = -dy, dx
    left, right = [], []
    for k in range(11):
        s_ = k / 10
        half = width * math.sin(math.pi * min(1.0, s_ * 1.05)) ** 0.7 * (1 - 0.35 * s_)
        x, y = cx + dx * length * s_, cy + dy * length * s_
        left.append((x + px * half, y + py * half))
        right.append((x - px * half, y - py * half))
    c.poly(left + right[::-1], col, style="bevel")
    if vein:
        c.line(cx + dx * length * 0.2, cy + dy * length * 0.2, cx + dx * length * 0.8, cy + dy * length * 0.8,
               mix(col, WHITE, 0.55), 0.35)


def lotus(c: Canvas, cx, cy, col, scale=1.0):
    """Đài sen 5 cánh xòe, vẽ từ ngoài vào trong."""
    for a, f in ((-3.0, 0.72), (-0.14, 0.72), (-2.4, 0.86), (-0.74, 0.86), (-1.57, 1.0)):
        petal(c, cx, cy, a, 8.4 * scale, 2.5 * scale, mix(shade(col, f), WHITE, 0.08 if f == 1.0 else 0))
    c.ellipse(cx, cy + 1.2 * scale, 6.5 * scale, 1.5 * scale, mix(JADE, col, 0.3), style="bevel")


def rune_ring(c: Canvas, cx, cy, r, col, rot, n=8, w=1.1):
    c.ring(cx, cy, r, w, col)
    for k in range(n):
        a = rot + 2 * math.pi * k / n
        x, y = cx + 0.5 + (r - w / 2) * math.cos(a), cy + 0.5 + (r - w / 2) * math.sin(a)
        c.dot(x - 0.25, y - 0.25, WHITE if k % 2 == 0 else mix(col, WHITE, 0.6))


# ------------------------------------------------------------------ đại cảnh giới
def draw_realm(idx: int, frame: int | None = None) -> Canvas:
    rng = random.Random(9000 + idx * 7 + (frame or 0))
    era, sub = idx // 6, idx % 6
    base = ERA_COL[era]
    el = list(ELEMENT_COL.values())[idx % len(ELEMENT_COL)]
    c = Canvas()
    f = frame or 0
    rot = f * math.pi / 16
    # vệt linh khí xoay phía sau
    for k in range(2 + era // 2):
        c.wisp(16, 15, 15, rot * 2 + k * 2 * math.pi / (2 + era // 2), 0.55, mix(base, WHITE, 0.4), 170)
    # vòng phù văn / đạo trận
    if era >= 4:
        rune_ring(c, 15.5, 14.5, 14.2, shade(base, 0.9), -rot, 10)
    rune_ring(c, 15.5, 14.5, 12.2 if era >= 4 else 13.2, mix(GOLD, base, 0.35), rot, 6 + era)
    # pháp tướng theo kỷ nguyên
    if era == 2:  # kiếm quang
        for k in range(6):
            a = rot + k * math.pi / 3
            c.line(16 + 6 * math.cos(a), 14 + 6 * math.sin(a), 16 + 11.5 * math.cos(a), 14 + 11.5 * math.sin(a), mix(base, WHITE, 0.5), 0.9, "glow")
    if era >= 3:  # vương miện linh hỏa
        c.flame(16, 7, 11, 6.5 + (f % 3) * 0.6 if frame is not None else 7, mix(base, (255, 150, 60), 0.5), rng, 5)
    if era == 5:  # nhật thực hư vô
        c.disc(15.5, 10.5, 7.2, (250, 240, 255), style="glow")
    # pháp châu
    orb_col = (36, 22, 60) if era == 5 else base
    c.disc(15.5, 10.5, 5.8, orb_col, light=True)
    c.poly(star(16, 11, 4.2, 1.8, 3 + sub, rot), el if era != 5 else (230, 210, 255), style="glow")
    c.disc(15.5, 10.5, 1.1, WHITE, style="glow")
    # đài sen (vẽ sau để nâng pháp châu)
    lotus(c, 16, 23, mix(base, (255, 150, 196), 0.7), 1.0)
    if era >= 1:
        c.cloud(16, 28.8, 8.5, mix(WHITE, base, 0.12))
    c.aura(base, 4 + (1 if era >= 3 else 0) + (f % 2 if frame is not None else 0))
    gr = random.Random(500 + idx * 13 + f)
    c.sparkle(gr, 4 + era, WHITE)
    return c


# ------------------------------------------------------------------ tài nguyên
def draw_gem(col, rng, shape=0) -> Canvas:
    c = Canvas()
    if shape == 0:
        pts = [(16, 3), (26, 11), (22, 27), (10, 27), (6, 11)]
    elif shape == 1:
        pts = [(16, 2), (24, 15), (16, 29), (8, 15)]
    elif shape == 2:
        pts = [(10, 4), (22, 4), (27, 13), (16, 28), (5, 13)]
    else:
        pts = [(16, 3), (27, 9), (27, 21), (16, 28), (5, 21), (5, 9)]
    c.poly(pts, col, style="gem")
    cx = sum(p[0] for p in pts) / len(pts)
    for p in pts:  # cạnh mặt cắt
        c.line(cx, 14.5, p[0], p[1], mix(col, WHITE, 0.55), 0.35)
    c.glint(11.5, 9.5, 2)
    c.aura(col, 3)
    c.sparkle(rng, 3, WHITE)
    return c


def draw_coinstack(col, rng) -> Canvas:
    c = Canvas()
    for k in range(4):
        y = 24 - k * 4.2
        c.ellipse(16, y + 1.2, 9, 3.2, shade(col, 0.6), style="bevel")
        c.ellipse(16, y, 9, 3.2, col, style="metal")
        c.rect(14.6, y - 0.9, 16.4, y + 0.2, shade(col, 0.45), style="flat")
    c.glint(10, 9, 2)
    c.aura(col, 3)
    c.sparkle(rng, 2, WHITE)
    return c


def draw_bag(col, rng) -> Canvas:
    c = Canvas()
    for k in range(3):  # linh thạch tràn ra
        c.poly([(9 + k * 6, 7), (12 + k * 6, 3), (15 + k * 6, 7), (12 + k * 6, 10)], mix(col, WHITE, 0.2), style="gem")
    c.disc(16, 20, 10, (170, 70, 60), light=True)
    c.poly([(10, 9), (22, 9), (20, 13), (12, 13)], (150, 60, 55), shaded=True)
    c.rect(11, 12, 21, 13.4, GOLD, style="metal")
    c.disc(16, 21, 4.2, GOLD, light=True)
    c.poly(star(16, 21, 3.2, 1.3, 4), col, style="glow")
    c.aura(col, 3)
    c.sparkle(rng, 3, WHITE)
    return c


# ------------------------------------------------------------------ bí kíp công pháp
def draw_book(col, rng, variant: int) -> Canvas:
    """Cổ thư đóng gáy chỉ, bìa ngọc, nhãn đề."""
    c = Canvas()
    c.wisp(16, 16, 14, variant, 0.5, mix(col, WHITE, 0.3), 150)
    c.poly([(8, 5), (25, 3.5), (26, 26.5), (9, 28.5)], PAPER, style="soft")  # ruột sách
    c.poly([(6, 4.5), (23.5, 3), (24.5, 26), (7, 28)], mix(col, (40, 40, 70), 0.25), style="bevel")
    c.rect(15, 6, 20, 20, PAPER, style="soft")
    for k in range(4):
        c.line(16.2, 8 + k * 3, 18.8, 8 + k * 3, INK, 0.45)
    for k in range(5):
        y = 6 + k * 5
        c.line(6.2, y, 8.6, y - 0.2, GOLD, 0.4)
    c.poly(star(11.5, 22, 2.6, 1.1, 4 + variant % 3), mix(col, WHITE, 0.4), style="glow")
    c.aura(col, 3)
    c.sparkle(rng, 2, WHITE)
    return c


def draw_scroll(col, rng, variant: int) -> Canvas:
    if variant % 3 == 1:
        return draw_book(col, rng, variant)
    c = Canvas()
    for k in range(2):
        c.wisp(16, 16, 14, variant + k * math.pi, 0.45, mix(col, WHITE, 0.3), 150)
    c.rect(6.5, 6.5, 24.5, 24.5, PAPER, style="soft")
    for i, y in enumerate(range(9, 23, 3)):  # chữ triện
        c.line(9.5, y, 20.5 - (i % 2) * 3, y, shade(col, 0.45) if i % 3 else INK, 0.55)
    rod = mix(col, JADE, 0.4)
    c.rect(4.5, 4.2, 26.5, 6.6, rod, style="metal")
    c.rect(4.5, 24.4, 26.5, 26.8, rod, style="metal")
    for (x, y) in ((4.4, 5.4), (26.6, 5.4), (4.4, 25.6), (26.6, 25.6)):
        c.disc(x - 0.5, y - 0.5, 1.6, GOLD, light=True)
    seal = [CINNABAR, INK, col][variant % 3]
    c.rect(18, 16.5, 22.5, 21, seal)
    c.line(19, 18.7, 21.5, 18.7, PAPER, 0.4)
    c.line(20.25, 17.4, 20.25, 20, PAPER, 0.4)
    c.poly([(23, 26.5), (25.5, 26.5), (25, 31), (24.2, 29.5), (23.5, 31)], CINNABAR)  # dải lụa
    if variant % 4 == 0:
        c.poly(star(13, 15.5, 3.2, 1.3, 4), col, style="glow")
    c.aura(col, 3)
    c.sparkle(rng, 2, WHITE)
    return c


# ------------------------------------------------------------------ pháp bảo
def draw_artifact(slot: str, col, grade_col, rng, variant: int) -> Canvas:
    c = Canvas()
    steel = (214, 222, 236)
    qi = mix(col, WHITE, 0.35)
    if slot == "vu_khi":
        kind = variant % 3
        c.arc(16, 17, 12.5, -2.6, -0.2, qi, 0.9, "glow")  # kiếm khí
        c.arc(16, 17, 10.5, -2.4, -0.6, mix(qi, WHITE, 0.4), 0.5, "glow")
        if kind == 0:  # kiếm
            c.poly([(16, 1.5), (18.6, 5), (18.6, 21), (13.4, 21), (13.4, 5)], steel, style="metal")
            c.line(16, 3.5, 16, 20, mix(col, WHITE, 0.5), 0.6, "glow")
            c.poly([(8.5, 20.5), (16, 22.8), (23.5, 20.5), (22, 23.6), (16, 24.8), (10, 23.6)], GOLD, style="metal")
            c.disc(15.5, 22.3, 1.4, col, light=True)
            c.rect(14.8, 24.8, 17.2, 28.6, (100, 52, 44))
            c.disc(15.5, 29.4, 1.7, GOLD, light=True)
            c.poly([(17, 29), (20, 31.5), (18, 31.5)], CINNABAR)
        elif kind == 1:  # thương
            c.line(16, 7, 16, 30.5, (120, 74, 48), 1.6, "bevel")
            c.poly([(16, 0.8), (20.5, 7.5), (16, 11.5), (11.5, 7.5)], steel, style="metal")
            c.line(16, 2.5, 16, 10, mix(col, WHITE, 0.5), 0.5, "glow")
            c.rect(13.5, 11, 18.5, 12.6, GOLD, style="metal")
            c.poly([(14, 12.6), (18, 12.6), (19.5, 17), (16, 15.5), (12.5, 17)], CINNABAR)
        else:  # đao
            c.poly([(9.5, 3), (22, 9.5), (20.5, 22), (14, 22), (14, 9.5)], steel, style="metal")
            c.line(14.5, 8, 19.5, 21, mix(col, WHITE, 0.5), 0.5, "glow")
            c.rect(11.5, 21.6, 20.5, 23.6, GOLD, style="metal")
            c.rect(14.8, 23.6, 17.2, 29, (100, 52, 44))
            c.disc(15.5, 29.6, 1.5, col, light=True)
    elif slot == "ho_than":
        if variant % 2 == 0:  # khiên kỳ lân
            c.poly([(16, 2.5), (27.5, 6.5), (25.5, 20), (16, 29.5), (6.5, 20), (4.5, 6.5)], shade(col, 0.85), style="bevel")
            c.poly([(16, 5.5), (24.5, 8.5), (23, 19), (16, 26), (9, 19), (7.5, 8.5)], mix(col, (40, 30, 60), 0.3), style="soft")
            c.poly(star(16, 15.5, 6.5, 2.6, 5), GOLD, style="metal")
            c.disc(15.5, 15, 1.8, grade_col, style="glow")
        else:  # đạo bào
            c.poly([(11, 3.5), (21, 3.5), (27.5, 12), (24.5, 29), (7.5, 29), (4.5, 12)], col, style="bevel")
            c.poly([(11, 3.5), (16, 12), (21, 3.5)], WHITE, style="soft")
            c.line(16, 11, 16, 28, GOLD, 0.8, "metal")
            c.rect(8.5, 17, 23.5, 18.8, CINNABAR, style="bevel")
            c.arc(11, 24, 2.2, 0, 2 * math.pi, GOLD, 0.45)
            c.arc(21, 24, 2.2, 0, 2 * math.pi, GOLD, 0.45)
    elif slot == "bao_vat":
        kind = variant % 3
        if kind == 0:  # hồ lô
            c.wisp(23, 6, 6, 0.5, 0.6, qi, 200, "over")
            c.disc(15.5, 21.5, 8.2, col, light=True)
            c.disc(15.5, 10.5, 5.2, col, light=True)
            c.rect(14.8, 2.4, 17.2, 5.6, (120, 76, 44))
            c.rect(11.5, 14.6, 20.5, 16.2, CINNABAR)
            c.poly([(20, 15.5), (23, 18), (21, 18)], CINNABAR)
        elif kind == 1:  # bảo châu trên đế
            c.poly([(8.5, 25.5), (23.5, 25.5), (21, 30), (11, 30)], (150, 98, 52), style="bevel")
            c.poly([(10, 24), (13, 21.5), (16, 24), (19, 21.5), (22, 24), (16, 26.5)], GOLD, style="metal")
            c.disc(15.5, 13.5, 9.2, col, light=True)
            c.wisp(16, 14, 6.5, variant, 0.9, mix(col, WHITE, 0.6), 220, "over")
        else:  # chuông Đông Hoàng
            c.poly([(16, 3), (22.5, 9), (25.5, 25), (6.5, 25), (9.5, 9)], col, style="metal")
            c.rect(5.5, 24.5, 26.5, 27, GOLD, style="metal")
            for k in range(3):
                c.line(10.5 + k * 5, 12, 10 + k * 5.5, 22, shade(col, 0.55), 0.45)
            c.disc(15.5, 28.3, 1.9, shade(col, 0.6), light=True)
            c.rect(14.5, 1.5, 17.5, 3.5, GOLD, style="metal")
    else:  # phụ trợ: phù lục / nhẫn / ấn
        kind = variant % 3
        if kind == 0:  # phù lục: nét chu sa khác nhau theo variant
            paper = mix((244, 214, 110), col, 0.22)
            ink = CINNABAR if variant % 4 else INK
            c.rect(10, 2.5, 22, 29.5, paper, style="soft")
            c.rect(10, 2.5, 22, 4.5, ink, style="flat")
            c.line(16, 6.5, 16, 27, ink, 0.8)
            r = random.Random(variant)
            for k in range(3):
                y = 9 + k * 6
                if r.random() < 0.5:
                    c.arc(16, y, 2.4, r.uniform(0, 1), r.uniform(4, 6), ink, 0.55)
                else:
                    c.line(12, y + r.uniform(-1, 1), 20, y + r.uniform(1, 3), ink, 0.55)
            c.disc(15.5, 26.5, 1.4, col, style="glow")
        elif kind == 1:
            c.ring(15.5, 18.5, 9, 3, GOLD)
            c.poly([(12, 3.5), (20, 3.5), (22.5, 8.5), (16, 13), (9.5, 8.5)], col, style="gem")
        else:  # ngọc tỷ
            c.rect(7.5, 15, 24.5, 27.5, col, style="bevel")
            c.poly([(10, 15), (12, 8), (16, 5.5), (20, 8), (22, 15)], shade(col, 0.85), style="bevel")
            c.disc(15.5, 9.5, 2, GOLD, light=True)
            c.poly(star(16, 21, 4.3, 1.7, 4), grade_col, style="glow")
    c.aura(grade_col, 3 + (1 if variant % 5 == 0 else 0))
    c.sparkle(rng, 2 + variant % 3, WHITE)
    return c


# ------------------------------------------------------------------ linh dược & đan dược
def draw_herb(col, rng, variant: int) -> Canvas:
    c = Canvas()
    kind = variant % 4
    stem = (62, 140, 72)
    leaf = (86, 178, 92)
    if kind == 0:  # linh hoa
        c.line(16, 14, 16, 29.5, stem, 1.1, "bevel")
        c.poly([(16, 23), (8, 18.5), (11, 25.5)], leaf, style="bevel")
        c.poly([(16, 26), (24, 21.5), (21, 28)], leaf, style="bevel")
        for k in range(6):
            a = k * math.pi / 3 + variant * 0.3
            petal(c, 16, 11, a, 6.5, 2.4, col)
        c.disc(15.5, 10.5, 2.4, (255, 226, 120), light=True)
    elif kind == 1:  # linh chi
        c.poly([(14.6, 15), (17.4, 15), (18.4, 29.5), (13.6, 29.5)], (226, 206, 176), style="bevel")
        c.poly([(4.5, 17), (8, 8), (16, 4.5), (24, 8), (27.5, 17), (16, 15.5)], col, style="bevel")
        c.arc(16, 17, 8.5, -2.7, -0.45, mix(col, WHITE, 0.45), 0.45)
        c.arc(16, 17, 5.5, -2.6, -0.55, mix(col, WHITE, 0.3), 0.45)
    elif kind == 2:  # nhân sâm vạn năm
        c.disc(15.5, 19, 6.2, (232, 200, 150), light=True)
        c.line(13, 24, 8.5, 30, (214, 178, 128), 1.0, "bevel")
        c.line(19, 24, 23.5, 30, (214, 178, 128), 1.0, "bevel")
        c.line(16, 25, 16, 30.5, (214, 178, 128), 0.8, "bevel")
        for k in range(3):
            c.poly([(16, 13), (10 + k * 6, 3), (13.5 + k * 6, 4.5)], leaf, style="bevel")
        c.disc(10 + variant % 3 * 6, 3.2, 1.3, (230, 50, 50), light=True)
    else:  # linh thảo
        for k in range(5):
            x = 8 + k * 4
            c.poly([(x - 1.2, 29.5), (x - 1.5 + rng.uniform(0, 3), 5 + rng.uniform(0, 8)), (x + 1.4, 29.5)],
                   shade(col, 0.8 + k * 0.08), style="bevel")
        c.disc(15 + rng.randint(-4, 4), 6.5, 2.2, (255, 238, 160), style="glow")
    if kind == 3:
        c.cloud(16, 30, 10, (226, 240, 236))
    c.aura(mix(col, (150, 255, 180), 0.3), 3)
    c.sparkle(rng, 3, (236, 255, 236))
    return c


def draw_pill(col, rng, variant: int) -> Canvas:
    c = Canvas()
    fire = mix(col, (255, 132, 48), 0.68)
    c.flame(16, 26, 25, 26, fire, rng, 5)  # đan hỏa phía sau
    c.disc(15.5, 16.5, 7.6, col, light=True)
    if variant % 2:
        c.ellipse(16, 16.5, 8.6, 1.4, GOLD, style="metal")
    n = variant % 4 + 2
    for k in range(n):  # đan văn
        a = k * 2 * math.pi / n + variant
        c.arc(16 + 4 * math.cos(a), 16.5 + 4 * math.sin(a), 1.4, a, a + 3.5, mix(col, WHITE, 0.7), 0.4)
    c.glint(12.5, 12, 2)
    c.cloud(16, 28, 12, (238, 238, 252))
    c.aura(col, 4)
    c.sparkle(rng, 3, mix(col, WHITE, 0.6))
    return c


# ------------------------------------------------------------------ linh thú
def draw_beast(col, rng, variant: int) -> Canvas:
    c = Canvas()
    kind = variant % 6
    dark = shade(col, 0.6)
    eye = mix(col, (255, 240, 120), 0.6)
    belly = (246, 238, 226)
    for k in range(2):
        c.wisp(16, 16, 14, variant + k * math.pi, 0.4, mix(col, WHITE, 0.4), 150)
    eyes = ((12, 16), (20, 16))
    if kind in (0, 1):  # hồ / lang
        for sx in (-1, 1):
            c.poly([(16 + sx * 8, 14), (16 + sx * 7, 1.5), (16 + sx * 2, 10)], col, style="bevel")
            c.poly([(16 + sx * 6.4, 11.5), (16 + sx * 6.2, 5), (16 + sx * 3.4, 10)], (244, 186, 196), style="soft")
        c.disc(15.5, 17.5, 9.3, col, light=True)
        c.poly([(9, 20), (16, 18), (23, 20), (20, 27), (16, 28.5), (12, 27)], belly, style="soft")
        c.poly([(14.6, 21), (17.4, 21), (16, 23)], INK)
        if kind == 1:
            c.poly(star(16, 9.5, 2.4, 1, 3), CINNABAR, style="glow")  # ấn trán
    elif kind == 2:  # thanh long cuộn mình
        seg = []
        for i in range(15):
            t = i / 14
            a = 0.6 + t * 4.6
            r = 9.5 - t * 4.5
            seg.append((16 + r * math.cos(a), 18 + r * math.sin(a) * 0.8, 3.1 - t * 1.9))
        for x, y, rr in reversed(seg):  # đuôi trước, thân sau
            c.disc(x - 0.5, y - 0.5, rr, col, light=True)
        for i, (x, y, rr) in enumerate(seg[:12:2]):  # vây lưng
            c.poly([(x - 1, y - rr + 0.5), (x, y - rr - 2.2), (x + 1, y - rr + 0.5)], mix(col, (255, 110, 80), 0.45), style="bevel")
        hx, hy = 22.5, 9.5
        c.line(hx - 2, hy - 2, hx - 5.5, hy - 8.5, GOLD, 0.9, "metal")
        c.line(hx + 0.5, hy - 2.5, hx + 1.5, hy - 9, GOLD, 0.9, "metal")
        c.disc(hx - 0.5, hy - 0.5, 4.8, col, light=True)
        c.poly([(hx + 1, hy - 1.5), (hx + 7.5, hy + 0.5), (hx + 6.5, hy + 3), (hx + 1, hy + 3)], col, style="bevel")
        c.poly([(hx + 2, hy + 2.2), (hx + 6.5, hy + 2.8), (hx + 2, hy + 3.8)], belly, style="soft")
        c.arc(hx + 7, hy + 6, 4, -2.2, -0.6, mix(col, WHITE, 0.5), 0.35)  # râu rồng
        c.arc(hx - 5, hy + 2, 3, -0.4, 1.4, mix(col, (255, 110, 80), 0.4), 0.8, "bevel")  # bờm
        c.disc(5.5, 22, 2.2, mix(GOLD, WHITE, 0.4), style="glow")  # long châu
        eyes = ((hx + 1, hy - 0.5), (hx + 1, hy - 0.5))
    elif kind == 3:  # linh điểu
        c.poly([(8, 12), (1.5, 2.5), (13, 9)], mix(col, (255, 220, 120), 0.3), style="bevel")
        c.poly([(8, 22), (1, 29), (13, 25)], dark, style="bevel")
        c.disc(14.5, 16.5, 8.2, col, light=True)
        c.poly([(21.5, 14.5), (29.5, 17), (21.5, 19.5)], (250, 196, 64), style="bevel")
        for k in range(3):
            c.line(11 + k * 3, 6.5, 12 + k * 2, 2, mix(col, WHITE, 0.4), 0.5, "glow")
        eyes = ((17, 15), (17, 15))
    elif kind == 4:  # huyền quy
        c.disc(15.5, 7, 4.2, col, light=True)
        c.disc(15.5, 18.5, 10.3, dark, light=True)
        for k in range(6):
            a = k * math.pi / 3 + 0.5
            c.poly(star(16 + 5.2 * math.cos(a), 19 + 5.2 * math.sin(a), 2.3, 2.3, 3, a), mix(col, WHITE, 0.25), style="bevel")
        c.poly(star(16, 19, 2.6, 2.6, 3), GOLD, style="metal")
        eyes = ((14, 6.5), (18, 6.5))
    else:  # bạch hổ / sư
        c.disc(15.5, 17, 11.3, col, light=True)
        for k in range(3):
            c.line(9 + k * 7, 6.5, 10 + k * 6, 11, INK, 0.8)
        c.line(4.5, 17, 8.5, 18, INK, 0.7)
        c.line(27.5, 17, 23.5, 18, INK, 0.7)
        c.poly([(10, 21), (16, 19), (22, 21), (19.5, 27.5), (12.5, 27.5)], belly, style="soft")
        c.poly([(14.6, 21.5), (17.4, 21.5), (16, 23.5)], INK)
        c.poly(star(16, 9, 2.3, 1, 3), GOLD, style="metal")  # vương văn
    for (x, y) in eyes:
        c.rect(x - 0.6, y - 0.6, x + 0.4, y + 0.4, eye, style="flat")
        c.dot(x - 0.5, y - 0.6, WHITE)
    c.aura(col, 3)
    c.sparkle(rng, 2, mix(col, WHITE, 0.6))
    return c


# ------------------------------------------------------------------ đại đạo
def draw_dao(col, group_idx: int, rng, variant: int) -> Canvas:
    c = Canvas()
    rot = variant * 0.37
    c.disc(15.5, 15.5, 13.2, mix(shade(col, 0.32), (30, 20, 50), 0.4), style="soft")
    rune_ring(c, 15.5, 15.5, 13.2, mix(GOLD, col, 0.3), rot, 8 + group_idx % 5, 1.2)
    style = group_idx % 3
    if style == 0:  # thái cực
        c.disc(15.5, 15.5, 8.5, WHITE, light=True)
        c.poly([(16 + 8.5 * math.cos(a), 16 + 8.5 * math.sin(a)) for a in [math.pi / 2 + i * math.pi / 24 for i in range(25)]] +
               [(16, 7.5)], shade(col, 0.55), style="bevel")
        c.disc(15.5, 11.25, 4.25, WHITE, light=True)
        c.disc(15.5, 19.75, 4.25, shade(col, 0.55), light=True)
        c.disc(15.5, 11.25, 1.2, shade(col, 0.55), style="flat")
        c.disc(15.5, 19.75, 1.2, WHITE, style="flat")
    elif style == 1:  # bát quái
        for k in range(8):
            a = rot + k * math.pi / 4
            ux, uy = math.cos(a), math.sin(a)
            tx, ty = -uy, ux
            for j in range(3):
                r = 7.0 + j * 1.75
                cx, cy = 16 + ux * r, 16 + uy * r
                half = 1.7 + j * 0.25
                if (variant >> ((k * 3 + j) % 7)) & 1:  # hào âm (đứt)
                    c.line(cx - tx * half, cy - ty * half, cx - tx * 0.45, cy - ty * 0.45, col, 0.8, "bevel")
                    c.line(cx + tx * 0.45, cy + ty * 0.45, cx + tx * half, cy + ty * half, col, 0.8, "bevel")
                else:  # hào dương
                    c.line(cx - tx * half, cy - ty * half, cx + tx * half, cy + ty * half, col, 0.8, "bevel")
        c.disc(15.5, 15.5, 4.6, WHITE, light=True)
        c.poly([(16 + 4.6 * math.cos(a), 16 + 4.6 * math.sin(a)) for a in [math.pi / 2 + i * math.pi / 16 for i in range(17)]],
               shade(col, 0.55), style="bevel")
    else:  # đạo văn tinh trận
        n = 3 + group_idx % 6
        c.poly(star(16, 16, 10, 4, n, rot), col, style="glow")
        c.ring(15.5, 15.5, 5, 1, mix(col, WHITE, 0.5), style="glow")
    c.disc(15.5, 15.5, 1.6 if style != 0 else 0.1, WHITE, style="glow")
    c.aura(col, 4)
    c.sparkle(rng, 3, WHITE)
    return c


# ------------------------------------------------------------------ giao diện, trạng thái, tiểu cảnh giới
def draw_ui(key: str, rng) -> Canvas:
    c = Canvas()
    col = GRADE_COL[sum(map(ord, key)) % 12]
    name = key.split(".", 1)[1]
    gold, red, jade, ink, paper = (240, 200, 90), (210, 60, 50), (90, 190, 140), (60, 50, 70), (238, 222, 180)
    if name in ("cultivate", "closed_door"):
        c.disc(16, 9, 4, (240, 210, 180), light=True)
        c.poly([(9, 28), (11, 15), (21, 15), (23, 28)], jade if name == "cultivate" else ink, shaded=True)
        c.rect(5, 26, 27, 29, (130, 90, 50))
        c.ring(16, 15, 14, 1, gold)
    elif name in ("breakthrough", "limit_break"):
        c.poly([(18, 2), (8, 17), (15, 17), (12, 30), (25, 12), (17, 12)], gold if name == "breakthrough" else red, shaded=True)
    elif name in ("giftcode", "welfare"):
        c.rect(6, 13, 26, 28, red if name == "giftcode" else jade)
        c.rect(5, 9, 27, 13, shade(red if name == "giftcode" else jade, 1.2))
        c.rect(15, 9, 17, 28, gold)
        c.poly([(16, 9), (9, 3), (12, 9)], gold); c.poly([(16, 9), (23, 3), (20, 9)], gold)
    elif name in ("compensation", "legacy_reward"):
        c.poly([(16, 3), (27, 7), (25, 20), (16, 29), (7, 20), (5, 7)], jade if name == "compensation" else (150, 120, 90), shaded=True)
        c.line(11, 16, 15, 20, (255, 255, 255)); c.line(15, 20, 22, 11, (255, 255, 255))
    elif name in ("profile", "stats", "title"):
        c.rect(7, 4, 25, 28, paper)
        c.disc(16, 11, 4, ink)
        for y in (18, 21, 24):
            c.line(10, y, 22, y, ink)
        if name == "title":
            c.poly(star(23, 24, 5, 2, 5), gold)
    elif name in ("technique", "skill", "quest", "mail"):
        return draw_scroll(gold if name != "mail" else red, rng, sum(map(ord, name)) * 3)
    elif name in ("artifact", "battle", "boss", "dungeon"):
        c.line(6, 6, 26, 26, (220, 225, 235)); c.line(7, 6, 27, 26, (200, 205, 215))
        c.line(26, 6, 6, 26, (220, 225, 235)); c.line(27, 6, 7, 26, (200, 205, 215))
        if name == "boss":
            c.disc(16, 16, 6, red, light=True)
        if name == "dungeon":
            c.rect(10, 20, 22, 29, ink)
    elif name in ("beast",):
        return draw_beast((230, 150, 70), rng, 0)
    elif name in ("world", "map", "explore"):
        c.disc(16, 16, 12, (70, 130, 210), light=True)
        c.poly([(9, 10), (15, 8), (17, 14), (11, 18)], jade)
        c.poly([(18, 18), (24, 16), (23, 24), (17, 23)], jade)
        if name == "explore":
            c.poly([(16, 4), (19, 16), (16, 28), (13, 16)], red)
    elif name in ("sect",):
        c.poly([(4, 13), (16, 4), (28, 13)], red, shaded=True)
        c.rect(7, 13, 25, 28, (200, 170, 120))
        c.rect(14, 19, 18, 28, ink)
    elif name in ("inventory", "shop", "market", "trade"):
        c.rect(5, 12, 27, 27, (150, 100, 60))
        c.rect(5, 9, 27, 12, (180, 120, 70))
        c.rect(14, 14, 18, 18, gold)
        if name in ("market", "trade"):
            c.disc(25, 8, 5, gold, light=True)
    elif name in ("dao", "enlighten", "dao_seed"):
        return draw_dao(jade if name != "dao" else gold, 3, rng, len(name))
    elif name in ("inner_world",):
        c.disc(16, 16, 12, (40, 30, 80))
        c.poly([(8, 20), (16, 12), (24, 20), (20, 24), (12, 24)], jade, shaded=True)
        c.sparkle(rng, 8, (255, 255, 230))
    elif name in ("profession",):
        c.poly([(8, 28), (8, 16), (16, 8), (24, 16), (24, 28)], (130, 90, 60), shaded=True)
        c.disc(16, 19, 4, red, light=True)
    elif name in ("spirit_root", "body"):
        return draw_herb(jade if name == "spirit_root" else red, rng, 3)
    elif name in ("npc",):
        c.disc(16, 10, 5, (240, 210, 180), light=True)
        c.poly([(7, 29), (10, 16), (22, 16), (25, 29)], (90, 110, 170), shaded=True)
        c.rect(11, 4, 21, 6, ink)
    elif name in ("achievement",):
        c.poly([(9, 5), (23, 5), (21, 17), (11, 17)], gold, shaded=True)
        c.rect(14, 17, 18, 24, gold); c.rect(10, 24, 22, 27, (150, 100, 60))
    elif name in ("reincarnation",):
        c.ring(16, 16, 12, 3, (160, 100, 220))
        c.poly([(24, 4), (30, 10), (22, 12)], (160, 100, 220))
        c.disc(16, 16, 4, (255, 240, 200))
    elif name in ("settings",):
        c.disc(16, 16, 10, (150, 150, 170), light=True)
        for k in range(8):
            a = k * math.pi / 4
            c.disc(16 + 11 * math.cos(a), 16 + 11 * math.sin(a), 2.2, (150, 150, 170))
        c.disc(16, 16, 4, ink)
    elif name in ("menu", "enter"):
        c.poly([(4, 14), (16, 4), (28, 14)], gold, shaded=True)
        c.rect(8, 14, 24, 28, (200, 60, 50))
        c.rect(14, 18, 18, 28, (80, 40, 30))
    elif name in ("refresh", "back", "next", "prev"):
        c.ring(16, 16, 11, 3, jade)
        c.poly([(23, 3), (29, 9), (21, 11)], jade)
    else:
        c.poly(star(16, 16, 12, 5, 5), col, shaded=True)
    c.glint(25, 6, 1)
    return c


def draw_status(name: str, rng) -> Canvas:
    c = Canvas()
    colors = {"success": (80, 200, 100), "failed": (220, 70, 60), "buff": (240, 180, 60), "debuff": (140, 90, 200), "meridian": (220, 80, 110),
              "burn": (240, 100, 40), "poison": (120, 200, 60), "bleed": (200, 30, 40), "freeze": (150, 220, 250), "stun": (250, 230, 90),
              "slow": (120, 140, 200), "armor_break": (170, 170, 170), "blind": (60, 60, 70), "silence": (200, 200, 220), "regen": (100, 230, 140)}
    col = colors.get(name, GRADE_COL[sum(map(ord, name)) % 12])
    if name == "success":
        c.disc(16, 16, 12, col, light=True)
        c.line(9, 16, 14, 21, (255, 255, 255)); c.line(14, 21, 23, 11, (255, 255, 255)); c.line(14, 22, 23, 12, (255, 255, 255))
    elif name == "failed":
        c.disc(16, 16, 12, col, light=True)
        c.line(10, 10, 22, 22, (255, 255, 255)); c.line(22, 10, 10, 22, (255, 255, 255))
    elif name in ("burn",):
        c.poly([(16, 3), (24, 16), (21, 27), (11, 27), (8, 16), (13, 12)], col, shaded=True)
        c.poly([(16, 14), (20, 22), (12, 22)], (255, 220, 120))
    elif name in ("freeze",):
        for k in range(3):
            a = k * math.pi / 3
            c.line(16 - 12 * math.cos(a), 16 - 12 * math.sin(a), 16 + 12 * math.cos(a), 16 + 12 * math.sin(a), col)
        c.disc(16, 16, 3, (255, 255, 255))
    elif name in ("poison", "bleed", "regen"):
        c.poly([(16, 3), (25, 18), (16, 29), (7, 18)], col, shaded=True)
        c.disc(13, 15, 1.5, (255, 255, 255))
    elif name in ("stun",):
        c.poly(star(16, 16, 12, 5, 5), col, shaded=True)
    else:
        c.disc(16, 16, 11, col, light=True)
        c.poly(star(16, 16, 7, 3, 3 + len(name) % 5), shade(col, 1.4))
    c.aura(col, 2)
    c.glint(9, 8, 1)
    return c


def draw_substage(idx: int, kind: str, rng) -> Canvas:
    c = Canvas()
    col = GRADE_COL[(idx * 2) % 12]
    if kind == "stage":
        c.poly([(16, 4), (26, 16), (16, 28), (6, 16)], col, shaded=True)
        for k in range(idx + 1):
            c.set(11 + k * 2, 16, (255, 255, 255))
    elif kind == "limit":
        c.disc(16, 16, 11, (60, 20, 40))
        c.poly(star(16, 16, 11, 4, 4 + idx), (240, 80, 80), shaded=True)
        c.disc(16, 16, 2 + idx * 0.5, (255, 230, 200))
    else:
        c.ring(16, 16, 11, 2, col)
        for k in range(idx + 1):
            a = -math.pi / 2 + k * 2 * math.pi / 6
            c.disc(16 + 7 * math.cos(a), 16 + 7 * math.sin(a), 1.6, (255, 250, 220))
    c.aura((240, 80, 80) if kind == 'limit' else col, 3)
    return c


