#!/usr/bin/env python3
"""Generate Phase 4 Step 2 placeholder demo backgrounds (1920x1080 RGB)
and two stylistically consistent characters with 3 expressions each (640x960 RGBA)."""

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

BASE = Path(r"d:\Projects\Senrenbanka\SenrenBankaCustomMod\stories\demo\assets")
BG_DIR = BASE / "backgrounds"
AKANE_DIR = BASE / "characters" / "akane"
SHIORI_DIR = BASE / "characters" / "shiori"

for d in (BG_DIR, AKANE_DIR, SHIORI_DIR):
    d.mkdir(parents=True, exist_ok=True)


def make_shrine_evening() -> Path:
    w, h = 1920, 1080
    ys = np.linspace(0, 1, h)[:, None]
    xs = np.linspace(0, 1, w)[None, :]
    r = np.clip(58 + 195 * np.power(ys, 0.85) + 28 * np.exp(-((xs - 0.5) ** 2) / 0.08), 0, 255)
    g = np.clip(36 + 112 * np.power(ys, 1.3) + 46 * np.exp(-((ys - 0.60) ** 2) / 0.03) * np.exp(-((xs - 0.5) ** 2) / 0.14), 0, 255)
    b = np.clip(95 + 78 * (1 - ys) + 20 * np.sin(xs * math.pi), 0, 255)
    img = Image.fromarray(np.stack([r, g, b], axis=-1).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")

    # Sun & warm glow
    d.ellipse([750, 355, 1170, 775], fill=(255, 218, 165, 95))
    d.ellipse([835, 440, 1085, 690], fill=(255, 240, 200, 190))

    # Distant hills
    d.polygon([(0, 740), (240, 560), (540, 675), (900, 535), (1280, 645), (1650, 520), (1920, 665), (1920, 1080), (0, 1080)], fill=(62, 40, 78, 230))
    d.polygon([(0, 815), (380, 690), (770, 775), (1180, 665), (1560, 755), (1920, 705), (1920, 1080), (0, 1080)], fill=(42, 27, 56, 245))

    # Side foliage silhouettes
    for cx, cy, rad in [(120, 420, 220), (300, 520, 180), (1800, 410, 230), (1620, 520, 175)]:
        d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(38, 22, 48, 220))

    # Torii gate
    t_main = (176, 40, 44, 255)
    t_dark = (108, 22, 28, 255)
    d.rectangle([756, 465, 796, 960], fill=t_main)
    d.rectangle([1124, 465, 1164, 960], fill=t_main)
    d.rectangle([746, 935, 806, 968], fill=(55, 48, 62, 255))
    d.rectangle([1114, 935, 1174, 968], fill=(55, 48, 62, 255))
    d.rectangle([672, 540, 1248, 576], fill=t_main)
    d.polygon([(608, 430), (960, 456), (1312, 430), (1298, 476), (960, 494), (622, 476)], fill=t_dark)
    d.polygon([(632, 452), (960, 474), (1288, 452), (1280, 486), (960, 504), (640, 486)], fill=t_main)
    d.rectangle([938, 494, 982, 544], fill=t_dark)

    # Stone steps & lanterns
    d.rectangle([0, 935, 1920, 1080], fill=(35, 25, 44, 255))
    d.polygon([(830, 935), (1090, 935), (1390, 1080), (530, 1080)], fill=(78, 66, 86, 255))
    for step_y in range(955, 1080, 26):
        d.line([(530, step_y), (1390, step_y)], fill=(52, 44, 62, 210), width=3)
    for lx in (645, 1275):
        d.rectangle([lx - 18, 760, lx + 18, 940], fill=(72, 64, 78, 255))
        d.rectangle([lx - 26, 730, lx + 26, 768], fill=(92, 82, 98, 255))
        d.ellipse([lx - 42, 708, lx + 42, 792], fill=(255, 210, 120, 75))
        d.rectangle([lx - 14, 738, lx + 14, 760], fill=(255, 232, 165, 240))
        d.polygon([(lx - 34, 730), (lx, 704), (lx + 34, 730)], fill=(58, 50, 68, 255))

    # Sakura petals
    rng = np.random.default_rng(101)
    for _ in range(110):
        px = int(rng.integers(20, w - 20))
        py = int(rng.integers(20, h - 100))
        ps = int(rng.integers(6, 15))
        pa = int(rng.integers(125, 235))
        d.ellipse([px, py, px + ps, py + int(ps * 0.65)], fill=(255, 202, 224, pa))

    out = BG_DIR / "shrine_evening.png"
    img.save(out, "PNG")
    return out


def make_tea_room() -> Path:
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h), (78, 52, 38))
    d = ImageDraw.Draw(img, "RGBA")

    # Wooden back wall gradient
    for y in range(0, 720, 2):
        t = y / 720.0
        col = (int(96 - 18 * t), int(66 - 14 * t), int(44 - 10 * t), 255)
        d.rectangle([0, y, w, y + 2], fill=col)

    # Shoji sliding screen (warm glowing sunset paper)
    d.rectangle([380, 120, 1540, 680], fill=(242, 216, 168, 255))
    d.rectangle([380, 120, 1540, 680], outline=(84, 52, 32, 255), width=16)
    # Soft garden silhouette behind shoji
    d.ellipse([1040, 210, 1340, 510], fill=(238, 174, 124, 95))
    d.polygon([(400, 680), (540, 460), (610, 680)], fill=(140, 112, 82, 55))
    d.polygon([(1260, 680), (1410, 380), (1530, 680)], fill=(140, 112, 82, 60))
    # Lattice grid
    for gx in range(380, 1541, 145):
        d.rectangle([gx - 5, 120, gx + 5, 680], fill=(92, 58, 36, 255))
    for gy in range(120, 681, 112):
        d.rectangle([380, gy - 4, 1540, gy + 4], fill=(92, 58, 36, 255))
    # Hanging scroll alcove on left
    d.rectangle([100, 140, 300, 560], fill=(236, 224, 198, 255), outline=(66, 40, 26, 255), width=10)
    d.rectangle([128, 185, 272, 480], fill=(214, 196, 166, 255))
    d.ellipse([160, 250, 240, 330], fill=(195, 76, 68, 210))
    d.line([(160, 370), (240, 370)], fill=(58, 42, 34, 200), width=4)
    d.line([(170, 400), (230, 400)], fill=(58, 42, 34, 200), width=4)

    # Structural beams
    d.rectangle([0, 0, w, 120], fill=(64, 40, 26, 255))
    d.rectangle([0, 680, w, 722], fill=(72, 46, 30, 255))
    for px in (360, 1560):
        d.rectangle([px - 22, 0, px + 22, 722], fill=(68, 42, 26, 255))

    # Tatami floor
    d.rectangle([0, 722, w, h], fill=(172, 164, 112, 255))
    for ty in range(722, h, 88):
        d.line([(0, ty), (w, ty)], fill=(86, 98, 62, 210), width=8)
    for tx in (0, 640, 1280, 1920):
        d.line([(tx, 722), (tx, h)], fill=(68, 82, 52, 220), width=10)

    # Low chabudai tea table
    d.polygon([(660, 790), (1260, 790), (1340, 905), (580, 905)], fill=(120, 70, 42, 255), outline=(74, 40, 22, 255))
    d.rectangle([580, 905, 1340, 932], fill=(82, 46, 26, 255))
    d.rectangle([620, 932, 660, 1020], fill=(66, 36, 20, 255))
    d.rectangle([1260, 932, 1300, 1020], fill=(66, 36, 20, 255))

    # Teapot & two teacups
    d.ellipse([900, 760, 988, 838], fill=(64, 52, 48, 255))
    d.ellipse([922, 750, 966, 770], fill=(86, 70, 62, 255))
    d.line([(984, 796), (1016, 780)], fill=(64, 52, 48, 255), width=8)
    for cx in (790, 1100):
        d.rectangle([cx - 24, 794, cx + 24, 836], fill=(238, 232, 216, 255), outline=(140, 124, 104, 255), width=2)
        d.ellipse([cx - 24, 788, cx + 24, 804], fill=(154, 186, 98, 255))

    # Warm pendant lantern glow
    d.ellipse([780, -40, 1140, 320], fill=(255, 226, 155, 65))
    d.line([(960, 0), (960, 76)], fill=(48, 30, 20, 255), width=6)
    d.ellipse([906, 72, 1014, 178], fill=(255, 238, 188, 240), outline=(112, 78, 46, 255), width=4)

    out = BG_DIR / "tea_room.png"
    img.save(out, "PNG")
    return out


def draw_character(
    out_path: Path,
    *,
    hair_main: tuple,
    hair_dark: tuple,
    eye_col: tuple,
    outfit_main: tuple,
    outfit_accent: tuple,
    sash_col: tuple,
    expression: str,
    ornament: str,
):
    w, h = 640, 960
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Back hair silhouette
    if ornament == "sakura":
        d.polygon([(205, 220), (140, 560), (195, 765), (445, 765), (500, 560), (435, 220)], fill=hair_dark)
    else:
        d.polygon([(210, 210), (155, 520), (180, 820), (460, 820), (485, 520), (430, 210)], fill=hair_dark)

    # Hakama / kimono skirt
    d.polygon([(218, 420), (146, 936), (494, 936), (422, 420)], fill=outfit_main)
    # Subtle fold lines
    for fx in (235, 285, 355, 405):
        d.line([(fx, 540), (fx + (fx - 320) // 4, 930)], fill=(0, 0, 0, 38), width=3)

    # Upper kimono sleeves & torso
    d.polygon([(214, 356), (148, 566), (242, 594), (272, 444), (368, 444), (398, 594), (492, 566), (426, 356)], fill=outfit_accent)
    # Sash / obi
    d.rectangle([232, 508, 408, 564], fill=sash_col)
    d.rectangle([296, 516, 344, 556], fill=outfit_main)
    # Collar V & ribbon
    d.polygon([(284, 368), (320, 456), (356, 368)], fill=(255, 232, 216, 255))
    d.polygon([(280, 412), (320, 444), (288, 472)], fill=outfit_main)
    d.polygon([(360, 412), (320, 444), (352, 472)], fill=outfit_main)
    d.ellipse([308, 434, 332, 458], fill=sash_col)

    # Neck & head
    d.rectangle([294, 326, 346, 384], fill=(255, 226, 206, 255))
    d.ellipse([228, 158, 412, 348], fill=(255, 234, 216, 255))

    # Blush
    if expression == "blush":
        d.ellipse([240, 266, 294, 296], fill=(255, 118, 136, 185))
        d.ellipse([346, 266, 400, 296], fill=(255, 118, 136, 185))
        for bx in (254, 266, 278, 362, 374, 386):
            d.line([(bx, 276), (bx - 4, 286)], fill=(240, 88, 112, 200), width=2)
    else:
        d.ellipse([248, 272, 286, 292], fill=(255, 165, 178, 115))
        d.ellipse([354, 272, 392, 292], fill=(255, 165, 178, 115))

    # Eyes & brows & mouth by expression
    if expression == "smile":
        # Happy curved closed-smile eyes
        d.arc([258, 240, 300, 274], start=190, end=350, fill=hair_dark, width=6)
        d.arc([340, 240, 382, 274], start=190, end=350, fill=hair_dark, width=6)
        d.line([(262, 224), (296, 218)], fill=hair_dark, width=4)
        d.line([(344, 218), (378, 224)], fill=hair_dark, width=4)
        d.chord([294, 284, 346, 326], start=0, end=180, fill=(228, 112, 122, 255), outline=hair_dark, width=3)
    elif expression == "surprised":
        # Wide open eyes & raised brows & small O mouth
        d.ellipse([258, 228, 302, 280], fill=(255, 255, 255, 255), outline=hair_dark, width=4)
        d.ellipse([338, 228, 382, 280], fill=(255, 255, 255, 255), outline=hair_dark, width=4)
        d.ellipse([270, 242, 292, 266], fill=eye_col)
        d.ellipse([350, 242, 372, 266], fill=eye_col)
        d.ellipse([275, 244, 283, 252], fill=(255, 255, 255, 255))
        d.ellipse([355, 244, 363, 252], fill=(255, 255, 255, 255))
        d.arc([258, 206, 298, 226], start=190, end=350, fill=hair_dark, width=4)
        d.arc([342, 206, 382, 226], start=190, end=350, fill=hair_dark, width=4)
        d.ellipse([306, 292, 334, 324], fill=(226, 108, 118, 255), outline=hair_dark, width=3)
    elif expression == "blush":
        # Slightly narrowed shy eyes & wavy smile
        d.ellipse([262, 242, 298, 274], fill=eye_col)
        d.ellipse([342, 242, 378, 274], fill=eye_col)
        d.ellipse([272, 246, 284, 258], fill=(255, 255, 255, 245))
        d.ellipse([352, 246, 364, 258], fill=(255, 255, 255, 245))
        d.line([(260, 224), (298, 232)], fill=hair_dark, width=4)
        d.line([(342, 232), (380, 224)], fill=hair_dark, width=4)
        d.arc([304, 296, 336, 314], start=15, end=165, fill=(185, 82, 92, 255), width=4)
    else:
        # Normal gentle open eyes
        d.ellipse([260, 234, 298, 276], fill=eye_col)
        d.ellipse([342, 234, 380, 276], fill=eye_col)
        d.ellipse([270, 240, 284, 254], fill=(255, 255, 255, 245))
        d.ellipse([352, 240, 366, 254], fill=(255, 255, 255, 245))
        d.line([(262, 222), (296, 220)], fill=hair_dark, width=4)
        d.line([(344, 220), (378, 222)], fill=hair_dark, width=4)
        d.arc([298, 290, 342, 316], start=15, end=165, fill=(180, 82, 92, 255), width=4)

    # Hair crown & bangs
    d.pieslice([202, 118, 438, 308], start=180, end=360, fill=hair_main)
    d.polygon([
        (212, 220), (248, 254), (274, 206), (312, 248),
        (348, 206), (382, 246), (424, 212), (414, 168), (226, 168)
    ], fill=hair_main)

    # Hair ornament
    if ornament == "sakura":
        for ang in range(0, 360, 72):
            rad = math.radians(ang)
            ox = 398 + int(17 * math.cos(rad))
            oy = 186 + int(17 * math.sin(rad))
            d.ellipse([ox - 10, oy - 10, ox + 10, oy + 10], fill=(255, 190, 214, 255))
        d.ellipse([390, 178, 406, 194], fill=(255, 234, 118, 255))
    else:
        # Ribbon hair clip
        d.polygon([(206, 180), (246, 196), (224, 222)], fill=(92, 168, 228, 255))
        d.polygon([(268, 174), (246, 196), (264, 220)], fill=(92, 168, 228, 255))
        d.ellipse([236, 188, 256, 208], fill=(242, 220, 140, 255))

    img.save(out_path, "PNG")


def verify_all():
    bgs = [BG_DIR / "shrine_evening.png", BG_DIR / "tea_room.png"]
    for p in bgs:
        im = Image.open(p)
        assert im.size == (1920, 1080) and im.mode == "RGB", f"Bad BG {p}: {im.size} {im.mode}"
        print(f"OK BG: {p.name} {im.size} {im.mode}")

    chars = list(AKANE_DIR.glob("*.png")) + list(SHIORI_DIR.glob("*.png"))
    assert len(chars) == 6
    for p in sorted(chars):
        im = Image.open(p)
        assert im.size == (640, 960) and im.mode == "RGBA", f"Bad CHAR {p}: {im.size} {im.mode}"
        for pt in [(0, 0), (639, 0), (0, 959), (639, 959)]:
            assert im.getpixel(pt)[3] == 0, f"Corner {pt} not transparent in {p}"
        print(f"OK CHAR: {p.relative_to(BASE)} {im.size} {im.mode} (corners alpha=0)")


def main():
    make_shrine_evening()
    make_tea_room()

    # Akane: crimson shrine maiden motif with dark plum hair & sakura ornament
    akane_cfg = dict(
        hair_main=(78, 46, 72, 255),
        hair_dark=(52, 28, 52, 255),
        eye_col=(168, 54, 72, 255),
        outfit_main=(196, 52, 68, 255),
        outfit_accent=(248, 242, 244, 255),
        sash_col=(240, 192, 92, 255),
        ornament="sakura",
    )
    for expr in ("normal", "smile", "surprised"):
        draw_character(AKANE_DIR / f"{expr}.png", expression=expr, **akane_cfg)

    # Shiori: indigo/cream kimono motif with chestnut hair & blue ribbon
    shiori_cfg = dict(
        hair_main=(62, 54, 88, 255),
        hair_dark=(40, 34, 62, 255),
        eye_col=(58, 108, 172, 255),
        outfit_main=(56, 86, 148, 255),
        outfit_accent=(244, 240, 232, 255),
        sash_col=(228, 148, 168, 255),
        ornament="ribbon",
    )
    for expr in ("normal", "smile", "blush"):
        draw_character(SHIORI_DIR / f"{expr}.png", expression=expr, **shiori_cfg)

    verify_all()


if __name__ == "__main__":
    main()
