"""2D 布局检查：把所有内部零件画在一张俯视图上，并做碰撞断言"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from shapely.geometry import Point, box, Polygon
from shapely.affinity import translate
from params import *
from outline import *


def cap_outline(name):
    x, dx, dy = KEYS[name]
    cx, cy = x + dx, Y_SW + dy
    if name == "B":
        w, h = NOSE_W, NOSE_H
        tri = Polygon([(-w / 2, h / 2), (w / 2, h / 2), (0, -h / 2)])
        shape = tri.buffer(-1.4, join_style=1).buffer(1.4, join_style=1)
        # 鼻子上缘略向上鼓
        shape = shape.union(Point(0, h / 2 - 1.6).buffer(1.0).buffer(0))
        shape = shape.buffer(0.3, join_style=1).buffer(-0.3, join_style=1)
    else:
        t = np.linspace(0, 2 * np.pi, 90)
        shape = Polygon(np.stack([PAD_W / 2 * np.cos(t), PAD_H / 2 * np.sin(t)], 1))
    return translate(shape, cx, cy)


def interior():
    return face_polygon().buffer(-WALL, join_style=1)


def plug_positions():
    """杜邦公头插的位置 (列, 行, 名称)"""
    return [(3, "f", "A"), (5, "f", "GND"), (8, "f", "B"), (15, "f", "C"), (17, "f", "BUZ")]


def check(verbose=True):
    inner = interior()
    errs = []
    cav = Point(0, YC).buffer(CAV_D / 2)
    board = Point(0, YC).buffer(43.5 / 2)
    bb = box(-BB_W / 2 - BB_POCKET_CLR - 1.2, BB_Y0 - BB_POCKET_CLR - 1.2,
             BB_W / 2 + BB_POCKET_CLR + 1.2, BB_Y0 + BB_H + BB_POCKET_CLR + 1.2)
    if not inner.contains(bb):
        errs.append("面包板槽超出外壳内腔")
    if not inner.buffer(-0.5).contains(Point(0, YC).buffer(LOC_ARC_OD / 2)):
        errs.append("屏幕定位弧超出内腔")
    for n in KEYS:
        rim = cap_outline(n).buffer(CAP_CLR + FLANGE_EXTRA + 0.25 + RIM_W)
        if rim.intersects(board):
            errs.append(f"按键 {n} 导向框与屏幕板重叠")
        if not inner.contains(rim):
            errs.append(f"按键 {n} 导向框超出内腔")
    names = list(KEYS)
    for i in range(3):
        for j in range(i + 1, 3):
            a = cap_outline(names[i]).buffer(CAP_CLR + FLANGE_EXTRA + 0.25)
            b = cap_outline(names[j]).buffer(CAP_CLR + FLANGE_EXTRA + 0.25)
            if a.distance(b) < 0.7:
                errs.append(f"按键 {names[i]}/{names[j]} 凸缘槽之间太薄 {a.distance(b):.2f}")
    for c, r, nm in plug_positions():
        p = box(col_x(c) - 1.3, row_y(r) - 1.3, col_x(c) + 1.3, row_y(r) + 1.3)
        if p.intersects(board):
            errs.append(f"杜邦头 {nm} 在屏幕板下方")
        for k in KEYS:
            if p.intersects(cap_outline(k).buffer(CAP_CLR + FLANGE_EXTRA + 0.25 + RIM_W)):
                errs.append(f"杜邦头 {nm} 在按键 {k} 凸缘下方")
    for (x, y) in BOSSES:
        b = Point(x, y).buffer(BOSS_D / 2)
        if not inner.contains(b.buffer(-0.01)):
            pass  # 螺丝柱允许与侧壁相连
        if b.intersects(bb):
            errs.append(f"螺丝柱 {x,y} 与面包板槽重叠")
        if b.intersects(cav.buffer(1.2)):
            errs.append(f"螺丝柱 {x,y} 与屏幕区重叠")
        usb = box(-60, YC - USB_W / 2 - 1, -CAV_D / 2 + 1, YC + USB_W / 2 + 1)
        if b.intersects(usb):
            errs.append(f"螺丝柱 {x,y} 挡住 USB 通道")
    batt = box(BATT_C[0] - BATT[0] / 2 - 1.5, BATT_C[1] - BATT[1] / 2 - 1.5,
               BATT_C[0] + BATT[0] / 2 + 1.5, BATT_C[1] + BATT[1] / 2 + 1.5)
    piezo = Point(*PIEZO_C).buffer(PIEZO_D / 2 + 1.5)
    # 电池叠在面包板上半区：不能盖住下半区 f/g 行插线孔
    if BATT_C[1] - BATT[1] / 2 < row_y("f") + 1.5:
        errs.append("电池盖住了面包板 f 行插孔")
    if BATT_Z[1] > SCREEN_ZONE - 0.8:
        errs.append("电池太厚，顶到屏幕板")
    for nm, shp in (("压电片", piezo),):
        if not inner.contains(shp):
            errs.append(f"{nm} 超出内腔")
        if nm == "压电片" and shp.intersects(bb):
            errs.append(f"{nm} 与面包板重叠")
        for (x, y) in BOSSES:
            if shp.intersects(Point(x, y).buffer(BOSS_D / 2 + 0.3)):
                errs.append(f"{nm} 与螺丝柱 {x,y} 重叠")

    for (x, y) in BB_POSTS:
        p = box(x - POST_SIZE / 2, y - POST_SIZE / 2, x + POST_SIZE / 2, y + POST_SIZE / 2)
        if p.intersects(board):
            errs.append(f"定位柱 {x,y} 碰屏幕板")
        usb = box(-60, YC - USB_W / 2, -CAV_D / 2 + 1, YC + USB_W / 2)
        if p.intersects(usb):
            errs.append(f"定位柱 {x,y} 挡住 USB")
        if not box(-BB_W / 2, BB_Y0, BB_W / 2, BB_Y0 + BB_H).intersects(p):
            errs.append(f"定位柱 {x,y} 碰不到面包板")
        for c in range(1, 18):
            for r in ROW_OFF:
                if p.intersects(Point(col_x(c), row_y(r)).buffer(0.6)):
                    errs.append(f"定位柱 {x,y} 压住了孔 {c}{r}")
    # 正面刻线必须在平整区域内（避开圆角区和各个孔）
    flat = face_polygon().buffer(-FRONT_ROUND - 0.3)
    holes = [Point(0, YC).buffer(WIN_D / 2 + WIN_CHAMFER + 1.0)]
    holes += [cap_outline(k).buffer(CAP_CLR + 0.9) for k in KEYS]
    for ln in engraving_lines():
        g = ln.buffer(0.5)
        if not flat.contains(g):
            errs.append(f"刻线超出平面区 {list(ln.coords)[0]}")
        for h in holes:
            if g.intersects(h):
                errs.append(f"刻线离孔太近 {list(ln.coords)[0]}")
    if verbose:
        print("\n".join(errs) if errs else "布局检查通过 ✓")
    return errs


def draw(path):
    fig, ax = plt.subplots(figsize=(8, 8.6), dpi=130)

    def poly(g, **kw):
        geoms = getattr(g, "geoms", [g])
        for gg in geoms:
            x, y = gg.exterior.xy
            ax.fill(x, y, **kw)

    poly(head_outline(), fc="#e9b07a", ec="#7a4a24", lw=1.5)
    poly(interior(), fc="#f7e6d2", ec="#b08060", lw=0.8)
    for s in ("L", "R"):
        poly(inner_ear_polygon(s), fc="#f4b8b0", ec="#c07070", lw=0.6)
    poly(box(-BB_W / 2, BB_Y0, BB_W / 2, BB_Y0 + BB_H), fc="#ffffff", ec="#666", lw=1, alpha=0.9)
    for c in range(1, 18):
        for r in ROW_OFF:
            ax.plot(col_x(c), row_y(r), ".", ms=2.2, color="#999")
    poly(Point(0, YC).buffer(43.5 / 2), fc="#4a90d9", ec="#1d4f8a", lw=1, alpha=0.25)
    poly(Point(0, YC).buffer(WIN_D / 2), fc="none", ec="#1d4f8a", lw=1)
    for k in KEYS:
        poly(cap_outline(k).buffer(CAP_CLR + FLANGE_EXTRA), fc="none", ec="#999", lw=0.6)
        poly(cap_outline(k), fc="#f28c9a" if k == "B" else "#fbe7c6", ec="#a0505a", lw=1)
        x = KEYS[k][0]
        poly(box(x - 3, Y_SW - 3, x + 3, Y_SW + 3), fc="#333", ec="#000", alpha=0.6)
        ax.text(x, Y_SW, k, color="w", ha="center", va="center", fontsize=8, weight="bold")
    for c, r, nm in plug_positions():
        poly(box(col_x(c) - 1.27, row_y(r) - 1.27, col_x(c) + 1.27, row_y(r) + 1.27), fc="#e74c3c", ec="#900")
    poly(box(BATT_C[0] - BATT[0] / 2, BATT_C[1] - BATT[1] / 2, BATT_C[0] + BATT[0] / 2, BATT_C[1] + BATT[1] / 2),
         fc="#9bd17a", ec="#3c7a20", alpha=0.6)
    poly(Point(*PIEZO_C).buffer(PIEZO_D / 2), fc="#d9c27a", ec="#8a7020", alpha=0.6)
    for (x, y) in BOSSES:
        poly(Point(x, y).buffer(BOSS_D / 2), fc="#888", ec="#333")
    for (x, y) in BB_POSTS:
        poly(box(x - POST_SIZE / 2, y - POST_SIZE / 2, x + POST_SIZE / 2, y + POST_SIZE / 2), fc="#555")
    poly(box(-46, YC - USB_W / 2, -CAV_D / 2, YC + USB_W / 2), fc="#c0392b", alpha=0.3, ec="#c0392b")
    for ln in engraving_lines():
        x, y = ln.xy
        ax.plot(x, y, color="#7a4a24", lw=1)
    ax.set_aspect("equal")
    ax.grid(alpha=0.2)
    ax.set_title("Layout check (front view, mm)")
    fig.savefig(path, bbox_inches="tight")


if __name__ == "__main__":
    errs = check()
    draw(sys.argv[1] if len(sys.argv) > 1 else "layout.png")
