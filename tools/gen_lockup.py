#!/usr/bin/env python3
"""Build the boot lockup: smooth moose mark plus the RattleOS wordmark.

The mark is sampled from assets/mascot-reference.png. The wordmark and
caption are rasterized from JetBrains Mono so the kernel can blit one
centered lockup. Host-side generation only.

Usage: gen_lockup.py /path/to/JetBrainsMono-Regular.ttf
"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
REF_BG = (34, 32, 31)
MARK_W = 336
TITLE = "RattleOS"
CAPTION = "a from-scratch operating system, written in Rattle"


def mark_masks():
    src = Image.open(os.path.join(ROOT, "assets", "mascot-reference.png")).convert("RGB")
    w, h = src.size
    px = src.load()
    cream = Image.new("L", (w, h), 0)
    eye = Image.new("L", (w, h), 0)
    cp, ep = cream.load(), eye.load()
    minx, miny, maxx, maxy = w, h, 0, 0
    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            dr = max(0, r - REF_BG[0])
            dg = max(0, g - REF_BG[1])
            db = max(0, b - REF_BG[2])
            lum = dr * 0.30 + dg * 0.59 + db * 0.11
            cream_a = min(255, int(lum * 255 / 175))
            eye_a = 0
            if r > g + 30 and r > b + 30 and r > 80:
                eye_a = min(255, int((r - REF_BG[0]) * 255 / 155))
                cream_a = 0
            if cream_a > 6 or eye_a > 6:
                minx, miny = min(minx, x), min(miny, y)
                maxx, maxy = max(maxx, x), max(maxy, y)
            cp[x, y] = cream_a
            ep[x, y] = eye_a
    pad = 4
    box = (
        max(0, minx - pad),
        max(0, miny - pad),
        min(w, maxx + 1 + pad),
        min(h, maxy + 1 + pad),
    )
    cream = cream.crop(box)
    eye = eye.crop(box)
    th = int(round(cream.size[1] * MARK_W / cream.size[0]))
    cream = cream.resize((MARK_W, th), Image.Resampling.LANCZOS)
    eye = eye.resize((MARK_W, th), Image.Resampling.LANCZOS)
    return cream, eye


def text_mask(text, font, tracking):
    widths = []
    for ch in text:
        bbox = font.getbbox(ch)
        widths.append(max(1, bbox[2] - bbox[0]))
    ascent, descent = font.getmetrics()
    height = ascent + descent + 2
    width = sum(widths) + tracking * (len(text) - 1) + 2
    img = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(img)
    x = 1
    split = None
    for i, (ch, cw) in enumerate(zip(text, widths)):
        if ch == "O" and text[i:] == "OS" and split is None:
            split = x
        draw.text((x, 0), ch, font=font, fill=255)
        x += cw + tracking
    # Crop empty margins so the lockup stays tight.
    bbox = img.getbbox()
    if bbox is None:
        return img, None
    cropped = img.crop(bbox)
    if split is not None:
        split = max(0, split - bbox[0])
    return cropped, split


def blit_mask(canvas, mask, origin, kind, pixels):
    ox, oy = origin
    mp = mask.load()
    for y in range(mask.size[1]):
        for x in range(mask.size[0]):
            alpha = mp[x, y]
            if alpha < 10:
                continue
            pixels.append((ox + x, oy + y, alpha, kind))
            canvas.putpixel((ox + x, oy + y), max(canvas.getpixel((ox + x, oy + y)), alpha))


def main():
    if len(sys.argv) != 2:
        print("usage: gen_lockup.py JetBrainsMono-Regular.ttf", file=sys.stderr)
        sys.exit(2)
    cream, eye = mark_masks()
    title_font = ImageFont.truetype(sys.argv[1], 56)
    caption_font = ImageFont.truetype(sys.argv[1], 30)
    title, title_split = text_mask(TITLE, title_font, 4)
    caption, _caption_split = text_mask(CAPTION, caption_font, 2)

    gap_mark = 32
    gap_title = 24
    width = max(cream.size[0], title.size[0], caption.size[0])
    height = cream.size[1] + gap_mark + title.size[1] + gap_title + caption.size[1]
    canvas = Image.new("L", (width, height), 0)
    pixels = []

    mark_x = (width - cream.size[0]) // 2
    # Keep the terracotta eye out of the cream stroke.
    cream_only = cream.copy()
    cp, ep = cream_only.load(), eye.load()
    for y in range(cream.size[1]):
        for x in range(cream.size[0]):
            if ep[x, y] > 24:
                cp[x, y] = 0
    # Clay outline, white eye. Wordmark is clay "Rattle" and white "OS".
    blit_mask(canvas, cream_only, (mark_x, 0), 1, pixels)
    blit_mask(canvas, eye, (mark_x, 0), 0, pixels)
    title_y = cream.size[1] + gap_mark
    title_x = (width - title.size[0]) // 2
    if title_split is None:
        blit_mask(canvas, title, (title_x, title_y), 1, pixels)
    else:
        rattle = title.crop((0, 0, title_split, title.size[1]))
        os_mark = title.crop((title_split, 0, title.size[0], title.size[1]))
        blit_mask(canvas, rattle, (title_x, title_y), 1, pixels)
        blit_mask(canvas, os_mark, (title_x + title_split, title_y), 0, pixels)
    caption_y = title_y + title.size[1] + gap_title
    blit_mask(canvas, caption, ((width - caption.size[0]) // 2, caption_y), 2, pixels)

    # Stable order keeps the generated file diffable.
    pixels.sort(key=lambda p: (p[1], p[0], p[3]))

    out = os.path.join(ROOT, "kernel", "src", "lockup.rt")
    lines = [
        "// Generated boot lockup: moose mark, RattleOS wordmark, caption.",
        "// Mark sampled from assets/mascot-reference.png.",
        "// kind 0 white eye and OS, kind 1 clay outline and Rattle, kind 2 caption.",
        "// Wordmark rasterized from JetBrains Mono. Do not edit by hand;",
        "// rerun tools/gen_lockup.py.",
        "#![dialect(Rust)]",
        "",
        f"pub const W: i32 = {width};",
        f"pub const H: i32 = {height};",
        f"pub const PIXELS: [(u16, u16, u8, u8); {len(pixels)}] = [",
    ]
    row = []
    for p in pixels:
        row.append(f"({p[0]},{p[1]},{p[2]},{p[3]})")
        if len(row) == 8:
            lines.append("    " + ",".join(row) + ",")
            row = []
    if row:
        lines.append("    " + ",".join(row) + ",")
    lines.append("];")
    open(out, "w").write("\n".join(lines) + "\n")

    preview = Image.new("RGB", (width, height), (20, 20, 19))
    colors = {0: (250, 249, 245), 1: (217, 119, 87), 2: (163, 158, 147)}
    pp = preview.load()
    for x, y, alpha, kind in pixels:
        fg = colors[kind]
        bg = (20, 20, 19)
        a = alpha / 255
        pp[x, y] = tuple(int(fg[i] * a + bg[i] * (1 - a)) for i in range(3))
    preview_path = os.path.join(ROOT, "assets", "lockup-preview.png")
    preview.save(preview_path)
    print(f"wrote {out}: {width}x{height}, {len(pixels)} pixels")
    print(f"preview {preview_path}")


if __name__ == "__main__":
    main()
