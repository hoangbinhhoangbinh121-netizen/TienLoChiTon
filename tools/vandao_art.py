"""324 icon V1.1.0 (300 PNG + 24 GIF dị tượng), vẽ bằng pixel_engine; mỗi icon có rng riêng nên không ảnh hưởng icon cũ."""
from __future__ import annotations

import math
import random

from emoji_art import draw_scroll, lotus, petal, rune_ring
from pixel_engine import Canvas, mix, shade, star

W, GOLD, RED, INK = (255, 248, 226), (244, 198, 80), (222, 72, 58), (40, 30, 56)
JADE, CYAN, VIO, GREY = (92, 200, 150), (110, 210, 240), (164, 116, 240), (138, 138, 152)
GRADE = [(150, 190, 160), (90, 150, 235), (240, 176, 60), (232, 92, 120)]
KIND_COL = {"dan_duoc": (232, 120, 70), "linh_thach": (90, 190, 240), "cong_phap": (206, 160, 90), "tran_phap": (150, 110, 240), "linh_mach": (70, 150, 235),
            "co_thu": (96, 176, 80), "son_mach": (150, 136, 124), "bi_canh": (170, 90, 220), "tong_mon": (214, 90, 66), "noi_canh": (80, 96, 200)}


# ---------------------------------------------------------------- hình khối từng loại vật
def body(c: Canvas, kind: str, col) -> tuple[float, float]:
    """Vẽ vật thể; trả về tâm khuôn mặt."""
    d = shade(col, 0.6)
    if kind == "dan_duoc":
        c.disc(16, 17, 8.5, col)
        c.arc(16, 17, 6, 3.4, 5.2, W, 0.8)
        return 16, 18
    if kind == "linh_thach":
        c.poly([(16, 6), (24, 13), (21, 26), (11, 26), (8, 13)], col, style="gem")
        return 16, 18
    if kind == "cong_phap":
        c.rect(8, 8, 24, 26, col)
        c.rect(8, 8, 10.5, 26, d)
        c.rect(12.5, 10, 22, 12.5, W, style="flat")
        return 17, 19
    if kind == "tran_phap":
        c.ring(16, 17, 9.5, 1.8, col)
        c.poly(star(16, 17, 8, 4.4, 6), mix(col, W, 0.2), style="bevel")
        return 16, 17.5
    if kind == "linh_mach":
        c.poly([(16, 5), (22, 14), (24, 20), (21, 26), (11, 26), (8, 20), (10, 14)], col, style="sphere")
        return 16, 20
    if kind == "co_thu":
        c.rect(13, 18, 19, 27, (134, 92, 58))
        for x, y, r in ((11, 13, 5.5), (21, 13, 5.5), (16, 9.5, 6.5)):
            c.disc(x, y, r, col)
        return 16, 14
    if kind == "son_mach":
        c.poly([(3, 26), (11, 11), (17, 20), (21, 14), (29, 26)], d, style="bevel")
        c.poly([(7, 26), (16, 6), (25, 26)], col, style="bevel")
        c.poly([(13.2, 12), (16, 6), (18.8, 12), (17, 11), (16, 13), (15, 11)], W, style="flat")
        return 16, 20
    if kind == "bi_canh":
        c.ring(16, 17, 9.5, 2.4, (150, 130, 170))
        c.disc(16, 17, 7.5, col, glow=True)
        c.arc(16, 17, 5, 0.5, 4.6, W, 0.8)
        return 16, 17.5
    if kind == "tong_mon":
        c.poly([(4, 13), (16, 5), (28, 13), (25, 14), (7, 14)], col, style="bevel")
        c.rect(8, 14, 24, 26, W)
        c.rect(6, 25, 26, 27, GOLD)
        return 16, 19.5
    c.disc(16, 17, 9, col, glow=True)
    c.ellipse(16, 22, 8, 3, JADE, style="bevel")
    c.poly(star(20, 12, 2.6, 1, 4), GOLD, style="flat")
    return 15, 17


def face(c: Canvas, x, y, form: int) -> None:
    if form == 0:
        for s in (-1, 1):
            c.line(x + s * 3 - 1.2, y, x + s * 3 + 1.2, y, INK, 0.9)
        return
    for s in (-1, 1):
        c.disc(x + s * 3, y, 1.5, INK, style="flat")
        c.dot(x + s * 3 - 0.4, y - 0.6, W)
    c.line(x - 1, y + 2.6, x + 1, y + 2.6, INK, 0.7)


def spirit(kind: str, form: int, rng) -> Canvas:
    c, col = Canvas(), KIND_COL[kind]
    if form == 0:
        col = mix(col, GREY, 0.65)
    if form == 3:
        c.ring(16, 16, 14, 1.2, GOLD)
        for i in range(8):
            a = i * math.pi / 4
            petal(c, 16 + 12.5 * math.cos(a), 16 + 12.5 * math.sin(a), a, 3.4, 2, mix(col, GOLD, 0.5), vein=False)
    x, y = body(c, kind, col)
    face(c, x, y, form)
    if form >= 1:
        c.glint(x - 6, y - 7, 1 + form // 2)
    if form >= 2:
        c.wisp(16, 17, 13, rng.random() * 6, 0.7, mix(col, W, 0.4))
        c.aura(mix(col, W, 0.3), 3 + form)
    if form >= 1:
        c.sparkle(rng, form * 2, mix(col, W, 0.5))
    return c


# ---------------------------------------------------------------- huy hiệu + ký hiệu nhỏ
def badge(col, square=False) -> Canvas:
    c = Canvas()
    if square:
        c.poly([(6, 3), (26, 3), (29, 6), (29, 26), (26, 29), (6, 29), (3, 26), (3, 6)], GOLD, style="metal")
        c.poly([(7, 5), (25, 5), (27, 7), (27, 25), (25, 27), (7, 27), (5, 25), (5, 7)], col, style="bevel")
    else:
        c.disc(16, 16, 14, GOLD, style="metal")
        c.disc(16, 16, 12, col)
    return c


def glyph(c: Canvas, name: str, col=W) -> None:
    d = shade(col, 0.7)
    L = lambda *p, w=2.0, cc=col: [c.line(*p[i], *p[i + 1], cc, w, "bevel") for i in range(len(p) - 1)]
    if name == "sun":
        c.poly(star(16, 16, 9.5, 6, 8), GOLD, style="bevel")
        c.disc(16, 16, 4.8, col)
    elif name == "moon":
        c.poly([(18, 7), (12, 9), (9, 15), (11, 22), (18, 25), (23, 22), (17, 20), (15, 16), (17, 11), (23, 10)], col, style="bevel")
    elif name == "star":
        c.poly(star(16, 16, 9.5, 4, 5, -math.pi / 2), col, style="bevel")
    elif name == "dragon":
        L((9, 23), (15, 21), (12, 15), (19, 13), (22, 9), w=3)
        c.poly([(19, 7), (26, 8), (24, 13), (19, 13)], col, style="bevel")
        c.dot(22.5, 9.5, RED)
        L((20, 7), (18, 5), w=1)
    elif name == "phoenix":
        for a in (-2.4, -1.9, -1.2, -0.7):
            petal(c, 16, 20, a, 11, 4, mix(col, (240, 120, 60), 0.5))
        c.disc(16, 20, 3.4, GOLD)
    elif name == "lotus":
        lotus(c, 16, 20, (240, 150, 190), 0.8)
    elif name == "sword":
        c.poly([(16, 5), (18.4, 9), (18.4, 19), (13.6, 19), (13.6, 9)], col, style="metal")
        c.rect(10, 19, 22, 21, GOLD)
        c.rect(14.8, 21, 17.2, 26, (150, 90, 60))
    elif name == "mountain":
        c.poly([(7, 23), (13, 11), (17, 18), (20, 13), (25, 23)], col, style="bevel")
    elif name == "wave":
        for y in (12, 17, 22):
            c.arc(12, y, 3.6, math.pi, 2 * math.pi, col, 1.8, "bevel")
            c.arc(20, y, 3.6, 0, math.pi, col, 1.8, "bevel")
    elif name == "bolt":
        c.poly([(18, 5), (10, 17), (15, 17), (13, 27), (23, 13), (17, 13)], GOLD, style="bevel")
    elif name == "eye":
        c.ellipse(16, 16, 10, 5.6, col, style="bevel")
        c.disc(16, 16, 3.8, VIO)
        c.disc(16, 16, 1.6, INK, style="flat")
    elif name == "up":
        c.poly([(16, 6), (24, 15), (19, 15), (19, 25), (13, 25), (13, 15), (8, 15)], col, style="bevel")
    elif name == "chest":
        c.rect(8, 13, 24, 24, (176, 112, 58))
        c.rect(8, 9, 24, 14, (206, 140, 70))
        c.rect(14.5, 12, 17.5, 17, GOLD)
    elif name == "taiji":
        c.disc(16, 16, 8.5, col, style="flat")
        c.poly([(16 + 8.5 * math.cos(a / 10), 16 + 8.5 * math.sin(a / 10)) for a in range(-15, 17)], INK, style="flat")
        c.disc(16, 11.8, 4.2, col, style="flat")
        c.disc(16, 20.2, 4.2, INK, style="flat")
        c.disc(16, 11.8, 1.4, INK, style="flat")
        c.disc(16, 20.2, 1.4, col, style="flat")
    elif name == "zen":
        c.disc(16, 10, 3.6, col)
        c.poly([(16, 13), (21, 19), (25, 24), (7, 24), (11, 19)], col, style="bevel")
    elif name == "knot":
        for x, y in ((13, 13), (19, 13), (13, 19), (19, 19)):
            c.ring(x, y, 4.4, 1.6, col)
    elif name == "scissors":
        L((10, 8), (20, 20), w=2.4)
        L((22, 8), (12, 20), w=2.4)
        c.ring(10.5, 22.5, 3.2, 1.4, RED)
        c.ring(21.5, 22.5, 3.2, 1.4, RED)
    elif name == "heart":
        c.disc(12.4, 13, 4.4, RED)
        c.disc(19.6, 13, 4.4, RED)
        c.poly([(8.4, 15), (23.6, 15), (16, 24.5)], RED, style="bevel")
    elif name == "hands":
        L((7, 19), (13, 14), (18, 17), w=3.4)
        L((25, 19), (19, 14), (14, 17), w=3.4, cc=d)
    elif name == "coin":
        c.disc(16, 16, 8, GOLD, style="metal")
        c.rect(13.5, 13.5, 18.5, 18.5, INK, style="flat")
    elif name == "scroll":
        c.rect(10, 9, 22, 23, col)
        c.rect(8, 7.5, 24, 10, GOLD)
        c.rect(8, 22, 24, 24.5, GOLD)
        for y in (13, 16, 19):
            c.line(12.5, y, 19.5, y, INK, 0.7)
    elif name == "cap":
        c.poly([(6, 14), (16, 9), (26, 14), (16, 19)], INK, style="bevel")
        c.rect(11, 16, 21, 21, shade(INK, 1.6))
        L((25, 14), (25, 21), w=1.2, cc=GOLD)
    elif name == "cross":
        c.rect(13.4, 7, 18.6, 25, JADE)
        c.rect(7, 13.4, 25, 18.6, JADE)
    elif name == "gate":
        c.rect(8, 11, 11, 25, RED)
        c.rect(21, 11, 24, 25, RED)
        c.poly([(5, 10), (16, 6), (27, 10), (26, 13), (6, 13)], GOLD, style="bevel")
    elif name == "chat":
        c.ellipse(16, 14, 9, 6.4, col, style="bevel")
        c.poly([(11, 18), (17, 19), (10, 25)], col)
        for x in (12, 16, 20):
            c.disc(x, 14, 1.1, INK, style="flat")
    elif name == "crown":
        c.poly([(7, 23), (6, 11), (12, 16), (16, 8), (20, 16), (26, 11), (25, 23)], GOLD, style="metal")
        c.disc(16, 19, 1.8, RED)
    elif name == "horn":
        c.poly([(8, 14), (13, 13), (24, 7), (24, 24), (13, 19), (8, 18)], col, style="bevel")
        c.rect(12, 19, 15, 25, GOLD)
    elif name == "person":
        c.disc(16, 11.5, 4, col)
        c.poly([(9, 25), (11, 17), (21, 17), (23, 25)], col, style="bevel")
    elif name == "leaf":
        petal(c, 12, 23, -0.9, 16, 8, JADE)
    elif name == "flame":
        c.flame(16, 25, 13, 18, (240, 110, 50), random.Random(7))
    elif name == "spiral":
        for i in range(26):
            a, r = i * 0.42, 1 + i * 0.34
            c.disc(16 + r * math.cos(a), 16 + r * math.sin(a), 1.3, col, style="flat")
    elif name == "hourglass":
        c.poly([(10, 8), (22, 8), (17, 16), (22, 24), (10, 24), (15, 16)], CYAN, style="gem")
        c.rect(8.5, 6, 23.5, 8.4, GOLD)
        c.rect(8.5, 23.6, 23.5, 26, GOLD)
    elif name == "brush":
        L((23, 7), (14, 18), w=2.6, cc=(176, 112, 58))
        c.poly([(15.5, 16), (16.5, 20), (9, 25), (12, 17)], INK, style="bevel")
    elif name == "seal":
        c.rect(9, 16, 23, 25, RED)
        c.rect(13, 8, 19, 16, GOLD)
    elif name == "ruler":
        c.poly([(8, 21), (21, 7), (25, 11), (12, 25)], GOLD, style="metal")
        for i in range(4):
            c.line(11 + i * 3, 19 - i * 3.2, 12.6 + i * 3, 20.4 - i * 3.2, INK, 0.7)
    elif name == "compass":
        c.ring(16, 16, 9, 1.6, GOLD)
        c.poly([(16, 8.5), (18.6, 16), (13.4, 16)], RED, style="bevel")
        c.poly([(16, 23.5), (18.6, 16), (13.4, 16)], col, style="bevel")
    elif name == "cauldron":
        c.ellipse(16, 18, 9, 6.5, GOLD, style="metal")
        c.rect(7.5, 12, 24.5, 14.5, shade(GOLD, 0.8))
        for x in (10, 16, 22):
            c.rect(x - 1, 23, x + 1, 27, shade(GOLD, 0.6))
    elif name == "hammer":
        L((12, 25), (18, 13), w=2.4, cc=(176, 112, 58))
        c.poly([(12, 8), (22, 12), (20, 17), (10, 13)], GREY, style="metal")
    elif name == "talisman":
        c.rect(11, 6, 21, 26, GOLD)
        L((16, 9), (13, 13), (19, 16), (13, 20), (17, 23), w=1.3, cc=RED)
    elif name == "paw":
        c.ellipse(16, 20, 5.4, 4.4, col, style="bevel")
        for x, y in ((9.5, 14), (13.5, 10.5), (18.5, 10.5), (22.5, 14)):
            c.disc(x, y, 2.1, col)
    elif name == "pick":
        L((11, 25), (19, 11), w=2.4, cc=(176, 112, 58))
        c.arc(15, 20, 12.5, 4.5, 6.0, GREY, 3, "metal")
    elif name == "rune":
        rune_ring(c, 16, 16, 8, col, 0.3)
        c.disc(16, 16, 3, CYAN)
    elif name == "clone":
        c.disc(13, 14, 5, d)
        c.disc(19, 18, 5, col)
    else:
        raise KeyError(name)


SYMBOLS = ["sun", "moon", "star", "dragon", "phoenix", "lotus", "sword", "mountain", "wave", "bolt"]
HEAVEN = {"main": ("eye", VIO), "law_tu_luyen": ("zen", JADE), "law_roi_do": ("chest", (60, 110, 190)), "law_dao_ngo": ("taiji", (130, 130, 170)),
          "law_dot_pha": ("up", (210, 90, 60)), "will_tich_mich": ("moon", (60, 60, 100)), "will_tu_luyen": ("zen", (60, 120, 190)),
          "will_roi_do": ("sword", (190, 60, 60)), "will_dao_ngo": ("lotus", (70, 130, 120)), "will_dot_pha": ("bolt", (90, 60, 170))}
KARMA = {"an_tinh": "heart", "truyen_thua": "scroll", "loi_hua": "hands", "su_do": "cap", "giao_dich": "coin", "cuu_tro": "cross", "khai_sang": "taiji", "tong_mon": "gate"}
KARMA_X = {"main": ("knot", (190, 60, 80)), "cut": ("scissors", (90, 90, 120)), "resolve": ("lotus", (70, 150, 120)), "promise": ("hands", (90, 120, 200)),
           "luck": ("star", (200, 140, 40)), "past": ("spiral", (110, 80, 170))}
DOCTRINE_X = {"main": ("gate", (90, 70, 160)), "debate": ("chat", (60, 130, 190)), "technique": ("scroll", (150, 90, 50)), "heir": ("person", (70, 150, 120)),
              "recruit": ("horn", (190, 80, 60)), "role_to_su": ("crown", (150, 50, 60)), "role_ke_thua": ("star", (80, 90, 190)), "role_mon_do": ("person", (110, 120, 140))}
GROUP_GLYPHS = ["taiji", "sword", "flame", "wave", "leaf", "bolt", "moon", "spiral", "star", "mountain", "lotus", "eye"]
PROF = {"luyen_dan_su": "cauldron", "luyen_khi_su": "hammer", "tran_phap_su": "rune", "phu_luc_su": "talisman", "linh_thuc_su": "leaf", "ngu_linh_su": "paw",
        "khoang_su": "pick", "khai_linh_su": "eye", "menh_van_su": "star", "nhan_qua_su": "knot", "su_dao_su": "brush", "thoi_khong_su": "hourglass",
        "thien_luat_su": "ruler", "dao_thong_su": "seal", "dien_hoa_su": "phoenix"}
PROF_REST = ["spiral", "compass", "clone", "scroll", "sun", "chest", "moon", "mountain"]
TL = {"mat_phap": ((170, 130, 86), ("mountain", "wave", "flame"), ("leaf", "chest", "brush")),
      "van_thu": ((190, 70, 60), ("paw", "moon", "talisman"), ("hands", "crown", "scroll")),
      "that_truyen": ((90, 110, 150), ("scroll", "spiral", "brush"), ("cap", "sword", "eye")),
      "vo_thien": ((120, 70, 190), ("spiral", "rune", "star"), ("ruler", "sun", "taiji")),
      "tang_dao": ((70, 76, 100), ("flame", "clone", "hourglass"), ("lotus", "coin", "seal"))}


def relic(col, g: str, idx: int) -> Canvas:
    """Di vật: phiến cổ nứt, mỗi loại một dáng."""
    c = Canvas()
    stone = mix(col, (196, 178, 140), 0.45)
    pts = ([(8, 4), (24, 5), (27, 27), (5, 28)], [(16, 2), (28, 10), (25, 28), (7, 28), (4, 10)], [(5, 6), (22, 3), (28, 14), (24, 29), (6, 26)],
           [(16, 2), (29, 16), (16, 30), (3, 16)])[idx]
    c.poly(pts, stone, style="bevel")
    glyph(c, g, mix(W, col, 0.15))
    c.line(pts[0][0] + 3, pts[0][1] + 3, pts[0][0] + 6, pts[0][1] + 9, shade(stone, 0.4), 0.7)
    c.aura(col, 3 + idx)
    return c


def v11_item(it: dict, rng) -> Canvas:
    iid = it["id"]
    if iid.startswith("tool_"):
        pid, g = iid[5:].rsplit("_", 1)
        c = badge(GRADE[int(g)], square=True)
        glyph(c, PROF[pid])
        c.aura(GRADE[int(g)], 2 + int(g))
        return c
    if iid.startswith("core_"):
        kind, t = iid[5:].rsplit("_", 1)
        c, col, t = Canvas(), KIND_COL[kind], int(t)
        c.poly([(16, 2), (27, 11), (24, 27), (8, 27), (5, 11)], mix(col, W, 0.1 + 0.12 * t), style="gem")
        c.disc(16, 16, 5.4, shade(col, 0.55))
        c.poly(star(16, 16, 4.4, 1.8, 3 + list(KIND_COL).index(kind) % 5, -math.pi / 2), GRADE[t], style="flat")
        c.glint(11, 9, 1 + t)
        c.aura(col, 2 + 2 * t)
        c.sparkle(rng, 1 + 2 * t, W)
        return c
    if iid.startswith("relic_"):
        tid, i = iid[6:].rsplit("_", 1)
        col, res, ends = TL[tid]
        return relic(col, (ends + (res[0],))[int(i)], int(i))
    if iid.startswith("vm_"):
        c, i = Canvas(), list(PROF).index(iid[3:]) - 7
        col = [JADE, GOLD, RED, INK, CYAN, VIO, (240, 160, 90), (120, 220, 120)][i]
        for x, y, r in ((11, 21, 5), (21, 21, 5), (16, 13, 6)):
            (c.disc(x, y, r, col) if i % 2 else c.poly(star(x, y, r + 1, r * 0.6, 4 + i // 2), col, style="gem"))
        c.sparkle(rng, 3, W)
        c.aura(mix(col, W, 0.3), 3)
        return c
    if iid.startswith("vp_"):
        pid, lv = iid[3:].rsplit("_", 1)
        c, lv = Canvas(), int(lv)
        col = GRADE[1 + 2 * lv]
        c.ring(16, 16, 14, 1.4 + lv, GOLD if lv else GREY)
        c.disc(16, 16, 11.5, mix(col, INK, 0.45))
        glyph(c, PROF[pid])
        c.aura(col, 4 + lv)
        c.sparkle(rng, 2 + 3 * lv, W)
        return c
    c = Canvas()
    if iid == "khai_linh_tinh_hoa":
        lotus(c, 16, 21, (120, 230, 220), 1.1)
        c.disc(16, 12, 4.4, W, glow=True)
        c.aura(CYAN, 6)
    else:
        c.poly([(16, 3), (27, 10), (25, 26), (7, 26), (5, 10)], (180, 60, 90), style="gem")
        glyph(c, "knot", (255, 210, 190))
        c.aura(RED, 5)
    c.sparkle(rng, 4, W)
    return c


def omen(i: int) -> list[Canvas]:
    """Dị tượng 8 khung: 8 cảnh × 3 sắc."""
    scene, col = i % 8, [(244, 190, 80), (120, 170, 255), (214, 110, 230)][i // 8]
    frames = []
    for f in range(8):
        c, t, rng = Canvas(), f / 8, random.Random(9000 + i * 10 + f)
        a0 = t * 2 * math.pi
        if scene == 0:  # nhật luân
            c.poly(star(16, 16, 14, 9, 12, a0 / 12), col, style="bevel")
            c.disc(16, 16, 7.5, W, glow=True)
        elif scene == 1:  # liên hoa nở
            lotus(c, 16, 23, col, 0.8 + 0.35 * math.sin(math.pi * t))
            c.disc(16, 10 - 2 * math.sin(a0), 3, W, glow=True)
        elif scene == 2:  # thiên môn
            glyph(c, "gate", W)
            c.rect(11.5, 13.5, 20.5, 25, mix(col, W, 0.5 + 0.5 * math.sin(a0) ** 2), style="flat")
        elif scene == 3:  # lôi vân
            c.cloud(16, 10, 20, mix(col, W, 0.4))
            if f % 3 != 2:
                x = 10 + (f * 5) % 13
                c.poly([(x + 2, 13), (x - 3, 21), (x, 21), (x - 2, 29), (x + 5, 19), (x + 2, 19)], col, style="bevel")
        elif scene == 4:  # tinh tuyền
            for k in range(18):
                a, r = k * 0.7 + a0 / 3 * 1.0 + 0, 2 + k * 0.68
                a = k * 0.7 + a0
                c.disc(16 + r * math.cos(a), 16 + r * math.sin(a), 1.7 - k * 0.04, mix(col, W, k / 24), style="flat")
        elif scene == 5:  # đạo văn chuyển
            rune_ring(c, 16, 16, 12, col, a0 / 8)
            rune_ring(c, 16, 16, 7, W, -a0 / 8)
            c.disc(16, 16, 3, col, glow=True)
        elif scene == 6:  # kiếm hà
            for k in range(5):
                y = 4 + (k * 6 + f * 3.75) % 30
                x = 5 + k * 5.4
                c.line(x, y - 5, x, y + 2, mix(col, W, 0.3), 2, "metal")
        else:  # song nguyệt
            for s in (0, math.pi):
                c.disc(16 + 8 * math.cos(a0 + s), 16 + 4 * math.sin(a0 + s), 5, col if s else W)
        c.aura(col, 3 + round(2 * math.sin(math.pi * t)))
        c.sparkle(rng, 4, W)
        frames.append(c)
    return frames


def draw_all(items: list[dict], profs: list[dict], timelines: list[dict]):
    """Sinh (khóa, canvas | khung GIF, nhóm, unicode, tiền tố tên Discord)."""
    R = lambda k: random.Random("v11:" + k)
    uni = {"dan_duoc": "🧪", "linh_thach": "💎", "cong_phap": "📖", "tran_phap": "🔯", "linh_mach": "🌊", "co_thu": "🌳", "son_mach": "⛰️", "bi_canh": "🌀", "tong_mon": "🏯", "noi_canh": "🌌"}
    for k in KIND_COL:
        for f in range(4):
            yield f"spirit.{k}_{f}", spirit(k, f, R(f"{k}{f}")), "spirit", uni[k], "l"
    su = ["☀️", "🌙", "⭐", "🐉", "🔥", "🪷", "🗡️", "⛰️", "🌊", "⚡"]
    for i, g in enumerate(SYMBOLS):
        c = badge([(200, 90, 50), (70, 80, 150), (50, 60, 120), (60, 130, 100), (150, 50, 60), (70, 120, 110), (110, 60, 70), (80, 120, 160), (40, 90, 170), (90, 60, 160)][i], square=True)
        glyph(c, g)
        yield f"heaven.symbol_{i:02d}", c, "heaven", su[i], "t"
    hu = {"main": "👁️", "law_tu_luyen": "🧘", "law_roi_do": "🎁", "law_dao_ngo": "☯️", "law_dot_pha": "⚡"}
    for k, (g, col) in HEAVEN.items():
        c = badge(col)
        glyph(c, g)
        c.aura(col, 3)
        yield f"heaven.{k}", c, "heaven", hu.get(k, "🌠"), "t"
    ku = {"an_tinh": "❤️", "truyen_thua": "📜", "loi_hua": "🤝", "su_do": "🎓", "giao_dich": "🪙", "cuu_tro": "💚", "khai_sang": "☯️", "tong_mon": "🏯"}
    for k, g in KARMA.items():
        for lv in range(3):
            c = badge([(104, 112, 134), (84, 96, 190), (176, 56, 86)][lv])
            glyph(c, g)
            if lv:
                c.aura([0, CYAN, RED][lv], 2 + lv * 2)
            yield f"karma.{k}_{lv}", c, "karma", ku[k], "k"
    for k, (g, col) in KARMA_X.items():
        c = badge(col)
        glyph(c, g)
        yield f"karma.{k}", c, "karma", {"cut": "✂️", "past": "♻️"}.get(k, "🪢"), "k"
    rest = iter(PROF_REST)
    pal = [(196, 90, 60), (90, 110, 170), (130, 80, 180), (190, 140, 50), (70, 150, 80), (150, 100, 70), (60, 140, 160), (170, 70, 110)]
    for i, p in enumerate(profs):
        g = PROF.get(p["id"]) or next(rest)
        for lv in range(2):
            c = badge(pal[i % 8] if i < 16 else shade(pal[i % 8], 0.75), square=bool(lv))
            glyph(c, g)
            if lv:
                c.aura(GOLD, 4)
                c.sparkle(R(p["id"]), 4, GOLD)
            yield f"prof.{p['id']}_{lv}", c, "prof", "⚒️", "p"
    for lv in range(1, 11):
        c = Canvas()
        col = mix((110, 130, 160), (220, 60, 60), lv / 10)
        c.rect(6, 3, 8, 30, (150, 100, 60))
        c.poly([(8, 4), (28, 4 + lv * 0.2), (24, 12), (28, 20), (8, 20)], col, style="bevel")
        for s in range((lv - 1) % 5 + 1):
            c.disc(11 + s * 3, 12, 1.2, GOLD if lv > 5 else W, style="flat")
        if lv > 5:
            c.aura(GOLD, lv - 4)
        yield f"doctrine.level_{lv}", c, "doctrine", "🚩", "o"
    for k, (g, col) in DOCTRINE_X.items():
        c = badge(col)
        glyph(c, g)
        yield f"doctrine.{k}", c, "doctrine", {"debate": "💬", "technique": "📖", "role_to_su": "👑"}.get(k, "🏛️"), "o"
    for i, g in enumerate(GROUP_GLYPHS):
        c = Canvas()
        col = pal[i % 8] if i < 8 else shade(pal[i % 8], 0.7)
        c.poly([(16, 2), (28, 9), (28, 23), (16, 30), (4, 23), (4, 9)], GOLD, style="metal")
        c.poly([(16, 4.5), (26, 10.2), (26, 21.8), (16, 27.5), (6, 21.8), (6, 10.2)], col, style="bevel")
        glyph(c, g)
        yield f"doctrine.group_{i:02d}", c, "doctrine", "☯️", "o"
    for t in timelines:
        col, res, ends = TL[t["id"]]
        c = Canvas()
        c.ring(16, 16, 13.5, 2.6, mix(col, GOLD, 0.35))
        c.disc(16, 16, 10.5, col, glow=True)
        c.wisp(16, 16, 8, 0, 1.4, W, layer="over")
        glyph(c, res[0], mix(W, col, 0.2))
        c.aura(col, 5)
        yield f"timeline.{t['id']}_gate", c, "timeline", "🌀", "g"
        for i, g in enumerate(res):
            c = Canvas()
            c.poly([(16, 2), (29, 16), (16, 30), (3, 16)], mix(col, W, 0.12 * i), style="gem")
            glyph(c, g)
            yield f"timeline.{t['id']}_res_{i}", c, "timeline", "🔹", "g"
        for ax, g, bc in zip(("thuan", "nghich", "trung"), ends, (JADE, RED, VIO)):
            c = badge(mix(col, bc, 0.55))
            glyph(c, g)
            c.aura(bc, 4)
            yield f"timeline.{t['id']}_end_{ax}", c, "timeline", {"thuan": "🟢", "nghich": "🔴", "trung": "🟣"}[ax], "g"
        c = draw_scroll(col, R(t["id"]), 0)
        yield f"timeline.{t['id']}_node", c, "timeline", "📜", "g"
    for it in items:
        if it["id"].startswith(("vm_", "vp_", "core_", "relic_")) or it["id"] in ("khai_linh_tinh_hoa", "nhan_qua_thach") or (
                it["id"].startswith("tool_") and it["id"][5:].rsplit("_", 1)[0] in list(PROF)[7:]):
            yield f"item.{it['id']}", v11_item(it, R(it["id"])), "item", {"linh_vat": "🔮", "di_vat": "🏺", "dao_khi": "🪄"}.get(it["category"], "🛠️"), "i"
    for i in range(24):
        yield f"omen.{i:02d}", omen(i), "omen", "🎆", "z"
