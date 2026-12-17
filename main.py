#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

Procedural one-frame cartoon, stdlib only, deterministic.
Writes /output/entry.png (1024x1024).
"""
import math
import os
import shutil
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
CW, CH = W * S, H * S
px = bytearray(CW * CH * 3)


def put(x, y, c):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        px[i:i + 3] = bytes(c)


def fill_rect(x0, y0, x1, y1, c):
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    x1, y1 = min(CW, int(x1)), min(CH, int(y1))
    row = bytes(c) * max(0, x1 - x0)
    for y in range(y0, y1):
        i = (y * CW + x0) * 3
        px[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, c):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        fill_rect(cx - dx, y, cx + dx, y + 1, c)


def ring(cx, cy, rx, ry, wdt, c):
    for y in range(int(cy - ry - wdt), int(cy + ry + wdt) + 1):
        for x in range(int(cx - rx - wdt), int(cx + rx + wdt) + 1):
            d = math.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
            if abs(d - 1.0) * min(rx, ry) <= wdt:
                put(x, y, c)


def poly(pts, c):
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            fill_rect(nodes[i], y, nodes[i + 1], y + 1, c)


def thick_line(x1, y1, x2, y2, wdt, c):
    steps = int(max(abs(x2 - x1), abs(y2 - y1))) + 1
    r = wdt / 2
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, r, c)


def rrect(x0, y0, x1, y1, r, c):
    fill_rect(x0 + r, y0, x1 - r, y1, c)
    fill_rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, c)


def outline_rrect(x0, y0, x1, y1, r, wdt, c):
    rrect(x0, y0, x1, y1, r, c)
    rrect(x0 + wdt, y0 + wdt, x1 - wdt, y1 - wdt, max(1, r - wdt), c)


# tiny 5x7 bitmap font for the letters we need
FONT = {
    'A': "01110 10001 10001 11111 10001 10001 10001",
    'B': "11110 10001 10001 11110 10001 10001 11110",
    'C': "01110 10001 10000 10000 10000 10001 01110",
    'D': "11100 10010 10001 10001 10001 10010 11100",
    'E': "11111 10000 10000 11110 10000 10000 11111",
    'F': "11111 10000 10000 11110 10000 10000 10000",
    'G': "01110 10001 10000 10111 10001 10001 01111",
    'H': "10001 10001 10001 11111 10001 10001 10001",
    'I': "01110 00100 00100 00100 00100 00100 01110",
    'J': "00111 00010 00010 00010 00010 10010 01100",
    'K': "10001 10010 10100 11000 10100 10010 10001",
    'L': "10000 10000 10000 10000 10000 10000 11111",
    'M': "10001 11011 10101 10101 10001 10001 10001",
    'N': "10001 11001 10101 10011 10001 10001 10001",
    'O': "01110 10001 10001 10001 10001 10001 01110",
    'P': "11110 10001 10001 11110 10000 10000 10000",
    'Q': "01110 10001 10001 10001 10101 10010 01101",
    'R': "11110 10001 10001 11110 10100 10010 10001",
    'S': "01111 10000 10000 01110 00001 00001 11110",
    'T': "11111 00100 00100 00100 00100 00100 00100",
    'U': "10001 10001 10001 10001 10001 10001 01110",
    'V': "10001 10001 10001 10001 10001 01010 00100",
    'W': "10001 10001 10001 10101 10101 11011 10001",
    'X': "10001 01010 00100 00100 00100 01010 10001",
    'Y': "10001 01010 00100 00100 00100 00100 00100",
    'Z': "11111 00001 00010 00100 01000 10000 11111",
    ';': "00000 00100 00100 00000 00100 00100 01000",
    "'": "00100 00100 01000 00000 00000 00000 00000",
    '.': "00000 00000 00000 00000 00000 00110 00110",
    '!': "00100 00100 00100 00100 00100 00000 00100",
    ' ': "00000 00000 00000 00000 00000 00000 00000",
}


def text(x, y, s, scale, c):
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[' ']).split()
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    fill_rect(cx + gx * scale, y + gy * scale,
                              cx + (gx + 1) * scale, y + (gy + 1) * scale, c)
        cx += 6 * scale
    return cx - x


def text_w(s, scale):
    return len(s) * 6 * scale - scale


# palette
WALL = (250, 231, 199)
WALL_D = (243, 214, 170)
DESK = (166, 106, 64)
DESK_D = (140, 86, 48)
MON = (52, 58, 74)
SCREEN = (198, 240, 214)
SCREEN_D = (150, 214, 180)
INK = (38, 74, 60)
KEY = (245, 245, 248)
KEY_D = (205, 208, 220)
KB = (86, 92, 112)
CAT = (244, 150, 62)
CAT_D = (214, 116, 40)
CREAM = (255, 243, 222)
PINK = (246, 150, 160)
DARK = (44, 34, 30)
WHITE = (255, 255, 255)
RED = (214, 64, 64)

u = S  # unit helper: coordinates below are in output pixels


def X(v):
    return v * u


# ---- background wall + picture frame askew
fill_rect(0, 0, CW, CH, WALL)
for i in range(0, W, 128):
    fill_rect(X(i), 0, X(i + 3), X(700), WALL_D)
# small askew sticky note, lower left wall
poly([(X(24), X(556)), (X(140), X(542)), (X(150), X(636)), (X(34), X(650))],
     (255, 224, 130))
text(X(44), X(572), "DO NOT", X(2), DARK)
text(X(36), X(598), "SIT HERE", X(2), RED)

# ---- monitor with gibberish
rrect(X(300), X(46), X(980), X(470), X(26), MON)
rrect(X(322), X(68), X(958), X(430), X(14), SCREEN)
fill_rect(X(322), X(68), X(958), X(112), SCREEN_D)
for i, cc in enumerate((RED, (250, 200, 80), (110, 200, 120))):
    ellipse(X(352 + i * 44), X(90), X(13), X(13), cc)
text(X(500), X(78), "IMPORTANT WORK.DOC", X(4), INK)
lines = [
    "DEAR BOSS,",
    "ASDFGHJKL;ASDFGHJK",
    "QWERTYUIOPQWERTYUI",
    "ZXCVBNMZXCVBNMZXCV",
    "PPPPPPPPPPPPPPPPPP",
    "SEND SNACKS. NOW.",
]
yy = 140
for ln in lines:
    text(X(352), X(yy), ln, X(5), INK)
    yy += 48
# blinking cursor block
fill_rect(X(352), X(yy - 6), X(352 + 30), X(yy + 34), INK)
# monitor stand
poly([(X(600), X(470)), (X(700), X(470)), (X(730), X(545)), (X(570), X(545))], MON)
rrect(X(520), X(540), X(780), X(568), X(12), MON)

# ---- desk
fill_rect(0, X(700), CW, CH, DESK)
fill_rect(0, X(700), CW, X(724), DESK_D)
for i in range(6):
    fill_rect(0, X(770 + i * 44), CW, X(776 + i * 44), DESK_D)

# coffee mug knocked, spill
ellipse(X(905), X(880), X(95), X(26), (120, 72, 40))
rrect(X(862), X(800), X(948), X(888), X(14), RED)
fill_rect(X(862), X(800), X(948), X(824), (240, 120, 120))
ring(X(962), X(844), X(26), X(30), X(9), RED)
text(X(884), X(838), "ME", X(4), WHITE)

# ---- keyboard (trapezoid, keys in perspective rows)
poly([(X(90), X(760)), (X(830), X(760)), (X(900), X(985)), (X(20), X(985))], KB)
rows = [(772, 40, 14), (820, 44, 14), (872, 48, 13), (928, 52, 12)]
for r_i, (ry, kh, n) in enumerate(rows):
    inset = 26 - r_i * 8
    kw = (740 + r_i * 36) / n
    for k in range(n):
        kx = 90 - inset + k * kw + 5
        pressed = (r_i == 2 and k in (5, 6)) or (r_i == 3 and k == 6)
        col = (255, 214, 120) if pressed else KEY
        rrect(X(kx), X(ry + (6 if pressed else 0)),
              X(kx + kw - 10), X(ry + kh), X(7), col)
        fill_rect(X(kx), X(ry + kh - 7), X(kx + kw - 10), X(ry + kh), KEY_D)
# spacebar
rrect(X(300), X(928), X(620), X(980), X(10), (255, 214, 120))

# ---- cat sitting ON the keyboard, center-left, huge
# tail curling around right side
for t in range(41):
    a = -0.4 + t / 40 * 2.6
    ellipse(X(560 + 190 * math.cos(a)), X(880 + 70 * math.sin(a)),
            X(34), X(30), CAT)
    if t % 8 < 3:
        ellipse(X(560 + 190 * math.cos(a)), X(880 + 70 * math.sin(a)),
                X(30), X(12), CAT_D)
# haunches + body
ellipse(X(330), X(800), X(215), X(150), CAT)
ellipse(X(395), X(660), X(185), X(210), CAT)
ellipse(X(395), X(720), X(118), X(150), CREAM)
# body stripes
for i, (sx, sy) in enumerate(((255, 580), (245, 640), (535, 580), (545, 645))):
    thick_line(X(sx), X(sy), X(sx + (36 if sx < 400 else -36)), X(sy + 16),
               X(17), CAT_D)
# back paws splayed on keys
ellipse(X(185), X(930), X(88), X(42), CAT)
ellipse(X(565), X(940), X(88), X(42), CAT)
for bx in (150, 185, 220, 530, 565, 600):
    thick_line(X(bx), X(912), X(bx), X(940), X(7), CAT_D)
# front leg planted on keys (the crime paw)
thick_line(X(490), X(700), X(560), X(895), X(74), CAT)
ellipse(X(565), X(905), X(62), X(40), CREAM)
for bx in (532, 565, 598):
    thick_line(X(bx), X(884), X(bx), X(912), X(8), CAT_D)
# other front paw raised in denial
thick_line(X(300), X(690), X(215), X(560), X(70), CAT)
ellipse(X(205), X(545), X(56), X(62), CREAM)
for bx in (178, 205, 232):
    thick_line(X(bx), X(500), X(bx), X(532), X(8), PINK)
ellipse(X(205), X(565), X(24), X(18), PINK)

# ---- head: big, innocent, looking away
ellipse(X(395), X(405), X(205), X(175), CAT)
# ears
poly([(X(235), X(330)), (X(255), X(185)), (X(370), X(265))], CAT)
poly([(X(555), X(330)), (X(535), X(185)), (X(420), X(265))], CAT)
poly([(X(262), X(305)), (X(272), X(222)), (X(335), X(268))], PINK)
poly([(X(528), X(305)), (X(518), X(222)), (X(455), X(268))], PINK)
# forehead stripes
for sx in (340, 395, 450):
    thick_line(X(sx), X(248), X(sx), X(300), X(16), CAT_D)
# muzzle
ellipse(X(395), X(490), X(105), X(72), CREAM)
# huge innocent eyes, pupils slid sideways (caught, looking away)
for ex in (315, 475):
    ellipse(X(ex), X(400), X(58), X(66), WHITE)
    ring(X(ex), X(400), X(58), X(66), X(6), DARK)
    ellipse(X(ex + 30), X(392), X(24), X(30), DARK)
    ellipse(X(ex + 38), X(380), X(9), X(11), WHITE)
# raised brows
thick_line(X(262), X(318), X(345), X(300), X(13), DARK)
thick_line(X(445), X(300), X(528), X(318), X(13), DARK)
# nose + tiny denying mouth (small o)
poly([(X(378), X(462)), (X(412), X(462)), (X(395), X(482))], PINK)
ring(X(395), X(512), X(17), X(21), X(8), DARK)
# whiskers
for wy, dy in ((470, -14), (495, 0), (520, 14)):
    thick_line(X(300), X(wy), X(180), X(wy + dy), X(6), WHITE)
    thick_line(X(490), X(wy), X(610), X(wy + dy), X(6), WHITE)
# cheek blush
ellipse(X(258), X(478), X(34), X(20), (250, 180, 150))
ellipse(X(532), X(478), X(34), X(20), (250, 180, 150))
# sweat drop of guilt
poly([(X(600), X(300)), (X(578), X(348)), (X(622), X(348))], (120, 200, 245))
ellipse(X(600), X(352), X(23), X(23), (120, 200, 245))

# flying key letters from the pressed keys
for ch, lx, ly, sc in (("A", 640, 800, 6), ("S", 705, 745, 7),
                       ("D", 760, 800, 6), ("F", 700, 665, 8),
                       (";", 790, 720, 7)):
    text(X(lx), X(ly), ch, X(sc), RED)

# ---- speech bubble, top-left over the wall
bx0, by0, bx1, by1 = 24, 28, 500, 178
poly([(X(300), X(170)), (X(368), X(170)), (X(360), X(248))], WHITE)
rrect(X(bx0), X(by0), X(bx1), X(by1), X(42), WHITE)
outline_rrect(X(bx0), X(by0), X(bx1), X(by1), X(42), X(7), DARK)
rrect(X(bx0 + 7), X(by0 + 7), X(bx1 - 7), X(by1 - 7), X(36), WHITE)
msg1, msg2 = "IT WASN'T ME.", "IT TYPED ITSELF"
text(X(262 - text_w(msg1, 6) // 2), X(52), msg1, X(6), DARK)
text(X(262 - text_w(msg2, 5) // 2), X(112), msg2, X(5), DARK)


def downscale():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((y * S + dy) * CW + x * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += px[i]
                    g += px[i + 1]
                    b += px[i + 2]
            o = (y * W + x) * 3
            n = S * S
            out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    for name in os.listdir(out_dir):
        p = os.path.join(out_dir, name)
        if os.path.isdir(p):
            shutil.rmtree(p)
        else:
            os.remove(p)
    write_png(os.path.join(out_dir, "entry.png"), downscale())


if __name__ == "__main__":
    main()
