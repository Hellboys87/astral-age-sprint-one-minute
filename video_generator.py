#!/usr/bin/env python3
"""Astral Age Sprint — procedural 60 s vertical video (1080x1920, 30 fps).

Hand-written procedural renderer: every frame is drawn with PIL from
primitives (ellipses, polygons, arcs, radial glows). No external assets.
8 shots x 7.5 s, 12 fps source (720 frames), upscaled to 1080x1920 by ffmpeg.
"""
import math
import os
import random
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter

W, H = 540, 960          # working canvas; ffmpeg scales to 1080x1920
FPS = 12
DUR = 60
NFRAMES = FPS * DUR
FRAMES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frames")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video.mp4")

# ---------------------------------------------------------------- palette
DEEP   = (16, 6, 38)
PURPLE = (88, 28, 135)
MAGENTA = (214, 51, 132)
PINK   = (255, 110, 180)
TEAL   = (45, 212, 191)
CYAN   = (120, 220, 255)
GOLD   = (255, 196, 84)
AMBER  = (255, 150, 60)
WHITE  = (255, 245, 250)
SILH   = (10, 5, 24)

# ---------------------------------------------------------------- helpers
def radial_glow(size, color, core=(255, 255, 255)):
    """Soft radial glow sprite, RGBA."""
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    px = img.load()
    cx = cy = s / 2.0
    for y in range(s):
        for x in range(s):
            d = math.hypot(x - cx, y - cy) / (s / 2.0)
            if d >= 1.0:
                continue
            a = (1.0 - d) ** 2.2
            # smooth blend from white core to the glow colour (no hard edge)
            k = (d - 0.12) / 0.30
            k = 0.0 if k < 0.0 else (1.0 if k > 1.0 else k)
            k = k * k * (3 - 2 * k)
            r = int(core[0] + (color[0] - core[0]) * k)
            g = int(core[1] + (color[1] - core[1]) * k)
            b = int(core[2] + (color[2] - core[2]) * k)
            px[x, y] = (r, g, b, int(255 * a))
    return img


def paste_glow(base, glow, cx, cy, scale=1.0, alpha=255):
    w, h = glow.size
    nw, nh = max(2, int(w * scale)), max(2, int(h * scale))
    g = glow.resize((nw, nh), Image.BILINEAR)
    if alpha < 255:
        a = g.split()[3].point(lambda v: v * alpha // 255)
        g.putalpha(a)
    base.alpha_composite(g, (int(cx - nw / 2), int(cy - nh / 2)))


def nebula(seed, blobs):
    """Soft cloudy nebula background on a small canvas, blurred and scaled up."""
    rng = random.Random(seed)
    small = Image.new("RGB", (135, 240), DEEP)
    ov = Image.new("RGBA", (135, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for color, count, rmin, rmax, amin, amax in blobs:
        for _ in range(count):
            x = rng.uniform(0, 135)
            y = rng.uniform(0, 240)
            r = rng.uniform(rmin, rmax)
            a = rng.randint(amin, amax)
            d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7],
                      fill=color + (a,))
    small = Image.alpha_composite(small.convert("RGBA"), ov)
    small = small.filter(ImageFilter.GaussianBlur(6))
    return small.resize((W, H), Image.BILINEAR).convert("RGBA")


def starfield(seed, n=140):
    rng = random.Random(seed)
    stars = []
    for _ in range(n):
        stars.append((rng.uniform(0, W), rng.uniform(0, H),
                      rng.uniform(0.6, 2.2), rng.uniform(0, 6.28),
                      rng.choice([WHITE, CYAN, GOLD, PINK])))
    return stars


def draw_stars(img, stars, t, drift=0.0, twinkle=True):
    d = ImageDraw.Draw(img)
    for x, y, r, ph, col in stars:
        yy = (y + drift * t) % H
        a = 1.0
        if twinkle:
            a = 0.55 + 0.45 * math.sin(t * 2.0 + ph)
        v = int(255 * a)
        d.ellipse([x - r, yy - r, x + r, yy + r], fill=col + (v,))
        if r > 1.6 and a > 0.8:
            d.line([x - r * 2.4, yy, x + r * 2.4, yy], fill=col + (int(120 * a),), width=1)
            d.line([x, yy - r * 2.4, x, yy + r * 2.4], fill=col + (int(120 * a),), width=1)


def draw_traveller(img, cx, base_y, s, rim=TEAL, bob=0.0, reach=False,
                 rim_width=2):
    """Hooded traveller silhouette, drawn from polygons/ellipses."""
    d = ImageDraw.Draw(img)
    y = base_y + bob
    # cloak: wide flowing robe
    cloak = [(cx - 31 * s, y), (cx - 18 * s, y - 118 * s),
             (cx - 7 * s, y - 132 * s), (cx + 7 * s, y - 132 * s),
             (cx + 18 * s, y - 118 * s), (cx + 31 * s, y),
             (cx + 14 * s, y - 4 * s), (cx, y - 8 * s),
             (cx - 14 * s, y - 4 * s)]
    d.polygon(cloak, fill=SILH + (255,))
    # hood: pointed cowl
    hood = [(cx - 16 * s, y - 128 * s), (cx - 13 * s, y - 158 * s),
            (cx, y - 176 * s), (cx + 13 * s, y - 158 * s),
            (cx + 16 * s, y - 128 * s), (cx + 7 * s, y - 136 * s),
            (cx, y - 138 * s), (cx - 7 * s, y - 136 * s)]
    d.polygon(hood, fill=SILH + (255,))
    # face shadow with two faint glowing eyes
    d.ellipse([cx - 7 * s, y - 152 * s, cx + 7 * s, y - 138 * s],
              fill=(4, 2, 12, 255))
    d.ellipse([cx - 4.5 * s, y - 148 * s, cx - 1 * s, y - 144.5 * s],
              fill=(150, 240, 255, 220))
    d.ellipse([cx + 1 * s, y - 148 * s, cx + 4.5 * s, y - 144.5 * s],
              fill=(150, 240, 255, 220))
    # rim light along the cloak edge
    d.line([(cx - 18 * s, y - 118 * s), (cx - 31 * s, y)], fill=rim + (200,), width=rim_width)
    d.line([(cx + 18 * s, y - 118 * s), (cx + 31 * s, y)], fill=rim + (160,), width=rim_width)
    d.line([(cx - 13 * s, y - 158 * s), (cx, y - 176 * s),
            (cx + 13 * s, y - 158 * s)], fill=rim + (220,), width=rim_width)
    # staff with glowing tip
    sx = cx + 30 * s
    d.line([sx, y - 6 * s, sx + 4 * s, y - 168 * s], fill=(40, 28, 60, 255), width=3)
    d.ellipse([sx - 3 * s, y - 178 * s, sx + 11 * s, y - 166 * s],
              fill=GOLD + (255,))
    if reach:
        # raised arm reaching toward the light
        d.line([cx + 12 * s, y - 112 * s, cx + 46 * s, y - 150 * s],
               fill=SILH + (255,), width=7)
        d.line([cx + 12 * s, y - 112 * s, cx + 46 * s, y - 150 * s],
               fill=rim + (180,), width=2)


def draw_sigil(img, cx, cy, r, rot, color=GOLD, alpha=255, spokes=8):
    """Glowing chrome sigil: concentric rings, radial spokes, orbiting runes."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for rr, wdt in ((r, 3), (r * 0.72, 2), (r * 0.45, 2)):
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                  outline=color + (alpha,), width=wdt)
    for k in range(spokes):
        a = rot + k * 2 * math.pi / spokes
        x1 = cx + math.cos(a) * r * 0.45
        y1 = cy + math.sin(a) * r * 0.45
        x2 = cx + math.cos(a) * r
        y2 = cy + math.sin(a) * r
        d.line([x1, y1, x2, y2], fill=color + (alpha,), width=2)
    # inner star polygon
    pts = []
    for k in range(5):
        a = rot * 1.5 - math.pi / 2 + k * 2 * math.pi / 5
        pts.append((cx + math.cos(a) * r * 0.45, cy + math.sin(a) * r * 0.45))
        a2 = a + math.pi / 5
        pts.append((cx + math.cos(a2) * r * 0.18, cy + math.sin(a2) * r * 0.18))
    d.polygon(pts, outline=color + (alpha,), width=2)
    # orbiting rune dots
    for k in range(6):
        a = -rot * 2 + k * math.pi / 3
        x = cx + math.cos(a) * r * 1.18
        y = cy + math.sin(a) * r * 1.18
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=color + (alpha,))
    img.alpha_composite(ov.filter(ImageFilter.GaussianBlur(0.6)))


def chrome_ring(img, cx, cy, rx, ry, tilt, color, alpha=200):
    """A chrome geometric ring (ellipse outline with a bright highlight arc)."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
              outline=color + (alpha,), width=4)
    d.arc([cx - rx, cy - ry, cx + rx, cy + ry],
          start=200 + tilt, end=320 + tilt, fill=(255, 255, 255, 230), width=5)
    img.alpha_composite(ov)


# ---------------------------------------------------------------- shot setups
GLOW_PINK = radial_glow(220, MAGENTA)
GLOW_TEAL = radial_glow(220, TEAL)
GLOW_GOLD = radial_glow(220, GOLD)
GLOW_PURPLE = radial_glow(240, PURPLE)
GLOW_WHITE = radial_glow(200, (200, 220, 255), core=(255, 255, 255))

BG1 = nebula(11, [(PURPLE, 14, 18, 46, 40, 90), (MAGENTA, 10, 12, 34, 35, 80),
                   (TEAL, 6, 10, 26, 25, 55)])
BG2 = nebula(22, [(PURPLE, 12, 16, 40, 40, 85), (TEAL, 12, 14, 36, 35, 80),
                   ((20, 60, 90), 8, 12, 30, 30, 60)])
BG3 = nebula(33, [((30, 8, 70), 12, 16, 44, 40, 90), (MAGENTA, 10, 12, 32, 30, 70),
                   (GOLD, 6, 8, 20, 25, 55)])
BG4 = nebula(44, [((12, 10, 50), 12, 16, 42, 40, 90), (PURPLE, 10, 12, 34, 30, 75),
                   (TEAL, 8, 10, 26, 25, 60)])
BG5 = nebula(55, [((40, 10, 80), 12, 16, 44, 40, 90), (MAGENTA, 10, 12, 34, 30, 70),
                   (TEAL, 8, 10, 28, 25, 60)])
BG6 = nebula(66, [((24, 8, 64), 12, 16, 42, 40, 90), (PURPLE, 10, 12, 34, 30, 75),
                   (GOLD, 8, 8, 22, 25, 55)])
BG7 = nebula(77, [(MAGENTA, 12, 16, 44, 40, 90), (PURPLE, 12, 16, 40, 40, 85),
                   (TEAL, 10, 12, 32, 30, 70)])
BG8 = nebula(88, [(MAGENTA, 12, 16, 42, 40, 85), (AMBER, 12, 14, 38, 35, 80),
                   (GOLD, 10, 10, 30, 30, 65), (PURPLE, 6, 12, 30, 25, 50)])

STARS = {i: starfield(100 + i, 150) for i in range(8)}


def shot1(img, p, t):
    img.alpha_composite(BG1)
    draw_stars(img, STARS[0], t, drift=2.0)
    # sigil rising from behind the traveller — enlarged and brighter so the
    # opening shot hooks immediately instead of whispering
    sy = H * 0.62 - p * H * 0.30
    sa = int(110 + 145 * min(1.0, p * 2))
    paste_glow(img, GLOW_GOLD, W * 0.5, sy, scale=1.6, alpha=sa)
    paste_glow(img, GLOW_PINK, W * 0.5, sy, scale=2.5, alpha=int(sa * 0.5))
    draw_sigil(img, W * 0.5, sy, 86, t * 0.25, color=GOLD, alpha=sa)
    # teal backlight halo so the traveller reads against the dark ground
    paste_glow(img, GLOW_TEAL, W * 0.5, H * 0.76, scale=1.1, alpha=120)
    draw_traveller(img, W * 0.5, H * 0.86, 1.15, rim=TEAL,
                   bob=math.sin(t * 1.4) * 2, rim_width=4)
    # ground haze
    d = ImageDraw.Draw(img)
    d.rectangle([0, H * 0.86, W, H], fill=(8, 4, 20, 140))


def shot2(img, p, t):
    img.alpha_composite(BG2)
    draw_stars(img, STARS[1], t, drift=6.0)
    paste_glow(img, GLOW_TEAL, W * 0.30, H * 0.30, scale=1.4, alpha=140)
    paste_glow(img, GLOW_PURPLE, W * 0.72, H * 0.62, scale=1.5, alpha=140)
    chrome_ring(img, W * 0.5, H * 0.42, 190 + 20 * math.sin(t * 0.5),
                62 + 8 * math.sin(t * 0.5), t * 12, (200, 220, 255))
    chrome_ring(img, W * 0.5, H * 0.42, 140, 46, -t * 18, GOLD)
    chrome_ring(img, W * 0.5, H * 0.42, 90, 30, t * 24, TEAL)
    # small orbiting chrome shard
    a = t * 0.6
    x = W * 0.5 + math.cos(a) * 190
    y = H * 0.42 + math.sin(a) * 62
    d = ImageDraw.Draw(img)
    d.polygon([(x, y - 12), (x + 9, y + 8), (x - 9, y + 8)], fill=(230, 240, 255, 230))


def shot3(img, p, t):
    img.alpha_composite(BG3)
    draw_stars(img, STARS[2], t, drift=3.0)
    cx, cy = W * 0.5, H * 0.44
    pulse = 1.0 + 0.08 * math.sin(t * 2.2)
    paste_glow(img, GLOW_GOLD, cx, cy, scale=2.0 * pulse, alpha=170)
    paste_glow(img, GLOW_WHITE, cx, cy, scale=0.9 * pulse, alpha=200)
    draw_sigil(img, cx, cy, 150 * pulse, t * 0.35, color=GOLD, alpha=235, spokes=12)
    draw_sigil(img, cx, cy, 95 * pulse, -t * 0.5, color=PINK, alpha=200, spokes=8)
    # light rays
    d = ImageDraw.Draw(img)
    for k in range(12):
        a = t * 0.15 + k * math.pi / 6
        x2 = cx + math.cos(a) * 260
        y2 = cy + math.sin(a) * 260
        d.line([cx, cy, x2, y2], fill=GOLD + (28,), width=3)


def shot4(img, p, t):
    img.alpha_composite(BG4)
    # perspective corridor: converging lines to a bright vanishing point
    cx, cy = W * 0.5, H * 0.40
    d = ImageDraw.Draw(img)
    for k in range(-5, 6):
        x0 = W * 0.5 + k * W * 0.16
        d.line([x0, H, cx + k * 14, cy], fill=TEAL + (70,), width=3)
    for k in range(1, 7):
        yy = cy + (H - cy) * (k / 6.0) ** 1.6
        d.line([W * 0.5 - (yy - cy) * 0.9, yy, W * 0.5 + (yy - cy) * 0.9, yy],
               fill=PURPLE + (60,), width=2)
    draw_stars(img, STARS[3], t, drift=26.0)
    paste_glow(img, GLOW_WHITE, cx, cy, scale=1.5, alpha=220)
    paste_glow(img, GLOW_TEAL, cx, cy, scale=2.4, alpha=130)
    # traveller walking toward the light, growing as p advances
    s = 0.62 + 0.5 * p
    draw_traveller(img, W * 0.5, H * (0.88 - 0.10 * p), s, rim=CYAN,
                   bob=math.sin(t * 6) * 2.5)


def shot5(img, p, t):
    img.alpha_composite(BG5)
    draw_stars(img, STARS[4], t, drift=2.0)
    # twin moons
    paste_glow(img, GLOW_WHITE, W * 0.24, H * 0.20, scale=0.9, alpha=200)
    paste_glow(img, GLOW_PINK, W * 0.78, H * 0.14, scale=0.8, alpha=190)
    d = ImageDraw.Draw(img)
    d.ellipse([W * 0.24 - 34, H * 0.20 - 34, W * 0.24 + 34, H * 0.20 + 34],
              fill=(240, 244, 255, 255))
    d.ellipse([W * 0.78 - 26, H * 0.14 - 26, W * 0.78 + 26, H * 0.14 + 26],
              fill=(255, 190, 210, 255))
    # chrome crystal city: faceted pyramids
    base = H * 0.88
    for (cx, wdt, hgt, col) in [(90, 150, 300, TEAL), (210, 190, 420, PURPLE),
                                (330, 170, 360, MAGENTA), (450, 150, 280, CYAN)]:
        apex = (cx, base - hgt - 10 * math.sin(t + cx))
        d.polygon([(cx - wdt / 2, base), apex, (cx + wdt / 2, base)],
                  fill=tuple(c // 3 for c in col) + (255,))
        d.polygon([(cx - wdt / 2, base), apex, (cx, base)],
                  fill=col + (235,))
        d.line([(cx - wdt / 2, base), apex, (cx + wdt / 2, base)],
               fill=(255, 255, 255, 160), width=2)
        # glowing apex
        paste_glow(img, GLOW_WHITE, cx, base - hgt, scale=0.28, alpha=200)
    d.rectangle([0, base, W, H], fill=(8, 4, 20, 160))
    # slow pan shimmer: a travelling light band
    bx = (p * 1.4 - 0.2) * W
    d.line([bx, base, bx + 60, H * 0.55], fill=GOLD + (60,), width=8)


def shot6(img, p, t):
    img.alpha_composite(BG6)
    draw_stars(img, STARS[5], t, drift=3.0)
    cx, cy = W * 0.66, H * 0.34
    pulse = 1.0 + 0.06 * math.sin(t * 2.6)
    paste_glow(img, GLOW_GOLD, cx, cy, scale=2.2 * pulse, alpha=200)
    paste_glow(img, GLOW_WHITE, cx, cy, scale=1.1 * pulse, alpha=230)
    d = ImageDraw.Draw(img)
    d.ellipse([cx - 74 * pulse, cy - 74 * pulse, cx + 74 * pulse, cy + 74 * pulse],
              fill=(255, 250, 230, 255))
    d.ellipse([cx - 74 * pulse, cy - 74 * pulse, cx + 74 * pulse, cy + 74 * pulse],
              outline=GOLD + (255,), width=3)
    # orbiting sigils
    for k in range(3):
        a = t * 0.9 + k * 2 * math.pi / 3
        ox = cx + math.cos(a) * 150
        oy = cy + math.sin(a) * 95
        draw_sigil(img, ox, oy, 26, t * 0.8, color=TEAL, alpha=210, spokes=6)
    # traveller reaching toward the orb
    draw_traveller(img, W * 0.30, H * 0.88, 0.95, rim=GOLD,
                   bob=math.sin(t * 1.4) * 2, reach=True)
    d.rectangle([0, H * 0.88, W, H], fill=(8, 4, 20, 140))


def shot7(img, p, t):
    img.alpha_composite(BG7)
    # swirling vortex: rotating spiral arcs
    cx, cy = W * 0.5, H * 0.44
    d = ImageDraw.Draw(img)
    for k in range(9):
        r = 30 + k * 26
        a0 = t * (0.9 - k * 0.05) + k * 0.5
        col = [MAGENTA, PURPLE, TEAL, GOLD, PINK][k % 5]
        d.arc([cx - r, cy - r * 0.62, cx + r, cy + r * 0.62],
              start=math.degrees(a0), end=math.degrees(a0) + 200,
              fill=col + (200,), width=7)
    draw_stars(img, STARS[6], t, drift=10.0)
    paste_glow(img, GLOW_WHITE, cx, cy, scale=1.3, alpha=175)
    paste_glow(img, GLOW_PINK, cx, cy, scale=2.2, alpha=140)
    # chrome geometry: rotating triangles
    for k in range(3):
        a = t * 0.5 + k * 2 * math.pi / 3
        r = 190
        pts = []
        for j in range(3):
            aa = a + j * 2 * math.pi / 3
            pts.append((cx + math.cos(aa) * r, cy + math.sin(aa) * r * 0.62))
        d.polygon(pts, outline=(220, 235, 255, 210), width=3)
    # central sigil
    draw_sigil(img, cx, cy, 70, -t * 0.6, color=WHITE, alpha=230, spokes=8)


def shot8(img, p, t):
    img.alpha_composite(BG8)
    draw_stars(img, STARS[7], t, drift=2.0)
    # dawn horizon glow
    paste_glow(img, GLOW_GOLD, W * 0.5, H * 0.72, scale=2.2, alpha=170)
    paste_glow(img, GLOW_PINK, W * 0.5, H * 0.30, scale=1.5, alpha=130)
    # rising sun disc
    d = ImageDraw.Draw(img)
    sy = H * 0.62 - p * H * 0.10
    d.ellipse([W * 0.5 - 52, sy - 52, W * 0.5 + 52, sy + 52],
              fill=(255, 220, 140, 255))
    d.ellipse([W * 0.5 - 52, sy - 52, W * 0.5 + 52, sy + 52],
              outline=(255, 255, 255, 220), width=3)
    # sigil above, calm now
    draw_sigil(img, W * 0.5, H * 0.24, 54, t * 0.15, color=GOLD, alpha=220, spokes=8)
    # the traveller, remembered — same silhouette, dawn rim light
    draw_traveller(img, W * 0.5, H * 0.86, 1.0, rim=GOLD,
                   bob=math.sin(t * 1.2) * 2)
    d.rectangle([0, H * 0.86, W, H], fill=(10, 5, 22, 140))


SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8]
SHOT_LEN = DUR / 8.0


def render_frame(i):
    t = i / FPS
    shot_idx = min(7, int(t // SHOT_LEN))
    p = (t - shot_idx * SHOT_LEN) / SHOT_LEN
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    SHOTS[shot_idx](img, p, t)
    return img.convert("RGB")


def main():
    os.makedirs(FRAMES_DIR, exist_ok=True)
    import time
    t0 = time.time()
    for i in range(NFRAMES):
        img = render_frame(i)
        img.save(os.path.join(FRAMES_DIR, "f%04d.jpg" % i), quality=92)
        if i % 60 == 0:
            print(f"frame {i}/{NFRAMES}  {time.time() - t0:.1f}s", flush=True)
    print(f"rendered {NFRAMES} frames in {time.time() - t0:.1f}s", flush=True)

    # --- synth-pad audio: layered sines with slow tremolo, 60 s ---
    filt = (
        "[0:a][1:a][2:a][3:a]amix=inputs=4:normalize=0,"
        "tremolo=f=0.1:d=0.35,tremolo=f=0.16:d=0.25,"
        "lowpass=f=2400,volume=0.5,afade=t=in:st=0:d=3,afade=t=out:st=57:d=3[aout]"
    )
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "sine=frequency=110:duration=60",
        "-f", "lavfi", "-i", "sine=frequency=164.81:duration=60",
        "-f", "lavfi", "-i", "sine=frequency=220:duration=60",
        "-f", "lavfi", "-i", "sine=frequency=329.63:duration=60",
        "-filter_complex", filt,
        "-map", "[aout]", "-t", "60", "-c:a", "aac", "-b:a", "128k",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "pad.m4a"),
    ]
    subprocess.run(cmd, check=True)

    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-framerate", str(FPS), "-i", os.path.join(FRAMES_DIR, "f%04d.jpg"),
        "-i", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pad.m4a"),
        "-vf", "scale=1080:1920",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
        "-c:a", "aac", "-b:a", "128k", "-shortest",
        "-movflags", "+faststart", OUT,
    ]
    subprocess.run(cmd, check=True)
    print("wrote", OUT, flush=True)


if __name__ == "__main__":
    main()
