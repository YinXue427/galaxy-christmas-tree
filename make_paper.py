"""生成信纸的手工纸纤维纹理平铺图（src/letter_paper.png）。"""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S = 512
rng = np.random.default_rng(20261224)
random.seed(20261224)

# 1) 细颗粒噪点
grain = rng.normal(0, 3.2, (S, S))
# 2) 低频云状斑驳（用整数波数的正弦叠加，保证四方连续无缝平铺）
yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S * (2 * np.pi)
low = np.zeros((S, S), dtype=np.float32)
for _ in range(22):
    kx, ky = int(rng.integers(-4, 5)), int(rng.integers(-4, 5))
    if kx == 0 and ky == 0:
        continue
    amp = 1.0 / (kx * kx + ky * ky) ** 0.85
    low += amp * np.sin(kx * xx + ky * yy + float(rng.uniform(0, 2 * np.pi)))
low /= max(0.0001, low.std())
lum = 250.0 + grain + low * 5.5

# 3) 暖纸底色
r = np.clip(lum + 2.5, 228, 255)
g = np.clip(lum - 3.0, 220, 252)
b = np.clip(lum - 10.0, 206, 244)
tex = np.stack([r, g, b], axis=-1).astype(np.float32)

# 4) 纤维丝：先在 2 倍画布绘制再缩回，线条更细腻
scale = 2
overlay = Image.new("RGBA", (S * scale, S * scale), (0, 0, 0, 0))
d = ImageDraw.Draw(overlay)
W = S * scale
for _ in range(360):
    x = random.random() * W
    y = random.random() * W
    ang = random.choice([0, 0, 0.08, -0.08, 0.25, -0.25, 1.57])
    ang += random.uniform(-0.18, 0.18)
    length = random.uniform(8, 64) * scale
    sag = random.uniform(-4, 4) * scale
    x2 = x + math.cos(ang) * length
    y2 = y + math.sin(ang) * length
    xm = (x + x2) / 2 + math.sin(ang) * sag
    ym = (y + y2) / 2 - math.cos(ang) * sag
    if random.random() < 0.72:
        col = (146, 112, 74, random.randint(10, 26))
    else:
        col = (255, 253, 244, random.randint(18, 44))
    w = 1 if random.random() < 0.75 else 2
    pts = []
    for t in np.linspace(0, 1, 8):
        px = (1 - t) ** 2 * x + 2 * (1 - t) * t * xm + t ** 2 * x2
        py = (1 - t) ** 2 * y + 2 * (1 - t) * t * ym + t ** 2 * y2
        pts.append((px, py))
    for ox in (-W, 0, W):
        for oy in (-W, 0, W):
            d.line([(px + ox, py + oy) for px, py in pts], fill=col, width=w)
# 5) 纸浆小斑点
for _ in range(520):
    x = random.random() * W
    y = random.random() * W
    rad = random.choice([0.6, 0.8, 1.0, 1.4, 2.2]) * scale
    alpha = random.randint(8, 30)
    for ox in (-W, 0, W):
        for oy in (-W, 0, W):
            d.ellipse([x - rad + ox, y - rad + oy, x + rad + ox, y + rad + oy], fill=(112, 82, 50, alpha))
for _ in range(80):
    x = random.random() * W
    y = random.random() * W
    rad = random.uniform(0.8, 2.0) * scale
    for ox in (-W, 0, W):
        for oy in (-W, 0, W):
            d.ellipse([x - rad + ox, y - rad + oy, x + rad + ox, y + rad + oy], fill=(255, 252, 242, random.randint(30, 60)))
overlay = overlay.resize((S, S), Image.LANCZOS)

# 6) 叠加纤维与斑点到纸纹
base = Image.fromarray(np.clip(tex, 0, 255).astype(np.uint8), "RGB")
base = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
# 轻微二次柔化颗粒，避免生硬
arr = np.asarray(base, dtype=np.float32)
arr = arr * 0.82 + np.asarray(base.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float32) * 0.18
Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").save("src/letter_paper.png", optimize=True)
print("saved src/letter_paper.png")
