"""画面包板接线图：python wiring.py → ../docs/wiring.png"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle
from matplotlib import font_manager
from params import *

for f in font_manager.findSystemFonts():
    if "wqy-zenhei" in f.lower() or "wqy" in f.lower():
        font_manager.fontManager.addfont(f)
plt.rcParams["font.family"] = ["WenQuanYi Zen Hei", "DejaVu Sans"]

ROWS = "abcdefghij"


def xy(c, r):
    return col_x(c), row_y(r)


fig, ax = plt.subplots(figsize=(13, 9.6), dpi=150)
ax.set_aspect("equal")
ax.axis("off")

# 面包板
ax.add_patch(FancyBboxPatch((-BB_W / 2, BB_Y0), BB_W, BB_H, boxstyle="round,pad=0,rounding_size=1.2",
                            fc="#fbfbf7", ec="#888", lw=1.5))
ax.add_patch(Rectangle((-BB_W / 2 + 1, BB_Y0 + 17.5 - 1.3), BB_W - 2, 2.6, fc="#e6e6e0", ec="none"))
for c in range(1, 18):
    for r in ROWS:
        x, y = xy(c, r)
        ax.add_patch(Rectangle((x - 0.45, y - 0.45), 0.9, 0.9, fc="#555", ec="none"))
    ax.text(col_x(c), BB_Y0 - 1.6, str(c), ha="center", va="top", fontsize=7, color="#666")
    ax.text(col_x(c), BB_Y0 + BB_H + 1.0, str(c), ha="center", va="bottom", fontsize=7, color="#666")
for r in ROWS:
    ax.text(-BB_W / 2 - 1.2, row_y(r), r, ha="right", va="center", fontsize=8, color="#666")
    ax.text(BB_W / 2 + 1.2, row_y(r), r, ha="left", va="center", fontsize=8, color="#666")
# 每列 5 孔导通示意（下半区）
for c in range(1, 18):
    ax.plot([col_x(c)] * 2, [row_y("j"), row_y("f")], color="#cfd8e3", lw=3.2, zorder=0, solid_capstyle="round")

# 上半区放电池
bx, by = BATT_C
ax.add_patch(FancyBboxPatch((bx - BATT[0] / 2, max(by - BATT[1] / 2, row_y("e") - 1.5)), BATT[0],
                            BB_Y0 + BB_H - max(by - BATT[1] / 2, row_y("e") - 1.5) + 0.5,
                            boxstyle="round,pad=0,rounding_size=1", fc="#bfe3a8", ec="#4f8a2b", alpha=0.55, lw=1))
ax.text(bx, row_y("a") + 0.3, "上半区不插线：贴泡棉胶，放 502030 锂电池（电池正好顶住屏幕板背面）",
        ha="center", va="center", fontsize=8.5, color="#2f5a17")

# 三个开关
for k, (cx, dx, dy) in KEYS.items():
    ax.add_patch(Rectangle((cx - 3, Y_SW - 3), 6, 6, fc="#2b2b2b", ec="#000", alpha=0.85, zorder=3))
    ax.add_patch(Circle((cx, Y_SW), 1.75, fc="#777", ec="#000", zorder=4))
    ax.text(cx, Y_SW, k, color="w", ha="center", va="center", fontsize=10, weight="bold", zorder=5)
    c0 = int(round(cx / PITCH + 9)) - 1
    for c in (c0, c0 + 2):
        for r in ("h", "j"):
            x, y = xy(c, r)
            ax.add_patch(Circle((x, y), 0.6, fc="#f1c40f", ec="#7d6608", zorder=6))

# 跳线（扁平 U 形面包板跳线）
def jumper(a, b, color):
    (x0, y0), (x1, y1) = xy(*a), xy(*b)
    ax.plot([x0, x0, x1, x1], [y0, y0 - 0.0, y1 - 0.0, y1], color=color, lw=3.0, zorder=7, solid_capstyle="round")
    for (x, y) in ((x0, y0), (x1, y1)):
        ax.add_patch(Circle((x, y), 0.55, fc=color, ec="k", lw=0.5, zorder=8))


jumper((5, "g"), (10, "g"), "#1f1f1f")
jumper((10, "f"), (13, "f"), "#1f1f1f")

# 杜邦公头（来自主板 SH1.0 线）
plugs = [(3, "f", "A 键\nGPIO_A", "#e67e22"), (5, "f", "GND\n地线", "#111111"), (8, "f", "B 键\nGPIO_B", "#2980b9"),
         (15, "f", "C 键\nGPIO_C", "#27ae60"), (17, "f", "蜂鸣\nGPIO_BUZ", "#8e44ad")]
for c, r, label, color in plugs:
    x, y = xy(c, r)
    ax.add_patch(Rectangle((x - 1.27, y - 1.27), 2.54, 2.54, fc=color, ec="k", lw=0.8, zorder=9))
    ax.annotate(label, (x, y), xytext=(x, row_y("f") + (10.6 if c in (5, 15) else 5.6)),
                ha="center", va="bottom", fontsize=8.5, color=color, weight="bold", zorder=10,
                arrowprops=dict(arrowstyle="-", color=color, lw=1.4))

# 压电片引线（裸线直接插）
for c, r, label, color in ((13, "g", "压电片 黑线(−)", "#333"), (17, "g", "压电片 红线(+)", "#c0392b")):
    x, y = xy(c, r)
    ax.add_patch(Circle((x, y), 0.6, fc=color, ec="k", zorder=9))
    ax.annotate(label, (x, y), xytext=(x + (6 if c == 17 else 0) + 1, BB_Y0 - 6.5), ha="center", fontsize=8.5, color=color,
                arrowprops=dict(arrowstyle="-", color=color, lw=1.2))

ax.text(0, BB_Y0 - 11.5,
        "GND 路径：5 列 →(g 行跳线)→ 10 列 →(f 行跳线)→ 13 列\n"
        "A 键 = 3 列 ↔ 5 列(GND)    B 键 = 8 列 ↔ 10 列(GND)    C 键 = 15 列 ↔ 13 列(GND)\n"
        "黄点 = 开关的 4 只脚（h、j 行，两列间隔一列）。如果上电后某个键一直是“按下”，把那个开关原地转 90° 再插回同样 4 个孔。\n"
        "程序里三个按键脚设 INPUT_PULLUP，按下读到 LOW；蜂鸣脚用 PWM（tone/ledc）。",
        ha="center", va="top", fontsize=9, linespacing=1.6)
ax.set_title("面包板接线图（从正面看，屏幕在上方）  SYB-170 迷你面包板 17 列 × 10 行", fontsize=13, pad=14)
ax.set_xlim(-BB_W / 2 - 6, BB_W / 2 + 6)
ax.set_ylim(BB_Y0 - 27, BB_Y0 + BB_H + 4)
out = os.path.join(os.path.dirname(__file__), "..", "docs", "wiring.png")
fig.savefig(out, bbox_inches="tight", facecolor="white")
print("saved", out)
