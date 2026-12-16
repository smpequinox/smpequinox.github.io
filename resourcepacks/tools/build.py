#!/usr/bin/env python3
"""Builds the Equinox Armory resource pack + data pack (32x / HD edition).

Run:  python3 resourcepacks/tools/build.py
Output: resourcepacks/equinox-armory-resourcepack/, resourcepacks/equinox-armory-datapack/ and .zip files.

Everything is painted onto character grids ("canvases"). Digits 1-7 are cloth shades that go on
the dyeable layer (grayscale, tinted by dye in game); every other character is a fixed colour.
Armour textures are 128x64 (32x), item icons 32x32.
"""
import json, math, os, random, shutil, zipfile
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RP = os.path.join(ROOT, "equinox-armory-resourcepack")
DP = os.path.join(ROOT, "equinox-armory-datapack")
NS = "equinox"

PAL = {
    # bone (light -> dark)
    "W": "#f4f0e6", "V": "#e1dccf", "w": "#c9c3b5", "b": "#a8a294", "B": "#878174", "k": "#66615a", "K": "#46433e",
    # darks
    "D": "#3f3d4a", "d": "#2d2c36", "x": "#1e1d25", "X": "#121117", "O": "#0c0b10",
    # steel
    "S": "#eef0f5", "T": "#c6cad3", "s": "#979ca8", "t": "#6c717d", "u": "#474b56",
    # fixed purple: glow + accents
    "E": "#f1e8ff", "P": "#c8a6ff", "Q": "#a27aff", "p": "#6a3fd6", "q": "#3d2391",
    # leather
    "L": "#ad7b4e", "l": "#8a5c33", "m": "#633e22", "M": "#4c2e18", "n": "#331f11",
    # gold
    "G": "#ffe594", "H": "#f2c24f", "g": "#b98a2c", "h": "#7a5a1c",
    # skin (icons only)
    "f": "#e0ac84", "F": "#b98462",
}
DYE = {"1": 255, "2": 232, "3": 208, "4": 182, "5": 154, "6": 124, "7": 96}
RAMPS = ["WVwbBkK", "DdxXO", "STstu", "EPQpq", "LlmMn", "GHgh", "1234567", "fF"]
LIGHT, DARK = {}, {}
for r in RAMPS:
    for i, c in enumerate(r):
        LIGHT[c] = r[max(0, i - 1)]
        DARK[c] = r[min(len(r) - 1, i + 1)]


def lt(c, n=1):
    for _ in range(n):
        c = LIGHT.get(c, c)
    return c


def dk(c, n=1):
    for _ in range(n):
        c = DARK.get(c, c)
    return c


def rgba(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


# ───────────────────────────── canvas ─────────────────────────────
class C:
    def __init__(s, w, h, fill="."):
        s.w, s.h = w, h
        s.g = [[fill] * w for _ in range(h)]

    def get(s, x, y):
        return s.g[y][x] if 0 <= x < s.w and 0 <= y < s.h else "."

    def set(s, x, y, c):
        if c is None or c == "_":
            return s
        if 0 <= x < s.w and 0 <= y < s.h:
            s.g[y][x] = c
        return s

    def map(s, fn):
        for y in range(s.h):
            for x in range(s.w):
                s.set(x, y, fn(x, y, s.g[y][x]))
        return s

    def rect(s, x0, y0, w, h, c):
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                s.set(x, y, c(x, y) if callable(c) else c)
        return s

    def line(s, x0, y0, x1, y1, c, w=1):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            x = round(x0 + (x1 - x0) * i / n)
            y = round(y0 + (y1 - y0) * i / n)
            for dx in range(w):
                for dy in range(w):
                    s.set(x + dx, y + dy, c(x, y, i / n) if callable(c) else c)
        return s

    def ellipse(s, cx, cy, rx, ry, c):
        for y in range(s.h):
            for x in range(s.w):
                if ((x + .5 - cx) / rx) ** 2 + ((y + .5 - cy) / ry) ** 2 <= 1:
                    s.set(x, y, c(x, y) if callable(c) else c)
        return s

    def poly(s, pts, c):
        for y in range(s.h):
            for x in range(s.w):
                px, py, inside, j = x + .5, y + .5, False, len(pts) - 1
                for i in range(len(pts)):
                    xi, yi = pts[i]
                    xj, yj = pts[j]
                    if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                        inside = not inside
                    j = i
                if inside:
                    s.set(x, y, c(x, y) if callable(c) else c)
        return s

    def art(s, x0, y0, rows):
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                if c != ".":
                    s.set(x0 + x, y0 + y, c)
        return s

    def filled(s, x, y):
        return s.get(x, y) not in (".",)

    def outline(s, c="O"):
        pts = [(x, y) for y in range(s.h) for x in range(s.w) if not s.filled(x, y) and any(
            s.filled(x + dx, y + dy) and s.get(x + dx, y + dy) != c for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        for x, y in pts:
            s.set(x, y, c)
        return s

    def bevel(s, skip="O"):
        """Lighten top/left edges, darken bottom/right edges of filled shapes."""
        out = [row[:] for row in s.g]
        for y in range(s.h):
            for x in range(s.w):
                c = s.g[y][x]
                if c in (".", skip):
                    continue
                up = s.get(x, y - 1) in (".", skip) or s.get(x - 1, y) in (".", skip)
                dn = s.get(x, y + 1) in (".", skip) or s.get(x + 1, y) in (".", skip)
                if up and not dn:
                    out[y][x] = lt(c)
                elif dn and not up:
                    out[y][x] = dk(c)
        s.g = out
        return s


class Tex:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.dye = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    def px(self, x, y, c):
        if c in (".", " ", "_"):
            return
        if c in DYE:
            g = DYE[c]
            self.dye.putpixel((x, y), (g, g, g, 255))
            self.base.putpixel((x, y), (0, 0, 0, 0))
        else:
            self.base.putpixel((x, y), rgba(PAL[c]))
            self.dye.putpixel((x, y), (0, 0, 0, 0))

    def put(self, r, cv):
        x0, y0, w, h = r
        assert (cv.w, cv.h) == (w, h), (r, cv.w, cv.h)
        for y in range(h):
            for x in range(w):
                self.px(x0 + x, y0 + y, cv.g[y][x])


def cube(u, v, w, h, d, k=2):
    u, v, w, h, d = u * k, v * k, w * k, h * k, d * k
    return {
        "top": (u + d, v, w, d), "bottom": (u + d + w, v, w, d),
        "right": (u, v + d, d, h), "front": (u + d, v + d, w, h),
        "left": (u + d + w, v + d, d, h), "back": (u + 2 * d + w, v + d, w, h),
    }


HEAD, HAT, BODY, ARM, LEG = cube(0, 0, 8, 8, 8), cube(32, 0, 8, 8, 8), cube(16, 16, 8, 12, 4), cube(40, 16, 4, 12, 4), cube(0, 16, 4, 12, 4)
SIDES = ("front", "back", "left", "right")


def blank(r):
    return C(r[2], r[3])


# ───────────────────────────── materials ─────────────────────────────
def cloth(w, h, seed, base=3, hem=2, slope=0.0, fold_every=5):
    """Cloth with wavy folds (highlight + shadow pairs), dithering and a darker hem."""
    r = random.Random(seed)
    cv = C(w, h)
    folds = []
    pos = r.randint(0, 2)
    while pos < w + h * abs(slope) + 4:
        folds.append((pos, r.randint(-4, h // 3), r.randint(h // 2, h + 4), r.random() * 6))
        pos += r.randint(fold_every - 1, fold_every + 2)
    for y in range(h):
        for x in range(w):
            u = x - slope * y
            s = base
            for (fx, y0, y1, ph) in folds:
                if y0 <= y <= y1:
                    fxx = fx - abs(slope) * h / 2 * (1 if slope else 0) + round(math.sin(y / 3.5 + ph) * 0.8)
                    if round(u) == round(fxx):
                        s -= 1
                    elif round(u) == round(fxx) + 1:
                        s += 1
                    elif round(u) == round(fxx) + 2 and r.random() < 0.5:
                        s += 1
            if r.random() < 0.05:
                s += r.choice((-1, 1))
            if y >= h - hem:
                s += 1 + (y == h - 1)
            cv.g[y][x] = str(max(1, min(7, s)))
    return cv


def bone_plate(cv, x0, y0, w, h, ridge=False, seed=0, crack=False):
    r = random.Random(seed)
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            ry = y - y0
            c = "W" if ry == 0 else ("V" if ry == 1 else ("b" if ry == h - 1 else "w"))
            if ry not in (0, h - 1) and r.random() < 0.12:
                c = r.choice("Vb")
            if x == x0 and ry < h - 1:
                c = lt(c)
            if x == x0 + w - 1:
                c = dk(c)
            if ridge and x in (x0 + w // 2 - 1, x0 + w // 2) and 0 < ry < h - 1:
                c = "W" if x == x0 + w // 2 - 1 else "b"
            cv.set(x, y, c)
    if crack:
        cx = x0 + r.randint(1, max(1, w - 3))
        for i in range(min(3, h - 1)):
            cv.set(cx + i % 2, y0 + 1 + i, "k")
    return cv


def plates(cv, x0, y0, w, rows, seed=0, ridge=False, outline="K"):
    """Stacked overlapping plates: rows = list of plate heights."""
    y = y0
    for i, h in enumerate(rows):
        bone_plate(cv, x0, y, w, h, ridge=ridge, seed=seed + i, crack=(i == 1))
        y += h
        if outline:
            cv.rect(x0, y - 1, w, 1, lambda x, yy: outline if (x + i) % 5 else "B")
    return cv


def buckle(cv, x0, y0, w, h, light="S", mid="T", dark="s", deep="u", inner="X"):
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            edge = x in (x0, x0 + w - 1) or y in (y0, y0 + h - 1)
            if not edge:
                cv.set(x, y, inner)
            elif y == y0 or x == x0:
                cv.set(x, y, light)
            elif y == y0 + h - 1 and x == x0 + w - 1:
                cv.set(x, y, deep)
            else:
                cv.set(x, y, dark if (y == y0 + h - 1 or x == x0 + w - 1) else mid)
    cv.set(x0 + w // 2, y0 + h // 2, mid)  # prong
    return cv


def tatter(cv, y, seed, prob=0.45):
    r = random.Random(seed)
    for x in range(cv.w):
        if r.random() < prob:
            cv.set(x, y, ".")
            if r.random() < 0.4:
                cv.set(x, y - 1, ".")
    return cv


def belt(cv, y0, h=3, studs="T", seed=0):
    for x in range(cv.w):
        cv.set(x, y0, "x")
        for y in range(y0 + 1, y0 + h - 1):
            cv.set(x, y, "X")
        cv.set(x, y0 + h - 1, "O")
        if studs and x % 4 == 1 and h >= 3:
            cv.set(x, y0 + 1, studs)
    return cv


def leather(w, h, seed, base="l"):
    r = random.Random(seed)
    cv = C(w, h, base)
    for y in range(h):
        for x in range(w):
            v = r.random()
            if v < 0.07:
                cv.g[y][x] = lt(base)
            elif v < 0.16:
                cv.g[y][x] = dk(base)
    return cv


def stitch(cv, x0, y0, x1, y1, c="L", step=2):
    n = max(abs(x1 - x0), abs(y1 - y0))
    for i in range(0, n + 1, step):
        cv.set(round(x0 + (x1 - x0) * i / max(n, 1)), round(y0 + (y1 - y0) * i / max(n, 1)), c)


def gem(cv, x, y):
    cv.art(x, y, ["qPq", "QEp", "qpq"])
    cv.set(x + 1, y, "Q")


# ───────────────────────────── VOIDREAPER ─────────────────────────────
def voidreaper():
    hu, lg = Tex(128, 64), Tex(128, 64)
    # ── helmet: hood with half skull mask ──
    f = cloth(16, 16, 101, base=4, hem=0)
    f.rect(0, 0, 16, 1, "2").rect(0, 1, 16, 1, "3").rect(2, 2, 12, 1, "6")
    f.rect(0, 0, 2, 16, lambda x, y: "3" if x == 0 else "4").rect(14, 0, 2, 16, lambda x, y: "4" if x == 14 else "5")
    sk = C(16, 16)
    sk.rect(2, 3, 7, 13, "w")
    sk.rect(2, 3, 7, 2, "V").rect(3, 3, 5, 1, "W").rect(2, 5, 1, 6, "V")
    sk.rect(2, 11, 1, 3, "b").rect(8, 4, 1, 7, "b")
    sk.art(3, 6, ["kXXk", "XXXX", "XXOX", "kXXk"])  # eye socket
    sk.set(4, 7, "x")
    sk.art(6, 10, ["Kk", "KK"])  # nose
    sk.art(2, 12, ["VKWKVKW", "wKwKwKb", "bkbkbkk", "kKkKkKK"])  # teeth + jaw
    sk.line(5, 3, 7, 5, "k")
    sk.set(4, 4, "k")
    for x in range(16):
        for y in range(16):
            if sk.g[y][x] != ".":
                f.set(x, y, sk.g[y][x])
    for y in range(3, 16):  # ragged seam where the hood wraps over the skull
        edge = 9 if y % 4 else 8
        f.set(edge, y, "7")
        f.set(edge + 1, y, "6")
    f.art(10, 7, ["OXXXO", "xXQXx", ".xxx."])  # shadowed eye with a violet glint
    f.set(12, 8, "p")
    hu.put(HEAD["front"], f)
    rs = cloth(16, 16, 102, base=4, hem=0)
    rs.rect(0, 0, 16, 1, "2").rect(12, 3, 1, 13, "6")
    rs.rect(13, 3, 3, 13, lambda x, y: "w" if x < 15 else "V")
    rs.rect(13, 3, 3, 1, "V").set(13, 12, "k")
    rs.art(13, 13, ["bkb", "kKk", "KKK"])
    hu.put(HEAD["right"], rs)
    ls = cloth(16, 16, 103, base=4, hem=0)
    ls.rect(0, 0, 16, 1, "2").rect(0, 0, 2, 16, lambda x, y: "3" if x == 0 else "4")
    hu.put(HEAD["left"], ls)
    bk = cloth(16, 16, 104, base=4, hem=0)
    bk.rect(7, 0, 2, 16, lambda x, y: "6" if x == 7 else "3")
    for y in range(1, 16, 3):
        bk.set(7, y, "2")
    hu.put(HEAD["back"], bk)
    tp = cloth(16, 16, 105, base=3, hem=0)
    tp.rect(7, 0, 2, 16, lambda x, y: "5" if x == 8 else "2")
    hu.put(HEAD["top"], tp)
    # hood overhang on the (larger) hat layer
    hf = blank(HAT["front"]).rect(0, 0, 16, 1, "2").rect(0, 1, 16, 1, "3").rect(0, 2, 16, 1, "5")
    hf.rect(0, 3, 1, 5, "4").rect(15, 3, 1, 5, "5")
    tatter(hf, 2, 11, 0.3)
    hu.put(HAT["front"], hf)
    for side, seed in (("right", 12), ("left", 13)):
        hs = cloth(16, 16, seed, base=4, hem=1)
        hs.map(lambda x, y, c: c if y < 6 + (x * 5) // 16 else ".")
        hu.put(HAT[side], hs)
    hb = cloth(16, 16, 14, base=4, hem=1)
    tatter(hb, 15, 15)
    hu.put(HAT["back"], hb)
    hu.put(HAT["top"], cloth(16, 16, 16, base=3, hem=0))

    # ── chestplate: dark tunic, exposed ribcage, diagonal drape ──
    b = C(16, 24, "d").map(lambda x, y, c: random.Random(x * 31 + y).choice("dddddxD"))
    b.rect(0, 0, 16, 2, "x").rect(7, 0, 2, 2, "W").set(8, 1, "b")
    b.rect(7, 3, 2, 13, lambda x, y: "V" if x == 7 else "b").rect(7, 3, 2, 1, "W").rect(7, 15, 2, 1, "B")
    for r, ln in ((4, 6), (7, 6), (10, 5), (13, 4)):
        for i in range(ln):
            dy = 1 if i >= ln - 2 else 0
            for side in (-1, 1):
                x = (6 - i) if side < 0 else (9 + i)
                b.set(x, r + dy, "W" if i < 2 else "V")
                b.set(x, r + dy + 1, "b")
                b.set(x, r + dy + 2, "K")
    for y in range(0, 18):
        c0 = 13 - y * 0.6
        for x in range(16):
            d = x - c0
            if -3.5 <= d <= 3.5:
                if d < -2.5:
                    ch = "6"
                elif d > 2.5:
                    ch = "7"
                else:
                    ch = {-2: "3", -1: "2", 0: "4", 1: "3", 2: "5"}.get(round(d), "4")
                    if (x * 7 + y * 3) % 11 == 0:
                        ch = dk(ch)
                b.set(x, y, ch)
    belt(b, 18, 3)
    buckle(b, 6, 17, 4, 5)
    b.rect(0, 21, 16, 3, lambda x, y: "x" if (x + y) % 5 else "d")
    tatter(b, 23, 21)
    hu.put(BODY["front"], b)
    bb = cloth(16, 24, 22, base=4, hem=2)
    bb.map(lambda x, y, c: ("6" if abs(x - 7.5) > 6.5 - y else "3") if abs(x - 7.5) < 7.5 - y and y < 7 else None)
    belt(bb, 18, 3)
    tatter(bb, 23, 23)
    hu.put(BODY["back"], bb)
    for side, seed in (("left", 24), ("right", 25)):
        s = cloth(8, 24, seed, base=4)
        belt(s, 18, 3, studs=None)
        tatter(s, 23, seed)
        hu.put(BODY[side], s)
    hu.put(BODY["top"], cloth(16, 8, 26, base=3, hem=0))
    # arms
    for side in SIDES:
        a = cloth(8, 24, 30 + len(side), base=4, hem=0)
        a.rect(0, 0, 8, 6, lambda x, y: "3" if y < 2 else ("2" if (x + y) % 4 == 0 else "4"))
        a.rect(0, 5, 8, 1, "6")
        a.rect(0, 14, 8, 1, "X")
        plates(a, 0, 15, 8, [3, 3], seed=40, ridge=(side == "front"))
        a.rect(0, 21, 8, 3, lambda x, y: ("D" if x % 2 == 0 else "x") if y == 21 else ("x" if y == 22 else "X"))
        if side == "right":
            gem(a, 2, 15)
        hu.put(ARM[side], a)
    hu.put(ARM["top"], cloth(8, 8, 36, base=3, hem=0))
    hu.put(ARM["bottom"], C(8, 8, "X"))
    # boots
    for side in SIDES:
        bo = C(8, 24).rect(0, 14, 8, 10, lambda x, y: random.Random(x + 9 * y).choice("dddxD"))
        bo.rect(0, 14, 8, 1, "D")
        if side == "front":
            plates(bo, 1, 15, 6, [3, 2], seed=50, ridge=True)
            bo.rect(1, 21, 6, 2, lambda x, y: "V" if y == 21 else "w").set(6, 22, "b")
        else:
            bo.rect(0, 17, 8, 2, "x")
            if side == "right":
                buckle(bo, 2, 16, 4, 4)
        bo.rect(0, 23, 8, 1, "X")
        hu.put(LEG[side], bo)
    hu.put(LEG["bottom"], C(8, 8, "X"))
    # leggings
    lf = C(16, 24)
    lf.rect(0, 16, 16, 2, lambda x, y: "D" if y == 16 else "x")
    lf.rect(0, 18, 16, 6, lambda x, y: "5" if (x + y) % 3 else "6")
    flap = cloth(8, 6, 60, base=3, hem=1)
    for y in range(6):
        for x in range(8):
            lf.set(4 + x, 18 + y, "6" if x in (0, 7) else flap.g[y][x])
    tatter(lf, 23, 61)
    lg.put(BODY["front"], lf)
    for side in ("back", "left", "right"):
        s = C(BODY[side][2], 24).rect(0, 16, BODY[side][2], 2, "x")
        s.rect(0, 18, BODY[side][2], 6, lambda x, y: "5" if (x + y) % 3 else "6")
        lg.put(BODY[side], s)
    for side in SIDES:
        l = cloth(8, 24, 70 + len(side), base=4, hem=1)
        l.rect(0, 11, 8, 2, lambda x, y: "D" if y == 11 else "X")
        if side == "right":
            plates(l, 2, 2, 4, [3, 3, 3, 3], seed=72, outline="K")
        lg.put(LEG[side], l)
    lg.put(LEG["top"], cloth(8, 8, 79, base=3, hem=0))
    return hu, lg


# ───────────────────────────── GRAVEWARDEN ─────────────────────────────
def vertebra(cv, x, y):
    cv.art(x - 2, y, ["bVWVb", ".wVb.", "..K.."])


def gravewarden():
    hu, lg = Tex(128, 64), Tex(128, 64)
    b = cloth(16, 24, 201, base=3, hem=1)
    for y in range(0, 8):  # V-neck showing the dark undershirt and ribs
        half = (8 - y) * 0.75
        for x in range(16):
            d = abs(x - 7.5)
            if d < half - 0.5:
                b.set(x, y, "k" if y in (2, 4) and 1.5 < d < half - 1.5 else "x")
            elif d < half + 0.5:
                b.set(x, y, "2" if x < 8 else "6")
    for k in range(6):
        vertebra(b, round(2 + 2.3 * k), round(1 + 2.9 * k))
    belt(b, 17, 3)
    b.art(5, 15, [".VWWV.", "VWWWWw", "WXXWXX", "wXOwOX", "bWWKWb", ".KwKw."])  # skull buckle
    b.rect(7, 20, 1, 4, "6").rect(8, 20, 1, 4, "2")
    hu.put(BODY["front"], b)
    bb = cloth(16, 24, 202, base=3, hem=1)
    for y in range(1, 16, 3):
        vertebra(bb, 7, y)
        bb.set(5, y + 1, "b")
        bb.set(10, y + 1, "b")
    belt(bb, 17, 3)
    hu.put(BODY["back"], bb)
    for side, seed in (("left", 203), ("right", 204)):
        s = cloth(8, 24, seed, base=3, hem=1)
        belt(s, 17, 3, studs=None)
        hu.put(BODY[side], s)
    hu.put(BODY["top"], cloth(16, 8, 205, base=2, hem=0))
    for side in SIDES:
        a = cloth(8, 24, 210 + len(side), base=3, hem=0)
        plates(a, 0, 0, 8, [3, 3, 3], seed=220 + len(side), ridge=(side == "right"))
        if side == "right":
            a.art(2, 0, ["KbbK", ".VW.", "..b."])
        a.rect(0, 15, 8, 3, lambda x, y: "5" if y == 15 else ("6" if y == 16 else "7"))
        a.rect(0, 18, 8, 6, lambda x, y: "k" if y == 18 else (
            ("K" if x % 2 else ("V" if y == 19 else ("b" if y == 21 else "w"))) if y < 23 else "k"))
        hu.put(ARM[side], a)
    hu.put(ARM["top"], bone_plate(C(8, 8), 0, 0, 8, 8, seed=230, crack=True))
    hu.put(ARM["bottom"], C(8, 8, "k"))
    for side in SIDES:
        bo = C(8, 24)
        plates(bo, 0, 12, 8, [3, 3, 3], seed=240, ridge=(side == "front"))
        bo.rect(0, 21, 8, 2, "x")
        if side == "front":
            bo.rect(1, 21, 6, 2, lambda x, y: "V" if y == 21 else "b")
        bo.rect(0, 23, 8, 1, "X")
        hu.put(LEG[side], bo)
    hu.put(LEG["bottom"], C(8, 8, "X"))
    for side in SIDES:
        w = BODY[side][2]
        s = cloth(w, 24, 250 + len(side), base=3, hem=0)
        s.map(lambda x, y, c: c if y >= 16 else ".")
        s.rect(0, 16, w, 2, lambda x, y: "D" if y == 16 else "x")
        lg.put(BODY[side], s)
    for side in SIDES:
        l = cloth(8, 24, 260 + len(side), base=3, hem=3)
        tatter(l, 23, 261 + len(side), 0.35)
        if side == "right":
            plates(l, 1, 3, 6, [3, 3, 3, 3], seed=270)
        lg.put(LEG[side], l)
    lg.put(LEG["top"], cloth(8, 8, 280, base=2, hem=0))
    return hu, lg


# ───────────────────────────── CORSAIR ─────────────────────────────
def corsair():
    hu, lg = Tex(128, 64), Tex(128, 64)
    f = C(16, 24)
    vest = leather(16, 24, 301)
    for y in range(24):
        lap = 4 + max(0, (6 - y)) // 2  # lapels widen near the collar
        for x in range(16):
            if x < lap or x >= 16 - lap:
                inner = x == lap - 1 or x == 16 - lap
                f.set(x, y, "M" if inner else vest.g[y][x])
    stitch(f, 2, 0, 2, 23)
    stitch(f, 13, 0, 13, 23)
    for y in (9, 14, 19):
        f.art(0, y, ["GH", "Hg"])
    for y in range(22):  # bandolier
        cx = 14 - y * 0.62
        for x in range(16):
            d = x - (cx - 2)
            if 0 <= d < 4:
                f.set(x, y, "LllM"[int(d)])
        bx = round(cx - 0.5)
        if y % 4 == 1:
            f.set(bx, y, "H")
            f.set(bx, y + 1, "g")
    buckle(f, 6, 9, 4, 4, light="G", mid="H", dark="g", deep="h", inner="l")
    hu.put(BODY["front"], f)
    bk = leather(16, 24, 302)
    bk.rect(0, 0, 16, 2, lambda x, y: "L" if y == 0 else "l").rect(7, 2, 2, 22, lambda x, y: "m" if x == 7 else "M")
    stitch(bk, 6, 3, 6, 23)
    stitch(bk, 9, 3, 9, 23)
    bk.rect(0, 0, 1, 24, "m").rect(15, 0, 1, 24, "M").rect(0, 23, 16, 1, "M")
    for y in range(22):
        cx = 1 + y * 0.62
        for x in range(16):
            d = x - cx
            if 0 <= d < 4:
                bk.set(x, y, "LllM"[int(d)])
    hu.put(BODY["back"], bk)
    for side, seed in (("left", 303), ("right", 304)):
        s = leather(8, 24, seed).rect(0, 0, 8, 1, "L").rect(0, 23, 8, 1, "M")
        stitch(s, 4, 1, 4, 22, "m")
        hu.put(BODY[side], s)
    hu.put(BODY["top"], C(16, 8).rect(0, 0, 4, 8, "l").rect(12, 0, 4, 8, "L"))
    for side in SIDES:
        a = C(8, 24)
        for y0 in (0, 3):
            a.rect(0, y0, 8, 3, lambda x, y, y0=y0: "L" if y == y0 else ("l" if y == y0 + 1 else "M"))
        stitch(a, 0, 1, 7, 1, "m")
        if side == "right":
            for p in ((1, 1), (6, 1), (1, 4), (6, 4)):
                a.set(*p, "G")
        a.rect(0, 6, 8, 1, "n")
        a.rect(0, 8, 8, 4, lambda x, y: {8: "2", 9: "4", 10: "3", 11: "5"}[y] if (x + y) % 6 else "6")
        if side == "right":
            a.art(3, 8, ["13", "31", "24", "4.", "5."])
        a.rect(0, 15, 8, 7, "m")
        a.rect(0, 15, 8, 1, "L").rect(0, 21, 8, 1, "n")
        if side == "front":
            a.map(lambda x, y, c: "L" if 16 <= y <= 20 and ((x - y) % 4 == 0 or (x + y) % 4 == 0) else None)
        if side == "right":
            a.art(3, 17, ["GH", "Hg"])
        hu.put(ARM[side], a)
    hu.put(ARM["top"], C(8, 8, "L").rect(0, 7, 8, 1, "l"))
    for side in SIDES:
        bo = C(8, 24)
        bo.rect(0, 9, 8, 5, lambda x, y: "L" if y == 9 else ("M" if y == 13 else ("m" if (x + y) % 5 == 0 else "l")))
        bo.rect(0, 14, 8, 8, lambda x, y: "l" if x == 1 else ("M" if y == 19 and x % 3 == 0 else "m"))
        bo.rect(0, 16, 8, 1, "n")
        if side == "front":
            buckle(bo, 2, 15, 4, 3, light="G", mid="H", dark="g", deep="h", inner="n")
        bo.rect(0, 22, 8, 2, lambda x, y: "M" if y == 22 else "n")
        hu.put(LEG[side], bo)
    hu.put(LEG["bottom"], C(8, 8, "n"))
    for side in SIDES:
        w = BODY[side][2]
        s = C(w, 24)
        s.rect(0, 16, w, 8, lambda x, y: ["2", "3", "4", "2", "3", "5", "3", "6"][y - 16] if (x * 3 + y) % 9 else "5")
        if side == "front":
            s.art(10, 16, [".24.", "2112", "4125", ".45.", ".3.5", ".4.5", ".5..", ".6.."])
        lg.put(BODY[side], s)
    for side in SIDES:
        l = C(8, 24).rect(0, 7, 8, 2, lambda x, y: "m" if y == 7 else "n")
        if side == "right":
            l.rect(3, 0, 4, 13, lambda x, y: ("2" if x == 3 else ("3" if x < 6 else "5")) if y < 11 else ("4" if (x + y) % 2 else "."))
            l.rect(3, 7, 4, 2, lambda x, y: "m" if y == 7 else "n")
        if side == "front":
            l.art(1, 9, ["GH", "lm", "lm", "nM"])  # dagger in the thigh strap
        lg.put(LEG[side], l)
    return hu, lg


# ───────────────────────────── ICONS (32x32) ─────────────────────────────
def scale_mask(rows):
    out = []
    for r in rows:
        line = "".join(c * 2 for c in r)
        out += [line, line]
    return out


CHEST_M = scale_mask(["................", "..OOO......OOO..", ".O###O....O###O.", ".O####OOOO####O.",
                      ".O############O.", ".OO##########OO.", "..O##########O..", "..O##########O..",
                      "..O##########O..", "..O##########O..", "..O##########O..", "..O##########O..",
                      "..O##########O..", "..O##########O..", "..OOOOOOOOOOOO..", "................"])
LEGS_M = scale_mask(["................", "..OOOOOOOOOOOO..", "..O##########O..", "..O##########O..",
                     "..O##########O..", "..O####OO####O..", "..O###O..O###O..", "..O###O..O###O..",
                     "..O###O..O###O..", "..O###O..O###O..", "..O###O..O###O..", "..O###O..O###O..",
                     "..O###O..O###O..", "..O###O..O###O..", "..OOOOO..OOOOO..", "................"])
BOOT_M = scale_mask(["................", "................", "................", "................",
                     "...OOOO..OOOO...", "...O##O..O##O...", "...O##O..O##O...", "...O##O..O##O...",
                     "...O##O..O##O...", "...O##O..O##O...", "..O###O..O###O..", ".O####O..O####O.",
                     ".O####O..O####O.", ".OOOOOO..OOOOOO.", "................", "................"])


def mask_canvas(mask, fill):
    cv = C(32, 32)
    for y, row in enumerate(mask):
        for x, ch in enumerate(row):
            if ch == "#":
                cv.set(x, y, fill(x, y))
    # thin the doubled outline back to 1px, then re-outline
    cv.outline()
    return cv.bevel()


def to_tex(cv):
    t = Tex(cv.w, cv.h)
    for y in range(cv.h):
        for x in range(cv.w):
            t.px(x, y, cv.g[y][x])
    return t


def icon_hood(skull_half):
    cv = C(32, 32)
    hood = lambda x, y: ("3" if (x + y // 3) % 7 else "5") if x < 18 else ("4" if (x + y // 3) % 7 else "6")
    cv.ellipse(16, 15, 13, 13, hood).rect(3, 15, 26, 12, hood)
    if not skull_half:
        cv.poly([(10, 4), (16, 0), (22, 4)], hood)
    cv.poly([(3, 26), (8, 30), (12, 26), (16, 29), (20, 26), (24, 30), (29, 26)], hood)
    cv.ellipse(16, 18, 9, 10, "7")
    face = C(32, 32).ellipse(16, 18.5, 7.5, 9, "w")
    for y in range(32):
        for x in range(32):
            if face.g[y][x] != ".":
                if skull_half and x >= 16:
                    cv.set(x, y, "5" if (x + y) % 5 else "6")
                else:
                    cv.set(x, y, "V" if y < 14 else ("w" if y < 22 else "b"))
    if skull_half:
        cv.ellipse(12.5, 17, 2.6, 2.6, "X").set(11, 16, "x")
        cv.rect(18, 16, 5, 2, "X").set(20, 16, "Q")
        cv.line(16, 10, 16, 27, "7")
        cv.line(10, 11, 13, 13, "k")
    else:
        cv.ellipse(12.5, 17, 2.6, 2.6, "X").ellipse(19.5, 17, 2.6, 2.6, "X")
        cv.rect(12, 16, 2, 2, "P").rect(19, 16, 2, 2, "P").set(12, 16, "E").set(19, 16, "E")
        cv.line(13, 11, 15, 13, "k")
    cv.art(15, 20, ["KK", "K."])
    for x in range(11, 21):
        if face.get(x, 23) != "." and (skull_half is False or x < 16):
            cv.set(x, 23, "K" if x % 2 else "W")
            cv.set(x, 24, "K" if x % 2 else "w")
    return cv.outline().bevel()


def icon_tricorn():
    cv = C(32, 32)
    felt = lambda x, y: "n" if (x + 2 * y) % 7 else "M"
    cv.ellipse(16, 9, 8, 5, felt)
    cv.poly([(1, 12), (16, 6), (31, 12), (16, 15)], felt)
    cv.line(1, 12, 16, 15, "H").line(16, 15, 31, 12, "H").line(1, 11, 16, 5, "G").line(16, 5, 31, 11, "G")
    cv.art(14, 8, [".WW.", "WXXW", ".WW.", "W..W"])  # skull & crossbones badge
    cv.line(26, 8, 30, 1, lambda x, y, t: "2" if t < .7 else "1", 1)
    cv.line(27, 8, 31, 2, "3")
    cv.ellipse(16, 21, 7, 6, lambda x, y: "f" if y < 20 else "F")
    cv.rect(11, 18, 3, 2, "X").rect(18, 18, 3, 2, "X").set(12, 18, "W").set(19, 18, "W")
    cv.poly([(8, 21), (24, 21), (24, 25), (16, 31), (8, 25)], lambda x, y: "1" if (x % 4 == 1 and y % 3 == 0) else ("3" if y < 25 else "4"))
    cv.line(8, 21, 24, 21, "2")
    return cv.outline().bevel()


ICONS = {}


def build_icons():
    sh = lambda x, a, m, d: a if x < 10 else (d if x > 22 else m)
    ICONS["voidreaper_hood"] = to_tex(icon_hood(True))
    ICONS["gravewarden_hood"] = to_tex(icon_hood(False))
    ICONS["corsair_hat"] = to_tex(icon_tricorn())

    def vr_chest(x, y):
        if y in (24, 25):
            return "T" if 14 <= x <= 17 else "X"
        if 20 - y * 0.7 <= x <= 25 - y * 0.7 and y < 24:
            return "3" if (x + y) % 4 else "5"
        if x in (15, 16):
            return "V"
        return ("V" if y % 4 == 0 else ("b" if y % 4 == 1 else "x")) if 6 <= y <= 20 else "d"
    ICONS["voidreaper_chestplate"] = to_tex(mask_canvas(CHEST_M, vr_chest))
    ICONS["voidreaper_leggings"] = to_tex(mask_canvas(LEGS_M, lambda x, y: (
        "X" if y in (4, 5) else ("T" if y == 6 and 14 <= x <= 17 else
                                 (("W" if y % 3 == 0 else ("b" if y % 3 == 1 else "K")) if x in (6, 7, 8) and 12 <= y <= 25 else sh(x, "3", "4", "6"))))))
    ICONS["voidreaper_boots"] = to_tex(mask_canvas(BOOT_M, lambda x, y: (
        ("V" if y < 14 else "w") if x in (8, 9, 22, 23) and 11 <= y <= 18 else ("W" if y in (23, 24) else ("x" if y % 5 else "D")))))

    def gw_chest(x, y):
        if y in (22, 23):
            return "W" if 14 <= x <= 17 else "X"
        if y <= 9 and (x <= 9 or x >= 22):
            return "W" if y % 3 == 0 else ("V" if y % 3 == 1 else "K")
        k = (x - 6) - (y - 9) * 0.9
        if 0 <= k < 3 and y < 22:
            return "V" if (y % 3) else "K"
        return sh(x, "2", "3", "5") if (x + y // 2) % 6 else "4"
    ICONS["gravewarden_chestplate"] = to_tex(mask_canvas(CHEST_M, gw_chest))
    ICONS["gravewarden_leggings"] = to_tex(mask_canvas(LEGS_M, lambda x, y: (
        "x" if y in (4, 5) else (("V" if y % 3 else "K") if x in (6, 7, 24, 25) and 10 <= y <= 24 else sh(x, "2", "3", "5")))))
    ICONS["gravewarden_boots"] = to_tex(mask_canvas(BOOT_M, lambda x, y: (
        "K" if y % 4 == 3 else ("W" if y % 4 == 0 else ("V" if x % 7 else "b")))))
    ICONS["corsair_vest"] = to_tex(mask_canvas(CHEST_M, lambda x, y: (
        "G" if (x, y) in ((7, 14), (7, 20), (24, 14), (24, 20)) else
        ("L" if 26 - y * 0.8 <= x <= 29 - y * 0.8 else ("l" if x <= 10 or x >= 21 else ("F" if x in (11, 20) else "f"))))))
    ICONS["corsair_sash"] = to_tex(mask_canvas(LEGS_M, lambda x, y: (
        ("1" if 21 <= x <= 24 and y < 12 else ["2", "3", "5"][y % 3]) if y <= 11 else
        ("4" if 22 <= x <= 24 and y < 20 else ("n" if y == 17 else ("x" if (x + y) % 5 else "D"))))))
    ICONS["corsair_boots"] = to_tex(mask_canvas(BOOT_M, lambda x, y: (
        "L" if y <= 12 else ("G" if y == 15 and x in (7, 8, 22, 23) else ("n" if y >= 24 else ("m" if (x + y) % 6 else "M"))))))


def weapon_icons():
    # Void glaive: diagonal shaft with two opposed crescent blades
    g = C(32, 32)
    g.line(7, 24, 24, 7, lambda x, y, t: "p" if (0.15 < t < 0.25 or 0.75 < t < 0.85) else ("D" if t * 20 % 2 < 1 else "x"), 2)
    for (cx, cy) in ((24, 6), (7, 25)):
        g.line(cx - 3, cy - 3, cx + 3, cy + 3, "T", 2)
    blade = C(32, 32).ellipse(27, 3, 7, 7, "T")
    cut = C(32, 32).ellipse(30, 8, 7, 7, "T")
    for y in range(32):
        for x in range(32):
            if blade.g[y][x] != "." and cut.g[y][x] == "." and x >= 21 and y <= 9:
                c = "S" if ((x - 27) ** 2 + (y - 3) ** 2) > 30 else ("T" if (x + y) % 3 else "s")
                g.set(x, y, c)
                g.set(31 - x, 31 - y, c)
    g.outline().bevel()
    sickle = C(32, 32)
    outer = C(32, 32).ellipse(15, 14, 12, 12, "T")
    inner = C(32, 32).ellipse(18, 17, 10.5, 10.5, "T")
    for y in range(32):
        for x in range(32):
            if outer.g[y][x] != "." and inner.g[y][x] == "." and y < 21 and not (x < 8 and y > 14):
                d = math.hypot(x - 15, y - 14)
                sickle.set(x, y, "S" if d > 10.8 else ("T" if d > 9 else "s"))
    sickle.line(24, 18, 9, 29, lambda x, y, t: "Q" if int(t * 10) % 2 else "p", 2)
    sickle.rect(22, 16, 4, 3, "t").rect(22, 16, 4, 1, "T")
    sickle.rect(7, 29, 3, 2, "X")
    sickle.outline().bevel()
    cut = C(32, 32)
    for i in range(22):
        t = i / 21
        x = 10 + i
        y = 21 - i + round(2.5 * math.sin(t * math.pi))
        wdt = 2 + round(2 * t)
        for k in range(wdt):
            cut.set(x, y - k, "S" if k == 0 else ("T" if k < wdt - 1 else "s"))
    cut.ellipse(9, 23, 5, 5, lambda x, y: "H" if (x + y) % 3 else "g")
    cut.ellipse(9, 23, 3.2, 3.2, ".")
    cut.line(9, 22, 4, 27, lambda x, y, t: "m" if int(t * 8) % 2 else "M", 2)
    cut.rect(2, 27, 3, 3, "G").set(2, 27, "H")
    cut.rect(8, 21, 4, 3, "H").rect(8, 21, 4, 1, "G")
    cut.outline().bevel()
    return {"void_glaive": to_tex(g), "grave_sickle": to_tex(sickle), "corsair_cutlass": to_tex(cut)}


# ───────────────────────────── 3D MODELS ─────────────────────────────
PPU = 2  # texture pixels per model unit for 3D helmets (64x64 textures)


def face_uv(ox, oy, w, h, tex=64):
    k = 16 / tex
    return [ox * k, oy * k, (ox + w * PPU) * k, (oy + h * PPU) * k]


def el(frm, to, faces, rot=None, name=None):
    e = {"from": frm, "to": to, "faces": faces}
    if rot:
        e["rotation"] = rot
    if name:
        e["name"] = name
    return e


def box_faces(frm, to, region, tint=None, skip=(), tex="#t"):
    sx, sy, sz = (to[i] - frm[i] for i in range(3))
    ox, oy = region
    dims = {"north": (sx, sy), "south": (sx, sy), "east": (sz, sy), "west": (sz, sy), "up": (sx, sz), "down": (sx, sz)}
    out = {}
    for f, (w, h) in dims.items():
        if f in skip:
            continue
        out[f] = {"uv": face_uv(ox, oy, w, h), "texture": tex}
        if tint is not None:
            out[f]["tintindex"] = tint
    return out


def solid(region):
    x, y = region
    return {"uv": face_uv(x, y, 0.5, 0.5), "texture": "#t"}


HEAD_DISPLAY = {"head": {"scale": [1.6, 1.6, 1.6]}}


def gravewarden_hood_3d():
    """64x64: cloth 0,0 (32x32, dyed); skull 32,0 (16x16); bone swatch 48,0; jaw 32,16."""
    t = Tex(64, 64)
    cv = C(64, 64)
    cl = cloth(32, 32, 290, base=3, hem=0, fold_every=4)
    rim = cloth(32, 16, 291, base=2, hem=0, fold_every=3)
    sk = C(16, 16, "w")
    sk.rect(0, 0, 16, 3, lambda x, y: "W" if y == 0 else "V").rect(0, 3, 1, 9, "V").rect(15, 3, 1, 9, "b")
    sk.art(2, 5, ["kXXXk", "XOOOX", "XOPOX", "kXXXk"]).art(9, 5, ["kXXXk", "XOOOX", "XOPOX", "kXXXk"])
    sk.set(4, 7, "E").set(11, 7, "E").set(3, 6, "q").set(10, 6, "q")
    sk.art(6, 10, [".KK.", "KKKK"])
    sk.rect(2, 12, 12, 3, lambda x, y: ("K" if x % 2 else ("W" if y == 12 else "w")) if y < 14 else "b")
    sk.rect(0, 15, 16, 1, "k")
    sk.line(3, 1, 6, 4, "k").line(12, 0, 13, 3, "B")
    for y in range(64):
        for x in range(64):
            if x < 32 and y < 32:
                cv.g[y][x] = cl.g[y][x]
            elif x < 32 and 32 <= y < 48:
                cv.g[y][x] = rim.g[y - 32][x]
    cv.art(32, 0, ["".join(r) for r in sk.g])
    cv.rect(48, 0, 4, 4, "V").rect(52, 0, 4, 4, "b").rect(56, 0, 4, 4, "X")
    for y in range(64):
        for x in range(64):
            t.px(x, y, cv.g[y][x])
    els = [
        el([3.25, 2.75, 3.5], [12.75, 12.75, 12.75], box_faces([3.25, 2.75, 3.5], [12.75, 12.75, 12.75], (0, 0), 1, skip=("north", "down")), name="hood"),
        el([3.0, 11.25, 2.75], [13.0, 13.25, 3.75], box_faces([3.0, 11.25, 2.75], [13.0, 13.25, 3.75], (0, 32), 1), name="rim_top"),
        el([3.0, 2.5, 2.75], [4.5, 11.25, 3.75], box_faces([3.0, 2.5, 2.75], [4.5, 11.25, 3.75], (20, 0), 1), name="rim_right"),
        el([11.5, 2.5, 2.75], [13.0, 11.25, 3.75], box_faces([11.5, 2.5, 2.75], [13.0, 11.25, 3.75], (25, 0), 1), name="rim_left"),
        el([4, 2.75, 3.0], [12, 11.25, 3.25], {"north": {"uv": [8, 0, 12, 4], "texture": "#t"}}, name="skull"),
        el([4.5, 9.0, 2.75], [11.5, 9.75, 3.0], {f: solid((48, 0)) for f in ("north", "up", "down", "east", "west")}, name="brow_ridge"),
        el([5.5, 2.25, 2.8], [10.5, 3.0, 3.0], {f: solid((52, 0)) for f in ("north", "up", "down", "east", "west")}, name="jaw"),
        el([6, 11.5, 12.75], [10, 13.5, 14.25], box_faces([6, 11.5, 12.75], [10, 13.5, 14.25], (16, 36), 1), name="hood_point_1"),
        el([6.75, 10.25, 14.25], [9.25, 12.25, 15.5], box_faces([6.75, 10.25, 14.25], [9.25, 12.25, 15.5], (20, 40), 1), name="hood_point_2"),
        el([7.25, 8.75, 15.5], [8.75, 10.75, 16.25], box_faces([7.25, 8.75, 15.5], [8.75, 10.75, 16.25], (24, 36), 1), name="hood_point_3"),
        el([2.75, 2.0, 6.5], [13.25, 3.75, 13.0], box_faces([2.75, 2.0, 6.5], [13.25, 3.75, 13.0], (0, 0), 1, skip=("north",)), name="mantle_back"),
        el([2.75, 2.0, 3.0], [3.75, 3.75, 6.5], box_faces([2.75, 2.0, 3.0], [3.75, 3.75, 6.5], (2, 2), 1), name="mantle_right"),
        el([12.25, 2.0, 3.0], [13.25, 3.75, 6.5], box_faces([12.25, 2.0, 3.0], [13.25, 3.75, 6.5], (4, 2), 1), name="mantle_left"),
    ]
    model = {"texture_size": [64, 64], "textures": {"t": f"{NS}:item/gravewarden_hood_3d", "particle": f"{NS}:item/gravewarden_hood_3d"},
             "elements": els, "display": HEAD_DISPLAY}
    return t, model


def corsair_hat_3d():
    """64x64: felt 0,0 (32x32); wall strip 0,32 (48x8); bandana 32,0 (cloth, dyed); badge 48,48; feather 32,48."""
    t = Tex(64, 64)
    cv = C(64, 64)
    r = random.Random(7)
    cv.rect(0, 0, 32, 32, lambda x, y: "n" if (x + y) % 4 else ("M" if r.random() < 0.6 else "n"))
    cv.rect(0, 26, 32, 3, lambda x, y: "1" if y == 26 else ("3" if y == 27 else "5"))  # dyed hat band
    cv.rect(0, 32, 48, 8, lambda x, y: "G" if y == 32 else ("H" if y == 33 else ("g" if y == 34 else
                                                                               ("h" if y == 35 and x % 6 == 0 else ("M" if (x + y) % 5 == 0 else "n")))))
    band = cloth(32, 24, 330, base=3, hem=0, fold_every=4)
    for y in range(24):
        for x in range(32):
            c = band.g[y][x]
            if (x % 6, y % 6) in ((1, 1), (2, 1), (1, 2), (4, 4), (5, 4), (4, 5)):
                c = "1"
            if y in (0, 1):
                c = "5" if y == 0 else "2"
            cv.set(32 + x, y, c)
    cv.rect(48, 48, 8, 8, lambda x, y: "g" if x in (48, 55) or y in (48, 55) else "H")
    cv.art(48, 48, ["..VWWV..", ".VWWWWw.", ".WXXWXXb", ".wXXwXXb", "..wWKWb.", "W.KwKw.W", ".W....W.", "W.W..W.W"])
    cv.rect(32, 48, 8, 16, lambda x, y: ("1" if x % 2 else "2") if x not in (35, 36) else "4")
    cv.rect(56, 0, 4, 4, "G")
    for y in range(64):
        for x in range(64):
            t.px(x, y, cv.g[y][x])
    gold = solid((56, 0))
    Y0, Y1 = 10.5, 13.5

    def wall(frm, to, length, ang, origin, nm):
        f = box_faces(frm, to, (0, 32))
        f["up"] = gold
        f["down"] = solid((4, 4))
        for side in ("east", "west"):
            f[side]["uv"] = face_uv(0, 32, length, Y1 - Y0)
        return el(frm, to, f, rot={"angle": ang, "axis": "y", "origin": origin}, name=nm)
    crown = box_faces([3.3, Y0, 3.3], [12.7, 14.75, 12.7], (0, 0), skip=("down",))
    els = [
        el([3.3, Y0, 3.3], [12.7, 14.75, 12.7], crown, name="crown"),
        el([3.2, 12.0, 3.2], [12.8, 13.0, 12.8], box_faces([3.2, 12, 3.2], [12.8, 13, 12.8], (0, 26), 1, skip=("up", "down")), name="hat_band"),
        el([2.5, Y0, 3.5], [13.5, Y0 + 0.5, 12.7], box_faces([2.5, Y0, 3.5], [13.5, Y0 + 0.5, 12.7], (2, 2)), name="brim_floor"),
        el([5.0, Y0, 0.5], [11.0, Y0 + 0.5, 3.5], box_faces([5, Y0, 0.5], [11, Y0 + 0.5, 3.5], (2, 2)), name="brim_floor_front"),
        wall([7.5, Y0, -2.0], [8.5, Y1, 5.8], 7.8, -45, [8, Y0, -2], "brim_front_right"),
        wall([7.5, Y0, -2.0], [8.5, Y1, 5.8], 7.8, 45, [8, Y0, -2], "brim_front_left"),
        wall([2.0, Y0, 3.5], [3.0, Y1, 13.2], 9.7, -22.5, [2.5, Y0, 3.5], "brim_side_right"),
        wall([13.0, Y0, 3.5], [14.0, Y1, 13.2], 9.7, 22.5, [13.5, Y0, 3.5], "brim_side_left"),
        el([-1.3, Y0, 12.7], [17.3, Y1, 13.7], dict(box_faces([-1.3, Y0, 12.7], [17.3, Y1, 13.7], (0, 32)), up=gold), name="brim_back"),
        el([6.5, Y1 - 2.0, -2.9], [9.5, Y1 + 1.0, -2.5], {"north": {"uv": face_uv(48, 48, 4, 4), "texture": "#t"},
                                                         **{f: gold for f in ("east", "west", "up", "down", "south")}}, name="skull_badge"),
    ]
    bf = (32, 0)
    els += [
        el([3.4, 3.6, 3.4], [12.6, 7.1, 12.6], box_faces([3.4, 3.6, 3.4], [12.6, 7.1, 12.6], bf, 1, skip=("up", "down")), name="bandana"),
        el([4.5, 2.6, 3.1], [11.5, 3.6, 3.6], box_faces([4.5, 2.6, 3.1], [11.5, 3.6, 3.6], (34, 8), 1), name="bandana_drop1"),
        el([5.75, 1.6, 3.1], [10.25, 2.6, 3.6], box_faces([5.75, 1.6, 3.1], [10.25, 2.6, 3.6], (36, 10), 1), name="bandana_drop2"),
        el([7.0, 0.6, 3.1], [9.0, 1.6, 3.6], box_faces([7, 0.6, 3.1], [9, 1.6, 3.6], (38, 12), 1), name="bandana_drop3"),
        el([7.0, 4.6, 12.6], [9.0, 6.6, 13.6], box_faces([7, 4.6, 12.6], [9, 6.6, 13.6], (44, 4), 1), name="knot"),
        el([7.0, 1.5, 12.9], [7.9, 4.6, 13.4], box_faces([7, 1.5, 12.9], [7.9, 4.6, 13.4], (48, 8), 1), name="tail1"),
        el([8.2, 2.2, 12.9], [9.1, 4.6, 13.4], box_faces([8.2, 2.2, 12.9], [9.1, 4.6, 13.4], (52, 8), 1), name="tail2"),
        el([12.0, 12.5, 9.0], [12.6, 18.5, 11.5], box_faces([12, 12.5, 9], [12.6, 18.5, 11.5], (32, 48), 1),
           rot={"angle": -22.5, "axis": "x", "origin": [12.4, 12.5, 10]}, name="feather"),
        el([12.1, 18.0, 10.8], [12.5, 20.5, 11.6], box_faces([12.1, 18, 10.8], [12.5, 20.5, 11.6], (34, 48), 1),
           rot={"angle": -45, "axis": "x", "origin": [12.3, 18, 11]}, name="feather_tip"),
    ]
    model = {"texture_size": [64, 64], "textures": {"t": f"{NS}:item/corsair_hat_3d", "particle": f"{NS}:item/corsair_hat_3d"},
             "elements": els, "display": HEAD_DISPLAY}
    return t, model


def glaive_art():
    """18 x 96 grid at half-unit voxels; point-symmetric double blade."""
    W, Hh = 18, 96
    g = [["."] * W for _ in range(Hh)]

    def s(x, y, c):
        if 0 <= x < W and 0 <= y < Hh:
            g[y][x] = c
    for y in range(28, 68):  # shaft
        for x in (8, 9):
            s(x, y, "D" if x == 8 else "x")
    for y0 in (30, 60):  # spiral violet wraps
        for i in range(7):
            s(8 + (i % 2), y0 + i, "Q" if i % 2 else "p")
            s(9 - (i % 2), y0 + i, "p" if i % 2 else "q")
    for y in range(44, 52):  # leather grip
        s(8, y, "m" if y % 2 else "M")
        s(9, y, "M" if y % 2 else "n")
    s(8, 47, "H"); s(9, 48, "g")
    guard = ["..uttu..", "stTSSTts", "utsTTstu", "..tTTt..", "...ss...", "...TT...", "...ts..."]
    for i, row in enumerate(guard):
        for j, c in enumerate(row):
            if c != ".":
                s(5 + j, 21 + i, c)
                s(W - 1 - (5 + j), Hh - 1 - (21 + i), c)
    for y in range(0, 21):  # top blade sweeping left
        tt = (20 - y) / 20
        cx = 9 - 11 * tt ** 1.4
        wdt = max(1, round(1.5 + 5.5 * math.sin(math.pi * min(1, tt * 1.05)) ** 0.8 * (1 - 0.35 * tt)))
        x0 = round(cx - wdt * 0.55)
        for k in range(wdt):
            c = "S" if k == 0 else ("u" if k == wdt - 1 else ("s" if k == wdt // 2 and wdt > 3 else "T"))
            s(x0 + k, y, c)
            s(W - 1 - (x0 + k), Hh - 1 - y, c)
    return ["".join(r) for r in g]


def glaive_3d():
    art = glaive_art()
    colors = sorted({c for row in art for c in row if c != "."})
    t = Tex(16, 16)
    sw = {}
    for i, c in enumerate(colors):
        x, y = (i % 8) * 2, (i // 8) * 2
        for yy in range(2):
            for xx in range(2):
                t.px(x + xx, y + yy, c)
        sw[c] = [x + 0.5, y + 0.5, x + 1.5, y + 1.5]
    els = []
    vs = 0.5
    for row_i, row in enumerate(art):
        y1 = 32 - row_i * vs
        x = 0
        while x < len(row):
            c = row[x]
            if c == ".":
                x += 1
                continue
            x2 = x
            while x2 + 1 < len(row) and row[x2 + 1] == c:
                x2 += 1
            depth = 1.25 if c in "xDpqQmMnHg" else 0.75
            frm = [3.5 + x * vs, y1 - vs, 8 - depth / 2]
            to = [3.5 + (x2 + 1) * vs, y1, 8 + depth / 2]
            els.append(el(frm, to, {f: {"uv": sw[c], "texture": "#t"} for f in ("north", "south", "east", "west", "up", "down")}))
            x = x2 + 1
    display = {
        "thirdperson_righthand": {"rotation": [0, -90, 55], "translation": [0, 2.5, 0.5], "scale": [0.85, 0.85, 0.85]},
        "thirdperson_lefthand": {"rotation": [0, 90, -55], "translation": [0, 2.5, 0.5], "scale": [0.85, 0.85, 0.85]},
        "firstperson_righthand": {"rotation": [0, -90, 25], "translation": [1.13, 3.2, 1.13], "scale": [0.6, 0.6, 0.6]},
        "firstperson_lefthand": {"rotation": [0, 90, -25], "translation": [1.13, 3.2, 1.13], "scale": [0.6, 0.6, 0.6]},
        "ground": {"translation": [0, 2, 0], "scale": [0.4, 0.4, 0.4]},
        "fixed": {"rotation": [0, 0, 45], "scale": [0.4, 0.4, 0.4]},
        "gui": {"rotation": [0, 0, -45], "scale": [0.38, 0.38, 0.38]},
    }
    model = {"texture_size": [16, 16], "textures": {"t": f"{NS}:item/void_glaive_3d", "particle": f"{NS}:item/void_glaive_3d"},
             "elements": els, "display": display}
    return t, model


build_icons()


# ───────────────────────────── WRITE PACK ─────────────────────────────
def argb(hexrgb):
    v = 0xFF000000 | int(hexrgb.lstrip("#"), 16)
    return v - (1 << 32)


SETS = {
    "voidreaper": {"name": "Voidreaper", "color": "#7a4ae0", "build": voidreaper, "helmet3d": False},
    "gravewarden": {"name": "Gravewarden", "color": "#5e34c8", "build": gravewarden, "helmet3d": True},
    "corsair": {"name": "Corsair", "color": "#b3262e", "build": corsair, "helmet3d": True},
}
PIECES = {  # set -> [(item id, display name, slot, base item)]
    "voidreaper": [("voidreaper_hood", "Voidreaper Hood", "head", "leather_helmet"),
                   ("voidreaper_chestplate", "Voidreaper Shroud", "chest", "leather_chestplate"),
                   ("voidreaper_leggings", "Voidreaper Leggings", "legs", "leather_leggings"),
                   ("voidreaper_boots", "Voidreaper Boots", "feet", "leather_boots")],
    "gravewarden": [("gravewarden_hood", "Gravewarden Cowl", "head", "leather_helmet"),
                    ("gravewarden_chestplate", "Gravewarden Robe", "chest", "leather_chestplate"),
                    ("gravewarden_leggings", "Gravewarden Greaves", "legs", "leather_leggings"),
                    ("gravewarden_boots", "Gravewarden Boots", "feet", "leather_boots")],
    "corsair": [("corsair_hat", "Corsair's Tricorn", "head", "leather_helmet"),
                ("corsair_vest", "Corsair's Vest", "chest", "leather_chestplate"),
                ("corsair_sash", "Corsair's Sash", "legs", "leather_leggings"),
                ("corsair_boots", "Corsair's Boots", "feet", "leather_boots")],
}
STATS = {  # armor, toughness, extra
    "voidreaper": {"head": (3, 2), "chest": (8, 2), "legs": (6, 2), "feet": (3, 2)},
    "gravewarden": {"head": (3, 2), "chest": (8, 2), "legs": (6, 2), "feet": (3, 2)},
    "corsair": {"head": (2, 0), "chest": (5, 0), "legs": (4, 0), "feet": (2, 0)},
}
DURABILITY = {"head": 363, "chest": 528, "legs": 495, "feet": 429}
WEAPONS = [  # id, name, damage, attack speed, extra reach, 3d?
    ("void_glaive", "Void Glaive", 9, 1.1, 1.0, True),
    ("grave_sickle", "Grave Sickle", 6.5, 1.8, 0, False),
    ("corsair_cutlass", "Corsair's Cutlass", 7, 1.7, 0, False),
]


def save(img, *parts):
    p = os.path.join(RP, "assets", NS, "textures", *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    img.save(p)


def wjson(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def amodel(*p):
    return os.path.join(RP, "assets", NS, *p)


def tinted(model, color):
    return {"type": "minecraft:model", "model": model,
            "tints": [{"type": "minecraft:constant", "value": -1}, {"type": "minecraft:dye", "default": argb(color)}]}


def main():
    for d in (RP, DP):
        shutil.rmtree(d, ignore_errors=True)
    wjson(os.path.join(RP, "pack.mcmeta"), {"pack": {
        "description": "Equinox Armory: Voidreaper, Gravewarden & Corsair sets",
        "pack_format": 55, "supported_formats": [55, 99], "min_format": 55, "max_format": 99}})
    wjson(os.path.join(DP, "pack.mcmeta"), {"pack": {
        "description": "Equinox Armory give functions",
        "pack_format": 71, "supported_formats": [71, 120], "min_format": 71, "max_format": 120}})

    # armour layers
    for sid, s in SETS.items():
        hu, lg = s["build"]()
        save(hu.base, "entity", "equipment", "humanoid", f"{sid}.png")
        save(hu.dye, "entity", "equipment", "humanoid", f"{sid}_cloth.png")
        save(lg.base, "entity", "equipment", "humanoid_leggings", f"{sid}.png")
        save(lg.dye, "entity", "equipment", "humanoid_leggings", f"{sid}_cloth.png")
        dy = {"dyeable": {"color_when_undyed": argb(s["color"])}}
        wjson(amodel("equipment", f"{sid}.json"), {"layers": {
            "humanoid": [{"texture": f"{NS}:{sid}"}, dict(texture=f"{NS}:{sid}_cloth", **dy)],
            "humanoid_leggings": [{"texture": f"{NS}:{sid}"}, dict(texture=f"{NS}:{sid}_cloth", **dy)]}})

    # 2D icons + item definitions
    for sid, pieces in PIECES.items():
        color = SETS[sid]["color"]
        for item, _, slot, _ in pieces:
            ic = ICONS[item]
            save(ic.base, "item", f"{item}.png")
            save(ic.dye, "item", f"{item}_overlay.png")
            wjson(amodel("models", "item", f"{item}.json"), {"parent": "minecraft:item/generated", "textures": {
                "layer0": f"{NS}:item/{item}", "layer1": f"{NS}:item/{item}_overlay"}})
            flat = tinted(f"{NS}:item/{item}", color)
            if slot == "head" and SETS[sid]["helmet3d"]:
                definition = {"type": "minecraft:select", "property": "minecraft:display_context",
                              "cases": [{"when": "head", "model": tinted(f"{NS}:item/{item}_3d", color)}], "fallback": flat}
            else:
                definition = flat
            wjson(amodel("items", f"{item}.json"), {"model": definition})

    for item, fn in (("gravewarden_hood", gravewarden_hood_3d), ("corsair_hat", corsair_hat_3d)):
        t, m = fn()
        merged = Image.alpha_composite(t.base, t.dye)  # cloth parts are grayscale; tintindex on those faces
        save(merged, "item", f"{item}_3d.png")
        wjson(amodel("models", "item", f"{item}_3d.json"), m)

    # weapons
    for wid, ic in weapon_icons().items():
        save(ic.base, "item", f"{wid}.png")
        wjson(amodel("models", "item", f"{wid}.json"), {"parent": "minecraft:item/handheld", "textures": {"layer0": f"{NS}:item/{wid}"}})
    t, m = glaive_3d()
    save(t.base, "item", "void_glaive_3d.png")
    wjson(amodel("models", "item", "void_glaive_3d.json"), m)
    flat = lambda w: {"type": "minecraft:model", "model": f"{NS}:item/{w}"}
    wjson(amodel("items", "void_glaive.json"), {"model": {
        "type": "minecraft:select", "property": "minecraft:display_context",
        "cases": [{"when": ["gui", "ground", "fixed"], "model": flat("void_glaive")}], "fallback": flat("void_glaive_3d")}})
    for w in ("grave_sickle", "corsair_cutlass"):
        wjson(amodel("items", f"{w}.json"), {"model": flat(w)})

    # data pack give functions
    fdir = os.path.join(DP, "data", NS, "function", "give")
    os.makedirs(fdir, exist_ok=True)
    sounds = {"voidreaper": "item.armor.equip_netherite", "gravewarden": "item.armor.equip_chain", "corsair": "item.armor.equip_leather"}
    all_lines = []
    for sid, pieces in PIECES.items():
        lines = []
        for item, name, slot, base in pieces:
            armor, tough = STATS[sid][slot]
            mods = [f'{{type:"armor",amount:{armor},id:"{NS}:{item}_armor",operation:"add_value",slot:"{slot}"}}']
            if tough:
                mods.append(f'{{type:"armor_toughness",amount:{tough},id:"{NS}:{item}_toughness",operation:"add_value",slot:"{slot}"}}')
            if sid == "corsair":
                mods.append(f'{{type:"movement_speed",amount:0.03,id:"{NS}:{item}_speed",operation:"add_multiplied_base",slot:"{slot}"}}')
            asset = "" if (slot == "head" and SETS[sid]["helmet3d"]) else f',asset_id:"{NS}:{sid}"'
            lines.append(
                f'give @s {base}[item_name="{name}",item_model="{NS}:{item}",'
                f'equippable={{slot:"{slot}"{asset},equip_sound:"{sounds[sid]}"}},'
                f'attribute_modifiers=[{",".join(mods)}],max_damage={DURABILITY[slot]}]')
        wid = {"voidreaper": 0, "gravewarden": 1, "corsair": 2}[sid]
        w, wname, dmg, spd, reach, _ = WEAPONS[wid]
        wm = [f'{{type:"attack_damage",amount:{dmg - 1},id:"{NS}:{w}_damage",operation:"add_value",slot:"mainhand"}}',
              f'{{type:"attack_speed",amount:{round(spd - 4, 2)},id:"{NS}:{w}_speed",operation:"add_value",slot:"mainhand"}}']
        if reach:
            wm.append(f'{{type:"entity_interaction_range",amount:{reach},id:"{NS}:{w}_reach",operation:"add_value",slot:"mainhand"}}')
        count = 2 if w == "grave_sickle" else 1
        lines.append(f'give @s netherite_sword[item_name="{wname}",item_model="{NS}:{w}",attribute_modifiers=[{",".join(wm)}]] {count}')
        with open(os.path.join(fdir, f"{sid}.mcfunction"), "w") as f:
            f.write(f"# Gives the full {SETS[sid]['name']} set\n" + "\n".join(lines) + "\n")
        all_lines.append(f"function {NS}:give/{sid}")
    with open(os.path.join(fdir, "all.mcfunction"), "w") as f:
        f.write("\n".join(all_lines) + "\n")

    for d in (RP, DP):
        z = d + ".zip"
        if os.path.exists(z):
            os.remove(z)
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for base, _, files in os.walk(d):
                for fn in sorted(files):
                    full = os.path.join(base, fn)
                    zf.write(full, os.path.relpath(full, d))
    print("built", RP, DP)


if __name__ == "__main__":
    main()
