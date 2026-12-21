#!/usr/bin/env python3
"""Generate RattleOS desktop bitmaps: UI font, app icons, and the moose mark.

The drawings follow the open-source desktops used as references:
Xfce and SerenityOS icon-plus-label launchers, elementary's dock icons,
and the RattleOS cream moose with a clay eye.
"""

from __future__ import annotations

import math
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "user", "desktop", "src")
PREVIEW = "/tmp/rattle-desktop-refs"
UI_FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
MASCOT = os.path.join(ROOT, "assets", "mascot-reference.png")

CREAM = (240, 238, 230, 255)
CLAY = (217, 119, 87, 255)
INK = (20, 20, 19, 255)


def write_bytes(path: str, header: str, name: str, data: bytes, width: int | None = None) -> None:
    lines = [header, ""]
    if width is None:
        lines.append(f"pub static {name}: [u8; {len(data)}] = [")
        row = 24
    else:
        lines.append(f"pub static {name}: [u8; {len(data)}] = [")
        row = width
    for i in range(0, len(data), row):
        chunk = ", ".join(str(b) for b in data[i : i + row])
        lines.append(f"    {chunk},")
    lines.append("];")
    lines.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def rounded_mask(size: int, radius: int) -> Image.Image:
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=255)
    return m


def paste_round(base: Image.Image, box, radius, fill) -> None:
    x0, y0, x1, y1 = box
    w, h = x1 - x0 + 1, y1 - y0 + 1
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=fill)
    base.alpha_composite(layer, (x0, y0))


def moose_rgba(size: int) -> Image.Image:
    src = Image.open(MASCOT).convert("RGBA")
    # The reference is a cream stroke on near-black, with a clay eye.
    px = src.load()
    w, h = src.size
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    op = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            lum = (r * 3 + g * 4 + b) // 8
            if r > 150 and g < 160 and b < 120 and r > g + 30:
                op[x, y] = (217, 119, 87, min(255, a if a else 255))
            elif lum > 40:
                op[x, y] = (250, 249, 245, min(255, lum + 20))
    # Crop to the mark.
    bbox = out.getbbox()
    if bbox:
        out = out.crop(bbox)
    out.thumbnail((size, size), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.alpha_composite(out, ((size - out.size[0]) // 2, (size - out.size[1]) // 2))
    return canvas


def icon_terminal(size: int = 48) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((10, 16, s - 8, s - 6), radius=28, fill=(0, 0, 0, 90))
    shadow = shadow.filter(ImageFilter.GaussianBlur(6))
    im.alpha_composite(shadow)
    paste_round(im, (8, 8, s - 12, s - 14), 26, (62, 56, 50, 255))
    paste_round(im, (8, 8, s - 12, 36), 18, (86, 76, 66, 255))
    d = ImageDraw.Draw(im)
    d.ellipse((22, 16, 34, 28), fill=(217, 119, 87, 255))
    d.ellipse((40, 16, 52, 28), fill=(196, 168, 120, 255))
    d.ellipse((58, 16, 70, 28), fill=(120, 150, 110, 255))
    paste_round(im, (20, 48, s - 24, s - 28), 12, (16, 15, 14, 255))
    # Prompt
    font = ImageFont.truetype("/tmp/jbmono/fonts/ttf/JetBrainsMono-Regular.ttf", 52)
    d.text((36, 78), ">", font=font, fill=CLAY)
    d.rectangle((78, 118, 108, 128), fill=CREAM)
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icon_files(size: int = 48) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((18, 58, s - 14, s - 18), radius=18, fill=(0, 0, 0, 100))
    shadow = shadow.filter(ImageFilter.GaussianBlur(7))
    im.alpha_composite(shadow)
    d = ImageDraw.Draw(im)
    # Back plate and tab.
    d.rounded_rectangle((22, 46, s - 22, s - 28), radius=16, fill=(168, 112, 52, 255))
    d.rounded_rectangle((22, 34, 92, 70), radius=12, fill=(196, 138, 68, 255))
    # Front plate with a lighter lip.
    d.rounded_rectangle((16, 62, s - 16, s - 22), radius=16, fill=(214, 154, 74, 255))
    d.rounded_rectangle((16, 62, s - 16, 86), radius=12, fill=(232, 180, 98, 255))
    d.rectangle((16, 78, s - 16, 90), fill=(232, 180, 98, 255))
    # Inner shade.
    d.rounded_rectangle((28, 100, s - 28, s - 36), radius=10, fill=(196, 132, 58, 70))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icon_about(size: int = 48) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((12, 16, s - 8, s - 6), radius=36, fill=(0, 0, 0, 90))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(6)))
    paste_round(im, (8, 8, s - 12, s - 14), 34, (78, 68, 58, 255))
    paste_round(im, (8, 8, s - 12, 40), 20, (98, 86, 72, 255))
    mark = moose_rgba(int(s * 0.70))
    im.alpha_composite(mark, ((s - mark.size[0]) // 2 - 2, (s - mark.size[1]) // 2 + 2))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icon_shadow(im: Image.Image, box, radius: int = 22) -> None:
    s = im.size[0]
    shadow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(box, radius=radius, fill=(0, 0, 0, 96))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(7)))


def icon_editor(size: int = 48) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    icon_shadow(im, (28, 22, s - 18, s - 12), 18)
    d = ImageDraw.Draw(im)
    # Cream page with a folded corner.
    d.rounded_rectangle((24, 16, s - 28, s - 20), radius=16, fill=(236, 230, 216, 255))
    d.polygon([(s - 68, 16), (s - 28, 56), (s - 68, 56)], fill=(206, 196, 178, 255))
    d.polygon([(s - 68, 16), (s - 28, 16), (s - 28, 56)], fill=(248, 244, 234, 255))
    # Clay margin and ruled lines.
    d.rectangle((44, 36, 52, s - 40), fill=(217, 119, 87, 255))
    for i, y in enumerate((72, 96, 120, 144)):
        right = s - 52 if i < 3 else s - 84
        d.rounded_rectangle((64, y, right, y + 8), radius=3, fill=(168, 156, 140, 255))
    # Pencil across the lower right.
    pencil = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pencil)
    pd.rounded_rectangle((78, 118, 168, 142), radius=8, fill=(217, 119, 87, 255))
    pd.polygon([(168, 118), (188, 130), (168, 142)], fill=(240, 214, 170, 255))
    pd.polygon([(180, 126), (188, 130), (180, 134)], fill=(42, 36, 32, 255))
    pd.rectangle((78, 118, 96, 142), fill=(92, 78, 64, 255))
    pencil = pencil.rotate(-38, resample=Image.Resampling.BICUBIC, center=(s // 2, s // 2))
    im.alpha_composite(pencil)
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icon_calculator(size: int = 48) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    icon_shadow(im, (36, 18, s - 28, s - 10), 28)
    paste_round(im, (32, 12, s - 34, s - 18), 26, (92, 82, 72, 255))
    paste_round(im, (46, 26, s - 48, 70), 10, (28, 26, 24, 255))
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 28)
    d.text((s - 78, 32), "42", font=font, fill=CREAM)
    keys = [
        (46, 84, (168, 150, 128)),
        (86, 84, (168, 150, 128)),
        (126, 84, (217, 119, 87)),
        (46, 122, (132, 118, 102)),
        (86, 122, (132, 118, 102)),
        (126, 122, (214, 184, 128)),
        (46, 160, (132, 118, 102)),
        (86, 160, (132, 118, 102)),
        (126, 160, (214, 184, 128)),
    ]
    for x, y, color in keys:
        d.rounded_rectangle((x, y, x + 32, y + 28), radius=7, fill=color + (255,))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icon_viewer(size: int = 48) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    icon_shadow(im, (22, 28, s - 14, s - 16), 18)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((18, 20, s - 20, s - 24), radius=16, fill=(58, 50, 44, 255))
    d.rounded_rectangle((30, 32, s - 32, s - 36), radius=10, fill=(36, 52, 62, 255))
    # Sky, sun, and two hills.
    d.rectangle((30, 32, s - 32, 108), fill=(62, 92, 108, 255))
    d.ellipse((118, 46, 150, 78), fill=(232, 196, 120, 255))
    d.polygon([(30, 132), (78, 78), (126, 132)], fill=(120, 142, 108, 255))
    d.polygon([(86, 132), (138, 70), (s - 32, 132)], fill=(86, 112, 92, 255))
    d.rectangle((30, 124, s - 32, s - 36), fill=(48, 62, 52, 255))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icon_monitor(size: int = 48) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    icon_shadow(im, (24, 22, s - 16, s - 14), 22)
    paste_round(im, (20, 16, s - 22, s - 22), 20, (86, 78, 68, 255))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((34, 30, s - 36, s - 36), radius=10, fill=(22, 20, 18, 255))
    bars = [(46, 118, 28, (120, 150, 110)), (82, 86, 60, (196, 168, 120)), (118, 62, 84, (217, 119, 87))]
    for x, y, h, color in bars:
        d.rounded_rectangle((x, y, x + 26, y + h), radius=6, fill=color + (255,))
    d.rounded_rectangle((46, 150, s - 48, 158), radius=3, fill=(70, 64, 58, 255))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icon_settings(size: int = 48) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    icon_shadow(im, (28, 24, s - 20, s - 12), 40)
    gear = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gear)
    cx = cy = s // 2
    for i in range(8):
        tooth = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(tooth).rounded_rectangle((cx - 16, 22, cx + 16, 70), radius=8, fill=(196, 168, 120, 255))
        gear.alpha_composite(tooth.rotate(-i * 45, resample=Image.Resampling.BICUBIC, center=(cx, cy)))
    gd.ellipse((cx - 58, cy - 58, cx + 58, cy + 58), fill=(168, 138, 92, 255))
    gd.ellipse((cx - 46, cy - 46, cx + 46, cy + 46), fill=(214, 176, 112, 255))
    gd.ellipse((cx - 22, cy - 22, cx + 22, cy + 22), fill=(28, 26, 24, 255))
    gd.ellipse((cx - 12, cy - 12, cx + 12, cy + 12), fill=(217, 119, 87, 255))
    im.alpha_composite(gear)
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icon_clock(size: int = 48) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    icon_shadow(im, (26, 22, s - 18, s - 12), 70)
    d = ImageDraw.Draw(im)
    cx = cy = s // 2
    d.ellipse((cx - 74, cy - 74, cx + 74, cy + 74), fill=(58, 50, 44, 255))
    d.ellipse((cx - 64, cy - 64, cx + 64, cy + 64), fill=(236, 230, 216, 255))
    for i in range(12):
        ang = math.radians(i * 30 - 90)
        inner = 48 if i % 3 == 0 else 52
        x0 = cx + int(math.cos(ang) * inner)
        y0 = cy + int(math.sin(ang) * inner)
        x1 = cx + int(math.cos(ang) * 58)
        y1 = cy + int(math.sin(ang) * 58)
        d.line((x0, y0, x1, y1), fill=(90, 78, 66, 255), width=4 if i % 3 == 0 else 2)
    # Hands at about 10:10, a classic clock pose.
    d.line((cx, cy, cx - 28, cy - 22), fill=(42, 36, 32, 255), width=8)
    d.line((cx, cy, cx + 34, cy - 18), fill=(42, 36, 32, 255), width=6)
    d.line((cx, cy, cx + 8, cy + 40), fill=(217, 119, 87, 255), width=3)
    d.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=(217, 119, 87, 255))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def icon_display(size: int = 48) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((16, 28, s - 12, s - 36), radius=16, fill=(0, 0, 0, 90))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((14, 18, s - 16, s - 52), radius=16, fill=(132, 118, 102, 255))
    d.rounded_rectangle((26, 30, s - 28, s - 66), radius=8, fill=(36, 48, 56, 255))
    # Soft clay glow on the screen.
    glow = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((48, 48, s - 50, s - 84), fill=(217, 119, 87, 150))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(8)))
    d.rectangle((s // 2 - 10, s - 52, s // 2 + 8, s - 36), fill=(156, 140, 122, 255))
    d.rounded_rectangle((s // 2 - 36, s - 38, s // 2 + 34, s - 24), radius=6, fill=(186, 168, 146, 255))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def glyph_folder(size: int = 20) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 18, s - 4, s - 6), radius=8, fill=(196, 138, 68, 255))
    d.rounded_rectangle((4, 10, 36, 28), radius=6, fill=(214, 158, 82, 255))
    d.rounded_rectangle((2, 26, s - 2, s - 4), radius=8, fill=(222, 164, 84, 255))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def glyph_file(size: int = 20) -> Image.Image:
    s = size * 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 4, s - 12, s - 4), radius=6, fill=(232, 226, 214, 255))
    d.polygon([(s - 28, 4), (s - 12, 20), (s - 28, 20)], fill=(196, 186, 170, 255))
    d.rectangle((18, 28, s - 22, 34), fill=(168, 158, 146, 255))
    d.rectangle((18, 40, s - 28, 46), fill=(168, 158, 146, 255))
    return im.resize((size, size), Image.Resampling.LANCZOS)


def rgba_bytes(im: Image.Image) -> bytes:
    return im.convert("RGBA").tobytes()


def gen_icons() -> None:
    icons = {
        "TERM": icon_terminal(),
        "FILES": icon_files(),
        "ABOUT": icon_about(),
        "DISP": icon_display(),
        "EDIT": icon_editor(),
        "CALC": icon_calculator(),
        "VIEW": icon_viewer(),
        "MON": icon_monitor(),
        "SETT": icon_settings(),
        "CLOCK": icon_clock(),
        "FOLDER": glyph_folder(),
        "FILE": glyph_file(),
        "MARK": moose_rgba(18),
    }
    keys = ("TERM", "FILES", "EDIT", "CALC", "VIEW", "MON", "SETT", "CLOCK", "ABOUT", "DISP")
    preview = Image.new("RGBA", (48 * 5 + 48, 168), (20, 20, 19, 255))
    for i, key in enumerate(keys):
        preview.alpha_composite(icons[key], (12 + (i % 5) * 56, 12 + (i // 5) * 56))
    preview.alpha_composite(icons["FOLDER"], (12, 132))
    preview.alpha_composite(icons["FILE"], (40, 132))
    preview.alpha_composite(icons["MARK"], (72, 128))
    os.makedirs(PREVIEW, exist_ok=True)
    preview.save(os.path.join(PREVIEW, "icons-preview.png"))

    parts = [
        "// Generated by tools/gen_desktop.py. App icons are 48x48 RGBA,",
        "// list glyphs are 20x20 RGBA, and the panel mark is 18x18 RGBA.",
        "pub const ICON: usize = 48;",
        "pub const GLYPH: usize = 20;",
        "pub const MARK_SIZE: usize = 18;",
        "",
    ]
    blobs = {name: icons[name] for name in (
        "TERM", "FILES", "ABOUT", "DISP", "EDIT", "CALC", "VIEW", "MON", "SETT", "CLOCK",
        "FOLDER", "FILE", "MARK",
    )}
    path = os.path.join(OUT, "icons.rt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
        for name, im in blobs.items():
            data = rgba_bytes(im)
            f.write(f"pub static {name}: [u8; {len(data)}] = [\n")
            for i in range(0, len(data), 16):
                chunk = ", ".join(str(b) for b in data[i : i + 16])
                f.write(f"    {chunk},\n")
            f.write("];\n\n")
    print("wrote", path)


def gen_wall() -> None:
    mark = moose_rgba(280)
    # Store cream alpha and a separate eye mask so the desktop can tint them.
    cream = []
    eye = []
    px = mark.load()
    for y in range(mark.size[1]):
        for x in range(mark.size[0]):
            r, g, b, a = px[x, y]
            if a < 8:
                cream.append(0)
                eye.append(0)
            elif r > 160 and g < 170 and b < 140 and r > g + 20:
                cream.append(0)
                eye.append(a)
            else:
                cream.append(a)
                eye.append(0)
    path = os.path.join(OUT, "wall.rt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("// Generated by tools/gen_desktop.py from assets/mascot-reference.png.\n")
        f.write("// Cream stroke alpha and clay-eye alpha, 280x280.\n")
        f.write("pub const WALL_W: usize = 280;\n")
        f.write("pub const WALL_H: usize = 280;\n")
        for name, data in (("WALL", cream), ("EYE", eye)):
            f.write(f"pub static {name}: [u8; {len(data)}] = [\n")
            for i in range(0, len(data), 28):
                chunk = ", ".join(str(b) for b in data[i : i + 28])
                f.write(f"    {chunk},\n")
            f.write("];\n\n")
    preview = Image.new("RGBA", (320, 320), (20, 20, 19, 255))
    preview.alpha_composite(mark, (20, 20))
    preview.save(os.path.join(PREVIEW, "wall-preview.png"))
    print("wrote", path)

    small = moose_rgba(72)
    path = os.path.join(OUT, "mark.rt")
    data = rgba_bytes(small)
    with open(path, "w", encoding="utf-8") as f:
        f.write("// Generated by tools/gen_desktop.py. 72x72 RGBA moose mark.\n")
        f.write("pub const MARK_W: usize = 72;\n")
        f.write("pub const MARK_H: usize = 72;\n")
        f.write(f"pub static MARK: [u8; {len(data)}] = [\n")
        for i in range(0, len(data), 16):
            chunk = ", ".join(str(b) for b in data[i : i + 16])
            f.write(f"    {chunk},\n")
        f.write("];\n")
    print("wrote", path)


def gen_ui_font() -> None:
    font = ImageFont.truetype(UI_FONT, 14)
    ascent, descent = font.getmetrics()
    cell_h = ascent + descent + 2
    glyphs = []
    bits = bytearray()
    for code in range(32, 127):
        ch = chr(code)
        adv = max(1, int(round(font.getlength(ch))))
        bbox = font.getbbox(ch)
        # Render into a tall cell, then crop to ink with a 1px pad.
        canvas = Image.new("L", (adv + 8, cell_h + 4), 0)
        ImageDraw.Draw(canvas).text((2, 1), ch, font=font, fill=255)
        ink = canvas.getbbox()
        if ink is None:
            glyphs.append((adv, 0, 0, 0, 0, 0))
            continue
        x0, y0, x1, y1 = ink
        crop = canvas.crop((x0, y0, x1, y1))
        gw, gh = crop.size
        off = len(bits)
        bits.extend(crop.tobytes())
        glyphs.append((adv, gw, gh, x0 - 2, y0 - 1, off))

    path = os.path.join(OUT, "ui.rt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("// Generated by tools/gen_desktop.py. Liberation Sans 14px UI glyphs.\n")
        f.write(f"pub const CELL_H: usize = {cell_h};\n")
        f.write("pub static ADV: [u8; 95] = [\n    ")
        f.write(", ".join(str(g[0]) for g in glyphs))
        f.write(",\n];\n")
        f.write("pub static GW: [u8; 95] = [\n    ")
        f.write(", ".join(str(g[1]) for g in glyphs))
        f.write(",\n];\n")
        f.write("pub static GH: [u8; 95] = [\n    ")
        f.write(", ".join(str(g[2]) for g in glyphs))
        f.write(",\n];\n")
        f.write("pub static OX: [i8; 95] = [\n    ")
        f.write(", ".join(str(g[3]) for g in glyphs))
        f.write(",\n];\n")
        f.write("pub static OY: [i8; 95] = [\n    ")
        f.write(", ".join(str(g[4]) for g in glyphs))
        f.write(",\n];\n")
        f.write("pub static OFF: [u16; 95] = [\n    ")
        f.write(", ".join(str(g[5]) for g in glyphs))
        f.write(",\n];\n")
        f.write(f"pub static BITS: [u8; {len(bits)}] = [\n")
        for i in range(0, len(bits), 24):
            chunk = ", ".join(str(b) for b in bits[i : i + 24])
            f.write(f"    {chunk},\n")
        f.write("];\n")
    print("wrote", path, "bits", len(bits), "cell", cell_h)

    # Preview a line of UI text.
    prev = Image.new("RGB", (420, 40), (27, 26, 24))
    ImageDraw.Draw(prev).text((8, 10), "Applications   Terminal   Files   11:20", font=font, fill=(240, 238, 230))
    prev.save(os.path.join(PREVIEW, "ui-font-preview.png"))


def gen_clock_font() -> None:
    font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 42)
    chars = "0123456789:"
    glyphs = []
    bits = bytearray()
    cell_h = 52
    for ch in chars:
        adv = max(1, int(round(font.getlength(ch))))
        canvas = Image.new("L", (adv + 10, cell_h + 6), 0)
        ImageDraw.Draw(canvas).text((3, 2), ch, font=font, fill=255)
        ink = canvas.getbbox()
        if ink is None:
            glyphs.append((adv, 0, 0, 0, 0, 0))
            continue
        x0, y0, x1, y1 = ink
        crop = canvas.crop((x0, y0, x1, y1))
        gw, gh = crop.size
        off = len(bits)
        bits.extend(crop.tobytes())
        glyphs.append((adv, gw, gh, x0 - 3, y0 - 2, off))

    path = os.path.join(ROOT, "user", "clock", "src", "big.rt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("// Generated by tools/gen_desktop.py. Liberation Sans Bold 42px clock digits.\n")
        f.write(f"pub const N: usize = {len(chars)};\n")
        f.write("pub static CH: [u8; 11] = [\n    ")
        f.write(", ".join(str(ord(ch)) for ch in chars))
        f.write(",\n];\n")
        f.write(f"pub static ADV: [u8; {len(chars)}] = [\n    ")
        f.write(", ".join(str(g[0]) for g in glyphs))
        f.write(",\n];\n")
        f.write(f"pub static GW: [u8; {len(chars)}] = [\n    ")
        f.write(", ".join(str(g[1]) for g in glyphs))
        f.write(",\n];\n")
        f.write(f"pub static GH: [u8; {len(chars)}] = [\n    ")
        f.write(", ".join(str(g[2]) for g in glyphs))
        f.write(",\n];\n")
        f.write(f"pub static OX: [i8; {len(chars)}] = [\n    ")
        f.write(", ".join(str(g[3]) for g in glyphs))
        f.write(",\n];\n")
        f.write(f"pub static OY: [i8; {len(chars)}] = [\n    ")
        f.write(", ".join(str(g[4]) for g in glyphs))
        f.write(",\n];\n")
        f.write(f"pub static OFF: [u16; {len(chars)}] = [\n    ")
        f.write(", ".join(str(g[5]) for g in glyphs))
        f.write(",\n];\n")
        f.write(f"pub static BITS: [u8; {len(bits)}] = [\n")
        for i in range(0, len(bits), 24):
            chunk = ", ".join(str(b) for b in bits[i : i + 24])
            f.write(f"    {chunk},\n")
        f.write("];\n")
    print("wrote", path, "bits", len(bits))


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    gen_icons()
    gen_wall()
    gen_ui_font()
    gen_clock_font()


if __name__ == "__main__":
    main()
