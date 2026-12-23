# -*- coding: utf-8 -*-
"""把 album.json 里的祝福短句手写到六张配图上，生成圆形照片挂件贴图。

用法：python3 make_photos.py
输入：src/blessing_photos/raw_N.jpg（1536×1536 原图）
输出：src/blessing_photos/photo_0N.jpg（960×960，已压字，直接内联进单文件 HTML）
"""
import json, math, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "src", "blessing_photos")
OUT_SIZE = 960
TTF = os.path.join(BASE, ".fontcache", "LongCang-Regular.ttf")

album = json.load(open(os.path.join(BASE, "album.json"), encoding="utf-8"))


def draw_four_point_star(draw, cx, cy, r, fill):
    """四角星 ✦"""
    pts = []
    for k in range(8):
        ang = -math.pi / 2 + k * math.pi / 4
        rad = r if k % 2 == 0 else r * 0.28
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    draw.polygon(pts, fill=fill)


def blur_layer(layer, radius):
    return layer.filter(ImageFilter.GaussianBlur(radius))


def compose(item, W):
    im = Image.open(os.path.join(SRC, item["raw"])).convert("RGB").resize((W, W), Image.LANCZOS)
    lines = item["lines"]
    ax, ay = item.get("anchor", [0.5, 0.45])

    # —— 自适应字号：保证每一行都落在圆形挂件安全区内 ——
    size = 98
    while True:
        font = ImageFont.truetype(TTF, size)
        gap = int(size * 1.34)
        block_h = gap * len(lines)
        top = ay * W - block_h / 2 + gap / 2  # 第一行中心
        ok = True
        for i, ln in enumerate(lines):
            cy = top + i * gap
            w = font.getlength(ln)
            dy = cy - W / 2
            chord = math.sqrt(max(0.0, (W / 2) ** 2 - dy ** 2))
            if w / 2 > chord * 0.80 - 24 or cy - size * 0.6 < 40 or cy + size * 0.6 > W - 40:
                ok = False
                break
        if ok or size <= 52:
            break
        size -= 2

    font = ImageFont.truetype(TTF, size)
    gap = int(size * 1.34)
    block_h = gap * len(lines)
    first_cy = ay * W - block_h / 2 + gap / 2
    max_w = max(font.getlength(l) for l in lines)

    # —— 文字底层柔光遮罩：压暗文字区域，任何背景上都清晰 ——
    mask = Image.new("L", (W, W), 0)
    md = ImageDraw.Draw(mask)
    mw, mh = max_w * 0.86 + size * 1.6, block_h * 0.80 + size * 1.4
    md.ellipse([W * ax - mw / 2, W * ay - mh / 2, W * ax + mw / 2, W * ay + mh / 2], fill=132)
    mask = blur_layer(mask, W * 0.085)
    scrim = Image.new("RGBA", (W, W), (8, 6, 14, 0))
    scrim.putalpha(mask)
    base = Image.alpha_composite(im.convert("RGBA"), scrim)

    # —— 装饰：文字上方一颗小四角星，下方一条细金线 ——
    deco = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    dd = ImageDraw.Draw(deco)
    star_y = first_cy - gap * 0.78
    draw_four_point_star(dd, W * ax, star_y, size * 0.30, (255, 216, 150, 235))
    draw_four_point_star(dd, W * ax - size * 0.52, star_y + size * 0.10, size * 0.12, (255, 216, 150, 190))
    draw_four_point_star(dd, W * ax + size * 0.52, star_y + size * 0.10, size * 0.12, (255, 216, 150, 190))
    base = Image.alpha_composite(base, blur_layer(deco, 6))
    base = Image.alpha_composite(base, deco)

    # —— 三层文字：暖金外发光 → 深色柔影 → 象牙白正文 ——
    def text_layer(fill, dx=0, dy=0):
        layer = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for i, ln in enumerate(lines):
            cy = first_cy + i * gap
            d.text((W * ax + dx, cy + dy), ln, font=font, fill=fill, anchor="mm")
        return layer

    glow = blur_layer(text_layer((255, 186, 104, 205)), 16)
    glow2 = blur_layer(text_layer((255, 204, 130, 170)), 7)
    shadow = blur_layer(text_layer((12, 8, 6, 215), 0, 4), 7)
    core = text_layer((255, 247, 230, 255))
    for l in (glow, glow2, shadow, core):
        base = Image.alpha_composite(base, l)

    return base.convert("RGB")


def main():
    for item in album:
        out = compose(item, OUT_SIZE)
        path = os.path.join(SRC, item["photo"])
        out.save(path, "JPEG", quality=86, optimize=True, progressive=True)
        print(item["id"], "->", item["photo"], os.path.getsize(path) // 1024, "KB")


if __name__ == "__main__":
    main()