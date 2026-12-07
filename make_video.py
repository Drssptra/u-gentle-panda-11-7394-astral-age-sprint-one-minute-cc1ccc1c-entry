#!/usr/bin/env python3
"""Astral Age Sprint - original 80s New Age space-magic pilot, generated end to end.

Every pixel and every sample is synthesised here: nebula skies, chrome geometry,
glowing sigils and the hooded Star Pilgrim are drawn with PIL/numpy, the synth-pad
score is summed from oscillators, and ffmpeg only encodes the result.
Output: video.mp4 (720x1280, 48 s, H.264 + AAC) next to this file.
"""
import math, os, random, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS, SCENES, SCENE_S = 720, 1280, 24, 8, 6
DUR = SCENES * SCENE_S
HERE = os.path.dirname(os.path.abspath(__file__))
rng = random.Random(1984)

SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def font(path, size):
    try: return ImageFont.truetype(path, size)
    except Exception: return ImageFont.load_default()

# ---------- colour helpers ----------
def lerp(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def grad(stops):
    """Vertical gradient image from [(pos, rgb), ...]."""
    y = np.linspace(0, 1, H)[:, None]
    img = np.zeros((H, W, 3), np.float32)
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        m = (y >= p0) & (y <= p1)
        t = np.clip((y - p0) / max(p1 - p0, 1e-6), 0, 1)
        for ch in range(3):
            img[:, :, ch] = np.where(m, c0[ch] + (c1[ch] - c0[ch]) * t, img[:, :, ch])
    return Image.fromarray(img.astype(np.uint8))

def nebula(base, blobs):
    """Soft airbrushed nebula clouds: tiny random field, blurred huge, screen-blended."""
    small = np.zeros((80, 45, 3), np.float32)
    yy, xx = np.mgrid[0:80, 0:45]
    for (cx, cy, r, col, amp) in blobs:
        d2 = ((xx - cx * 45) ** 2 + (yy - cy * 80) ** 2) / (r * 45) ** 2
        g = np.exp(-d2 * 2.2) * amp
        for ch in range(3): small[:, :, ch] += g * col[ch]
    cloud = Image.fromarray(np.clip(small, 0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    cloud = cloud.filter(ImageFilter.GaussianBlur(30))
    return Image.fromarray(np.clip(np.asarray(base, np.float32) + np.asarray(cloud, np.float32), 0, 255).astype(np.uint8))

def stars(d, n=420, seed=7, ymax=1.0):
    r = random.Random(seed)
    for _ in range(n):
        x, y = r.uniform(0, W), r.uniform(0, H * ymax)
        b, s = r.randint(90, 255), r.choice([1, 1, 1, 2, 2, 3])
        tint = r.choice([(255, 255, 255), (190, 230, 255), (255, 225, 190), (255, 190, 240)])
        c = tuple(int(v * b / 255) for v in tint)
        d.ellipse([x - s, y - s, x + s, y + s], fill=c)
        if s == 3:
            d.line([x - 9, y, x + 9, y], fill=c, width=1)
            d.line([x, y - 9, x, y + 9], fill=c, width=1)

def glow(base, draw_fn, blur=14, gain=1.6):
    layer = Image.new("RGB", (W, H), (0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    arr = np.asarray(base, np.float32) + np.asarray(layer, np.float32) * gain
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))

# ---------- chrome / geometry ----------
CHROME = [(245, 250, 255), (140, 190, 225), (40, 60, 110), (200, 235, 255), (90, 60, 150), (255, 190, 230)]
def chrome_ring(d, cx, cy, r, width=26):
    for i in range(width):
        t = i / width
        c = CHROME[int(t * (len(CHROME) - 1))]
        d.ellipse([cx - r + i, cy - r + i, cx + r - i, cy + r - i], outline=c, width=2)
    d.arc([cx - r, cy - r, cx + r, cy + r], 200, 320, fill=(255, 255, 255), width=5)

def chrome_poly(d, pts, tone=0):
    """Faceted chrome polygon: fan of metallic triangles from centroid."""
    cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
    for i in range(len(pts)):
        c = CHROME[(i + tone) % len(CHROME)]
        d.polygon([pts[i], pts[(i + 1) % len(pts)], (cx, cy)], fill=c)
    d.line(pts + [pts[0]], fill=(240, 250, 255), width=3)

def crystal(d, x, y, h, wdt, col, light):
    pts = [(x, y - h), (x + wdt, y - h * 0.25), (x + wdt * 0.55, y), (x - wdt * 0.55, y), (x - wdt, y - h * 0.25)]
    d.polygon(pts, fill=col)
    d.polygon([(x, y - h), (x + wdt, y - h * 0.25), (x, y)], fill=light)
    d.line(pts + [pts[0]], fill=(255, 255, 255), width=2)
    d.line([x, y - h, x, y], fill=(255, 255, 255), width=2)

def planet(d, cx, cy, r, c_dark, c_mid, c_light, ring=True):
    for i in range(r, 0, -2):
        t = i / r
        c = lerp(c_light, c_dark, t) if t > 0.45 else lerp(c_mid, c_light, t / 0.45)
        d.ellipse([cx - i, cy - i * 0.96, cx + i, cy + i * 0.96], fill=c)
    for k in range(5):  # airbrush bands
        yy = cy - r * 0.6 + k * r * 0.3
        d.arc([cx - r * 0.92, yy - r * 0.16, cx + r * 0.92, yy + r * 0.16], 15, 165, fill=c_light, width=3)
    if ring:
        for i, c in enumerate([(255, 230, 190), (240, 170, 220), (150, 220, 255), (255, 255, 255)]):
            rr = r * (1.35 + i * 0.16)
            d.arc([cx - rr, cy - rr * 0.30, cx + rr, cy + rr * 0.30], 8, 172, fill=c, width=5)
            d.arc([cx - rr, cy - rr * 0.30, cx + rr, cy + rr * 0.30], 188, 352, fill=c, width=5)

def sigil(d, cx, cy, r, rot, col, width=4, points=7):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=width)
    d.ellipse([cx - r * 0.82, cy - r * 0.82, cx + r * 0.82, cy + r * 0.82], outline=col, width=2)
    pts = [(cx + r * 0.82 * math.cos(rot + i * 2 * math.pi / points),
            cy + r * 0.82 * math.sin(rot + i * 2 * math.pi / points)) for i in range(points)]
    order = [(i * 3) % points for i in range(points + 1)] if points == 7 else [i % points for i in range(points + 1)]
    d.line([pts[i] for i in order], fill=col, width=3)
    for i in range(24):  # rune ticks
        a = rot * -0.6 + i * math.pi / 12
        r1, r2 = r * 0.88, r * (0.97 if i % 3 else 1.04)
        d.line([cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                cx + r2 * math.cos(a), cy + r2 * math.sin(a)], fill=col, width=3)
    d.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(255, 255, 255))

def caption(img, text, sub, y=1120):
    d = ImageDraw.Draw(img)
    size = 54
    while size > 30:
        f = font(SERIF, size)
        if sum(d.textlength(ch, font=f) for ch in text) + 8 * (len(text) - 1) <= W - 56: break
        size -= 4
    fs = font(SANS, 25)
    def spaced(t, fnt, yy, col, sp=10):
        widths = [d.textlength(ch, font=fnt) for ch in t]
        total = sum(widths) + sp * (len(t) - 1); x = (W - total) / 2
        for ch, wdt in zip(t, widths):
            d.text((x + 2, yy + 3), ch, font=fnt, fill=(10, 0, 30))
            d.text((x, yy), ch, font=fnt, fill=col); x += wdt + sp
    d.line([90, y - 26, W - 90, y - 26], fill=(255, 205, 120), width=2)
    d.polygon([(W/2, y - 36), (W/2 + 12, y - 26), (W/2, y - 16), (W/2 - 12, y - 26)], fill=(255, 205, 120))
    spaced(text, f, y, (255, 240, 205), 8)
    if sub: spaced(sub, fs, y + 74, (170, 230, 255), 6)

# ---------- the Star Pilgrim (original hooded traveller) ----------
def pilgrim(height=560, cloak=(38, 16, 84), trim=(255, 196, 86), glow_col=(120, 240, 255)):
    """Transparent sprite: deep hood, shadow face, twin star-eyes, gold trim, crystal staff."""
    s = height / 560.0
    img = Image.new("RGBA", (int(430 * s), height), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = 215 * s
    # flowing cloak, layered folds
    cloak_pts = [(cx, 30*s), (cx+95*s, 120*s), (cx+120*s, 300*s), (cx+165*s, 545*s),
                 (cx+60*s, 520*s), (cx, 552*s), (cx-70*s, 518*s), (cx-165*s, 545*s),
                 (cx-118*s, 300*s), (cx-92*s, 118*s)]
    d.polygon(cloak_pts, fill=cloak + (255,))
    for k, fx in enumerate([-95, -55, -18, 22, 62, 100]):
        shade = lerp(cloak, (150, 90, 230), 0.18 + 0.1 * (k % 3))
        d.polygon([(cx + fx*s*0.35, 150*s), (cx + (fx+26)*s, 540*s), (cx + (fx-8)*s, 540*s)], fill=shade + (255,))
    # starfield woven into the cloak
    r = random.Random(11)
    for _ in range(70):
        x = cx + r.uniform(-130, 130)*s; y = r.uniform(200, 530)*s
        if abs(x - cx) < (40 + (y/s - 180) * 0.32) * s:
            d.ellipse([x-2*s, y-2*s, x+2*s, y+2*s], fill=(220, 240, 255, 220))
    # hood: outer shell, inner shadow, face void
    d.ellipse([cx-102*s, 18*s, cx+102*s, 250*s], fill=lerp(cloak, (120, 70, 200), 0.35) + (255,))
    d.ellipse([cx-84*s, 40*s, cx+84*s, 238*s], fill=cloak + (255,))
    d.ellipse([cx-60*s, 66*s, cx+60*s, 224*s], fill=(6, 2, 22, 255))
    # crescent circlet + forehead gem
    d.arc([cx-66*s, 52*s, cx+66*s, 150*s], 200, 340, fill=trim + (255,), width=max(2, int(6*s)))
    d.polygon([(cx, 66*s), (cx+13*s, 88*s), (cx, 112*s), (cx-13*s, 88*s)], fill=glow_col + (255,))
    # twin star eyes
    for ex in (-27, 27):
        x, y = cx + ex*s, 150*s
        d.ellipse([x-8*s, y-8*s, x+8*s, y+8*s], fill=(255, 255, 255, 255))
        d.line([x-17*s, y, x+17*s, y], fill=glow_col + (255,), width=max(1, int(3*s)))
        d.line([x, y-17*s, x, y+17*s], fill=glow_col + (255,), width=max(1, int(3*s)))
    # gold-trimmed collar + chest sigil medallion
    d.polygon([(cx-88*s, 228*s), (cx+88*s, 228*s), (cx+40*s, 330*s), (cx, 292*s), (cx-40*s, 330*s)],
              fill=lerp(cloak, (90, 40, 160), 0.5) + (255,))
    d.line([(cx-88*s, 228*s), (cx-40*s, 330*s), (cx, 292*s), (cx+40*s, 330*s), (cx+88*s, 228*s)],
           fill=trim + (255,), width=max(2, int(5*s)))
    sigil(d, cx, 352*s, 34*s, 0.4, trim + (255,), width=max(2, int(4*s)), points=7)
    # sash + belt crystals
    d.polygon([(cx-105*s, 430*s), (cx+105*s, 398*s), (cx+108*s, 436*s), (cx-102*s, 468*s)], fill=(150, 30, 90, 255))
    for bx in (-60, 0, 60):
        crystal(d, cx + bx*s, 452*s, 34*s, 13*s, (30, 180, 220, 255), (190, 250, 255, 255))
    # staff with orb, held to the right
    sx = cx + 168*s
    d.line([sx, 120*s, sx - 26*s, 545*s], fill=(120, 80, 40, 255), width=max(3, int(11*s)))
    d.line([sx, 120*s, sx - 26*s, 545*s], fill=trim + (255,), width=max(1, int(3*s)))
    for rr, cc in [(46, glow_col), (34, (200, 250, 255)), (20, (255, 255, 255))]:
        d.ellipse([sx-rr*s, 78*s-rr*s, sx+rr*s, 78*s+rr*s], fill=cc + (255,))
    d.arc([sx-62*s, 16*s, sx+62*s, 140*s], 210, 330, fill=trim + (255,), width=max(2, int(5*s)))
    # sleeve + hand on staff
    d.polygon([(cx+70*s, 300*s), (sx-6*s, 268*s), (sx+16*s, 322*s), (cx+96*s, 380*s)], fill=cloak + (255,))
    d.ellipse([sx-17*s, 282*s, sx+17*s, 316*s], fill=(240, 200, 160, 255))
    return img

PILGRIM = pilgrim(600)
PILGRIM_SMALL = pilgrim(330, cloak=(24, 40, 96))
PILGRIM_DARK = pilgrim(470, cloak=(14, 8, 40))

def paste(img, sprite, cx, bottom):
    img.paste(sprite, (int(cx - sprite.width / 2), int(bottom - sprite.height)), sprite)

# ---------- scene backgrounds ----------
def scene_bg(i):
    palettes = [
        ([(0, (16, 2, 48)), (0.45, (74, 10, 110)), (0.78, (190, 40, 130)), (1, (255, 140, 90))],
         [(0.25, 0.2, 0.5, (90, 30, 180), 0.9), (0.8, 0.35, 0.45, (0, 160, 200), 0.7), (0.55, 0.75, 0.5, (255, 80, 160), 0.55)]),
        ([(0, (2, 10, 52)), (0.5, (10, 60, 120)), (0.85, (0, 150, 170)), (1, (120, 230, 200))],
         [(0.7, 0.18, 0.45, (0, 120, 220), 0.8), (0.2, 0.55, 0.4, (140, 40, 200), 0.6)]),
        ([(0, (6, 26, 40)), (0.5, (8, 80, 90)), (0.85, (30, 160, 120)), (1, (190, 255, 190))],
         [(0.5, 0.15, 0.55, (0, 220, 160), 0.55), (0.15, 0.4, 0.35, (120, 60, 220), 0.6)]),
        ([(0, (26, 0, 60)), (0.55, (90, 10, 130)), (1, (230, 90, 60))],
         [(0.5, 0.4, 0.6, (200, 60, 220), 0.7), (0.85, 0.8, 0.4, (255, 140, 40), 0.6)]),
        ([(0, (10, 4, 70)), (0.5, (40, 30, 140)), (0.85, (120, 60, 190)), (1, (255, 170, 200))],
         [(0.2, 0.25, 0.45, (60, 160, 255), 0.7), (0.85, 0.55, 0.45, (255, 90, 200), 0.6)]),
        ([(0, (4, 0, 36)), (0.5, (44, 8, 96)), (0.85, (150, 30, 110)), (1, (255, 110, 70))],
         [(0.75, 0.2, 0.5, (255, 70, 140), 0.65), (0.2, 0.6, 0.45, (40, 120, 255), 0.7)]),
        ([(0, (8, 8, 44)), (0.5, (60, 20, 110)), (0.85, (190, 90, 40)), (1, (255, 200, 110))],
         [(0.5, 0.3, 0.55, (255, 150, 60), 0.6), (0.15, 0.15, 0.4, (90, 60, 220), 0.7)]),
        ([(0, (20, 4, 64)), (0.45, (110, 20, 140)), (0.8, (240, 90, 120)), (1, (255, 190, 110))],
         [(0.3, 0.25, 0.5, (255, 90, 180), 0.75), (0.8, 0.4, 0.45, (0, 190, 230), 0.7), (0.5, 0.85, 0.5, (255, 170, 70), 0.6)]),
    ]
    stops, blobs = palettes[i]
    img = nebula(grad(stops), blobs)
    d = ImageDraw.Draw(img)
    stars(d, 460, seed=100 + i)
    r = random.Random(50 + i)

    if i == 0:  # HERO: chrome ring + triangle gate, crystals, horizon grid
        chrome_ring(d, W/2, 430, 300, 30)
        chrome_poly(d, [(W/2, 120), (W/2 + 255, 640), (W/2 - 255, 640)], tone=1)
        d.polygon([(W/2, 205), (W/2 + 185, 600), (W/2 - 185, 600)], fill=(30, 6, 80))
        planet(d, 118, 190, 62, (40, 10, 90), (170, 60, 200), (255, 190, 240))
        for x, h in [(40, 300), (105, 210), (640, 330), (585, 200), (685, 180)]:
            crystal(d, x, 1080, h, 34, (24, 120, 190), (170, 240, 255))
        for k in range(9):  # synthwave horizon grid
            y = 980 + k * k * 4.2
            d.line([0, y, W, y], fill=(255, 90, 200), width=2)
        for k in range(-8, 9):
            d.line([W/2 + k * 26, 980, W/2 + k * 120, H], fill=(255, 90, 200), width=2)
    elif i == 1:  # ringed planet + chrome pyramids
        planet(d, 470, 330, 215, (16, 30, 110), (40, 140, 210), (190, 245, 255))
        planet(d, 110, 150, 44, (70, 20, 90), (220, 90, 170), (255, 215, 240), ring=False)
        chrome_poly(d, [(90, 1080), (300, 700), (510, 1080)], tone=2)
        chrome_poly(d, [(430, 1080), (590, 790), (720, 1080)], tone=4)
        d.polygon([(0, 1080), (W, 1080), (W, H), (0, H)], fill=(4, 26, 54))
        for x in range(0, W, 46):
            crystal(d, x + 20, 1150, r.randint(50, 130), 16, (20, 160, 190), (190, 255, 240))
    elif i == 2:  # crystal forest, aurora ribbons, path of light
        for k in range(4):
            pts = [(x, 150 + k * 55 + 70 * math.sin(x / 130 + k)) for x in range(-20, W + 21, 20)]
            d.line(pts, fill=[(80, 255, 190), (60, 220, 255), (190, 120, 255), (255, 150, 220)][k], width=16)
        img = img.filter(ImageFilter.GaussianBlur(2)); d = ImageDraw.Draw(img)
        for x in range(-10, W + 10, 58):
            h = r.randint(240, 560)
            crystal(d, x, 1100, h, 30, (10, 90, 110), (140, 255, 220))
        d.polygon([(300, H), (420, H), (385, 760), (335, 760)], fill=(255, 230, 160))
        d.polygon([(0, 1100), (W, 1100), (W, H), (0, H)], fill=(3, 34, 40))
        d.polygon([(285, H), (435, H), (390, 900), (330, 900)], fill=(255, 214, 130))
    elif i == 3:  # sigil gate / portal
        for rr, c in [(320, (255, 190, 90)), (272, (255, 110, 200)), (226, (120, 230, 255))]:
            d.ellipse([W/2 - rr, 470 - rr, W/2 + rr, 470 + rr], outline=c, width=10)
        d.ellipse([W/2 - 205, 265, W/2 + 205, 675], fill=(250, 240, 255))
        d.ellipse([W/2 - 205, 265, W/2 + 205, 675], outline=(255, 255, 255), width=6)
        for x, h in [(55, 420), (130, 280), (665, 440), (592, 270)]:
            chrome_poly(d, [(x - 42, 1100), (x, 1100 - h), (x + 42, 1100)], tone=x % 5)
        d.polygon([(0, 1100), (W, 1100), (W, H), (0, H)], fill=(26, 4, 44))
        for k in range(6):
            d.ellipse([W/2 - 260 + k * 18, 1060 + k * 26, W/2 + 260 - k * 18, 1120 + k * 26],
                      outline=(255, 150, 90), width=3)
    elif i == 4:  # floating chrome islands, twin moons
        planet(d, 130, 170, 70, (50, 20, 110), (150, 90, 230), (235, 215, 255), ring=False)
        planet(d, 600, 130, 48, (90, 30, 60), (240, 130, 150), (255, 225, 215), ring=False)
        for (x, y, wdt) in [(150, 560, 210), (560, 680, 240), (330, 880, 300), (110, 980, 170), (620, 1010, 180)]:
            chrome_poly(d, [(x - wdt/2, y), (x + wdt/2, y), (x + wdt*0.22, y + 90), (x, y + 190), (x - wdt*0.22, y + 90)], tone=int(x) % 5)
            crystal(d, x - wdt*0.28, y, 110, 20, (30, 170, 220), (200, 250, 255))
            crystal(d, x + wdt*0.3, y, 80, 15, (190, 60, 200), (255, 200, 245))
            for fx in range(-3, 4):  # light waterfall
                d.line([x + fx * 16, y + 6, x + fx * 20, y + 300], fill=(150, 230, 255), width=3)
    elif i == 5:  # peak under a cosmic serpent of light (drawn animated too)
        chrome_poly(d, [(60, 1120), (360, 640), (660, 1120)], tone=3)
        d.polygon([(60, 1120), (360, 640), (660, 1120)], outline=(255, 255, 255), width=3)
        d.polygon([(0, 1120), (W, 1120), (W, H), (0, H)], fill=(18, 2, 40))
        for x in range(20, W, 64):
            crystal(d, x, 1160, r.randint(60, 170), 18, (120, 40, 180), (255, 180, 240))
        planet(d, 590, 180, 84, (60, 10, 80), (220, 70, 140), (255, 200, 220))
    elif i == 6:  # eclipse temple of chrome spheres
        d.ellipse([W/2 - 190, 90, W/2 + 190, 470], fill=(255, 214, 130))
        d.ellipse([W/2 - 165, 70, W/2 + 165, 400], fill=(16, 8, 48))
        for (x, y, rr) in [(110, 620, 78), (610, 600, 92), (180, 830, 54), (545, 850, 60), (360, 560, 40)]:
            for k in range(rr, 0, -3):
                d.ellipse([x - k, y - k, x + k, y + k], fill=CHROME[min(5, int(k / rr * 6))])
            d.ellipse([x - rr*0.45, y - rr*0.6, x - rr*0.1, y - rr*0.25], fill=(255, 255, 255))
        for x in (70, 650):
            d.rectangle([x - 26, 760, x + 26, 1120], fill=(70, 50, 130))
            chrome_poly(d, [(x - 52, 760), (x, 660), (x + 52, 760)], tone=0)
        d.polygon([(0, 1120), (W, 1120), (W, H), (0, H)], fill=(30, 12, 30))
        for k in range(5):
            d.line([60 + k * 30, 1150 + k * 22, W - 60 - k * 30, 1150 + k * 22], fill=(255, 190, 100), width=3)
    else:  # FINALE dawn: big ring, rays, crystals
        for k in range(24):
            a = k * math.pi / 12
            d.polygon([(W/2, 470), (W/2 + 620 * math.cos(a), 470 + 620 * math.sin(a)),
                       (W/2 + 620 * math.cos(a + 0.09), 470 + 620 * math.sin(a + 0.09))],
                      fill=(255, 205, 130) if k % 2 else (255, 140, 190))
        img = img.filter(ImageFilter.GaussianBlur(6)); d = ImageDraw.Draw(img)
        chrome_ring(d, W/2, 470, 285, 34)
        planet(d, 105, 165, 54, (40, 10, 90), (190, 70, 210), (255, 205, 245))
        planet(d, 622, 205, 40, (20, 40, 100), (60, 180, 220), (210, 250, 255), ring=False)
        for x, h in [(35, 360), (110, 230), (685, 380), (612, 220)]:
            crystal(d, x, 1100, h, 36, (150, 40, 170), (255, 205, 250))
        d.polygon([(0, 1080), (W, 1080), (W, H), (0, H)], fill=(40, 6, 60))
    # vignette
    vig = Image.new("L", (W, H), 0); vd = ImageDraw.Draw(vig)
    vd.ellipse([-W*0.35, -H*0.18, W*1.35, H*1.12], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(120))
    black = Image.new("RGB", (W, H), (2, 0, 12))
    return Image.composite(img, black, vig)

CAPTIONS = [("ASTRAL AGE", "THE STAR PILGRIM AWAKENS"), ("THE STAR PILGRIM", "SHE WALKS THE CHROME ROAD"),
            ("CRYSTAL FOREST", "THE TREES REMEMBER STARLIGHT"), ("THE SIGIL GATE", "EVERY DOOR IS A SPELL"),
            ("ISLES OF CHROME", "THE SKY IS A SEA"), ("THE SERPENT OF DAWN", "IT KNOWS HER NAME"),
            ("ECLIPSE TEMPLE", "SHE RAISES THE STAR STAFF"), ("ASTRAL AGE", "THE PILGRIM RETURNS")]
BGS = []
for i in range(SCENES):
    bg = scene_bg(i); caption(bg, *CAPTIONS[i]); BGS.append(bg)

PARTICLES = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(14, 46), rng.uniform(1.5, 4)) for _ in range(90)]

def frame(t):
    i = min(SCENES - 1, int(t // SCENE_S)); lt = t - i * SCENE_S
    img = BGS[i].copy(); d = ImageDraw.Draw(img, "RGBA")
    bob = math.sin(t * 1.7) * 9
    # rising star-motes
    for (x, y, sp, s) in PARTICLES:
        yy = (y - t * sp) % H
        a = int(120 + 110 * math.sin(t * 2 + x))
        d.ellipse([x - s, yy - s, x + s, yy + s], fill=(255, 240, 200, max(0, a)))
    if i == 0:
        sigil(d, W/2, 430, 215, t * 0.35, (140, 245, 255), 4)
        paste(img, PILGRIM, W/2 - 18, 1065 + bob)
    elif i == 1:
        sigil(d, 470, 330, 300, -t * 0.12, (255, 220, 150), 3)
        paste(img, PILGRIM, 215, 1095 + bob)
    elif i == 2:
        x = 250 + lt * 38
        sigil(d, 360, 300, 130, t * 0.4, (170, 255, 220), 4, points=6)
        paste(img, PILGRIM_SMALL, x, 1090 + abs(math.sin(t * 3.2)) * -12)
    elif i == 3:
        sigil(d, W/2, 470, 352, t * 0.5, (255, 215, 140), 5)
        sigil(d, W/2, 470, 245, -t * 0.7, (255, 130, 220), 3, points=6)
        paste(img, PILGRIM_DARK, W/2 - 8, 1085 + bob)
    elif i == 4:
        sigil(d, 330, 640, 150, t * 0.3, (160, 235, 255), 4)
        paste(img, PILGRIM_SMALL, 330, 895 + bob)
    elif i == 5:  # serpent of light arcs over the peak
        for k in range(46):
            a = k / 45 * math.pi * 1.25 + t * 0.25
            x = W/2 + 300 * math.cos(a + 2.4); y = 400 + 215 * math.sin(a + 2.4) - k * 1.1
            rr = 26 - k * 0.42
            c = lerp((255, 230, 160), (255, 80, 190), k / 45)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=c + (235,))
            d.ellipse([x - rr*0.45, y - rr*0.45, x + rr*0.45, y + rr*0.45], fill=(255, 255, 255, 235))
        hx = W/2 + 300 * math.cos(2.4 + t * 0.25); hy = 400 + 215 * math.sin(2.4 + t * 0.25)
        d.polygon([(hx, hy - 34), (hx + 58, hy + 6), (hx, hy + 40), (hx - 30, hy)], fill=(255, 240, 200, 255))
        d.ellipse([hx + 8, hy - 12, hx + 24, hy + 4], fill=(30, 0, 60, 255))
        paste(img, PILGRIM_SMALL, 352, 760 + bob)
    elif i == 6:
        beam = 26 + 10 * math.sin(t * 4)
        d.polygon([(W/2 + 128, 560), (W/2 + 128 + beam, 560), (W/2 + 40, 300), (W/2 - 10, 300)],
                  fill=(255, 240, 190, 150))
        sigil(d, W/2, 300, 150, t * 0.45, (255, 220, 150), 4)
        paste(img, PILGRIM, W/2 - 60, 1115 + bob)
    else:
        sigil(d, W/2, 470, 240, t * 0.3, (255, 235, 180), 4)
        sigil(d, W/2, 470, 330, -t * 0.18, (150, 240, 255), 3, points=6)
        paste(img, PILGRIM, W/2 - 18, 1075 + bob)
    # gentle crossfade into next scene (never from black)
    if lt > SCENE_S - 0.45 and i < SCENES - 1:
        nxt = BGS[i + 1]
        img = Image.blend(img, nxt, (lt - (SCENE_S - 0.45)) / 0.45 * 0.85)
    return img

# ---------- original synth-pad score ----------
def score(path):
    sr = 44100; n = int(sr * DUR); t = np.arange(n) / sr
    out = np.zeros((n, 2))
    chords = [[110.0, 164.81, 261.63, 329.63], [87.31, 130.81, 220.0, 349.23],
              [98.0, 146.83, 246.94, 392.0], [110.0, 164.81, 261.63, 440.0],
              [73.42, 110.0, 220.0, 293.66], [87.31, 174.61, 261.63, 349.23],
              [98.0, 196.0, 293.66, 493.88], [110.0, 220.0, 329.63, 523.25]]
    for ci, chord in enumerate(chords):
        seg = slice(int(ci * SCENE_S * sr), int((ci + 1) * SCENE_S * sr))
        tt = t[seg] - ci * SCENE_S
        env = np.minimum(tt / 1.6, 1) * np.minimum((SCENE_S - tt) / 1.6, 1)
        env = np.clip(env, 0, 1) ** 1.5
        for fi, f in enumerate(chord):
            for det, amp in [(0.998, 0.16), (1.0, 0.22), (1.003, 0.16), (2.0, 0.05)]:
                ph = 2 * np.pi * f * det * tt + fi
                lfo = 0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * tt + fi * 1.7)
                out[seg, 0] += np.sin(ph) * amp * env * lfo
                out[seg, 1] += np.sin(ph + 0.6) * amp * env * (1.5 - lfo)
        # slow sub pulse + sparkling arp bells
        out[seg, 0] += np.sin(2 * np.pi * chord[0] / 2 * tt) * 0.20 * env
        out[seg, 1] += np.sin(2 * np.pi * chord[0] / 2 * tt) * 0.20 * env
        for k in range(12):
            f = chord[k % 4] * (4 if k % 3 == 0 else 2)
            start = int((ci * SCENE_S + k * 0.5) * sr); ln = min(int(1.1 * sr), n - start)
            tt2 = np.arange(ln) / sr
            bell = np.sin(2 * np.pi * f * tt2) * np.exp(-tt2 * 3.2) * 0.10
            bell += np.sin(2 * np.pi * f * 2.76 * tt2) * np.exp(-tt2 * 5) * 0.035
            pan = 0.3 + 0.4 * ((k * 37) % 10) / 10
            out[start:start + ln, 0] += bell * (1 - pan)
            out[start:start + ln, 1] += bell * pan
    fade = np.minimum(t / 0.8, 1) * np.minimum((DUR - t) / 2.2, 1)
    out *= np.clip(fade, 0, 1)[:, None]
    out = np.tanh(out * 1.15) * 0.82
    pcm = (out * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

def main():
    wav = os.path.join(HERE, ".score.wav"); out = os.path.join(HERE, "video.mp4")
    score(wav)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "medium",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(DUR * FPS):
        proc.stdin.write(frame(f / FPS).tobytes())
    proc.stdin.close(); proc.wait()
    os.remove(wav)
    if proc.returncode: sys.exit(proc.returncode)
    print(out)

if __name__ == "__main__":
    main()
