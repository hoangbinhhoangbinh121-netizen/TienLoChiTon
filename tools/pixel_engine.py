"""Pixel engine phong cách Donghua cho emoji 128×128.

Vẽ trên lưới 64×64 (phóng 2× nearest → điểm ảnh sắc nét), toạ độ API theo không gian 32×32 (số thực) để tương thích
với các hàm vẽ cũ. Mỗi lệnh vẽ tạo một "vật liệu" (material) có kiểu chiếu sáng riêng; bước `finish()` sẽ:

1. Đổ bóng theo vật liệu: cầu (sphere, có điểm phản quang), vát cạnh (bevel), kim loại (metal, có dải sáng),
   ngọc/pha lê (gem, chia mặt cắt theo góc), phẳng (flat).
2. Ánh xạ độ sáng vào dải màu 7 tông có lệch sắc (bóng ngả tím lam, sáng ngả vàng ngọc) + dither Bayer 2×2.
3. Viền chọn lọc (selout): viền tối theo màu vật thể thay vì đen tuyền; vạch tách giữa các vật liệu.
4. Hiệu ứng tiên hiệp: hào quang linh khí bậc thang alpha, vệt khí xoắn, tinh quang 4 cánh, tường vân (mây cát tường).
"""
from __future__ import annotations

import colorsys
import math
import random

from PIL import Image

N = 32          # không gian toạ độ API
K = 2           # hệ số lưới chi tiết
H = N * K       # 64
OUT = 128

LIGHT = (-0.55, -0.68, 0.48)
_l = math.sqrt(sum(v * v for v in LIGHT))
LIGHT = tuple(v / _l for v in LIGHT)
BAYER = ((0.0, 0.5), (0.75, 0.25))
SHADOW_TINT = (58, 28, 104)
LIGHT_TINT = (255, 246, 204)
OUTLINE_TINT = (30, 14, 46)


def clamp(v, lo=0, hi=255):
    return max(lo, min(hi, int(round(v))))


def mix(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


def shade(c, f):
    return tuple(clamp(v * f) for v in c[:3])


def saturate(c, s=1.15, v=1.0):
    h, l, sat = colorsys.rgb_to_hls(*(x / 255 for x in c[:3]))
    r, g, b = colorsys.hls_to_rgb(h, min(1, l * v), min(1, sat * s))
    return (clamp(r * 255), clamp(g * 255), clamp(b * 255))


def ramp(base) -> list[tuple]:
    """7 tông: 0 bóng sâu … 3 gốc … 6 phản quang. Bóng lệch về tím lam, sáng lệch về vàng ngọc."""
    b = saturate(base, 1.1)
    out = [
        mix(shade(b, 0.34), SHADOW_TINT, 0.45),
        mix(shade(b, 0.52), SHADOW_TINT, 0.28),
        mix(shade(b, 0.74), SHADOW_TINT, 0.12),
        b,
        mix(shade(b, 1.14), LIGHT_TINT, 0.18),
        mix(shade(b, 1.28), LIGHT_TINT, 0.42),
        mix(b, (255, 255, 248), 0.82),
    ]
    return [tuple(clamp(v) for v in c) for c in out]


def _inside(x, y, pts):
    ins = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi:
            ins = not ins
        j = i
    return ins


def star(cx, cy, r1, r2, n, rot=0.0):
    pts = []
    for i in range(n * 2):
        r = r1 if i % 2 == 0 else r2
        a = rot + math.pi * i / n
        pts.append((cx + r * math.sin(a), cy - r * math.cos(a)))
    return pts


class Material:
    __slots__ = ("style", "base", "ramp", "cx", "cy", "r", "bbox", "glow")

    def __init__(self, style, base, cx=None, cy=None, r=None, glow=False):
        self.style = style
        self.base = tuple(int(v) for v in base[:3])
        self.ramp = ramp(self.base)
        self.cx, self.cy, self.r = cx, cy, r
        self.bbox = [H, H, -1, -1]
        self.glow = glow


class Canvas:
    """API toạ độ 32×32 (số thực), lưu 64×64."""

    def __init__(self, size=N):
        self.n = size
        self.mat = [[0] * H for _ in range(H)]
        self.mats: list[Material | None] = [None]
        self.over: list[list] = [[None] * H for _ in range(H)]   # lớp hiệu ứng phía trên (RGBA)
        self.under: list[list] = [[None] * H for _ in range(H)]  # lớp hiệu ứng phía dưới (RGBA)
        self.aura_col = None
        self.aura_size = 0
        self._flat_cache: dict = {}
        self._final = None

    # ------------------------------------------------------------ vật liệu
    def _new(self, style, c, **kw) -> int:
        self.mats.append(Material(style, c, **kw))
        return len(self.mats) - 1

    def _flat(self, c) -> int:
        key = tuple(int(v) for v in c[:3])
        if key not in self._flat_cache:
            self._flat_cache[key] = self._new("flat", key)
        return self._flat_cache[key]

    def _put(self, X, Y, m):
        if 0 <= X < H and 0 <= Y < H:
            self.mat[Y][X] = m
            b = self.mats[m].bbox
            b[0], b[1], b[2], b[3] = min(b[0], X), min(b[1], Y), max(b[2], X), max(b[3], Y)

    def _fill(self, test, x0, y0, x1, y1, m):
        for Y in range(max(0, int(y0 * K) - 1), min(H, int(y1 * K) + 2)):
            for X in range(max(0, int(x0 * K) - 1), min(H, int(x1 * K) + 2)):
                if test((X + 0.5) / K, (Y + 0.5) / K):
                    self._put(X, Y, m)

    # ------------------------------------------------------------ API tương thích
    def set(self, x, y, c):
        if c is None:
            return
        m = self._flat(c)
        for dy in range(K):
            for dx in range(K):
                self._put(int(x) * K + dx, int(y) * K + dy, m)

    def dot(self, x, y, c):
        """Một điểm ảnh lưới chi tiết (½ ô)."""
        self._put(int(x * K), int(y * K), self._flat(c))

    def get(self, x, y):
        X, Y = int(x * K), int(y * K)
        return self.mat[Y][X] if 0 <= X < H and 0 <= Y < H and self.mat[Y][X] else None

    def rect(self, x0, y0, x1, y1, c, style="bevel"):
        m = self._new(style, c)
        self._fill(lambda x, y: x0 <= x <= x1 + 1 and y0 <= y <= y1 + 1, x0, y0, x1 + 1, y1 + 1, m)

    def disc(self, cx, cy, r, c, light=None, style=None, glow=False):
        cx, cy = cx + 0.5, cy + 0.5
        st = style or ("sphere" if light else "soft")
        m = self._new(st, c, cx=cx, cy=cy, r=max(0.5, r + 0.3), glow=glow)
        self._fill(lambda x, y: math.hypot(x - cx, y - cy) <= r + 0.3, cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1, m)

    def ellipse(self, cx, cy, rx, ry, c, style="sphere"):
        m = self._new(style, c, cx=cx, cy=cy, r=max(rx, ry))
        self._fill(lambda x, y: ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1, cx - rx - 1, cy - ry - 1, cx + rx + 1, cy + ry + 1, m)

    def ring(self, cx, cy, r, w, c, style="metal"):
        cx, cy = cx + 0.5, cy + 0.5
        m = self._new(style, c, cx=cx, cy=cy, r=r)
        self._fill(lambda x, y: r - w < math.hypot(x - cx, y - cy) <= r + 0.25, cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1, m)

    def poly(self, pts, c, shaded=False, style=None):
        st = style or ("bevel" if shaded else "soft")
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        m = self._new(st, c, cx=cx + 0.5, cy=cy + 0.5, r=max(math.hypot(p[0] - cx, p[1] - cy) for p in pts))
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self._fill(lambda x, y: _inside(x - 0.5, y - 0.5, pts), min(xs), min(ys), max(xs) + 1, max(ys) + 1, m)

    def line(self, x0, y0, x1, y1, c, w=1.0, style="flat"):
        m = self._flat(c) if style == "flat" else self._new(style, c)
        x0, y0, x1, y1 = x0 + 0.5, y0 + 0.5, x1 + 0.5, y1 + 0.5
        L = math.hypot(x1 - x0, y1 - y0) or 1e-6
        half = w / 2 + 0.05

        def test(x, y):
            t = max(0, min(1, ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / (L * L)))
            return math.hypot(x - (x0 + t * (x1 - x0)), y - (y0 + t * (y1 - y0))) <= half
        self._fill(test, min(x0, x1) - w, min(y0, y1) - w, max(x0, x1) + w, max(y0, y1) + w, m)

    def arc(self, cx, cy, r, a0, a1, c, w=0.6, style="flat"):
        """Cung tròn (radian), dùng cho đạo văn, vệt kiếm khí."""
        steps = max(6, int(abs(a1 - a0) * r * 2))
        pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps), cy + r * math.sin(a0 + (a1 - a0) * i / steps)) for i in range(steps + 1)]
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            self.line(xa, ya, xb, yb, c, w, style)

    def outline(self):
        """Giữ tương thích: viền được tạo trong finish()."""
        return None

    # ------------------------------------------------------------ hiệu ứng tiên hiệp
    def aura(self, c, size=5):
        self.aura_col, self.aura_size = tuple(int(v) for v in c[:3]), size

    def _fx(self, layer, X, Y, c, a=255):
        if 0 <= X < H and 0 <= Y < H:
            layer[Y][X] = (clamp(c[0]), clamp(c[1]), clamp(c[2]), a)

    def glint(self, x, y, size=2, c=(255, 252, 230), layer="over"):
        """Tinh quang 4 cánh."""
        L = self.over if layer == "over" else self.under
        X, Y = int(x * K), int(y * K)
        self._fx(L, X, Y, (255, 255, 255))
        for k in range(1, size + 1):
            a = 255 if k < size else 170
            col = c if k > 1 else mix(c, (255, 255, 255), 0.5)
            for dx, dy in ((k, 0), (-k, 0), (0, k), (0, -k)):
                self._fx(L, X + dx, Y + dy, col, a)

    def sparkle(self, rng, n, c, near=True):
        """Tinh quang rải ở vùng trống gần vật thể."""
        placed = 0
        tries = 0
        while placed < n and tries < 200:
            tries += 1
            X, Y = rng.randrange(3, H - 3), rng.randrange(3, H - 3)
            if self.mat[Y][X]:
                continue
            if near and not any(self.mat[yy][xx] for yy in range(max(0, Y - 7), min(H, Y + 8))
                                for xx in range(max(0, X - 7), min(H, X + 8))):
                continue
            if rng.random() < 0.5:
                self.glint(X / K, Y / K, rng.choice((1, 2, 2, 3)), c)
            else:
                self._fx(self.over, X, Y, c)
            placed += 1

    def wisp(self, cx, cy, r, a0, turns, c, alpha=200, layer="under"):
        """Vệt linh khí xoắn (đường xoắn ốc mảnh)."""
        L = self.over if layer == "over" else self.under
        steps = int(60 * turns)
        for i in range(steps):
            t = i / steps
            a = a0 + t * turns * 2 * math.pi
            rr = r * (1 - 0.55 * t)
            X, Y = int((cx + rr * math.cos(a)) * K), int((cy + rr * math.sin(a)) * K)
            self._fx(L, X, Y, c, int(alpha * (1 - t * 0.7)))

    def cloud(self, cx, cy, w, c=(236, 240, 255)):
        """Tường vân: mây cát tường kiểu cuộn."""
        r = w / 4
        for k, (dx, dy, rr) in enumerate(((-r * 1.4, 0.3, r), (0, -r * 0.4, r * 1.25), (r * 1.4, 0.3, r))):
            self.disc(cx + dx, cy + dy, rr, c, light=True)
        self.rect(cx - r * 2.2, cy + 0.2, cx + r * 2.2, cy + r * 0.9, c, style="soft")
        self.arc(cx - r * 1.4, cy + 0.3, r * 0.55, math.pi, 2.4 * math.pi, shade(c, 0.72), 0.45)
        self.arc(cx + r * 1.4, cy + 0.3, r * 0.55, -1.2 * math.pi, 0.2, shade(c, 0.72), 0.45)

    def flame(self, cx, base_y, w, h, c, rng, tongues=3):
        """Linh hỏa: các lưỡi lửa hình giọt cong (đỉnh uốn lượn), lõi sáng."""
        def tongue(x0, hw, hh, sway, col, style="glow"):
            left, right = [], []
            for i in range(13):
                s_ = i / 12
                half = hw * math.sin(math.pi * (0.18 + 0.82 * s_)) * (1 - s_) ** 0.55
                xc = x0 + sway * math.sin(s_ * math.pi * 0.9) * s_
                y = base_y - hh * s_
                left.append((xc - half, y))
                right.append((xc + half, y))
            self.poly(left + right[::-1], col, style=style)
        for i in range(tongues):
            off = (i - (tongues - 1) / 2) * w / max(1, tongues - 0.5)
            k = 1 - abs(off) / (w / 2 + 1e-6)
            hh = h * (0.5 + 0.5 * k) * (0.85 + rng.random() * 0.3)
            tongue(cx + off, w / tongues * 0.95, hh, rng.uniform(-2.2, 2.2) + off * 0.25, c)
        tongue(cx, w * 0.22, h * 0.62, rng.uniform(-1.5, 1.5), mix(c, (255, 248, 200), 0.55))
        tongue(cx, w * 0.1, h * 0.38, 0, (255, 252, 230))

    # ------------------------------------------------------------ đổ bóng
    def _same(self, X, Y, m):
        return 0 <= X < H and 0 <= Y < H and self.mat[Y][X] == m

    def _edge(self, X, Y, m, sx, sy, depth=3):
        for k in range(1, depth + 1):
            if not self._same(X + sx * k, Y + sy * k, m) or not self._same(X + sx * k, Y, m) or not self._same(X, Y + sy * k, m):
                return k
        return 0

    def _level(self, X, Y, m: Material) -> float:
        x, y = (X + 0.5) / K, (Y + 0.5) / K
        st = m.style
        if st == "flat":
            return 3.0
        if st == "glow":
            b = m.bbox
            t = (Y - b[1]) / max(1, b[3] - b[1])
            e = self._edge(X, Y, m, 1, 1, 2) or self._edge(X, Y, m, -1, -1, 2)
            return 5.2 - 1.6 * t - (0.9 if e == 1 else 0)
        if st == "sphere" and m.r:
            nx, ny = (x - m.cx) / m.r, (y - m.cy) / m.r
            d2 = nx * nx + ny * ny
            nz = math.sqrt(max(0.0, 1 - min(1.0, d2)))
            diff = nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]
            lvl = 1.0 + 4.4 * max(0.0, diff)
            if diff > 0.94:
                lvl = 6.0
            if d2 > 0.78 and nx + ny > 0.3:  # phản xạ viền (rim light)
                lvl = max(lvl, 3.2)
            return lvl
        if st == "gem" and m.r:
            a = math.atan2(y - m.cy, x - m.cx)
            facets = 6
            fa = (math.floor((a + math.pi) / (2 * math.pi) * facets) + 0.5) * 2 * math.pi / facets - math.pi
            dist = math.hypot(x - m.cx, y - m.cy) / m.r
            nx, ny = math.cos(fa) * min(1, dist * 1.3), math.sin(fa) * min(1, dist * 1.3)
            nz = math.sqrt(max(0, 1 - nx * nx - ny * ny))
            diff = nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]
            lvl = 1.2 + 4.2 * max(0, diff)
            if dist < 0.28:
                lvl = 4.6
            return lvl
        b = m.bbox
        h = max(1, b[3] - b[1])
        w = max(1, b[2] - b[0])
        t = (Y - b[1]) / h
        u = (X - b[0]) / w
        lvl = 3.55 - 1.1 * t - 0.45 * u
        tl = self._edge(X, Y, m, -1, -1)
        br = self._edge(X, Y, m, 1, 1)
        if tl == 1:
            lvl += 1.9
        elif tl == 2:
            lvl += 0.9
        if br == 1:
            lvl -= 1.6
        elif br == 2:
            lvl -= 0.7
        if st == "metal":
            lvl += 1.0 * math.sin((t * 2.6 + u * 0.8) * math.pi)
            if tl == 1:
                lvl = 6.0
        elif st == "soft":
            lvl = 3.0 + (lvl - 3.0) * 0.55
        return lvl

    def finish(self):
        if self._final is not None:
            return self._final
        px = [[None] * H for _ in range(H)]
        for Y in range(H):
            for X in range(H):
                mi = self.mat[Y][X]
                if not mi:
                    continue
                m = self.mats[mi]
                if m.style == "flat":
                    px[Y][X] = (*m.base, 255)
                    continue
                lvl = max(0.0, min(6.0, self._level(X, Y, m)))
                lo = int(lvl)
                frac = lvl - lo
                if 0.38 < frac < 0.62:  # dither tiết chế: chỉ ở vùng chuyển tông
                    up = BAYER[Y % 2][X % 2] < 0.5
                else:
                    up = frac >= 0.62
                idx = lo + (1 if up and lo < 6 else 0)
                px[Y][X] = (*m.ramp[idx], 255)
        # vạch tách giữa vật liệu (phía dưới/phải tối hơn)
        for Y in range(H - 1, -1, -1):
            for X in range(H - 1, -1, -1):
                mi = self.mat[Y][X]
                if not mi or self.mats[mi].style in ("flat", "glow"):
                    continue
                for dx, dy in ((-1, 0), (0, -1)):
                    nX, nY = X + dx, Y + dy
                    if 0 <= nX and 0 <= nY:
                        nm = self.mat[nY][nX]
                        if nm and nm != mi and nm > mi and self.mats[nm].style != "flat":
                            c = px[Y][X]
                            px[Y][X] = (*shade(c, 0.72), 255)
                            break
        # viền chọn lọc
        filled = [[px[Y][X] is not None for X in range(H)] for Y in range(H)]
        for Y in range(H):
            for X in range(H):
                if filled[Y][X]:
                    continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nX, nY = X + dx, Y + dy
                    if 0 <= nX < H and 0 <= nY < H and filled[nY][nX]:
                        mi = self.mat[nY][nX]
                        base = self.mats[mi].base if mi else (80, 60, 90)
                        oc = mix(shade(base, 0.32), OUTLINE_TINT, 0.6)
                        if self.mats[mi].style == "glow":
                            oc = mix(shade(base, 0.6), OUTLINE_TINT, 0.3)
                        px[Y][X] = (clamp(oc[0]), clamp(oc[1]), clamp(oc[2]), 255)
                        break
        solid = [[px[Y][X] is not None for X in range(H)] for Y in range(H)]
        # hào quang: bậc thang alpha theo khoảng cách
        if self.aura_col and self.aura_size:
            dist = [[0] * H for _ in range(H)]
            frontier = [(X, Y) for Y in range(H) for X in range(H) if solid[Y][X]]
            seen = {p for p in frontier}
            for d in range(1, self.aura_size + 1):
                nxt = []
                for X, Y in frontier:
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)):
                        p = (X + dx, Y + dy)
                        if 0 <= p[0] < H and 0 <= p[1] < H and p not in seen:
                            seen.add(p)
                            dist[p[1]][p[0]] = d
                            nxt.append(p)
                frontier = nxt
            for Y in range(H):
                for X in range(H):
                    d = dist[Y][X]
                    if d and px[Y][X] is None:
                        f = d / self.aura_size
                        a = 190 if f <= 0.34 else (110 if f <= 0.67 else 48)
                        if f > 0.67 and (X + Y) % 2:
                            continue  # dither rìa
                        col = mix(self.aura_col, (255, 255, 240), 0.35 if f <= 0.34 else 0.0)
                        px[Y][X] = (clamp(col[0]), clamp(col[1]), clamp(col[2]), a)
        # lớp hiệu ứng dưới (chỉ vùng chưa vẽ vật thể) và trên
        for Y in range(H):
            for X in range(H):
                u = self.under[Y][X]
                if u and not solid[Y][X]:
                    px[Y][X] = _over(px[Y][X], u)
                o = self.over[Y][X]
                if o:
                    px[Y][X] = _over(px[Y][X], o)
        self._final = px
        return px

    def image(self, scale=None, gif=False) -> Image.Image:
        px = self.finish()
        img = Image.new("RGBA", (H, H), (0, 0, 0, 0))
        data = []
        for Y in range(H):
            for X in range(H):
                p = px[Y][X]
                if p is None:
                    data.append((0, 0, 0, 0))
                elif gif:
                    if p[3] < 100:
                        data.append((0, 0, 0, 0))
                    else:
                        a = p[3] / 255
                        bg = (36, 24, 52)
                        data.append((clamp(p[0] * a + bg[0] * (1 - a)), clamp(p[1] * a + bg[1] * (1 - a)), clamp(p[2] * a + bg[2] * (1 - a)), 255))
                else:
                    data.append(p)
        img.putdata(data)
        return img.resize((OUT, OUT), Image.NEAREST)


def _over(dst, src):
    if dst is None:
        return src
    a = src[3] / 255
    da = dst[3] / 255
    oa = a + da * (1 - a)
    if oa <= 0:
        return None
    return tuple(clamp((src[i] * a + dst[i] * da * (1 - a)) / oa) for i in range(3)) + (clamp(oa * 255),)


def save_gif(frames: list[Image.Image], path, duration=90) -> None:
    """GIF trong suốt chuẩn Discord: bảng màu chung ≤255 màu + 1 chỉ số trong suốt."""
    sheet = Image.new("RGB", (OUT * len(frames), OUT))
    for i, f in enumerate(frames):
        sheet.paste(f.convert("RGB"), (i * OUT, 0))
    pal_img = sheet.quantize(colors=255, method=Image.MEDIANCUT)
    out = []
    for f in frames:
        rgb = f.convert("RGB").quantize(palette=pal_img, dither=Image.Dither.NONE)
        alpha = f.getchannel("A")
        p = rgb.load()
        a = alpha.load()
        for y in range(OUT):
            for x in range(OUT):
                if a[x, y] < 128:
                    p[x, y] = 255
        pal = rgb.getpalette()[:768]
        pal += [0] * (768 - len(pal))
        rgb.putpalette(pal)
        rgb.info["transparency"] = 255
        out.append(rgb)
    out[0].save(path, save_all=True, append_images=out[1:], duration=duration, loop=0, disposal=2, transparency=255, optimize=False)


__all__ = ["Canvas", "star", "shade", "mix", "ramp", "save_gif", "saturate", "random"]
