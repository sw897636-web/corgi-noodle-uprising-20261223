#!/usr/bin/env python3
"""Noodle Uprising: a corgi astronaut whose ramen escapes in zero gravity.

Pure standard library. Draws with scanline shapes on a 2x supersampled
canvas, box-downsamples to 1024x1024, and writes a hand-encoded PNG.
"""
import math
import os
import random
import struct
import zlib

SS = 2
W = 1024
S = W * SS
buf = bytearray(S * S * 3)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shade(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c)


def row_fill(y, x0, x1, color, alpha=255):
    if y < 0 or y >= S:
        return
    x0 = max(0, int(x0))
    x1 = min(S - 1, int(x1))
    if x1 < x0:
        return
    base = (y * S + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        buf[base:base + n * 3] = bytes(color) * n
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = color
        for i in range(base, base + n * 3, 3):
            buf[i] = int(buf[i] * ia + r * a)
            buf[i + 1] = int(buf[i + 1] * ia + g * a)
            buf[i + 2] = int(buf[i + 2] * ia + b * a)


def rect(x, y, w, h, color, alpha=255):
    for yy in range(int(y * SS), int((y + h) * SS)):
        row_fill(yy, x * SS, (x + w) * SS, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=255, rot=0.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    if rot == 0.0:
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            dy = (yy - cy) / ry
            if -1.0 <= dy <= 1.0:
                dx = rx * math.sqrt(1.0 - dy * dy)
                row_fill(yy, cx - dx, cx + dx, color, alpha)
        return
    th = math.radians(rot)
    ct, st = math.cos(th), math.sin(th)
    ext = math.sqrt((rx * ct) ** 2 + (ry * st) ** 2)
    ey = math.sqrt((rx * st) ** 2 + (ry * ct) ** 2)
    for yy in range(int(cy - ey), int(cy + ey) + 1):
        dy = yy - cy
        # (u/rx)^2 + (v/ry)^2 <= 1 with u = dx*ct + dy*st, v = -dx*st + dy*ct
        A = (ct / rx) ** 2 + (st / ry) ** 2
        B = 2 * dy * (ct * st / rx ** 2 - st * ct / ry ** 2)
        C = (dy * st / rx) ** 2 + (dy * ct / ry) ** 2 - 1
        disc = B * B - 4 * A * C
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        row_fill(yy, cx + (-B - sq) / (2 * A), cx + (-B + sq) / (2 * A),
                 color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def polygon(points, color, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            row_fill(yy, xs[i], xs[i + 1], color, alpha)


def thick_line(p1, p2, width, color, alpha=255):
    x1, y1 = p1
    x2, y2 = p2
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist / max(2.0, width * 0.55)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color, alpha)


def polyline(points, width, color, alpha=255):
    for i in range(len(points) - 1):
        thick_line(points[i], points[i + 1], width, color, alpha)


def arc(cx, cy, r, a0, a1, width, color, alpha=255, ry=None):
    ry = r if ry is None else ry
    arc_len = math.radians(abs(a1 - a0)) * max(r, ry)
    steps = max(8, int(arc_len / max(3.0, width * 0.5)))
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + r * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, width, color, alpha)


def bezier(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        pts.append((
            u ** 3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
            u ** 3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t ** 3 * p3[1],
        ))
    return pts


def glow(cx, cy, r, color, peak=90):
    for i in range(8, 0, -1):
        circle(cx, cy, r * i / 8, color, int(peak * (1 - i / 9)))


# ---------------------------------------------------------------- palette
NAVY_TOP = (13, 22, 52)
NAVY_BOT = (24, 52, 84)
WALL = (38, 62, 96)
WALL_D = (27, 45, 74)
METAL = (168, 186, 205)
METAL_D = (96, 116, 140)
SPACE = (7, 13, 36)
EARTH = (42, 116, 205)
EARTH_D = (24, 74, 160)
LAND = (58, 158, 96)
LAND_D = (38, 122, 76)
CLOUD = (240, 248, 255)
ORANGE = (232, 138, 52)
ORANGE_D = (196, 102, 34)
CREAM = (255, 240, 214)
PINK = (244, 150, 150)
DARK = (43, 30, 28)
SUIT = (244, 247, 250)
SUIT_SH = (196, 210, 226)
STRIPE = (240, 116, 40)
TEAL = (28, 140, 150)
RED = (214, 44, 40)
RED_D = (164, 28, 30)
NOODLE = (250, 205, 96)
NOODLE_D = (232, 168, 62)
BROTH = (246, 166, 66)
WOOD = (150, 96, 52)


def background():
    for y in range(W):
        t = y / W
        c = mix(NAVY_TOP, NAVY_BOT, t)
        for yy in range(y * SS, (y + 1) * SS):
            row_fill(yy, 0, S - 1, c)
    # cabin wall panel seams, kept quiet so the scene stays readable
    for x in (64, 960):
        rect(x, 0, 5, W, WALL_D, 120)
    rect(0, 918, W, 5, WALL_D, 120)
    for (x, y) in [(64, 918), (960, 918)]:
        circle(x + 2, y + 2, 9, METAL_D)
        circle(x + 2, y + 2, 4, METAL)
    rng = random.Random(20261223)
    for _ in range(150):
        x, y = rng.uniform(0, W), rng.uniform(0, W)
        r = rng.choice([1.2, 1.6, 2.2, 3.0])
        circle(x, y, r, CLOUD, rng.randint(70, 200))


def window_and_earth():
    cx, cy = 745, 288
    glow(cx, cy, 300, (70, 140, 220), 60)
    circle(cx, cy, 246, METAL_D)
    circle(cx, cy, 238, METAL)
    circle(cx, cy, 214, shade(METAL, 0.82))
    circle(cx, cy, 206, SPACE)
    rng = random.Random(77)
    for _ in range(70):
        a = rng.uniform(0, 2 * math.pi)
        rr = 200 * math.sqrt(rng.random())
        circle(cx + rr * math.cos(a), cy + rr * math.sin(a),
               rng.choice([1.2, 1.8, 2.6]), CLOUD, rng.randint(120, 255))
    # Earth, low in the porthole so it reads at a glance
    ex, ey, er = 758, 312, 148
    glow(ex, ey, er + 26, (90, 170, 255), 110)
    for i in range(24, 0, -1):
        t = i / 24
        circle(ex - er * 0.18 * (1 - t), ey - er * 0.18 * (1 - t), er * t,
               mix(EARTH, EARTH_D, t * 0.85))
    # continents: two smooth landmasses from overlapping rotated ellipses
    land = [(712, 258, 58, 40, -24), (676, 300, 40, 52, 18),
            (742, 300, 34, 26, 30), (700, 356, 30, 44, -14),
            (824, 330, 52, 66, 22), (856, 272, 34, 30, -30),
            (792, 404, 44, 28, 12), (738, 420, 30, 20, -18)]
    for (x, y, rx, ry, rot) in land:
        ellipse(x + 5, y + 6, rx, ry, LAND_D, rot=rot)
    for (x, y, rx, ry, rot) in land:
        ellipse(x, y, rx, ry, LAND, rot=rot)
    for (x, y, rx, ry, rot) in [(696, 244, 34, 20, -24), (812, 306, 30, 36, 22),
                                (690, 340, 18, 26, -14)]:
        ellipse(x, y, rx, ry, shade(LAND, 1.14), rot=rot)
    # soft cloud wisps, translucent so the land still shows through
    for (x, y, rx) in [(712, 322, 52), (812, 258, 42), (772, 372, 58),
                       (664, 248, 30), (846, 402, 34)]:
        ellipse(x, y, rx, rx * 0.18, CLOUD, 165)
        ellipse(x + rx * 0.45, y + 9, rx * 0.5, rx * 0.13, CLOUD, 130)
    # polar cap and night-side shading
    ellipse(ex, ey - er + 16, 62, 20, CLOUD, 235)
    arc(ex, ey, er - 4, -58, 78, 26, (10, 30, 80), 90)
    arc(ex, ey, er - 2, 128, 232, 7, (150, 215, 255), 200)
    # porthole rim, bolts and glass streak
    arc(cx, cy, 226, 0, 360, 13, shade(METAL, 1.08))
    arc(cx, cy, 210, 0, 360, 6, METAL_D)
    for k in range(10):
        a = math.radians(k * 36 + 10)
        bx, by = cx + 226 * math.cos(a), cy + 226 * math.sin(a)
        circle(bx, by, 10, METAL_D)
        circle(bx - 3, by - 3, 4, CLOUD)
    arc(cx, cy, 188, 195, 262, 15, CLOUD, 64)
    arc(cx, cy, 168, 205, 248, 8, CLOUD, 48)


def suit_body():
    # stubby corgi tail nub poking out behind the suit
    circle(150, 714, 34, ORANGE_D)
    circle(144, 706, 28, ORANGE)
    circle(136, 696, 16, CREAM)
    # backpack peeking behind the left shoulder
    ellipse(168, 612, 74, 118, TEAL, rot=14)
    ellipse(156, 596, 52, 92, shade(TEAL, 1.18), rot=14)
    rect(128, 512, 58, 20, STRIPE)
    circle(150, 560, 13, RED)
    circle(150, 560, 6, CREAM)
    # kicking legs first, boots in orange
    thick_line((300, 742), (238, 826), 74, SUIT_SH)
    thick_line((300, 742), (238, 826), 62, SUIT)
    ellipse(222, 848, 58, 34, STRIPE, rot=-24)
    ellipse(210, 858, 58, 20, shade(STRIPE, 0.78), rot=-24)
    thick_line((442, 748), (492, 828), 74, SUIT_SH)
    thick_line((442, 748), (492, 828), 62, SUIT)
    ellipse(512, 850, 58, 34, STRIPE, rot=20)
    ellipse(524, 860, 58, 20, shade(STRIPE, 0.78), rot=20)
    # round little body, tilted as if slowly tumbling
    ellipse(360, 642, 212, 172, SUIT_SH, rot=-12)
    ellipse(352, 630, 204, 164, SUIT, rot=-12)
    ellipse(330, 668, 128, 104, (255, 255, 255), 160, rot=-12)
    # orange mission stripes sweeping the belly
    arc(352, 612, 176, 18, 150, 17, STRIPE, ry=138)
    arc(352, 612, 148, 24, 144, 11, shade(STRIPE, 1.12), ry=114)
    # chest control panel with chunky buttons, clear of the neck ring
    polygon([(280, 596), (400, 578), (414, 660), (294, 682)], TEAL)
    polygon([(290, 606), (390, 590), (400, 650), (302, 670)], shade(TEAL, 1.22))
    for (x, y, c) in [(320, 626, RED), (354, 620, NOODLE), (386, 614, LAND)]:
        circle(x, y, 15, shade(c, 0.72))
        circle(x, y - 3, 13, c)
        circle(x - 4, y - 7, 4, CLOUD)
    rect(312, 648, 66, 9, CLOUD, 200)
    # mission patch: tiny earth
    circle(462, 588, 30, NAVY_TOP)
    circle(462, 588, 24, EARTH)
    circle(452, 580, 10, LAND)
    circle(474, 598, 8, LAND)
    arc(462, 588, 29, 0, 360, 5, NOODLE)
    # left arm flailing for balance
    thick_line((206, 606), (122, 526), 70, SUIT_SH)
    thick_line((206, 606), (122, 526), 58, SUIT)
    arc(150, 562, 34, 0, 360, 10, STRIPE)
    circle(112, 512, 40, ORANGE)
    for (x, y) in [(84, 488), (112, 476), (140, 488)]:
        circle(x, y, 17, ORANGE)
    ellipse(112, 520, 22, 17, PINK)
    for (x, y) in [(88, 496), (112, 488), (136, 496)]:
        ellipse(x, y, 8, 10, PINK)


def corgi_head():
    # tall corgi ears, broad at the base so they do not read as fox ears
    polygon([(188, 334), (168, 166), (306, 228)], ORANGE_D)
    polygon([(198, 310), (188, 198), (282, 238)], ORANGE)
    polygon([(208, 288), (204, 224), (260, 248)], PINK)
    polygon([(482, 334), (508, 174), (378, 226)], ORANGE_D)
    polygon([(472, 310), (490, 204), (398, 238)], ORANGE)
    polygon([(462, 288), (474, 228), (420, 248)], PINK)
    # head
    ellipse(338, 372, 172, 156, ORANGE_D)
    ellipse(334, 364, 166, 150, ORANGE)
    # cream blaze and muzzle
    ellipse(340, 300, 62, 92, CREAM)
    ellipse(344, 446, 118, 82, CREAM)
    ellipse(240, 420, 56, 66, shade(ORANGE, 1.08))
    ellipse(440, 420, 56, 66, shade(ORANGE, 1.08))
    ellipse(344, 446, 104, 72, (255, 248, 230))
    # blush
    ellipse(232, 452, 34, 20, PINK, 150)
    ellipse(456, 452, 34, 20, PINK, 150)
    # rounded ear tips, corgi rather than cat
    circle(176, 176, 20, ORANGE_D)
    circle(500, 184, 20, ORANGE_D)
    # raised brows: delighted, not worried
    arc(272, 322, 40, 205, 325, 11, ORANGE_D, ry=20)
    arc(408, 316, 40, 215, 335, 11, ORANGE_D, ry=20)
    # big shiny eyes, both locked on the escaping noodles
    for (ex, ey) in [(276, 366), (412, 360)]:
        ellipse(ex, ey, 30, 38, (255, 255, 255))
        ellipse(ex + 7, ey + 2, 21, 29, DARK)
        circle(ex + 13, ey - 10, 8, CLOUD)
        circle(ex + 2, ey + 12, 4, CLOUD)
    # broad blunt corgi nose on a wide muzzle
    ellipse(346, 426, 40, 25, (74, 42, 44))
    ellipse(332, 417, 15, 8, (150, 104, 104))
    # open chomping mouth with tongue out, no fangs
    ellipse(356, 492, 54, 37, (122, 38, 42))
    ellipse(356, 486, 45, 29, (160, 52, 56))
    ellipse(366, 514, 34, 19, (246, 128, 140))
    ellipse(358, 507, 18, 9, (255, 170, 178))


def helmet():
    # glass bubble over the whole head: rim and streaks imply the glass
    arc(338, 356, 214, 0, 360, 13, (196, 222, 242))
    arc(338, 356, 206, 0, 360, 4, (120, 165, 205))
    arc(338, 356, 192, 168, 246, 17, CLOUD, 110)
    arc(338, 356, 172, 188, 232, 9, CLOUD, 80)
    # neck ring where bubble meets suit
    ellipse(352, 548, 132, 34, METAL_D)
    ellipse(352, 540, 132, 32, METAL)
    ellipse(352, 536, 112, 24, shade(METAL, 1.14))
    for x in (262, 318, 386, 442):
        circle(x, 542, 8, METAL_D)
    # little helmet lamp
    circle(528, 252, 17, METAL_D)
    circle(528, 252, 12, NOODLE)
    glow(528, 252, 44, NOODLE, 70)


def ramen_cup():
    cx, top = 662, 716
    # cup body, tipped a touch toward the dog
    polygon([(cx - 138, top), (cx + 138, top), (cx + 104, top + 196),
             (cx - 104, top + 196)], RED_D)
    polygon([(cx - 138, top), (cx + 60, top), (cx + 40, top + 196),
             (cx - 104, top + 196)], RED)
    polygon([(cx - 118, top + 62), (cx + 122, top + 62), (cx + 112, top + 128),
             (cx - 108, top + 128)], CREAM)
    # label: noodle swirl badge
    circle(cx, top + 96, 34, RED)
    circle(cx, top + 96, 27, (255, 250, 238))
    arc(cx, top + 96, 17, 20, 330, 6, NOODLE_D)
    arc(cx, top + 96, 9, 200, 520, 5, STRIPE)
    for dx in (-92, 92):
        arc(cx + dx, top + 96, 16, 30, 320, 6, STRIPE)
    # rim and broth surface
    ellipse(cx, top, 142, 40, shade(RED, 0.7))
    ellipse(cx, top - 4, 142, 40, CLOUD)
    ellipse(cx, top - 4, 126, 33, BROTH)
    ellipse(cx - 30, top - 10, 70, 18, shade(BROTH, 1.16))
    # noodles mounded on the surface, one green onion ring
    for (x, y, r) in [(cx - 62, top - 12, 30), (cx, top - 18, 36),
                      (cx + 62, top - 10, 28)]:
        arc(x, y, r, 180, 360, 9, NOODLE, ry=r * 0.55)
        arc(x, y - 6, r * 0.62, 190, 350, 7, NOODLE_D, ry=r * 0.4)
    arc(cx + 34, top - 16, 11, 0, 360, 6, LAND)
    circle(cx - 38, top - 20, 10, PINK)
    arc(cx - 38, top - 20, 6, 0, 360, 4, RED)


def noodle_uprising():
    # helix of noodles escaping from cup to mouth, one clear diagonal
    # strands dangling from the chopstick pinch back down into the cup
    for (x0, x1, col) in [(648, 622, NOODLE), (662, 656, NOODLE_D),
                          (676, 692, NOODLE)]:
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((x0 + (x1 - x0) * t + math.sin(t * 9 + x0) * 9,
                        642 + 58 * t))
        polyline(pts, 13, col)
    # route through the free space right of the body so the arc reads clearly
    spine = bezier((662, 642), (688, 520), (566, 462), (440, 490), n=60)
    for strand, (phase, amp, width, col) in enumerate([
            (0.0, 30, 18, NOODLE_D), (2.4, 36, 17, NOODLE)]):
        pts = []
        for i, (x, y) in enumerate(spine):
            t = i / 60
            sway = math.sin(t * math.pi * 4 + phase) * amp * math.sin(t * math.pi)
            pts.append((x + sway * 0.7, y + sway * 0.7))
        polyline(pts, width, col)
    # the mustache: one strand draped right over the snout
    polyline(bezier((244, 436), (302, 478), (390, 478), (446, 428)), 10, NOODLE_D)
    polyline(bezier((244, 436), (302, 478), (390, 478), (446, 428)), 7, NOODLE)
    polyline(bezier((244, 436), (230, 470), (248, 490), (238, 516)), 8, NOODLE)
    polyline(bezier((446, 428), (464, 458), (448, 480), (460, 506)), 8, NOODLE)
    # chopsticks actively pinching the lifted noodle bundle
    thick_line((536, 518), (650, 644), 13, shade(WOOD, 0.8))
    thick_line((536, 518), (650, 644), 9, WOOD)
    thick_line((572, 502), (678, 634), 13, shade(WOOD, 0.8))
    thick_line((572, 502), (678, 634), 9, shade(WOOD, 1.14))
    circle(536, 518, 9, RED)
    circle(572, 502, 9, RED)
    # right arm reaching in, paw wrapped round the sticks
    thick_line((498, 632), (584, 556), 72, SUIT_SH)
    thick_line((498, 632), (584, 556), 60, SUIT)
    arc(536, 598, 36, 0, 360, 10, STRIPE)
    circle(592, 546, 42, ORANGE)
    for (x, y) in [(566, 516), (596, 508), (624, 520)]:
        circle(x, y, 17, ORANGE)
    ellipse(592, 558, 23, 18, PINK)
    # one perfect broth sphere drifting clear of helmet and window rim
    glow(752, 584, 58, BROTH, 80)
    for i in range(16, 0, -1):
        t = i / 16
        circle(752 - 8 * (1 - t), 584 - 8 * (1 - t), 29 * t,
               mix(shade(BROTH, 1.25), shade(BROTH, 0.72), t))
    circle(740, 570, 8, CLOUD)
    circle(762, 598, 4, CLOUD, 180)
    # two small droplets and one narutomaki, no clutter
    circle(700, 500, 11, BROTH)
    circle(696, 496, 4, CLOUD)
    circle(500, 330, 8, BROTH)
    circle(497, 327, 3, CLOUD)
    # broth splash escaping the cup rim, and one drop splatted on the helmet
    for (x, y, r) in [(536, 676, 10), (512, 646, 8), (498, 612, 6),
                      (566, 652, 7)]:
        circle(x, y, r, BROTH)
        circle(x - r * 0.3, y - r * 0.3, r * 0.35, CLOUD)
    ellipse(478, 298, 15, 19, BROTH, 235, rot=24)
    circle(472, 290, 5, CLOUD)
    # sparkle accents
    for (x, y, r) in [(120, 250, 16), (900, 540, 13), (636, 170, 12)]:
        polygon([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                 (x + r * 0.28, y + r * 0.28), (x, y + r),
                 (x - r * 0.28, y + r * 0.28), (x - r, y),
                 (x - r * 0.28, y - r * 0.28)], NOODLE, 220)


def vignette():
    for i in range(13):
        a = int(6.4 * i)
        rect(0, i * 4, W, 4, (4, 8, 24), a)
        rect(0, W - 4 - i * 4, W, 4, (4, 8, 24), a)
        rect(i * 4, 0, 4, W, (4, 8, 24), a)
        rect(W - 4 - i * 4, 0, 4, W, (4, 8, 24), a)


def downsample():
    out = bytearray(W * W * 3)
    for y in range(W):
        r0 = (2 * y) * S * 3
        r1 = (2 * y + 1) * S * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
            o += 3
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(W):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    background()
    window_and_earth()
    suit_body()
    corgi_head()
    helmet()
    ramen_cup()
    noodle_uprising()
    vignette()
    pixels = downsample()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, pixels)
    print(f"wrote {path} {W}x{W} {size} bytes")


if __name__ == "__main__":
    main()
