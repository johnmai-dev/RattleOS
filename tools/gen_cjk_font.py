#!/usr/bin/env python3
"""Build the console CJK font used by the pi-style agent TUI.

Glyphs are 40x40, 1 bit per pixel, for double-width cells. The set is
GB2312 plus CJK punctuation and fullwidth forms. Output: build/cjk.font
"""
import os
import struct

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "build", "cjk.font")
FONT = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
CELL = 40


def codepoints():
    found = set()
    for hi in range(0xA1, 0xF8):
        for lo in range(0xA1, 0xFF):
            try:
                ch = bytes((hi, lo)).decode("gb2312")
            except UnicodeDecodeError:
                continue
            found.add(ord(ch))
    for cp in range(0x3000, 0x3040):
        found.add(cp)
    for cp in range(0xFF00, 0xFFF0):
        found.add(cp)
    for cp in (0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026, 0x00B7):
        found.add(cp)
    return sorted(found)


def raster(font, cp):
    img = Image.new("L", (CELL, CELL), 0)
    draw = ImageDraw.Draw(img)
    ch = chr(cp)
    bbox = draw.textbbox((0, 0), ch, font=font)
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]
    x = (CELL - w) // 2 - bbox[0]
    y = (CELL - h) // 2 - bbox[1]
    draw.text((x, y), ch, font=font, fill=255)
    bits = bytearray(CELL * CELL // 8)
    px = img.load()
    for y in range(CELL):
        for x in range(CELL):
            if px[x, y] >= 96:
                bits[y * (CELL // 8) + (x // 8)] |= 0x80 >> (x % 8)
    return bits


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    font = ImageFont.truetype(FONT, 32, index=0)
    cps = codepoints()
    with open(OUT, "wb") as out:
        out.write(b"RCF1")
        out.write(struct.pack("<I", len(cps)))
        for cp in cps:
            out.write(struct.pack("<I", cp))
            out.write(raster(font, cp))
    print(f"{OUT}: {len(cps)} glyphs, {os.path.getsize(OUT)} bytes")


if __name__ == "__main__":
    main()
