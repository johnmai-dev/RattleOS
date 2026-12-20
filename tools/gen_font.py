#!/usr/bin/env python3
"""Rasterize JetBrains Mono Regular into kernel/src/font.rt.

Font: JetBrains Mono 2.304 (JetBrainsMono-Regular.ttf), SIL Open
Font License 1.1 (see licenses/JetBrainsMono-OFL.txt).
Source: https://github.com/JetBrains/JetBrainsMono/releases/tag/v2.304
Archive JetBrainsMono-2.304.zip SHA-256:
6f6376c6ed2960ea8a963cd7387ec9d76e3f629125bc33d1fdcd7eb7012f7bbf

Usage: gen_font.py /path/to/JetBrainsMono-Regular.ttf
Output: 20x40 grayscale alpha glyphs for ASCII 0x20..0x7e,
rendered at 32px with Pillow. Host-side generation only; the
console renderer itself is Rattle (kernel/src/console.rt).
"""
import sys
from PIL import Image, ImageDraw, ImageFont

CELL_W, CELL_H, SIZE, Y_OFF = 20, 40, 32, -2

def main():
    font = ImageFont.truetype(sys.argv[1], SIZE)
    out = []
    out.append("// JetBrains Mono 2.304 Regular, rasterized to 20x40")
    out.append("// grayscale alpha glyphs (ASCII 0x20..0x7e) at 32px.")
    out.append("// Font license: SIL Open Font License 1.1, see")
    out.append("// licenses/JetBrainsMono-OFL.txt. Source and archive")
    out.append("// hash: tools/gen_font.py. Generated data; do not edit.")
    out.append("#![dialect(Rust)]")
    out.append("")
    out.append(f"pub const CELL_W: usize = {CELL_W};")
    out.append(f"pub const CELL_H: usize = {CELL_H};")
    out.append("pub const FIRST: u8 = 0x20;")
    out.append(f"pub const GLYPHS: [[u8; {CELL_W * CELL_H}]; 95] = [")
    for code in range(0x20, 0x7f):
        ch = chr(code)
        img = Image.new("L", (CELL_W, CELL_H), 0)
        ImageDraw.Draw(img).text((0, Y_OFF), ch, font=font, fill=255)
        px = list(img.getdata())
        label = ch if ch not in "\\" else "backslash"
        out.append(f"    // {code:#04x} {label}")
        for r in range(CELL_H):
            row = ",".join(str(v) for v in px[r * CELL_W:(r + 1) * CELL_W])
            out.append(f"    [{row}]," if r == 0 else f"     {row},")
        # fix bracket placement: rows above form one array literal
    out.append("];")
    # The per-row emission above needs glyph brackets; rebuild cleanly.
    lines = out[:11]
    for code in range(0x20, 0x7f):
        ch = chr(code)
        img = Image.new("L", (CELL_W, CELL_H), 0)
        ImageDraw.Draw(img).text((0, Y_OFF), ch, font=font, fill=255)
        px = list(img.getdata())
        label = ch if ch != "\\" else "backslash"
        lines.append(f"    // {code:#04x} {label}")
        rows = [",".join(str(v) for v in px[r * CELL_W:(r + 1) * CELL_W])
                for r in range(CELL_H)]
        lines.append("    [" + ",\n     ".join(rows) + "],")
    lines.append("];")
    open("kernel/src/font.rt", "w").write("\n".join(lines) + "\n")
    print("wrote kernel/src/font.rt")

if __name__ == "__main__":
    main()
