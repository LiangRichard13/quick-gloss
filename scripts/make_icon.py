# -*- coding: utf-8 -*-
"""生成应用图标 assets/app.ico 与 assets/app.png（QuickGloss：蓝紫渐变 + Q + 光泽星芒）。"""

import math
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
os.makedirs(ASSETS, exist_ok=True)


def _lerp(a, b, t):
    return int(round(a + (b - a) * t))


def make(size: int) -> Image.Image:
    # 对角三段渐变：#4F8DF9 -> #3B82F6 -> #6D5EF5
    c0, c1, c2 = (0x4F, 0x8D, 0xF9), (0x3B, 0x82, 0xF6), (0x6D, 0x5E, 0xF5)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    denom = max(1, 2.0 * (size - 1))
    for y in range(size):
        for x in range(size):
            t = (x + y) / denom
            if t <= 0.55:
                k = t / 0.55
                rgb = (_lerp(c0[0], c1[0], k), _lerp(c0[1], c1[1], k), _lerp(c0[2], c1[2], k))
            else:
                k = (t - 0.55) / 0.45
                rgb = (_lerp(c1[0], c2[0], k), _lerp(c1[1], c2[1], k), _lerp(c1[2], c2[2], k))
            px[x, y] = (*rgb, 255)

    mask = Image.new("L", (size, size), 0)
    m = max(1, int(round(size * 0.04)))
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([m, m, size - 1 - m, size - 1 - m], radius=int(size * 0.23), fill=255)
    img.putalpha(mask)

    # 光泽斜带（半透明白色叠加）
    if size >= 24:
        gloss = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        gd = ImageDraw.Draw(gloss)
        gd.polygon(
            [
                (size * 0.0, size * 0.02),
                (size * 0.62, size * 0.02),
                (size * 0.26, size * 0.56),
                (size * 0.0, size * 0.56),
            ],
            fill=(255, 255, 255, 22),
        )
        gloss.putalpha(Image.composite(gloss.getchannel("A"), Image.new("L", (size, size), 0), mask))
        img = Image.alpha_composite(img, gloss)

    draw = ImageDraw.Draw(img)
    font_path = r"C:\Windows\Fonts\segoeuib.ttf"
    try:
        font = ImageFont.truetype(font_path, int(round(size * 0.56)))
    except Exception:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), "Q", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(
        ((size - tw) / 2 - bbox[0] - size * 0.015, (size - th) / 2 - bbox[1] - size * 0.01),
        "Q",
        font=font,
        fill=(255, 255, 255, 255),
    )

    # 星芒
    cx, cy = size * 0.745, size * 0.245
    r_out, r_in = size * 0.115, size * 0.034
    pts = []
    for i in range(8):
        ang = math.radians(-90 + i * 45)
        rad = r_out if i % 2 == 0 else r_in
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    draw.polygon(pts, fill=(255, 255, 255, 255))
    if size >= 22:
        d = size * 0.021
        dx, dy = size * 0.825, size * 0.345
        draw.ellipse([dx - d, dy - d, dx + d, dy + d], fill=(255, 255, 255, 255))
    return img


def main():
    sizes = [16, 20, 24, 32, 48, 64, 128, 256]
    imgs = {s: make(s) for s in sizes}
    base = imgs[256]
    base.save(os.path.join(ASSETS, "app.png"))
    base.save(
        os.path.join(ASSETS, "app.ico"),
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=[imgs[s] for s in sizes[:-1]],
    )
    print("icon written:", os.path.join(ASSETS, "app.ico"))


if __name__ == "__main__":
    main()
