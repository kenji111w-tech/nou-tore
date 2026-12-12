"""アイコン画像を作る（オリジナルの図形）: python3 tools/make_icons.py"""
from PIL import Image, ImageDraw
import math, os
S = 2048
img = Image.new("RGB", (S, S), "#1f2a44")
d = ImageDraw.Draw(img)
# 背景のやわらかい斜めしま
for k in range(-S, S * 2, 160):
    d.polygon([(k, 0), (k + 70, 0), (k + 70 - S, S), (k - S, S)], fill="#24304d")
# 紙のカード
m = 250
d.rounded_rectangle([m, m, S - m, S - m], radius=200, fill="#f6f1e7", outline="#0e1424", width=36)
c = S / 2
r = 300
cells = [(c - 330, c - 330), (c + 330, c - 330), (c - 330, c + 330), (c + 330, c + 330)]
ol = "#1b1b1b"; w = 44
# ● あか
x, y = cells[0]; d.ellipse([x - r * .8, y - r * .8, x + r * .8, y + r * .8], fill="#D55E00", outline=ol, width=w)
# ■ あお
x, y = cells[1]; d.rounded_rectangle([x - r * .72, y - r * .72, x + r * .72, y + r * .72], radius=40, fill="#0072B2", outline=ol, width=w)
# ▲ みどり
x, y = cells[2]; d.polygon([(x, y - r * .85), (x + r * .85, y + r * .65), (x - r * .85, y + r * .65)], fill="#009E73", outline=ol, width=w)
# ◆ きいろ
x, y = cells[3]; d.polygon([(x, y - r * .88), (x + r * .88, y), (x, y + r * .88), (x - r * .88, y)], fill="#F0E442", outline=ol, width=w)
# まんなかの 切りかえ矢印（ぐるり）
d.ellipse([c - 120, c - 120, c + 120, c + 120], fill="#f6f1e7")
d.arc([c - 95, c - 95, c + 95, c + 95], 200, 520, fill="#1f2a44", width=40)
a = math.radians(160)
tx, ty = c + 95 * math.cos(a), c + 95 * math.sin(a)
d.polygon([(tx - 60, ty - 10), (tx + 30, ty - 40), (tx + 10, ty + 55)], fill="#1f2a44")
out = os.path.join(os.path.dirname(__file__), "..", "icons")
os.makedirs(out, exist_ok=True)
for n in (180, 192, 512):
    img.resize((n, n), Image.LANCZOS).save(os.path.join(out, f"icon-{n}.png"), optimize=True)
print("ok")
