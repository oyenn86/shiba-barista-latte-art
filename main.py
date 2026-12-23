#!/usr/bin/env python3
"""Original procedural picture: a focused Shiba Inu barista pouring latte art.

Pure standard library. Draws at 2x and box-downsamples to a 1024x1024 PNG
written to /output/entry.png (or ./entry.png when /output is unavailable).
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024
CW = W * SS
px = bytearray(CW * CW * 3)


def C(hexs):
    return tuple(int(hexs[i:i + 2], 16) for i in (0, 2, 4))


def blend_span(y, x0, x1, col, alpha=255):
    if y < 0 or y >= CW:
        return
    x0 = max(0, x0); x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    base = (y * CW + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        px[base:base + n * 3] = bytes(col) * n
    else:
        a = alpha / 255.0
        for i in range(base, base + n * 3, 3):
            px[i] = int(px[i] * (1 - a) + col[0] * a)
            px[i + 1] = int(px[i + 1] * (1 - a) + col[1] * a)
            px[i + 2] = int(px[i + 2] * (1 - a) + col[2] * a)


def rect(x, y, w, h, col, alpha=255):
    for yy in range(int(y * SS), int((y + h) * SS)):
        blend_span(yy, int(x * SS), int((x + w) * SS) - 1, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=255):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        t = ((yy / SS) - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        blend_span(yy, int((cx - dx) * SS), int((cx + dx) * SS), col, alpha)


def ring(cx, cy, rx, ry, thick, col, alpha=255, a0=0.0, a1=360.0):
    steps = max(24, int(abs(a1 - a0) * 2))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        ellipse(cx + rx * math.cos(a), cy + ry * math.sin(a),
                thick / 2, thick / 2, col, alpha)


def poly(points, col, alpha=255):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        xs = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            blend_span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), col, alpha)


def line(x1, y1, x2, y2, thick, col, alpha=255):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist * 2))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                thick / 2, thick / 2, col, alpha)


def curve(points, thick, col, alpha=255):
    # Catmull-Rom through the points
    pts = [points[0]] + list(points) + [points[-1]]
    for i in range(len(pts) - 3):
        p0, p1, p2, p3 = pts[i:i + 4]
        for s in range(41):
            t = s / 40.0
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t * t +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t ** 3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t * t +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t ** 3)
            ellipse(x, y, thick / 2, thick / 2, col, alpha)


def rrect(x, y, w, h, r, col, alpha=255):
    rect(x + r, y, w - 2 * r, h, col, alpha)
    rect(x, y + r, w, h - 2 * r, col, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, col, alpha)


# tiny 5x7 bitmap font for the cafe board
FONT = {
    'S': ["01110", "10001", "10000", "01110", "00001", "10001", "01110"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'B': ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    ' ': ["00000"] * 7,
    '!': ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
}


def text(s, cx, y, scale, col):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    rect(x + gx * scale, y + gy * scale, scale, scale, col)
        x += 6 * scale


def draw():
    # ---- cafe wall: warm vertical gradient with soft polka glow
    top, bot = C("f9e7c8"), C("eec493")
    for yy in range(CW):
        t = yy / CW
        col = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3))
        blend_span(yy, 0, CW - 1, col)
    for gx in range(60, 1024, 120):
        for gy in range(50, 760, 120):
            ellipse(gx + (30 if (gy // 120) % 2 else 0), gy, 26, 26,
                    C("ffffff"), 26)

    # arched window, left
    rrect(52, 96, 232, 430, 110, C("8a5a34"))
    rrect(68, 112, 200, 398, 96, C("bfe3e0"))
    ellipse(150, 210, 46, 46, C("fff3b0"))
    poly([(68, 420), (150, 330), (225, 405), (268, 360), (268, 510),
          (68, 510)], C("7fb069"), 200)
    rect(160, 112, 10, 398, C("8a5a34"))
    rect(68, 300, 200, 10, C("8a5a34"))

    # menu board, right
    rrect(700, 70, 292, 238, 18, C("6b4226"))
    rrect(716, 86, 260, 206, 12, C("264653"))
    text("SHIBA CAFE", 846, 108, 4, C("ffe8b6"))
    line(760, 150, 932, 150, 4, C("e9c46a"))
    text("MENU", 846, 166, 3, C("ffffff"))
    for i, wd in enumerate((150, 190, 130)):
        rect(760, 204 + i * 30, wd, 9, C("cfe8e4"), 210)
        ellipse(940, 208 + i * 30, 10, 10, C("e9c46a"))

    # bunting + hanging lamps
    curve([(0, 26), (260, 84), (520, 30), (780, 84), (1024, 24)], 4,
          C("8a5a34"))
    flag_cols = ["e76f51", "e9c46a", "2a9d8f", "f4a261", "e76f51", "2a9d8f"]
    for i in range(12):
        x = 34 + i * 84
        y = 44 + 30 * math.sin(i * 1.05)
        poly([(x, y), (x + 44, y + 4), (x + 22, y + 52)],
             C(flag_cols[i % len(flag_cols)]))
    for lx in (360, 640):
        line(lx, 0, lx, 74, 5, C("5a3a22"))
        poly([(lx - 42, 116), (lx + 42, 116), (lx + 18, 72), (lx - 18, 72)],
             C("264653"))
        ellipse(lx, 124, 20, 13, C("ffd97a"))
        ellipse(lx, 150, 64, 40, C("ffd97a"), 42)

    # shelf with jars, mid-left
    rect(66, 566, 250, 14, C("8a5a34"))
    for jx, jc in ((96, "e76f51"), (160, "2a9d8f"), (224, "e9c46a")):
        rrect(jx, 500, 48, 66, 10, C(jc))
        rect(jx + 4, 490, 40, 14, C("6b4226"))
        ellipse(jx + 24, 534, 13, 16, C("ffffff"), 190)

    # ---- Shiba body: shirt, apron, bow tie (head drawn over the top)
    poly([(300, 640), (560, 640), (620, 1024), (240, 1024)], C("fdf6e3"))
    poly([(322, 668), (538, 668), (586, 1024), (274, 1024)], C("1d7874"))
    poly([(322, 668), (538, 668), (548, 742), (312, 742)], C("17635f"))
    line(348, 668, 392, 592, 20, C("1d7874"))
    line(512, 668, 468, 592, 20, C("1d7874"))
    rrect(452, 700, 74, 34, 8, C("fdf6e3"))          # name tag
    ellipse(472, 717, 9, 9, C("d64550"))
    rect(488, 711, 28, 6, C("264653"))
    rect(488, 722, 20, 5, C("8aa6ae"))
    ellipse(372, 736, 24, 20, C("e9c46a"))           # paw-print badge
    for dx, dy in ((-22, -18), (0, -26), (22, -18)):
        ellipse(372 + dx, 736 + dy, 8, 11, C("e9c46a"))
    poly([(430, 644), (382, 620), (382, 668)], C("d64550"))   # bow tie
    poly([(430, 644), (478, 620), (478, 668)], C("d64550"))
    ellipse(430, 644, 14, 14, C("a92c3a"))

    # left arm down, holding a striped towel
    curve([(316, 700), (252, 790), (238, 880)], 74, C("e08a3c"))
    ellipse(240, 892, 40, 34, C("f6e3c5"))
    poly([(196, 872), (282, 862), (296, 986), (214, 1000)], C("ffffff"))
    for i in range(3):
        line(214 + i * 4, 900 + i * 30, 288, 892 + i * 30, 8, C("2a9d8f"))

    # ---- head
    # ears
    poly([(238, 300), (268, 96), (408, 206)], C("d97b2f"))
    poly([(622, 300), (592, 96), (452, 206)], C("d97b2f"))
    poly([(272, 272), (288, 152), (368, 216)], C("f2b8a0"))
    poly([(588, 272), (572, 152), (492, 216)], C("f2b8a0"))
    # skull + cheeks
    ellipse(430, 392, 252, 224, C("e89443"))
    ellipse(430, 330, 236, 190, C("f0a24e"))
    ellipse(300, 486, 118, 96, C("f6e3c5"))
    ellipse(560, 486, 118, 96, C("f6e3c5"))
    ellipse(430, 520, 150, 104, C("fdf0d5"))
    # forehead cream blaze
    poly([(430, 196), (472, 330), (430, 420), (388, 330)], C("f6e3c5"), 220)
    # focused brows, gently angled down toward the cup
    line(302, 356, 382, 366, 15, C("8a4b1d"))
    line(558, 356, 478, 366, 15, C("8a4b1d"))
    # eyes glancing right-down at the pour, with highlights
    for ex in (348, 512):
        ellipse(ex, 416, 34, 40, C("33241a"))
        ellipse(ex + 16, 434, 16, 19, C("000000"))
        ellipse(ex + 24, 414, 10, 10, C("ffffff"))
        ellipse(ex + 4, 442, 5, 5, C("ffffff"), 220)
    # blush + concentration sweat drop
    ellipse(282, 492, 42, 22, C("f2997a"), 170)
    ellipse(578, 492, 42, 22, C("f2997a"), 170)
    poly([(648, 330), (622, 386), (674, 386)], C("7fd1e8"))
    ellipse(648, 392, 27, 24, C("7fd1e8"))
    ellipse(638, 384, 8, 11, C("ffffff"), 220)
    # muzzle: nose, mouth, tongue tip of concentration
    ellipse(430, 500, 44, 31, C("33241a"))
    ellipse(414, 488, 14, 8, C("ffffff"), 200)
    line(430, 528, 430, 552, 7, C("8a4b1d"))
    curve([(430, 552), (404, 572), (378, 562)], 7, C("8a4b1d"))
    curve([(430, 552), (458, 574), (486, 560)], 7, C("8a4b1d"))
    ellipse(500, 574, 17, 20, C("f28ba8"))           # tongue tip, concentrating
    line(500, 560, 500, 588, 4, C("d96a8a"))

    # ---- counter
    poly([(0, 806), (1024, 806), (1024, 1024), (0, 1024)], C("9c6642"))
    poly([(0, 780), (1024, 780), (1024, 818), (0, 818)], C("c08552"))
    for i in range(6):
        line(0, 852 + i * 30, 1024, 846 + i * 30, 4, C("8a5636"), 130)
    ellipse(772, 838, 190, 30, C("000000"), 46)      # cup shadow

    # right arm reaching up to the pitcher handle
    curve([(548, 706), (612, 640), (640, 566)], 72, C("e08a3c"))

    # ---- steel milk pitcher, tipped toward the cup, lip at upper right
    ring(632, 540, 36, 56, 18, C("8fa6ae"))          # handle
    poly([(656, 452), (782, 478), (756, 622), (672, 640), (644, 540)],
         C("c9d4d8"))                                # jug body
    poly([(656, 452), (782, 478), (768, 548), (656, 540)], C("e8f0f2"))
    poly([(672, 640), (756, 622), (748, 656), (680, 668)], C("9fb2ba"))
    poly([(656, 452), (782, 478), (812, 502), (756, 516), (668, 486)],
         C("d7e3e8"))                                # pouring lip
    ellipse(714, 472, 62, 20, C("fdf6e3"))           # milk surface
    line(680, 510, 692, 612, 12, C("ffffff"), 150)   # steel highlight
    ellipse(644, 566, 40, 38, C("f6e3c5"))           # paw gripping handle
    for i in range(3):
        line(624 + i * 20, 544, 620 + i * 20, 574, 5, C("d9b98c"))
    # the pour: a fine, careful stream from lip to the heart
    curve([(784, 492), (790, 596), (794, 700)], 14, C("d9b98c"))
    curve([(784, 492), (790, 596), (794, 700)], 9, C("fffaf0"))
    ellipse(794, 704, 19, 8, C("ffffff"), 235)

    # ---- ceramic cup with heart latte art
    ellipse(772, 852, 176, 34, C("e8dcc8"))          # saucer
    ellipse(772, 844, 150, 28, C("fdf6e3"))
    ring(912, 776, 52, 46, 26, C("fdf6e3"))          # handle
    ring(912, 776, 52, 46, 10, C("1d7874"))
    poly([(628, 716), (916, 716), (884, 842), (660, 842)], C("fdf6e3"))
    poly([(628, 716), (916, 716), (906, 772), (638, 772)], C("ffffff"))
    poly([(646, 800), (898, 800), (884, 842), (660, 842)], C("1d7874"))
    ellipse(772, 716, 146, 44, C("ffffff"))          # rim
    ellipse(772, 716, 132, 37, C("6f4423"))          # coffee
    ellipse(772, 714, 118, 31, C("8a5a2e"))
    # heart + rosetta in the foam
    ellipse(746, 706, 27, 15, C("fdf0d5"))
    ellipse(798, 706, 27, 15, C("fdf0d5"))
    poly([(722, 710), (822, 710), (772, 740)], C("fdf0d5"))
    curve([(700, 714), (730, 700), (756, 714)], 6, C("fdf0d5"), 200)
    curve([(788, 714), (816, 700), (844, 714)], 6, C("fdf0d5"), 200)

    # two small hearts of pride over the finished heart
    for hx, hy, hr in ((600, 640, 15), (958, 612, 12)):
        ellipse(hx - hr * 0.55, hy, hr * 0.62, hr * 0.55, C("f28ba8"), 215)
        ellipse(hx + hr * 0.55, hy, hr * 0.62, hr * 0.55, C("f28ba8"), 215)
        poly([(hx - hr, hy + 2), (hx + hr, hy + 2), (hx, hy + hr * 1.5)],
             C("f28ba8"), 215)

    # steam curls
    for sx, ph in ((908, 2),):
        pts = [(sx + 16 * math.sin(ph + i * 0.9), 672 - i * 26)
               for i in range(7)]
        curve(pts, 8, C("ffffff"), 120)

    # croissant plate + beans on the counter
    ellipse(150, 920, 118, 30, C("e8dcc8"))
    ellipse(150, 912, 100, 25, C("fdf6e3"))
    for i, (cx, cy, r) in enumerate(((96, 896, 34), (140, 880, 42),
                                     (188, 894, 34))):
        ellipse(cx, cy, r, r * 0.72, C("d99a4e"))
        ring(cx, cy, r * 0.55, r * 0.4, 6, C("b97a33"), 255, 200, 340)
    for bx, by in ((520, 896), (566, 924), (492, 934), (948, 916),
                   (420, 916)):
        ellipse(bx, by, 17, 12, C("5a3a22"))
        curve([(bx - 12, by), (bx, by - 5), (bx + 12, by)], 4, C("33241a"))


def save_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            i00 = ((2 * y) * CW + 2 * x) * 3
            i01 = i00 + 3
            i10 = i00 + CW * 3
            i11 = i10 + 3
            for ch in range(3):
                raw.append((px[i00 + ch] + px[i01 + ch] +
                            px[i10 + ch] + px[i11 + ch] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    size = save_png(out)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
