#!/usr/bin/env python3
"""Builds the Equinox Armory resource pack + data pack.

Run:  python3 resourcepacks/tools/build.py
Output: resourcepacks/equinox-armory-resourcepack/, resourcepacks/equinox-armory-datapack/ and .zip files.

Textures are written as pixel "string art". Characters 1-5 are cloth shades that go on the
dyeable layer (grayscale, tinted by dye in game); every other character is a fixed colour.
"""
import json, os, random, shutil, zipfile
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RP = os.path.join(ROOT, "equinox-armory-resourcepack")
DP = os.path.join(ROOT, "equinox-armory-datapack")
NS = "equinox"

PAL = {
    # plate steel
    "W": "#e3e6ec", "w": "#b8bdc7", "b": "#8b909b", "k": "#5c606a",
    # darks
    "D": "#3a3844", "d": "#2a2932", "x": "#1c1b22", "X": "#0f0e13", "O": "#121118",
    # steel
    "S": "#cfd2da", "s": "#8e929d", "t": "#5d616b",
    # fixed purple (weapons, glowing eyes)
    "P": "#a77bff", "p": "#6a3fd6", "q": "#3d2391",
    # leather
    "L": "#9a6a3e", "l": "#764a2a", "m": "#52321c", "n": "#2f1d12",
    # gold
    "G": "#f0cc5e", "g": "#b48c2e",
    # skin (icon only)
    "f": "#d8a27a",
}
DYE = {"1": 255, "2": 222, "3": 186, "4": 148, "5": 108}


def rgba(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


class Tex:
    def __init__(self, w, h):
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

    def rect(self, r, fn):
        x0, y0, w, h = r
        for y in range(h):
            for x in range(w):
                self.px(x0 + x, y0 + y, fn(x, y, w, h))

    def art(self, r, rows):
        x0, y0, w, h = r
        assert len(rows) == h, (r, len(rows))
        for y, row in enumerate(rows):
            assert len(row) == w, (r, row)
            for x, c in enumerate(row):
                self.px(x0 + x, y0 + y, c)

    def has_dye(self):
        return self.dye.getbbox() is not None


def cube(u, v, w, h, d):
    return {
        "top": (u + d, v, w, d), "bottom": (u + d + w, v, w, d),
        "right": (u, v + d, d, h), "front": (u + d, v + d, w, h),
        "left": (u + d + w, v + d, d, h), "back": (u + 2 * d + w, v + d, w, h),
    }


HEAD, BODY, ARM, LEG = cube(0, 0, 8, 8, 8), cube(16, 16, 8, 12, 4), cube(40, 16, 4, 12, 4), cube(0, 16, 4, 12, 4)


def cloth(seed, hem=1, base=None):
    """Cloth with vertical folds; returns fn(x,y,w,h)->char."""
    if base is None:
        base = CLOTH_BASE[0]
    r = random.Random(seed)
    cols = [r.choice([0, 0, 1, -1, 0, 1]) for _ in range(16)]
    noise = {}

    def fn(x, y, w, h):
        k = (x, y, w, h)
        if k not in noise:
            noise[k] = r.choice([0, 0, 0, 0, 1])
        s = base + cols[x] + noise[k]
        if y >= h - hem:
            s += 1
        return str(max(1, min(5, s)))
    return fn


def over(fn, g):
    """Overlay g on fn: g returns None to keep the underlying pixel."""
    def f(x, y, w, h):
        c = g(x, y, w, h)
        return fn(x, y, w, h) if c is None else c
    return f


CLOTH_BASE = [2]


def empty(x, y, w, h):
    return "."


# ───────────────────────────── VOIDREAPER ─────────────────────────────
def voidreaper():
    CLOTH_BASE[0] = 3  # deeper, moodier cloth than the other sets
    hu, lg = Tex(64, 32), Tex(64, 32)
    # helmet: hood over a half steel faceplate (viewer-left = steel, viewer-right = hood)
    hu.art(HEAD["front"], [
        "12222221",
        "WWWw1222",
        "WwWb2132",
        "XXXk2xx3",
        "wWWb3xx3",
        "WwWk2232",
        "wkWk3322",
        "bbbk3443",
    ])
    hu.rect(HEAD["right"], over(cloth(11), lambda x, y, w, h:
            {1: "WW", 2: "wW", 3: "kX", 4: "wW", 5: "wW", 6: "kw", 7: "kb"}.get(y, "  ")[x - 6] if x >= 6 and y >= 1 else None))
    hu.rect(HEAD["left"], cloth(12))
    hu.rect(HEAD["back"], over(cloth(13), lambda x, y, w, h: "4" if x in (3, 4) and y < 5 else None))
    hu.rect(HEAD["top"], cloth(14, hem=0))

    # chestplate: segmented steel breastplate with a diagonal drape over the right shoulder
    def body_front(x, y, w, h):
        band = 5 - y // 2  # drape slides left as it goes down
        if y == 10:
            return "S" if x in (3, 4) else "X"
        if y == 11:
            return "d"
        if band <= x < band + 3:
            return "4" if x == band + 2 else ("1" if x == band else "3")
        if y == 0:
            return "x"
        return {1: "W", 2: "w", 0: "k"}[y % 3] if x != 7 else {1: "w", 2: "b", 0: "k"}[y % 3]
    hu.rect(BODY["front"], body_front)
    hu.rect(BODY["back"], over(cloth(21), lambda x, y, w, h: "X" if y == 10 else None))
    hu.rect(BODY["right"], over(cloth(22), lambda x, y, w, h: "X" if y == 10 else None))
    hu.rect(BODY["left"], over(cloth(23), lambda x, y, w, h: "X" if y == 10 else None))
    hu.rect(BODY["top"], cloth(24, hem=0))
    # arms: cloth sleeve, steel vambrace, dark glove
    bracer = {7: "kkkk", 8: "WWWb", 9: "wwwk", 10: "bbbk", 11: "xxxx"}
    for f in ("front", "back", "left", "right"):
        hu.rect(ARM[f], over(cloth(30 + len(f), hem=0), lambda x, y, w, h: bracer[y][x] if y in bracer else None))
    hu.rect(ARM["top"], cloth(35, hem=0))
    hu.rect(ARM["bottom"], lambda *a: "x")
    # boots
    boot = {7: "DDDD", 8: "WWWb", 9: "wwwk", 10: "kkkk", 11: "WWwb"}
    for f in ("front", "back", "left", "right"):
        hu.rect(LEG[f], lambda x, y, w, h, f=f: (boot[y][x] if f == "front" or y not in (8, 11) else ("k" if y == 8 else "X")) if y in boot else ".")
    hu.rect(LEG["bottom"], lambda *a: "X")

    # leggings: cloth trousers with steel tassets/greaves on the outer side and knee cops
    lg.rect(BODY["front"], lambda x, y, w, h: "." if y < 8 else ("S" if y == 10 and x in (3, 4) else ("X" if y == 10 else cloth(40)(x, y, w, h))))
    for f in ("back", "left", "right"):
        lg.rect(BODY[f], lambda x, y, w, h: "." if y < 8 else ("X" if y == 10 else "3"))
    lg.rect(LEG["front"], over(cloth(46, hem=2), lambda x, y, w, h:
            {5: "WWWb", 6: "wwbk"}[y][x] if y in (5, 6) else None))
    for f in ("back", "left"):
        lg.rect(LEG[f], cloth(41 + len(f), hem=2))
    lg.rect(LEG["right"], over(cloth(45, hem=2), lambda x, y, w, h:
            ({1: "W", 2: "w", 0: "k"}[y % 3] if x < 3 else {1: "w", 2: "b", 0: "k"}[y % 3]) if 1 <= y <= 9 else None))
    lg.rect(LEG["top"], cloth(46, hem=0))
    return hu, lg


# ───────────────────────────── GRAVEWARDEN ─────────────────────────────
def gravewarden():
    CLOTH_BASE[0] = 2
    hu, lg = Tex(64, 32), Tex(64, 32)

    def body_front(x, y, w, h):
        if y == 9:
            return "W" if x in (3, 4) else "X"
        if y == 10 and x in (3, 4):
            return "b"
        if y == 0 and 2 <= x <= 5:
            return "x"
        c = int(y * 0.75)
        if c <= x <= c + 1 and y < 9:
            return "k" if y % 3 == 2 else ("S" if y % 3 == 0 and x == c else ("W" if x == c else "w"))
        return None
    hu.rect(BODY["front"], over(cloth(50, hem=1), body_front))
    hu.rect(BODY["back"], over(cloth(51), lambda x, y, w, h:
            "X" if y == 9 else (("w" if (y + x) % 3 else "k") if 7 - int(y * 0.75) <= x <= 8 - int(y * 0.75) and y < 9 else None)))
    for i, f in enumerate(("left", "right")):
        hu.rect(BODY[f], over(cloth(52 + i), lambda x, y, w, h: "X" if y == 9 else None))
    hu.rect(BODY["top"], cloth(54, hem=0))
    # arms: layered steel pauldron, robe sleeve, steel gauntlets
    paul = {0: "WWWw", 1: "wwwb", 2: "kkkk", 3: "Wwwb", 4: "kkkk", 9: "kkkk", 10: "WWwb", 11: "wbbk"}
    for f in ("front", "back", "left", "right"):
        hu.rect(ARM[f], over(cloth(60 + len(f), hem=0), lambda x, y, w, h: paul[y][x] if y in paul else None))
    hu.rect(ARM["top"], lambda x, y, w, h: "W" if (x + y) % 3 else "w")
    hu.rect(ARM["bottom"], lambda *a: "k")
    # steel-plated sabatons
    boot = {6: "WWWb", 7: "wwwb", 8: "kkkk", 9: "WWwb", 10: "wwbk", 11: "xxxx"}
    for f in ("front", "back", "left", "right"):
        hu.rect(LEG[f], lambda x, y, w, h: boot[y][x] if y in boot else ".")
    hu.rect(LEG["bottom"], lambda *a: "X")
    # leggings: long robe with steel greaves on the outside
    for i, f in enumerate(("front", "back", "left", "right")):
        lg.rect(BODY[f], lambda x, y, w, h, i=i: "." if y < 8 else cloth(70 + i)(x, y, w, h))
    for i, f in enumerate(("front", "back", "left")):
        lg.rect(LEG[f], cloth(74 + i, hem=2))
    lg.rect(LEG["right"], over(cloth(77, hem=2), lambda x, y, w, h:
            ({1: "W", 2: "w", 0: "k"}[y % 3] if x < 3 else {1: "w", 2: "b", 0: "k"}[y % 3]) if 2 <= y <= 9 else None))
    lg.rect(LEG["top"], cloth(78, hem=0))
    return hu, lg


# ───────────────────────────── CORSAIR ─────────────────────────────
def corsair():
    hu, lg = Tex(64, 32), Tex(64, 32)

    def body_front(x, y, w, h):
        c = 6 - int(y * 0.55)  # bandolier from right shoulder to left hip
        if c <= x <= c + 1:
            return "G" if y % 4 == 1 and x == c else ("L" if x == c else "l")
        if x in (0, 7):
            return "m"
        return "."
    hu.rect(BODY["front"], body_front)
    r = random.Random(5)
    hu.rect(BODY["back"], lambda x, y, w, h: "l" if x in (0, 7) else ("n" if x in (3, 4) and y > 6 else ("L" if y == 0 else "m")))
    for f in ("left", "right"):
        hu.rect(BODY[f], lambda x, y, w, h: "l" if y == 0 else ("n" if y == 11 else "m"))
    hu.rect(BODY["top"], lambda x, y, w, h: "m" if x in (0, 1, 6, 7) else ".")
    arm = {0: "LLLl", 1: "lGll", 2: "mmmm", 3: "2312", 4: "3433", 7: "mmmm", 8: "mLmL", 9: "LmGm", 10: "mmmm"}
    for f in ("front", "back", "left", "right"):
        hu.rect(ARM[f], lambda x, y, w, h, f=f: arm[y][x] if y in arm and (f == "right" or y != 1) else
                ({1: "llll"}.get(y, ".")[x] if y == 1 else "."))
    hu.rect(ARM["top"], lambda *a: "L")
    boot = {5: "LLLL", 6: "lGGl", 7: "mmmm", 8: "mmmm", 9: "mnmm", 10: "mmmm", 11: "nnnn"}
    for f in ("front", "back", "left", "right"):
        hu.rect(LEG[f], lambda x, y, w, h, f=f: (boot[y][x] if f == "front" or y != 6 else "l") if y in boot else ".")
    hu.rect(LEG["bottom"], lambda *a: "n")
    # leggings: just a wide sash knotted at the hip, sash tails, thigh strap
    def sash(x, y, w, h, f):
        if y < 9:
            return "."
        if f == "front" and x == 6:
            return "1"
        return "2" if (x + y) % 3 else "3"
    for f in ("front", "back", "left", "right"):
        lg.rect(BODY[f], lambda x, y, w, h, f=f: sash(x, y, w, h, f))
    for f in ("front", "back", "left"):
        lg.rect(LEG[f], lambda x, y, w, h: "m" if y == 3 else ".")
    lg.rect(LEG["right"], lambda x, y, w, h: ("3" if x == 2 else "4") if x >= 2 and y <= 4 else ("m" if y == 3 else "."))
    return hu, lg


# ───────────────────────────── ICONS ─────────────────────────────
CHEST_M = ["................", "..OOO......OOO..", ".O###O....O###O.", ".O####OOOO####O.",
           ".O############O.", ".OO##########OO.", "..O##########O..", "..O##########O..",
           "..O##########O..", "..O##########O..", "..O##########O..", "..O##########O..",
           "..O##########O..", "..O##########O..", "..OOOOOOOOOOOO..", "................"]
LEGS_M = ["................", "..OOOOOOOOOOOO..", "..O##########O..", "..O##########O..",
          "..O##########O..", "..O####OO####O..", "..O###O..O###O..", "..O###O..O###O..",
          "..O###O..O###O..", "..O###O..O###O..", "..O###O..O###O..", "..O###O..O###O..",
          "..O###O..O###O..", "..O###O..O###O..", "..OOOOO..OOOOO..", "................"]
BOOT_M = ["................", "................", "................", "................",
          "...OOOO..OOOO...", "...O##O..O##O...", "...O##O..O##O...", "...O##O..O##O...",
          "...O##O..O##O...", "...O##O..O##O...", "..O###O..O###O..", ".O####O..O####O.",
          ".O####O..O####O.", ".OOOOOO..OOOOOO.", "................", "................"]


def icon(mask, fill):
    t = Tex(16, 16)
    for y, row in enumerate(mask):
        assert len(row) == 16, row
        for x, c in enumerate(row):
            t.px(x, y, fill(x, y) if c == "#" else c)
    return t


def art_icon(rows):
    t = Tex(16, 16)
    t.art((0, 0, 16, 16), rows)
    return t


def shade(x, ch_l, ch_m, ch_d):
    return ch_l if x <= 3 else (ch_d if x >= 12 else ch_m)


ICONS = {
    "voidreaper_hood": art_icon([
        "................", "......OOOO......", "....OO2222OO....", "...O22222223O...",
        "..O2222222233O..", "..O2WWWw22233O..", ".O2WWWWWw22334O.", ".O2XXXXk2xx234O.",
        ".O2wWWWb2xx334O.", ".O2wkWkb222334O.", ".O3wWWWb233344O.", ".O3bbbbk333444O.",
        "..O3OOOO3O344O..", "..O4O....O444O..", "...OO.....OOO...", "................"]),
    "voidreaper_chestplate": icon(CHEST_M, lambda x, y: (
        "X" if y == 12 else ("2" if 9 - (y // 2) <= x <= 11 - (y // 2) + 1 else (("W" if x % 2 else "w") if y % 2 else "x")))),
    "voidreaper_leggings": icon(LEGS_M, lambda x, y: (
        "X" if y == 2 else (("W" if y % 2 else "x") if x in (3, 4) and 6 <= y <= 12 else shade(x, "1", "2", "4")))),
    "voidreaper_boots": icon(BOOT_M, lambda x, y: "W" if y in (8, 12) else "D"),
    "gravewarden_hood": art_icon([
        "................", ".......OO.......", ".....OO22OO.....", "....O222222O....",
        "...O22222223O...", "..O222OOOO233O..", "..O22OWWWWO33O..", ".O22OWWWWWbO34O.",
        ".O2OXXXwXXXbO4O.", ".O2OwqwbwqwbO4O.", ".O3OwwwbwwwkO4O.", ".O3OwkwbwkwkO4O.",
        "..O3ObbbbbkO44O.", "..O33OOOOOO444O.", "...OO444444OOO..", "................"]),
    "gravewarden_chestplate": icon(CHEST_M, lambda x, y: (
        ("W" if y % 2 else "w") if y <= 4 and (x <= 4 or x >= 11) else
        ("X" if y == 11 else (("W" if y % 2 else "k") if x - 3 == y - 5 or x - 4 == y - 5 else shade(x, "1", "2", "4"))))),
    "gravewarden_leggings": icon(LEGS_M, lambda x, y: (
        "X" if y == 2 else (("W" if y % 2 else "k") if x in (3, 12) and 6 <= y <= 11 else shade(x, "1", "2", "4")))),
    "gravewarden_boots": icon(BOOT_M, lambda x, y: "k" if y % 2 else ("W" if x in (2, 3, 4, 10, 11, 12) else "w")),
    "corsair_hat": art_icon([
        "................", "................", "......OOOO......", "..OO.OnnnnO.OO..",
        ".OGnOnnnnnnOnGO.", ".OnGGnnnnnnGGnO.", "..OnnGGGGGGnnO..", "...OOOOOOOOOO...",
        "....OffffffO....", "....OfXffXfO....", "....O222222O....", "....O212212O....",
        "....O222222O....", ".....O3223O.....", "......O33O......", ".......OO......."]),
    "corsair_vest": icon(CHEST_M, lambda x, y: (
        "G" if (x, y) in ((10, 4), (8, 8)) else ("L" if 13 - y <= x <= 14 - y else ("m" if x <= 4 or x >= 11 else "f")))),
    "corsair_sash": icon(LEGS_M, lambda x, y: (
        ("2" if (x + y) % 3 else "3") if y <= 4 else ("1" if x == 11 and y <= 9 else ("m" if y == 8 else "x")))),
    "corsair_boots": icon(BOOT_M, lambda x, y: "L" if y <= 6 else ("G" if y == 7 and x in (4, 11) else ("n" if y == 12 else "m"))),
}


def weapon_icons():
    g = Tex(16, 16)  # void glaive: point-symmetric double blade
    cells = {}
    for i in range(4, 12):
        cells[(i, 15 - i)] = "p" if i in (5, 6, 9, 10) else "x"
    for (x, y, c) in [(12, 3, "S"), (11, 2, "s"), (13, 4, "s"),
                      (13, 2, "w"), (14, 1, "W"), (15, 0, "W"), (14, 0, "S"), (13, 1, "S"), (12, 0, "s"), (13, 0, "S"), (15, 1, "s"), (14, 2, "s")]:
        cells[(x, y)] = c
        cells[(15 - x, 15 - y)] = c
    for (x, y), c in cells.items():
        g.px(x, y, c)
    sickle = art_icon([
        "......sSSSs.....", "....sSWWWWSs....", "...sWWsssbWWs...", "..sWs......sWs..",
        "..Ss........SWs.", "..s..........Ws.", ".............Ss.", "............sS..",
        "...........sq...", "..........qP....", ".........Pq.....", "........qP......",
        ".......Pq.......", "......qP........", ".....XX.........", "................"])
    cutlass = art_icon([
        "................", "..............Ws", ".............WS.", "............WSs.",
        "...........WSs..", "..........WSs...", ".........WSs....", "........WSs.....",
        ".......WSs......", "...gG.WSs.......", "...GgWSs........", "....GmG.........",
        "...lmgG.........", "..lm..Gg........", ".Gl.............", "................"])
    return {"void_glaive": g, "grave_sickle": sickle, "corsair_cutlass": cutlass}


# ───────────────────────────── 3D MODELS ─────────────────────────────
def face_uv(ox, oy, w, h, scale):
    return [ox / scale, oy / scale, (ox + w) / scale, (oy + h) / scale]


def el(frm, to, faces, rot=None, name=None):
    e = {"from": frm, "to": to, "faces": faces}
    if rot:
        e["rotation"] = rot
    if name:
        e["name"] = name
    return e


def box_faces(frm, to, region, scale, tint=None, skip=(), tex="#t"):
    """All six faces mapped 1px-per-unit from a texture region origin."""
    sx, sy, sz = (to[i] - frm[i] for i in range(3))
    ox, oy = region
    dims = {"north": (sx, sy), "south": (sx, sy), "east": (sz, sy), "west": (sz, sy), "up": (sx, sz), "down": (sx, sz)}
    out = {}
    for f, (w, h) in dims.items():
        if f in skip:
            continue
        out[f] = {"uv": face_uv(ox, oy, w, h, scale), "texture": tex}
        if tint is not None:
            out[f]["tintindex"] = tint
    return out


HEAD_DISPLAY = {"head": {"scale": [1.6, 1.6, 1.6]}}


def gravewarden_hood_3d():
    """32x32 texture: cloth (grayscale, dyed) at 0,0; steel faceplate at 16,0."""
    t = Tex(32, 32)
    t.rect((0, 0, 16, 16), cloth(90, hem=0))
    t.art((16, 0, 8, 8), [
        "WWWWWWWw",
        "WwwWWwwb",
        "XXXwwXXX",
        "wqXwwXqb",
        "wwwbbwwb",
        "wkwbbwkb",
        "wwkwwkwb",
        "bbbbbbbk",
    ])
    S = 2
    els = [
        el([3.25, 3.75, 3.5], [12.75, 12.75, 12.75], box_faces([3.25, 3.75, 3.5], [12.75, 12.75, 12.75], (0, 0), S, 1, skip=("north", "down")), name="hood"),
        el([3.0, 11.25, 2.75], [13.0, 13.0, 3.75], box_faces([3.0, 11.25, 2.75], [13.0, 13.0, 3.75], (2, 2), S, 1), name="rim_top"),
        el([3.0, 3.0, 2.75], [4.5, 11.25, 3.75], box_faces([3.0, 3.0, 2.75], [4.5, 11.25, 3.75], (4, 3), S, 1), name="rim_right"),
        el([11.5, 3.0, 2.75], [13.0, 11.25, 3.75], box_faces([11.5, 3.0, 2.75], [13.0, 11.25, 3.75], (8, 3), S, 1), name="rim_left"),
        el([4, 3.25, 3.0], [12, 11.25, 3.25], {"north": {"uv": face_uv(16, 0, 8, 8, S), "texture": "#t"}}, name="faceplate"),
        el([6, 11.5, 12.75], [10, 13.5, 14.25], box_faces([6, 11.5, 12.75], [10, 13.5, 14.25], (5, 6), S, 1), name="hood_point"),
        el([3.25, 2.25, 7], [12.75, 3.75, 12.75], box_faces([3.25, 2.25, 7], [12.75, 3.75, 12.75], (0, 8), S, 1, skip=("north",)), name="collar"),
    ]
    model = {"texture_size": [32, 32], "textures": {"t": f"{NS}:item/gravewarden_hood_3d", "particle": f"{NS}:item/gravewarden_hood_3d"},
             "elements": els, "display": HEAD_DISPLAY}
    return t, model


def corsair_hat_3d():
    """Tricorn hat + bandit bandana. Texture 32x32: felt 0,0; wall strip 0,16; bandana 16,0; swatches row 28."""
    t = Tex(32, 32)
    r = random.Random(7)
    t.rect((0, 0, 16, 16), lambda *a: r.choice("nnnnm"))
    t.rect((0, 16, 32, 4), lambda x, y, w, h: "G" if y == 0 else ("g" if y == 1 and x % 5 == 0 else r.choice("nnnm")))
    t.rect((16, 0, 16, 10), lambda x, y, w, h: "1" if (x % 4 == 1 and y % 4 == 1) or (x % 4 == 3 and y % 4 == 3) else ("3" if y == 0 else "2"))
    t.rect((0, 28, 4, 4), lambda *a: "G")
    t.rect((4, 28, 4, 4), lambda *a: "n")
    t.rect((8, 28, 4, 4), lambda x, y, w, h: "1" if x < 2 else "2")
    S = 2
    gold = {"uv": [0, 14, 1, 15], "texture": "#t"}
    Y0, Y1 = 10.5, 13.5  # brim wall height (upturned brim)

    def wall(frm, to, length, ang, origin, nm):
        f = box_faces(frm, to, (0, 16), S)
        f["up"] = gold
        for side in ("east", "west"):
            f[side]["uv"] = face_uv(0, 16, length, Y1 - Y0, S)
        return el(frm, to, f, rot={"angle": ang, "axis": "y", "origin": origin}, name=nm)
    els = [
        el([3.3, Y0, 3.3], [12.7, 14.5, 12.7], box_faces([3.3, Y0, 3.3], [12.7, 14.5, 12.7], (1, 1), S, skip=("down",)), name="crown"),
        el([2.5, Y0, 3.5], [13.5, Y0 + 0.5, 12.7], box_faces([2.5, Y0, 3.5], [13.5, Y0 + 0.5, 12.7], (2, 2), S), name="brim_floor"),
        el([5.0, Y0, 0.5], [11.0, Y0 + 0.5, 3.5], box_faces([5, Y0, 0.5], [11, Y0 + 0.5, 3.5], (2, 2), S), name="brim_floor_front"),
        # front corner: two walls meeting at a point ahead of the face
        wall([7.5, Y0, -2.0], [8.5, Y1, 5.8], 7.8, -45, [8, Y0, -2], "brim_front_right"),
        wall([7.5, Y0, -2.0], [8.5, Y1, 5.8], 7.8, 45, [8, Y0, -2], "brim_front_left"),
        # side walls flare outwards to the two back corners
        wall([2.0, Y0, 3.5], [3.0, Y1, 13.2], 9.7, -22.5, [2.5, Y0, 3.5], "brim_side_right"),
        wall([13.0, Y0, 3.5], [14.0, Y1, 13.2], 9.7, 22.5, [13.5, Y0, 3.5], "brim_side_left"),
        el([-1.3, Y0, 12.7], [17.3, Y1, 13.7], dict(box_faces([-1.3, Y0, 12.7], [17.3, Y1, 13.7], (0, 16), S), up=gold), name="brim_back"),
        el([7.25, Y1 - 1.5, -2.75], [8.75, Y1 + 0.5, -1.75], {k: gold for k in ("north", "east", "west", "up", "south", "down")}, name="brim_tip"),
    ]
    # bandana: covers nose to chin, knot and tails at the back
    bf = (16, 0)
    els += [
        el([3.4, 3.6, 3.4], [12.6, 7.1, 12.6], box_faces([3.4, 3.6, 3.4], [12.6, 7.1, 12.6], bf, S, 1, skip=("up", "down")), name="bandana"),
        el([5.0, 2.6, 3.1], [11.0, 3.6, 3.6], box_faces([5, 2.6, 3.1], [11, 3.6, 3.6], (18, 4), S, 1), name="bandana_drop1"),
        el([6.5, 1.6, 3.1], [9.5, 2.6, 3.6], box_faces([6.5, 1.6, 3.1], [9.5, 2.6, 3.6], (20, 5), S, 1), name="bandana_drop2"),
        el([7.0, 4.6, 12.6], [9.0, 6.6, 13.6], box_faces([7, 4.6, 12.6], [9, 6.6, 13.6], (22, 2), S, 1), name="knot"),
        el([7.0, 1.5, 12.9], [7.9, 4.6, 13.4], box_faces([7, 1.5, 12.9], [7.9, 4.6, 13.4], (24, 4), S, 1), name="tail1"),
        el([8.2, 2.2, 12.9], [9.1, 4.6, 13.4], box_faces([8.2, 2.2, 12.9], [9.1, 4.6, 13.4], (26, 4), S, 1), name="tail2"),
        # feather tucked in the hat band (dyed with the bandana)
        el([12.0, 12.5, 9.0], [12.8, 17.5, 11.0], box_faces([12, 12.5, 9], [12.8, 17.5, 11], (8, 28), S, 1),
           rot={"angle": -22.5, "axis": "x", "origin": [12.4, 12.5, 10]}, name="feather"),
    ]
    model = {"texture_size": [32, 32], "textures": {"t": f"{NS}:item/corsair_hat_3d", "particle": f"{NS}:item/corsair_hat_3d"},
             "elements": els, "display": HEAD_DISPLAY}
    return t, model


GLAIVE_ART = [  # 9 wide x 48 tall, drawn upright; voxelised into the 3D model
    "......W..", ".....WS..", "....WSs..", "....WSs..", "...WSs...", "...WSs...", "..WSs....", "..WSs....",
    "..WS.....", "..wSs....", "...wSs...", "....bS...", "..sSSSs..", "..tsSst..", "....x....", "....p....",
    "....x....", "....p....", "....x....", "....x....", "....x....", "....x....", "....x....", "....D....",
    "....D....", "....x....", "....x....", "....x....", "....x....", "....x....", "....p....", "....x....",
    "....p....", "....x....", "..tsSst..", "..sSSSs..", "...Sb....", "....sSw..", ".....sSw.", ".....SW..",
    "....sSW..", "....sSW..", "...sSW...", "...sSW...", "..sSW....", "..sSW....", "..SW.....", "..W......",
]


def glaive_3d():
    """Voxel glaive: one element per colour run. 16x16 swatch texture."""
    colors = sorted({c for row in GLAIVE_ART for c in row if c != "."})
    t = Tex(16, 16)
    sw = {}
    for i, c in enumerate(colors):
        x, y = (i % 8) * 2, (i // 8) * 2
        t.rect((x, y, 2, 2), lambda *a, c=c: c)
        sw[c] = [x + 0.5, y + 0.5, x + 1.5, y + 1.5]
    assert all(len(r) == 9 for r in GLAIVE_ART) and len(GLAIVE_ART) == 48
    els = []
    for row_i, row in enumerate(GLAIVE_ART):
        y1 = 32 - row_i
        x = 0
        while x < 9:
            c = row[x]
            if c == ".":
                x += 1
                continue
            x2 = x
            while x2 + 1 < 9 and row[x2 + 1] == c:
                x2 += 1
            depth = 1.5 if c in "xpD" else 1.0
            frm = [3.5 + x, y1 - 1, 8 - depth / 2]
            to = [3.5 + x2 + 1, y1, 8 + depth / 2]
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
