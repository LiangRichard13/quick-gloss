# -*- coding: utf-8 -*-
"""生成应用图标 assets/app.ico 与 assets/app.png（通过 Pillow）。"""

import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
os.makedirs(ASSETS, exist_ok=True)


def make(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = grad.load()
    denom = max(1, 2.0 * (size - 1))
    for y in range(size):
        for x in range(size):
            t = (x + y) / denom
            r = int(0x4F + (0x25 - 0x4F) * t)
            g = int(0x8F + (0x63 - 0x8F) * t)
            b = int(0xF7 + (0xEB - 0xF7) * t)
            px[x, y] = (r, g, b, 255)
    mask = Image.new("L", (size, size), 0)
    m = max(1, int(round(size * 0.06)))
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([m, m, size - 1 - m, size - 1 - m], radius=int(size * 0.24), fill=255)
    img.paste(grad, (0, 0), mask)
    draw = ImageDraw.Draw(img)
    font_path = r"C:\Windows\Fonts\msyhbd.ttc"
    try:
        font = ImageFont.truetype(font_path, int(size * 0.56))
    except Exception:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), "译", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((size - tw) / 2 - bbox[0], (size - th) / 2 - bbox[1]), "译", font=font, fill=(255, 255, 255, 255))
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
