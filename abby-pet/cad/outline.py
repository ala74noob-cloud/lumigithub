"""猫头轮廓（2D）：圆润的脸 + 两只阿比西尼亚大耳朵"""
import numpy as np
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union


def superellipse_half(rx, ry, n, cx, cy, upper, num=200):
    t = np.linspace(0, np.pi, num) if upper else np.linspace(np.pi, 2 * np.pi, num)
    c, s = np.cos(t), np.sin(t)
    x = cx + rx * np.sign(c) * np.abs(c) ** (2 / n)
    y = cy + ry * np.sign(s) * np.abs(s) ** (2 / n)
    return np.stack([x, y], 1)


def face_polygon():
    """脸：上半略尖（楔形头），下半是鼓鼓的腮帮子"""
    top = superellipse_half(rx=41.0, ry=36.0, n=2.4, cx=0, cy=-1.5, upper=True)
    bot = superellipse_half(rx=41.0, ry=36.5, n=3.6, cx=0, cy=-1.5, upper=False)
    pts = np.concatenate([top, bot[1:-1]])
    return Polygon(pts).buffer(0)


def ear_polygon(side):
    """阿比的耳朵：大、底宽、略向外张、耳尖微圆"""
    s = 1 if side == "R" else -1
    base_out = (s * 39.5, 9.0)
    base_in = (s * 9.0, 31.5)
    tip = (s * 35.0, 54.0)
    tri = Polygon([base_out, tip, base_in])
    # 耳尖倒圆
    return tri.buffer(-3.2, join_style=1).buffer(3.2, join_style=1)


def inner_ear_polygon(side):
    s = 1 if side == "R" else -1
    tri = Polygon([(s * 31.0, 19.5), (s * 33.0, 47.0), (s * 15.5, 32.5)])
    return tri.buffer(-2.0, join_style=1).buffer(2.0, join_style=1)


def head_outline():
    """整体外轮廓（用于后盖、示意图）"""
    u = unary_union([face_polygon(), ear_polygon("L"), ear_polygon("R")])
    return u.buffer(4.0, join_style=1).buffer(-4.0, join_style=1)


def engraving_lines():
    """正面刻线：额头 M 纹、胡须、ω 嘴"""
    lines = []
    # 阿比的额头 "M" 纹
    lines.append(LineString([(-7.5, 25.6), (-5.0, 28.6), (-2.2, 26.4), (0.0, 29.0),
                             (2.2, 26.4), (5.0, 28.6), (7.5, 25.6)]))
    # 胡须：每边 3 根，略向外散开
    for s in (-1, 1):
        for (y0, y1, x1) in ((-19.5, -17.5, 33.0), (-22.0, -22.0, 33.0), (-24.5, -26.0, 31.5)):
            lines.append(LineString([(s * 21.5, y0), (s * x1, y1)]))
    # ω 嘴
    t = np.linspace(0, np.pi, 24)
    for s in (-1, 1):
        cx = s * 2.4
        pts = [(cx + 2.4 * np.cos(a), -31.0 - 1.5 * np.sin(a)) for a in t]
        lines.append(LineString(pts))
    return lines

