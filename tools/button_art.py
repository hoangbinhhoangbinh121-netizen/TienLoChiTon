"""Icon nút & giao diện dạng huy hiệu tròn (Donghua pixel): vành vàng, nền màu theo nhóm, ký hiệu sáng ở giữa.

Một bộ thống nhất cho mọi nút Discord: dễ nhận ở cỡ 20px, cùng phong cách với emoji pixel còn lại.
"""
from __future__ import annotations

import math

from pixel_engine import Canvas, mix, star

W = (255, 248, 226)       # ký hiệu chính
GOLD = (244, 198, 80)
RED = (222, 72, 58)
INK = (40, 30, 56)

GROUP = {
    "nav": (96, 132, 196), "cult": (64, 170, 132), "war": (196, 64, 56), "gift": (220, 150, 50), "eco": (176, 112, 58),
    "world": (60, 120, 200), "soc": (132, 92, 196), "stop": (150, 40, 48), "misc": (60, 150, 170),
}


def _l(c, pts, w=2.2, col=W, style="bevel"):
    for a, b in zip(pts, pts[1:]):
        c.line(a[0], a[1], b[0], b[1], col, w, style)


def _arrow(c, d):  # d = -1 trái, 1 phải
    pts = [(23.5, 16), (16, 8.5), (16, 13), (8.5, 13), (8.5, 19), (16, 19), (16, 23.5)]
    c.poly([(x if d > 0 else 32 - x, y) for x, y in pts], W)


def g_prev(c): _arrow(c, -1)
def g_next(c): _arrow(c, 1)


def g_close(c):
    c.line(10.5, 10.5, 21.5, 21.5, W, 3, "bevel")
    c.line(21.5, 10.5, 10.5, 21.5, W, 3, "bevel")


def g_refresh(c):
    c.arc(16, 16, 7.5, 0.5, 5.4, W, 2.4, "bevel")
    c.poly([(23.5, 7.5), (24.5, 14.5), (18, 12)], W)


def g_home(c):
    c.poly([(7, 16), (16, 7.5), (25, 16)], GOLD, style="bevel")
    c.rect(10, 15.5, 22, 24, W)
    c.rect(14.3, 18.5, 17.7, 24, INK, style="flat")


def g_menu(c):
    c.poly([(6, 13), (16, 6.5), (26, 13), (23, 13), (16, 9.5), (9, 13)], GOLD, style="bevel")
    c.rect(9.5, 13, 22.5, 15, RED)
    c.rect(11, 15, 21, 24.5, W)
    c.rect(14.5, 18, 17.5, 24.5, INK, style="flat")
    c.rect(7.5, 24, 24.5, 25.8, GOLD)


def g_check(c): _l(c, [(9, 16.5), (14, 21.5), (23.5, 10.5)], 3)


def g_plus(c):
    c.rect(14.3, 8.5, 17.7, 23.5, W)
    c.rect(8.5, 14.3, 23.5, 17.7, W)


def g_minus(c): c.rect(8.5, 14.3, 23.5, 17.7, W)
def g_star(c): c.poly(star(16, 16.5, 9, 3.8, 5, -math.pi / 2), GOLD, style="bevel")


def g_edit(c):
    c.poly([(9, 23), (10, 19), (20.5, 8.5), (23.5, 11.5), (13, 22)], W)
    c.poly([(9, 23), (10, 19), (13, 22)], GOLD)
    c.line(19, 10, 22, 13, RED, 1.2)


def g_ban(c):
    c.ring(15.5, 15.5, 8.5, 2.4, W, "bevel")
    c.line(10, 21, 21, 10, W, 2.4, "bevel")


def g_stop(c):
    c.poly([(12.5, 7.5), (19.5, 7.5), (24.5, 12.5), (24.5, 19.5), (19.5, 24.5), (12.5, 24.5), (7.5, 19.5), (7.5, 12.5)], RED, style="bevel")
    c.rect(10.5, 14.3, 21.5, 17.7, W)


def g_lock(c):
    c.arc(16, 13, 4.5, math.pi, 2 * math.pi, W, 2, "bevel")
    c.rect(10, 13.5, 22, 24, GOLD)
    c.rect(15, 17, 17, 21, INK, style="flat")


def g_search(c):
    c.ring(13.5, 13.5, 6, 2.2, W, "bevel")
    c.disc(13.5, 13.5, 3.8, (170, 220, 250), style="glow")
    c.line(18.5, 18.5, 24, 24, GOLD, 3, "bevel")


def g_hourglass(c):
    c.rect(9, 7, 23, 9, GOLD)
    c.rect(9, 23, 23, 25, GOLD)
    c.poly([(10.5, 9), (21.5, 9), (16, 16), ], W)
    c.poly([(16, 16), (21.5, 23), (10.5, 23)], W)
    c.poly([(13, 23), (19, 23), (16, 19.5)], GOLD)


def g_infinity(c):
    c.ring(11.5, 15.5, 4.2, 2, W, "bevel")
    c.ring(19.5, 15.5, 4.2, 2, W, "bevel")


def g_cycle(c):
    c.arc(16, 16, 7.5, -0.3, 2.6, W, 2.4, "bevel")
    c.arc(16, 16, 7.5, 2.85, 5.75, GOLD, 2.4, "bevel")
    c.poly([(9.5, 22.5), (6.5, 16.5), (12.5, 17.5)], W)
    c.poly([(22.5, 9.5), (25.5, 15.5), (19.5, 14.5)], GOLD)


def g_gear(c):
    for k in range(8):
        a = k * math.pi / 4
        c.disc(15.5 + 8 * math.cos(a), 15.5 + 8 * math.sin(a), 2.3, W, style="bevel")
    c.disc(15.5, 15.5, 7, W, light=True)
    c.disc(15.5, 15.5, 2.8, INK, style="flat")


def g_meditate(c):
    c.ring(15.5, 10.5, 5.6, 0.9, GOLD, style="glow")           # vầng sáng sau đầu
    c.disc(15.5, 10, 3.4, (250, 222, 190), light=True)
    c.poly([(11.5, 21), (12.5, 14.5), (19.5, 14.5), (20.5, 21)], W)
    c.poly([(6.5, 23.5), (11, 19.5), (21, 19.5), (25.5, 23.5), (16, 25.5)], W)
    c.disc(15.5, 19.5, 1.6, GOLD, style="glow")                 # đan điền
    c.line(12.5, 15.5, 15, 19.5, mix(W, INK, 0.3), 0.6)
    c.line(19.5, 15.5, 17, 19.5, mix(W, INK, 0.3), 0.6)


def g_door(c):
    c.rect(9.5, 7.5, 22.5, 24.5, GOLD)
    c.rect(11.3, 9.3, 20.7, 24.5, (120, 70, 50))
    c.line(16, 9.3, 16, 24.5, GOLD, 0.9)
    c.disc(14, 17, 0.9, W, style="flat")
    c.disc(17.2, 17, 0.9, W, style="flat")


def g_bolt(c): c.poly([(18.5, 6.5), (9.5, 17.5), (15, 17.5), (12.5, 25.5), (22.5, 13.5), (17, 13.5)], GOLD, style="bevel")


def g_burst(c):
    c.poly(star(16, 16, 10.5, 4, 8, 0.2), RED, style="bevel")
    c.poly(star(16, 16, 6, 2.6, 8, 0.6), GOLD, style="glow")


def g_eye(c):
    c.poly([(6.5, 16), (11, 11), (16, 9.5), (21, 11), (25.5, 16), (21, 21), (16, 22.5), (11, 21)], W)
    c.disc(15.5, 15.5, 4, (90, 200, 220), light=True)
    c.disc(15.5, 15.5, 1.8, INK, style="flat")


def g_taiji(c):
    c.disc(15.5, 15.5, 8.5, W, light=True)
    c.poly([(16 + 8.5 * math.cos(a), 16 + 8.5 * math.sin(a)) for a in [math.pi / 2 + i * math.pi / 24 for i in range(25)]] + [(16, 7.5)],
           INK, style="bevel")
    c.disc(15.5, 11.25, 4.25, W, light=True)
    c.disc(15.5, 19.75, 4.25, INK, style="bevel")
    c.disc(15.5, 11.25, 1.3, INK, style="flat")
    c.disc(15.5, 19.75, 1.3, W, style="flat")


def g_sprout(c):
    c.line(16, 24.5, 16, 13, (150, 230, 140), 1.8, "bevel")
    c.poly([(16, 15), (8, 10), (9.5, 16.5)], (150, 230, 140), style="bevel")
    c.poly([(16, 13), (24, 7.5), (22.5, 14.5)], (150, 230, 140), style="bevel")
    c.ellipse(16, 24.5, 6, 1.6, (150, 100, 60), style="bevel")


def g_galaxy(c):
    c.disc(15.5, 15.5, 8.8, (40, 30, 90), style="soft")
    c.poly([(8, 20), (13, 13), (16, 16), (19, 11), (24, 20)], (120, 220, 170), style="bevel")
    for (x, y) in ((11, 10), (20, 8.5), (23, 13), (13, 7.5)):
        c.dot(x, y, W)
    c.ring(15.5, 15.5, 8.8, 1.2, GOLD)


def g_root(c):
    c.disc(15.5, 11, 4.5, (150, 230, 140), light=True)
    _l(c, [(16, 15), (16, 24)], 1.8, W)
    _l(c, [(16, 19), (11, 24.5)], 1.4, W)
    _l(c, [(16, 19), (21, 24.5)], 1.4, W)


def g_fist(c):
    c.rect(9.5, 10.5, 22.5, 22, W)
    for k in range(4):
        c.line(9.5 + k * 3.25 + 3.25, 10.5, 9.5 + k * 3.25 + 3.25, 15, INK, 0.5)
    c.rect(9.5, 21, 22.5, 25, GOLD)
    c.poly([(7, 13.5), (10, 13.5), (10, 19), (7, 18)], W)


def g_martial(c):  # võ bào thắt đai
    c.poly([(10, 7.5), (22, 7.5), (25, 13), (23, 25), (9, 25), (7, 13)], W)
    c.poly([(10, 7.5), (16, 14), (22, 7.5)], (120, 70, 50))
    c.rect(8.5, 16, 23.5, 18.5, INK)
    c.poly([(15, 18), (12.5, 24), (15.5, 22.5), (17, 18)], INK)


def g_cap(c):  # học vị
    c.poly([(5.5, 13), (16, 8), (26.5, 13), (16, 18)], W)
    c.poly([(10, 15.5), (22, 15.5), (21, 21), (16, 23), (11, 21)], INK, style="bevel")
    c.line(24.5, 13.5, 24.5, 21, GOLD, 1)
    c.disc(24, 21.5, 1.3, GOLD, style="flat")


def g_book(c):
    c.poly([(5.5, 9), (15.5, 10.5), (15.5, 24), (5.5, 22.5)], W)
    c.poly([(26.5, 9), (16.5, 10.5), (16.5, 24), (26.5, 22.5)], W)
    for k in range(3):
        c.line(8, 13 + k * 3, 13.5, 13.7 + k * 3, INK, 0.5)
        c.line(18.5, 13.7 + k * 3, 24, 13 + k * 3, INK, 0.5)
    c.line(16, 10.5, 16, 24.5, GOLD, 1)


def g_books(c):
    for k, col in enumerate(((210, 80, 70), (90, 170, 130), (90, 130, 210))):
        x = 8 + k * 5.6
        c.rect(x, 9 - (k % 2) * 1.5, x + 4.6, 24.5, col)
        c.rect(x + 1, 12, x + 3.6, 13.2, GOLD, style="flat")
    c.rect(6.5, 24.5, 25.5, 26, W)


def g_scroll(c):
    c.rect(9, 9, 23, 23, W, style="soft")
    for y in (12.5, 15.5, 18.5):
        c.line(11.5, y, 20.5, y, INK, 0.6)
    c.rect(7, 7.5, 25, 9.6, GOLD)
    c.rect(7, 22.4, 25, 24.5, GOLD)
    c.rect(17.5, 18, 20.5, 21, RED, style="flat")


def g_note(c):
    c.rect(8.5, 7, 21, 25, W, style="soft")
    for y in (11, 14, 17, 20):
        c.line(10.5, y, 18.5, y, INK, 0.5)
    c.poly([(19, 21), (25, 9.5), (26.5, 11), (20.5, 22.5)], GOLD)
    c.poly([(19, 21), (20.5, 22.5), (18.6, 23.4)], RED)


def g_calendar(c):
    c.rect(8, 9, 24, 25, W)
    c.rect(8, 9, 24, 13, RED)
    c.rect(11, 7, 12.6, 10.5, GOLD, style="flat")
    c.rect(19.4, 7, 21, 10.5, GOLD, style="flat")
    for i in range(3):
        for j in range(3):
            c.rect(10.5 + i * 4, 15 + j * 3.2, 12.5 + i * 4, 16.6 + j * 3.2, INK if (i + j) % 2 else (150, 140, 160), style="flat")


def g_chat(c):
    c.poly([(7, 9), (25, 9), (25, 20), (14, 20), (9.5, 24.5), (10.5, 20), (7, 20)], W)
    for x in (11.5, 16, 20.5):
        c.disc(x - 0.5, 14, 1.1, INK, style="flat")


def g_horn(c):
    c.poly([(7, 14), (12, 14), (23, 7.5), (23, 24.5), (12, 18), (7, 18)], GOLD, style="bevel")
    c.rect(9, 18, 12, 23, GOLD)
    c.arc(23, 16, 3.5, -1, 1, W, 1, "glow")


def g_title(c):
    c.poly([(7, 9), (25, 9), (25, 20), (16, 25), (7, 20)], RED, style="bevel")
    c.poly(star(16, 14.5, 4.5, 1.9, 5, -math.pi / 2), GOLD, style="bevel")


def g_profile(c):
    c.rect(8.5, 7, 23.5, 25, W, style="soft")
    c.disc(15.5, 12, 3.2, INK, light=True)
    c.poly([(11, 19.5), (12.5, 16.5), (19.5, 16.5), (21, 19.5)], INK)
    c.line(11, 22.5, 21, 22.5, GOLD, 0.8)


def g_stats(c):
    for k, h in enumerate((6, 10, 14)):
        x = 8.5 + k * 5.5
        c.rect(x, 24 - h, x + 4, 24, (120, 220, 170) if k < 2 else GOLD)
    c.rect(7, 24, 25, 25.5, W)


def g_quest(c):
    g_scroll(c)
    c.disc(21.5, 9.5, 3, GOLD, light=True)
    c.line(21.5, 8, 21.5, 10, INK, 0.6)
    c.dot(21.3, 10.6, INK)


def g_skill(c):
    c.poly(star(16, 16, 11, 2.5, 4, 0), W, style="glow")
    c.poly(star(16, 16, 6, 1.6, 4, math.pi / 4), GOLD, style="glow")


def g_sword(c):
    c.poly([(23.5, 6.5), (24.5, 7.5), (13, 19), (11.8, 17.8)], W, style="metal")
    c.line(9.5, 15.5, 15.5, 21.5, GOLD, 1.6, "bevel")
    c.line(12, 19.5, 8, 23.5, (130, 80, 50), 1.8)
    c.disc(7.5, 23.5, 1.4, GOLD, style="flat")


def g_swords(c):
    for s in (1, -1):
        x0, x1 = (8, 24) if s > 0 else (24, 8)
        c.line(x0, 7.5, x1 - s * 4, 20, W, 1.8, "metal")
        c.line(x1 - s * 6, 17.5, x1 - s * 2, 21.5, GOLD, 1.4)
        c.line(x1 - s * 4, 20, x1, 24.5, (130, 80, 50), 1.6)


def g_demon(c):
    c.poly([(9, 10), (6, 4.5), (12.5, 8.5)], W, style="bevel")
    c.poly([(23, 10), (26, 4.5), (19.5, 8.5)], W, style="bevel")
    c.disc(15.5, 16, 8.5, (200, 60, 60), light=True)
    c.poly([(10.5, 14), (14.5, 15.5), (11, 16.5)], GOLD)
    c.poly([(21.5, 14), (17.5, 15.5), (21, 16.5)], GOLD)
    c.poly([(11.5, 20), (20.5, 20), (19, 22.5), (13, 22.5)], INK)


def g_cave(c):
    c.poly([(5.5, 25), (10, 12), (16, 7), (22, 12), (26.5, 25)], (150, 130, 120), style="bevel")
    c.poly([(11, 25), (12.5, 17), (16, 14), (19.5, 17), (21, 25)], INK)
    c.disc(15.5, 20.5, 1.4, GOLD, style="glow")


def g_shield(c):
    c.poly([(16, 6.5), (24.5, 9.5), (23, 19), (16, 25.5), (9, 19), (7.5, 9.5)], W, style="bevel")
    c.poly([(16, 9.5), (21.5, 11.5), (20.5, 18), (16, 22.5), (11.5, 18), (10.5, 11.5)], GOLD, style="bevel")


def g_shield_check(c):
    g_shield(c)
    _l(c, [(12.5, 16), (15.3, 19), (20, 13)], 1.6, INK, "flat")


def g_blood(c):
    c.poly([(16, 6.5), (22.5, 16.5), (22, 21), (16, 25), (10, 21), (9.5, 16.5)], (220, 40, 50), style="bevel")
    c.disc(13, 17.5, 1.4, W, style="flat")


def g_storm(c):
    c.cloud(16, 11.5, 15, W)
    c.ellipse(16, 11, 8.5, 4, W, style="soft")
    c.poly([(17.5, 14), (12, 21), (15.5, 21), (13.5, 26.5), (20.5, 18.5), (17, 18.5), (19, 14)], GOLD, style="glow")


def g_gift(c):
    c.rect(8, 13.5, 24, 25, RED)
    c.rect(7, 10.5, 25, 14, (240, 100, 80))
    c.rect(14.5, 10.5, 17.5, 25, GOLD)
    c.poly([(16, 10.5), (9.5, 5.5), (11.5, 10.5)], GOLD)
    c.poly([(16, 10.5), (22.5, 5.5), (20.5, 10.5)], GOLD)


def g_lantern(c):  # phúc lợi: đèn lồng
    c.line(16, 5.5, 16, 8, GOLD, 0.9)
    c.ellipse(16, 16, 8, 8.5, RED, style="sphere")
    c.rect(11.5, 7.5, 20.5, 9, GOLD)
    c.rect(11.5, 23, 20.5, 24.5, GOLD)
    c.line(16, 24.5, 16, 27, GOLD, 0.9)
    c.poly(star(16, 16, 3.5, 1.4, 4), GOLD, style="glow")


def g_chest(c):
    c.rect(7, 13, 25, 25, (150, 90, 50))
    c.poly([(7, 13), (8.5, 8.5), (23.5, 8.5), (25, 13)], (180, 110, 60), style="bevel")
    c.rect(7, 12.5, 25, 14.2, GOLD)
    c.rect(14, 12.5, 18, 18.5, GOLD)
    c.rect(15.3, 15, 16.7, 17, INK, style="flat")


def g_inbox(c):
    c.poly([(7, 17), (11, 10.5), (21, 10.5), (25, 17), (25, 25), (7, 25)], W)
    c.poly([(7, 17), (12, 17), (13.5, 19.5), (18.5, 19.5), (20, 17), (25, 17), (25, 25), (7, 25)], (150, 140, 170), style="bevel")
    c.poly([(13, 5.5), (19, 5.5), (19, 10), (22, 10), (16, 15.5), (10, 10), (13, 10)], GOLD, style="bevel")


def g_mail(c):
    c.rect(6.5, 10, 25.5, 23, W)
    _l(c, [(6.5, 10.5), (16, 17.5), (25.5, 10.5)], 1.2, INK, "flat")
    c.disc(15.5, 17.5, 2.2, RED, light=True)


def g_gem(c):
    c.poly([(11, 8), (21, 8), (25.5, 13), (16, 25), (6.5, 13)], (120, 220, 250), style="gem")
    c.line(6.5, 13, 25.5, 13, W, 0.5)
    c.glint(12, 10, 1)


def g_medal(c):
    c.poly([(10, 5.5), (14, 5.5), (17, 13), (13, 13)], RED)
    c.poly([(22, 5.5), (18, 5.5), (15, 13), (19, 13)], (80, 120, 210))
    c.disc(15.5, 18.5, 6.5, GOLD, light=True)
    c.poly(star(16, 19, 3.6, 1.5, 5, -math.pi / 2), W, style="flat")


def g_trophy(c):
    c.poly([(9.5, 7), (22.5, 7), (21, 15), (16, 18), (11, 15)], GOLD, style="bevel")
    c.arc(9.5, 11, 3, 1.5, 4.7, GOLD, 1)
    c.arc(22.5, 11, 3, -1.6, 1.6, GOLD, 1)
    c.rect(14.5, 17.5, 17.5, 21.5, GOLD)
    c.rect(10.5, 21.5, 21.5, 25, (150, 90, 50))


def g_firework(c):
    for k in range(10):
        a = k * math.pi / 5
        c.line(16 + 3 * math.cos(a), 16 + 3 * math.sin(a), 16 + 9.5 * math.cos(a), 16 + 9.5 * math.sin(a),
               GOLD if k % 2 else (250, 130, 170), 1.2, "glow")
    c.disc(15.5, 15.5, 2, W, style="glow")


def g_bag(c):
    c.disc(15.5, 18.5, 7.5, (180, 110, 60), light=True)
    c.poly([(11, 8), (21, 8), (19, 12), (13, 12)], (160, 95, 50), style="bevel")
    c.rect(12, 11.5, 20, 13, GOLD)
    c.disc(15.5, 19, 2.5, GOLD, light=True)


def g_shop(c):
    for k in range(5):
        c.poly([(6 + k * 4, 8), (10 + k * 4, 8), (10 + k * 4, 13), (6 + k * 4, 13)], RED if k % 2 == 0 else W)
    c.rect(8, 13, 24, 24.5, (190, 130, 70))
    c.rect(12, 16, 20, 24.5, INK, style="flat")
    c.disc(15.5, 20, 2, GOLD, style="glow")


def g_scales(c):
    c.line(16, 7, 16, 24, GOLD, 1.4, "metal")
    c.line(7.5, 10, 24.5, 10, GOLD, 1.4, "metal")
    for x in (9.5, 22.5):
        c.line(x, 10, x - 2.5, 16, W, 0.6)
        c.line(x, 10, x + 2.5, 16, W, 0.6)
        c.ellipse(x, 16.5, 3.8, 1.5, W, style="bevel")
    c.rect(11, 23.5, 21, 25.5, GOLD)


def g_trade(c):
    c.disc(11.5, 12, 4.5, GOLD, light=True)
    c.disc(20.5, 20, 4.5, (200, 210, 230), light=True)
    c.arc(16, 16, 9, -2.6, -1.2, W, 1.4, "bevel")
    c.poly([(19, 6), (22, 8.5), (18.5, 10)], W)
    c.arc(16, 16, 9, 0.5, 1.9, W, 1.4, "bevel")
    c.poly([(13, 26), (10, 23.5), (13.5, 22)], W)


def g_bank(c):
    c.poly([(6, 12), (16, 6), (26, 12)], GOLD, style="bevel")
    for x in (8.5, 13, 17.5, 22):
        c.rect(x, 13, x + 1.8, 22, W)
    c.rect(6.5, 22, 25.5, 25, GOLD)


def g_globe(c):
    c.disc(15.5, 15.5, 9, (80, 150, 230), light=True)
    c.poly([(9, 11), (14, 9), (16, 13), (12, 17)], (120, 210, 120), style="bevel")
    c.poly([(17, 17), (23, 15), (22, 22), (17.5, 22)], (120, 210, 120), style="bevel")
    c.ring(15.5, 15.5, 9, 0.9, GOLD)


def g_map(c):
    c.poly([(6.5, 9), (12, 7), (20, 9.5), (25.5, 7.5), (25.5, 23), (20, 25), (12, 22.5), (6.5, 24.5)], (240, 220, 170), style="soft")
    c.line(12, 7, 12, 22.5, (190, 160, 110), 0.6)
    c.line(20, 9.5, 20, 25, (190, 160, 110), 0.6)
    _l(c, [(8.5, 19), (13, 15), (17, 18), (22, 12)], 0.6, RED, "flat")
    c.line(21, 11, 23, 13, RED, 0.8)
    c.line(23, 11, 21, 13, RED, 0.8)


def g_compass(c):
    c.disc(15.5, 15.5, 8.5, W, light=True)
    c.ring(15.5, 15.5, 8.5, 1.1, GOLD)
    c.poly([(16, 8.5), (18.5, 16), (16, 23.5), (13.5, 16)], RED, style="bevel")
    c.poly([(16, 16), (18.5, 16), (16, 23.5), (13.5, 16)], INK)


def g_landscape(c):
    c.disc(21.5, 10.5, 2.5, GOLD, style="glow")
    c.poly([(6, 23.5), (13, 11), (18, 18), (21, 14.5), (26, 23.5)], (120, 200, 150), style="bevel")
    c.poly([(11.2, 14.2), (13, 11), (14.8, 13.6)], W)
    c.rect(6, 23, 26, 25, (80, 150, 220))


def g_tree(c):
    c.rect(14.5, 18, 17.5, 25, (130, 80, 50))
    c.disc(15.5, 13, 7.5, (110, 200, 110), light=True)
    c.disc(10.5, 16, 4, (90, 180, 100), light=True)
    c.disc(20.5, 16, 4, (90, 180, 100), light=True)


def g_grain(c):
    c.line(16, 25, 16, 9, GOLD, 1.2, "bevel")
    for k in range(4):
        y = 10 + k * 3.4
        c.ellipse(13.5, y + 1, 2.4, 1.3, GOLD, style="bevel")
        c.ellipse(18.5, y + 1, 2.4, 1.3, GOLD, style="bevel")


def g_vortex(c):
    pts = [(16 + (1 + t * 0.85) * math.cos(t), 16 + (1 + t * 0.85) * math.sin(t)) for t in [i * 0.3 for i in range(31)]]
    _l(c, pts, 1.6, W)


def g_dna(c):
    for k in range(9):
        y = 7.5 + k * 2.1
        x = 4.5 * math.sin(k * 0.8)
        c.disc(15.5 + x, y, 1.3, W, style="bevel")
        c.disc(15.5 - x, y, 1.3, GOLD, style="bevel")
        if k % 2 == 0:
            c.line(16 + x, y + 0.5, 16 - x, y + 0.5, (180, 170, 200), 0.5)


def g_cabinet(c):
    c.rect(8.5, 6.5, 23.5, 25.5, (180, 140, 90))
    for y in (8.5, 14.5, 20.5):
        c.rect(10, y, 22, y + 4.5, W)
        c.rect(14.5, y + 1.6, 17.5, y + 2.8, GOLD, style="flat")


def g_save(c):
    c.rect(7.5, 6.5, 24.5, 25.5, (90, 110, 190))
    c.poly([(21, 6.5), (24.5, 10), (24.5, 25.5), (21, 25.5)], (70, 85, 160), style="flat")
    c.rect(11, 6.5, 21, 13, W)
    c.rect(17.5, 7.5, 19.5, 12, INK, style="flat")
    c.rect(10, 17, 22, 25.5, (240, 236, 225))
    c.line(12, 20, 20, 20, (150, 140, 170), 0.5)
    c.line(12, 22.5, 20, 22.5, (150, 140, 170), 0.5)


def g_cloud(c):
    c.cloud(15.5, 12.5, 19, W)
    c.poly([(13.5, 13), (17.5, 13), (17.5, 19), (21, 19), (15.5, 25.5), (10, 19), (13.5, 19)], GOLD, style="bevel")


def g_npc(c):
    c.poly([(9, 10), (16, 4.5), (23, 10)], INK, style="bevel")
    c.rect(8, 9.5, 24, 11, INK)
    c.disc(15.5, 14, 4, (250, 220, 190), light=True)
    c.poly([(13, 17), (19, 17), (16, 23)], W)
    c.poly([(8, 26), (10, 18.5), (22, 18.5), (24, 26)], (110, 120, 200), style="bevel")


def g_sect(c):
    c.poly([(5.5, 12), (16, 6.5), (26.5, 12), (23.5, 12), (16, 9), (8.5, 12)], GOLD, style="bevel")
    c.rect(8, 12, 24, 13.5, RED)
    for x in (9.5, 21):
        c.rect(x, 13.5, x + 1.8, 25, RED)
    c.rect(7, 17.5, 25, 19, GOLD)
    c.rect(13, 20, 19, 25, INK, style="flat")


def g_hammer(c):
    c.line(10, 23.5, 19, 14.5, (150, 100, 60), 2, "bevel")
    c.poly([(15, 8), (22, 8), (25.5, 11.5), (22.5, 14.5), (19, 11)], (200, 205, 220), style="metal")


def g_paw(c):
    c.ellipse(16, 19.5, 5.5, 4.6, W, style="bevel")
    for (x, y) in ((9.5, 13.5), (13.5, 9.5), (18.5, 9.5), (22.5, 13.5)):
        c.ellipse(x, y, 2.3, 2.8, W, style="bevel")


def g_spark(c):
    c.poly(star(16, 16, 10, 4, 5, -math.pi / 2), GOLD, style="glow")


GLYPHS = {  # tên → (hàm, nhóm)
    # điều hướng
    "prev": (g_prev, "nav"), "next": (g_next, "nav"), "close": (g_close, "stop"), "refresh": (g_refresh, "nav"),
    "home": (g_home, "nav"), "search": (g_search, "nav"), "plus": (g_plus, "cult"), "minus": (g_minus, "war"),
    "check": (g_check, "cult"), "star": (g_star, "gift"), "edit": (g_edit, "soc"), "ban": (g_ban, "stop"), "stop": (g_stop, "stop"),
    "lock": (g_lock, "misc"), "hourglass": (g_hourglass, "misc"), "infinity": (g_infinity, "misc"),
    # tu luyện
    "cultivate": (g_meditate, "cult"), "closed_door": (g_door, "cult"), "breakthrough": (g_bolt, "cult"), "limit_break": (g_burst, "war"),
    "enlighten": (g_eye, "cult"), "dao": (g_taiji, "cult"), "dao_seed": (g_sprout, "cult"), "inner_world": (g_galaxy, "world"),
    "spirit_root": (g_root, "cult"), "body": (g_fist, "war"), "martial": (g_martial, "war"), "graduate": (g_cap, "soc"),
    "reincarnation": (g_cycle, "misc"), "dna": (g_dna, "misc"),
    # công pháp, văn thư
    "technique": (g_book, "soc"), "books": (g_books, "soc"), "skill": (g_skill, "soc"), "quest": (g_quest, "soc"), "scroll": (g_scroll, "soc"),
    "note": (g_note, "soc"), "calendar": (g_calendar, "soc"), "chat": (g_chat, "soc"), "horn": (g_horn, "gift"),
    "title": (g_title, "gift"), "profile": (g_profile, "soc"), "stats": (g_stats, "soc"), "cabinet": (g_cabinet, "eco"),
    # chiến đấu
    "artifact": (g_sword, "war"), "battle": (g_swords, "war"), "boss": (g_demon, "war"), "dungeon": (g_cave, "war"),
    "shield": (g_shield, "nav"), "blood": (g_blood, "war"), "storm": (g_storm, "soc"),
    # phần thưởng
    "giftcode": (g_gift, "gift"), "welfare": (g_lantern, "gift"), "compensation": (g_shield_check, "cult"), "legacy_reward": (g_chest, "gift"),
    "inbox": (g_inbox, "gift"), "save": (g_save, "nav"), "cloud": (g_cloud, "nav"), "mail": (g_mail, "gift"), "gem": (g_gem, "nav"), "medal": (g_medal, "gift"), "achievement": (g_trophy, "gift"),
    "event": (g_firework, "soc"),
    # kinh tế
    "inventory": (g_bag, "eco"), "shop": (g_shop, "eco"), "market": (g_scales, "eco"), "trade": (g_trade, "eco"), "bank": (g_bank, "eco"),
    # thế giới
    "world": (g_globe, "world"), "map": (g_map, "world"), "explore": (g_compass, "world"), "landscape": (g_landscape, "world"),
    "tree": (g_tree, "world"), "grain": (g_grain, "world"), "vortex": (g_vortex, "world"),
    # xã hội, hệ thống
    "npc": (g_npc, "soc"), "sect": (g_sect, "war"), "profession": (g_hammer, "nav"), "settings": (g_gear, "nav"), "menu": (g_menu, "war"),
    "beast": (g_paw, "eco"), "spark": (g_spark, "gift"),
}


def draw_badge(name: str) -> Canvas:
    fn, group = GLYPHS[name]
    col = GROUP[group]
    c = Canvas()
    c.disc(15.5, 15.5, 14.6, mix(col, GOLD, 0.5), style="metal")         # vành
    c.disc(15.5, 15.5, 12.6, mix(col, INK, 0.25), light=True)            # mặt huy hiệu
    c.ring(15.5, 15.5, 12.6, 0.6, mix(col, (255, 255, 255), 0.35), style="flat")
    fn(c)
    c.aura(col, 2)
    c.glint(24.5, 7, 1)
    return c
