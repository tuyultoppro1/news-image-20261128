#!/usr/bin/env python3
"""The World Today -- 28 November 2026.

Pure-stdlib program (no PIL, no numpy, no network) that draws a
1024x1024 newspaper-style poster summarising the day's world news and
writes it as a PNG to $MAKEFUN_OUTPUT_DIR/entry.png
(default /output/entry.png).

The PNG is encoded by hand (zlib + struct) and every glyph is drawn
from a small 5x7 bitmap font defined below. All scenes are simple
shapes drawn in code -- no photos.

Deterministic: fixed text, fixed geometry, no random, no time, no
network. Two runs produce byte-identical files.
"""

import os
import struct
import zlib
from math import cos, sin, sqrt

W = 1024
H = 1024

PAPER = (247, 243, 234)
CARD = (255, 255, 255)
INK = (26, 26, 26)
BODY = (61, 61, 61)
NAVY = (20, 38, 63)
GOLD = (201, 162, 39)
GREY = (130, 130, 130)
WHITE = (255, 255, 255)

# ---------------------------------------------------------------- font
# 5x7 bitmap font. Each glyph is 7 rows of 5 bits ("1" = filled).
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "+": ("00000", "00100", "00100", "01110", "00100", "00100", "00000"),
}

# ------------------------------------------------------------- canvas
canvas = bytearray(bytes(PAPER) * (W * H))


def put(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        canvas[i] = color[0]
        canvas[i + 1] = color[1]
        canvas[i + 2] = color[2]


def fill_rect(x, y, w, h, color):
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(W, x + w)
    y1 = min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    row = bytes(color) * (x1 - x0)
    for yy in range(y0, y1):
        i = (yy * W + x0) * 3
        canvas[i:i + len(row)] = row


def rect(x, y, w, h, color):
    fill_rect(x, y, w, 1, color)
    fill_rect(x, y + h - 1, w, 1, color)
    fill_rect(x, y, 1, h, color)
    fill_rect(x + w - 1, y, 1, h, color)


def line(x1, y1, x2, y2, color):
    dx = abs(x2 - x1)
    sx = 1 if x1 < x2 else -1
    dy = -abs(y2 - y1)
    sy = 1 if y1 < y2 else -1
    err = dx + dy
    while True:
        put(x1, y1, color)
        if x1 == x2 and y1 == y2:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x1 += sx
        if e2 <= dx:
            err += dx
            y1 += sy


def disc(cx, cy, r, color):
    for dy in range(-r, r + 1):
        dx = int(sqrt(r * r - dy * dy))
        fill_rect(cx - dx, cy + dy, 2 * dx + 1, 1, color)


def ring(cx, cy, r, color):
    for deg in range(360):
        a = deg * 3.141592653589793 / 180.0
        put(cx + int(r * cos(a)), cy + int(r * sin(a)), color)


def _edge(ax, ay, bx, by, px, py):
    return (bx - ax) * (py - ay) - (by - ay) * (px - ax)


def triangle(x1, y1, x2, y2, x3, y3, color):
    minx = max(0, min(x1, x2, x3))
    maxx = min(W - 1, max(x1, x2, x3))
    miny = max(0, min(y1, y2, y3))
    maxy = min(H - 1, max(y1, y2, y3))
    for yy in range(miny, maxy + 1):
        for xx in range(minx, maxx + 1):
            e1 = _edge(x1, y1, x2, y2, xx, yy)
            e2 = _edge(x2, y2, x3, y3, xx, yy)
            e3 = _edge(x3, y3, x1, y1, xx, yy)
            if (e1 >= 0 and e2 >= 0 and e3 >= 0) or \
               (e1 <= 0 and e2 <= 0 and e3 <= 0):
                put(xx, yy, color)


# -------------------------------------------------------------- text
def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(x, y, s, scale, color):
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == "1":
                    fill_rect(cx + col * scale, y + row * scale,
                              scale, scale, color)
        cx += 6 * scale


def draw_text_centered(cx, y, s, scale, color):
    draw_text(cx - text_width(s, scale) // 2, y, s, scale, color)


def wrap(text, max_chars):
    lines = []
    cur = ""
    for word in text.split(" "):
        if not cur:
            cur = word
        elif len(cur) + 1 + len(word) <= max_chars:
            cur += " " + word
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


# ------------------------------------------------------------ scenes
# Each scene draws inside a ~286x72 box starting at (ox, oy).


def scene_blast(ox, oy):
    # School building with a blast burst and smoke.
    fill_rect(ox, oy + 64, 282, 2, INK)
    fill_rect(ox + 8, oy + 28, 88, 36, (232, 217, 176))
    triangle(ox + 4, oy + 28, ox + 100, oy + 28, ox + 52, oy + 10,
             (176, 58, 40))
    fill_rect(ox + 44, oy + 46, 14, 18, INK)
    fill_rect(ox + 18, oy + 38, 12, 12, (120, 180, 210))
    fill_rect(ox + 74, oy + 38, 12, 12, (120, 180, 210))
    bx, by = ox + 170, oy + 28
    for k in range(8):
        a = k * 3.141592653589793 / 4.0
        ex = bx + int(24 * cos(a))
        ey = by + int(24 * sin(a))
        line(bx, by, ex, ey, (214, 90, 40) if k % 2 == 0 else (232, 150, 30))
    disc(bx, by, 10, (232, 150, 30))
    disc(bx, by, 5, (245, 200, 60))
    disc(ox + 128, oy + 16, 7, (150, 150, 150))
    disc(ox + 146, oy + 8, 9, (170, 170, 170))
    disc(ox + 112, oy + 22, 5, (150, 150, 150))
    disc(ox + 210, oy + 58, 2, INK)
    disc(ox + 228, oy + 52, 2, INK)
    disc(ox + 244, oy + 60, 2, INK)


def scene_drones(ox, oy):
    # Night sky, moon, clouds and three drones.
    disc(ox + 252, oy + 14, 10, (240, 220, 130))
    disc(ox + 60, oy + 12, 6, WHITE)
    disc(ox + 70, oy + 10, 8, WHITE)
    disc(ox + 80, oy + 12, 6, WHITE)
    disc(ox + 150, oy + 58, 6, WHITE)
    disc(ox + 160, oy + 56, 8, WHITE)
    disc(ox + 170, oy + 58, 6, WHITE)
    for dx, dy in ((ox + 40, oy + 30), (ox + 120, oy + 20), (ox + 196, oy + 38)):
        fill_rect(dx - 11, dy - 3, 22, 7, INK)
        line(dx - 15, dy - 9, dx + 15, dy - 9, INK)
        disc(dx - 15, dy - 9, 2, INK)
        disc(dx + 15, dy - 9, 2, INK)
        line(dx - 7, dy + 4, dx - 7, dy + 10, INK)
        line(dx + 7, dy + 4, dx + 7, dy + 10, INK)


def scene_taiwan(ox, oy):
    # Ballot box, ballot paper, green check mark, small flag.
    fill_rect(ox + 56, oy + 26, 92, 40, WHITE)
    rect(ox + 56, oy + 26, 92, 40, INK)
    fill_rect(ox + 76, oy + 24, 52, 5, INK)
    fill_rect(ox + 94, oy + 6, 22, 20, WHITE)
    rect(ox + 94, oy + 6, 22, 20, INK)
    line(ox + 98, oy + 12, ox + 112, oy + 12, GREY)
    line(ox + 98, oy + 17, ox + 112, oy + 17, GREY)
    line(ox + 178, oy + 44, ox + 194, oy + 58, (30, 132, 73))
    line(ox + 179, oy + 44, ox + 195, oy + 58, (30, 132, 73))
    line(ox + 194, oy + 58, ox + 228, oy + 20, (30, 132, 73))
    line(ox + 195, oy + 58, ox + 229, oy + 20, (30, 132, 73))
    line(ox + 250, oy + 10, ox + 250, oy + 42, INK)
    fill_rect(ox + 250, oy + 10, 26, 16, (200, 60, 60))
    disc(ox + 260, oy + 18, 4, WHITE)


def scene_gaza(ox, oy):
    # Tents, rain and a clinic marked with a red cross.
    triangle(ox + 16, oy + 64, ox + 52, oy + 30, ox + 88, oy + 64,
             (127, 179, 213))
    triangle(ox + 48, oy + 64, ox + 52, oy + 50, ox + 56, oy + 64, INK)
    triangle(ox + 84, oy + 64, ox + 112, oy + 40, ox + 140, oy + 64,
             (93, 140, 170))
    triangle(ox + 108, oy + 64, ox + 112, oy + 52, ox + 116, oy + 64, INK)
    for i in range(10):
        x = ox + 152 + i * 11
        y = oy + 8 + (i % 3) * 4
        line(x, y, x - 4, y + 12, (90, 140, 200))
    fill_rect(ox + 210, oy + 16, 48, 48, WHITE)
    rect(ox + 210, oy + 16, 48, 48, INK)
    fill_rect(ox + 228, oy + 22, 12, 36, (200, 40, 40))
    fill_rect(ox + 219, oy + 31, 30, 12, (200, 40, 40))


def scene_kenya(ox, oy):
    # Scales of justice and a gavel.
    line(ox + 110, oy + 10, ox + 110, oy + 58, INK)
    line(ox + 66, oy + 14, ox + 154, oy + 14, INK)
    disc(ox + 110, oy + 10, 3, INK)
    line(ox + 66, oy + 14, ox + 52, oy + 36, INK)
    line(ox + 66, oy + 14, ox + 80, oy + 36, INK)
    triangle(ox + 48, oy + 36, ox + 84, oy + 36, ox + 66, oy + 48,
             (176, 141, 87))
    line(ox + 154, oy + 14, ox + 140, oy + 36, INK)
    line(ox + 154, oy + 14, ox + 168, oy + 36, INK)
    triangle(ox + 136, oy + 36, ox + 172, oy + 36, ox + 154, oy + 48,
             (176, 141, 87))
    fill_rect(ox + 98, oy + 58, 24, 5, INK)
    fill_rect(ox + 200, oy + 28, 36, 12, (120, 82, 40))
    line(ox + 218, oy + 40, ox + 240, oy + 62, (120, 82, 40))
    line(ox + 219, oy + 40, ox + 241, oy + 62, (120, 82, 40))
    fill_rect(ox + 230, oy + 60, 28, 5, INK)


def scene_climate(ox, oy):
    # Globe, thermometer and sun.
    ring(ox + 64, oy + 38, 26, (31, 97, 141))
    disc(ox + 56, oy + 30, 7, (46, 139, 87))
    disc(ox + 74, oy + 46, 6, (46, 139, 87))
    disc(ox + 70, oy + 28, 4, (46, 139, 87))
    rect(ox + 150, oy + 10, 14, 42, (200, 40, 40))
    fill_rect(ox + 153, oy + 30, 8, 22, (200, 40, 40))
    disc(ox + 157, oy + 58, 10, (200, 40, 40))
    disc(ox + 240, oy + 18, 10, (245, 200, 60))
    for k in range(8):
        a = k * 3.141592653589793 / 4.0
        x1 = ox + 240 + int(14 * cos(a))
        y1 = oy + 18 + int(14 * sin(a))
        x2 = ox + 240 + int(20 * cos(a))
        y2 = oy + 18 + int(20 * sin(a))
        line(x1, y1, x2, y2, (245, 200, 60))


# ------------------------------------------------------------ stories
STORIES = [
    {
        "region": "AFGHANISTAN",
        "accent": (192, 57, 43),
        "tint": (253, 237, 236),
        "scene": scene_blast,
        "headline": ("BLAST BESIDE SCHOOL", "KILLS 7 IN KUNAR"),
        "body": "AN EXPLOSIVES DEPOT BLEW UP BESIDE A SCHOOL IN "
                "ASADABAD, KUNAR. 7 STUDENTS DIED AND ABOUT 100 "
                "WERE HURT.",
    },
    {
        "region": "UKRAINE",
        "accent": (31, 97, 141),
        "tint": (235, 245, 251),
        "scene": scene_drones,
        "headline": ("DRONE WAR RAGES ON", "KYIV OFFERS SEA TRUCE"),
        "body": "RUSSIA SAID IT DOWNED 1,246 UKRAINIAN DRONES "
                "OVERNIGHT. KYIV PROPOSED A BLACK SEA CEASEFIRE "
                "FOR FOOD SHIPS. MOSCOW HAS NOT REPLIED.",
    },
    {
        "region": "TAIWAN",
        "accent": (30, 132, 73),
        "tint": (234, 250, 241),
        "scene": scene_taiwan,
        "headline": ("TAIWAN VOTES AS CHINA", "SENDS WARPLANES"),
        "body": "VOTERS PICKED LOCAL LEADERS IN 22 CITIES AND "
                "COUNTIES AND VOTED ON NUCLEAR POWER. CHINA SENT "
                "33 WARPLANES AND 8 WARSHIPS NEARBY.",
    },
    {
        "region": "GAZA",
        "accent": (17, 122, 101),
        "tint": (232, 248, 245),
        "scene": scene_gaza,
        "headline": ("TWO AID WORKERS KILLED", "STORMS FLOOD SHELTERS"),
        "body": "AN ISRAELI STRIKE KILLED TWO MSF AID WORKERS "
                "OUTSIDE A GAZA CITY CLINIC. WINTER STORMS HAVE "
                "FLOODED SHELTERS FOR A MILLION DISPLACED PEOPLE.",
    },
    {
        "region": "KENYA",
        "accent": (126, 81, 9),
        "tint": (254, 245, 231),
        "scene": scene_kenya,
        "headline": ("CULT LEADER GUILTY", "OVER 123 DEATHS"),
        "body": "A COURT IN MOMBASA FOUND PAUL MACKENZIE GUILTY "
                "OF THE MANSLAUGHTER OF 123 FOLLOWERS WHO WERE "
                "TOLD TO FAST TO DEATH IN SHAKAHOLA FOREST.",
    },
    {
        "region": "CLIMATE",
        "accent": (202, 111, 30),
        "tint": (253, 235, 208),
        "scene": scene_climate,
        "headline": ("COP31 CLIMATE TALKS", "END WITHOUT A DEAL"),
        "body": "UN CLIMATE TALKS IN ANTALYA COLLAPSED TWO DAYS "
                "PAST DEADLINE. THE EU AND ISLAND NATIONS "
                "REJECTED A DRAFT WITH NO FOSSIL-FUEL PHASE-OUT.",
    },
]

CARD_W = 480
CARD_H = 252


def draw_card(x, y, story):
    accent = story["accent"]
    fill_rect(x, y, CARD_W, CARD_H, CARD)
    fill_rect(x, y, CARD_W, 6, accent)
    fill_rect(x, y + 6, CARD_W, 82, story["tint"])
    rect(x, y, CARD_W, CARD_H, INK)
    region = story["region"]
    chip_w = text_width(region, 2) + 18
    fill_rect(x + 12, y + 16, chip_w, 24, accent)
    draw_text(x + 21, y + 20, region, 2, WHITE)
    story["scene"](x + 180, y + 12)
    hy = y + 98
    for i, hl in enumerate(story["headline"]):
        draw_text(x + 16, hy + i * 26, hl, 3, INK)
    fill_rect(x + 16, hy + 54, 64, 3, accent)
    by = y + 162
    for i, ln in enumerate(wrap(story["body"], 37)):
        draw_text(x + 16, by + i * 17, ln, 2, BODY)


def draw_header():
    fill_rect(24, 24, 976, 150, NAVY)
    fill_rect(24, 24, 976, 4, GOLD)
    fill_rect(24, 170, 976, 4, GOLD)
    draw_text_centered(512, 44, "THE WORLD TODAY", 5, PAPER)
    draw_text_centered(512, 100, "SATURDAY 28 NOVEMBER 2026", 3, GOLD)
    draw_text_centered(512, 136, "SIX STORIES FROM AROUND THE GLOBE",
                       2, (200, 205, 215))


def draw_footer():
    draw_text_centered(512, 988,
                       "SOURCES: AP, REUTERS, AFP, UN - ALL PICTURES "
                       "DRAWN IN CODE", 2, GREY)


# -------------------------------------------------------------- png
def _chunk(tag, data):
    out = struct.pack(">I", len(data)) + tag + data
    return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path, w, h, rgb):
    raw = b"".join(b"\x00" + rgb[y * w * 3:(y + 1) * w * 3]
                   for y in range(h))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n"
           + _chunk(b"IHDR", ihdr)
           + _chunk(b"IDAT", zlib.compress(raw, 9))
           + _chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    draw_header()
    positions = [(24, 190), (520, 190),
                 (24, 458), (520, 458),
                 (24, 726), (520, 726)]
    for pos, story in zip(positions, STORIES):
        draw_card(pos[0], pos[1], story)
    draw_footer()
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    write_png(os.path.join(outdir, "entry.png"), W, H, canvas)


if __name__ == "__main__":
    main()
