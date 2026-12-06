"""生成全部 STL：python build.py  → ../stl/*.stl

外形（圆润曲面）用 SDF + marching cubes 生成，内部结构用 manifold3d 布尔运算。
"""
import os
import numpy as np
import manifold3d as m3
import trimesh
from matplotlib.path import Path as MPath
from scipy import ndimage
from skimage import measure
import fast_simplification
import shapely
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from params import *
from outline import *
from layout_check import cap_outline, check

OUT = os.path.join(os.path.dirname(__file__), "..", "stl")
RES = 0.25  # SDF 网格精度 mm


# ---------------------------------------------------------------- 工具
def sdf2d(poly, xs, ys):
    """多边形的精确 2D 有符号距离场（内部为负）"""
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    pts = shapely.points(X.ravel(), Y.ravel())
    d = shapely.distance(pts, poly.boundary)
    inside = shapely.contains_xy(poly, X.ravel(), Y.ravel())
    return np.where(inside, -d, d).reshape(X.shape)


def rounded_slab(d2, z, z_top, z_bot, r_top, r_bot):
    """把 2D 距离场沿 z 拉伸成上下带圆角的实体（内部为负）"""
    def part(qx, qz, r):
        return np.minimum(np.maximum(qx, qz), 0) + np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) - r
    top = part(d2 + r_top, z - (z_top - r_top), r_top)
    bot = part(d2 + r_bot, (z_bot + r_bot) - z, r_bot)
    return np.maximum(top, bot)


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def mesh_from_sdf(field, origin, res, target_faces=None):
    f = np.pad(field, 1, constant_values=1.0)
    verts, faces, _, _ = measure.marching_cubes(f, 0.0, spacing=(res, res, res))
    verts += np.asarray(origin) - res
    if target_faces and len(faces) > target_faces:
        verts, faces = fast_simplification.simplify(verts.astype(np.float32), faces.astype(np.int32),
                                                    1 - target_faces / len(faces))
    tm = trimesh.Trimesh(verts, faces, process=True)
    tm.merge_vertices()
    if tm.volume < 0:
        tm.invert()
    return to_manifold(tm)


def to_manifold(tm):
    mesh = m3.Mesh(vert_properties=np.asarray(tm.vertices, np.float32),
                   tri_verts=np.asarray(tm.faces, np.uint32))
    man = m3.Manifold(mesh)
    assert man.status() == m3.Error.NoError, man.status()
    return man


def to_trimesh(man):
    mm = man.to_mesh()
    return trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts), process=False)


def cs(shape):
    """shapely → manifold CrossSection"""
    geoms = getattr(shape, "geoms", [shape])
    polys = []
    for g in geoms:
        g = g.simplify(0.01)
        polys.append(np.asarray(g.exterior.coords)[:-1][::1])
        for ring in g.interiors:
            polys.append(np.asarray(ring.coords)[:-1])
    return m3.CrossSection(polys, m3.FillRule.EvenOdd)


def prism(shape, z0, z1):
    return m3.Manifold.extrude(cs(shape), z1 - z0).translate((0, 0, z0))


def cyl(x, y, d, z0, z1, n=64):
    return m3.Manifold.cylinder(z1 - z0, d / 2, d / 2, n).translate((x, y, z0))


def cube(x0, y0, z0, x1, y1, z1):
    return m3.Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def export(man, name):
    tm = to_trimesh(man)
    path = os.path.join(OUT, name)
    tm.export(path)
    bb = tm.bounds
    print(f"{name:28s} {bb[1][0]-bb[0][0]:6.1f} x {bb[1][1]-bb[0][1]:6.1f} x {bb[1][2]-bb[0][2]:5.1f} mm"
          f"  体积 {tm.volume/1000:5.1f} cm³  三角面 {len(tm.faces)}  水密={tm.is_watertight}")
    return tm


# ---------------------------------------------------------------- 前壳
def front_shell():
    face = face_polygon()
    ears = unary_union([ear_polygon("L"), ear_polygon("R")])
    xs = np.arange(-50, 50 + RES, RES)
    ys = np.arange(-44, 62 + RES, RES)
    zs = np.arange(Z_REAR - 1.0, 1.0 + RES, RES)
    d_face = sdf2d(face, xs, ys)[:, :, None]
    d_ears = sdf2d(ears, xs, ys)[:, :, None]
    Z = zs[None, None, :]
    body = rounded_slab(d_face, Z, 0.0, Z_REAR, FRONT_ROUND, REAR_ROUND)
    ear = rounded_slab(d_ears, Z, 0.0, EAR_BACK, 3.0, 3.0)
    outer = smin(body, ear, 3.0)
    inner = rounded_slab(d_face + WALL, Z, -FRONT, Z_REAR - 5, FRONT_ROUND - FRONT, 0.01)
    shell = np.maximum(outer, -inner)
    del body, ear, outer, inner
    print("marching cubes …")
    sh = mesh_from_sdf(shell.astype(np.float32), (xs[0], ys[0], zs[0]), RES, target_faces=400_000)

    add, sub = [], []
    # ---- 屏幕：窗口 + 倒角 + 挡边 + 容纳腔 + 定位弧
    sub.append(cyl(0, YC, WIN_D, -5, 2))
    sub.append(m3.Manifold.cylinder(WIN_CHAMFER + 0.01, WIN_D / 2, WIN_D / 2 + WIN_CHAMFER, 128)
               .translate((0, YC, -WIN_CHAMFER)))
    sub.append(cyl(0, YC, CAV_D, SCREEN_ZONE - 20, -LIP, 160))
    arcs = []
    for a in LOC_ARC_ANGLES:
        t = np.radians(np.linspace(a - LOC_ARC_SPAN / 2, a + LOC_ARC_SPAN / 2, 24))
        ro, ri = LOC_ARC_OD / 2, CAV_D / 2
        pts = [(ro * np.cos(v), YC + ro * np.sin(v)) for v in t] + \
              [(ri * np.cos(v), YC + ri * np.sin(v)) for v in t[::-1]]
        arcs.append(Polygon(pts))
    add.append(prism(unary_union(arcs), LOC_ARC_Z, -LIP + 0.01))
    # ---- USB-C 通道（左侧）
    sub.append(cube(-60, YC - USB_W / 2, USB_Z[0], -CAV_D / 2 + 1, YC + USB_W / 2, USB_Z[1]))
    # ---- 按键：脸上的孔 + 背面凸缘导向框
    for k in KEYS:
        cap = cap_outline(k)
        sub.append(prism(cap.buffer(CAP_CLR), -FRONT - 1, 2))
        pocket = cap.buffer(CAP_CLR + FLANGE_EXTRA + 0.25)
        rim = pocket.buffer(RIM_W)
        add.append(prism(rim.difference(pocket), -FRONT - RIM_DEPTH, -FRONT + 0.01))
    # ---- 面包板定位柱
    for (x, y) in BB_POSTS:
        add.append(cube(x - POST_SIZE / 2, y - POST_SIZE / 2, BB_TOP_Z, x + POST_SIZE / 2, y + POST_SIZE / 2, -FRONT + 0.01))
    # ---- 螺丝柱（与侧壁相连）
    inner_face = face_polygon().buffer(-WALL + 0.01)
    for (x, y) in BOSSES:
        boss = Point(x, y).buffer(BOSS_D / 2, 48)
        # 用一条筋把柱子连到最近的侧壁
        far = Point(x * 1.35, y * 1.35)
        web = unary_union([boss, Polygon([(x - 1, y), (x + 1, y), (far.x + 1, far.y), (far.x - 1, far.y)])
                           .buffer(0.6)]).intersection(face_polygon().buffer(-0.5))
        add.append(prism(web, Z_REAR, -FRONT + 0.01))
    # ---- 正面装饰：刻线 / 腮红 / 内耳凹槽
    eng = unary_union([ln.buffer(0.5, cap_style=1) for ln in engraving_lines()])
    sub.append(prism(eng, -0.7, 2))
    ins = unary_union([inner_ear_polygon("L"), inner_ear_polygon("R")])
    sub.append(prism(ins, -1.0, 6))

    shell_m = sh + m3.Manifold.batch_boolean(add, m3.OpType.Add)
    shell_m = shell_m ^ sh_hull_mask()  # 防止内部结构穿出外表面
    shell_m = shell_m - m3.Manifold.batch_boolean(sub, m3.OpType.Add)
    # 螺丝孔最后打
    holes = [cyl(x, y, BOSS_PILOT, Z_REAR - 1, Z_REAR + 9) for (x, y) in BOSSES]
    shell_m = shell_m - m3.Manifold.batch_boolean(holes, m3.OpType.Add)
    return shell_m


_mask = None


def sh_hull_mask():
    """外形包络（实心），用于裁掉伸出外表面的内部结构"""
    global _mask
    if _mask is None:
        face = face_polygon()
        ears = unary_union([ear_polygon("L"), ear_polygon("R")])
        r = 0.5
        xs = np.arange(-50, 50 + r, r)
        ys = np.arange(-44, 62 + r, r)
        zs = np.arange(Z_REAR - 1.0, 1.0 + r, r)
        Z = zs[None, None, :]
        body = rounded_slab(sdf2d(face, xs, ys)[:, :, None] + 0.3, Z, 0.0, Z_REAR, FRONT_ROUND, REAR_ROUND)
        ear = rounded_slab(sdf2d(ears, xs, ys)[:, :, None], Z, 0.0, EAR_BACK, 3.0, 3.0)
        _mask = mesh_from_sdf(smin(body, ear, 3.0).astype(np.float32), (xs[0], ys[0], zs[0]), r, 150_000)
    return _mask


# ---------------------------------------------------------------- 后盖
def back_cover():
    face = face_polygon()
    r = 0.2
    xs = np.arange(-46, 46 + r, r)
    ys = np.arange(-42, 40 + r, r)
    zs = np.arange(Z_REAR - COVER_T - 0.6, Z_REAR + 0.6, r)
    Z = zs[None, None, :]
    d = sdf2d(face, xs, ys)[:, :, None]
    plate = rounded_slab(d, Z, Z_REAR, Z_REAR - COVER_T, 0.01, 1.2)
    cov = mesh_from_sdf(plate.astype(np.float32), (xs[0], ys[0], zs[0]), r, 120_000)

    add, sub = [], []
    # 止口（插进前壳内腔，对位用），绕开螺丝柱
    lip_out = face.buffer(-WALL - 0.2, join_style=1)
    lip = lip_out.difference(lip_out.buffer(-1.2, join_style=1))
    for (x, y) in BOSSES:
        lip = lip.difference(Point(x, y).buffer(BOSS_D / 2 + 0.4).union(
            Polygon([(x - 1.8, y), (x + 1.8, y), (x * 1.35 + 1.8, y * 1.35), (x * 1.35 - 1.8, y * 1.35)])))
    add.append(prism(lip, Z_REAR - 0.01, Z_REAR + 2.0))
    # 面包板槽
    bx0, by0 = -BB_W / 2 - BB_POCKET_CLR, BB_Y0 - BB_POCKET_CLR
    bx1, by1 = BB_W / 2 + BB_POCKET_CLR, BB_Y0 + BB_H + BB_POCKET_CLR
    pocket = box(bx0, by0, bx1, by1)
    add.append(prism(pocket.buffer(1.2, join_style=2).difference(pocket), Z_REAR - 0.01, Z_REAR + 2.0))
    # 压电片定位圈 + 出声孔
    pz = Point(*PIEZO_C)
    add.append(prism(pz.buffer(PIEZO_D / 2 + 1.6).difference(pz.buffer(PIEZO_D / 2 + 0.4)), Z_REAR - 0.01, Z_REAR + 1.2))
    for i, (rr, n) in enumerate(((0, 1), (3.2, 6), (6.2, 12))):
        for k in range(n):
            a = 2 * np.pi * k / n + (0.26 if i == 2 else 0)
            sub.append(cyl(PIEZO_C[0] + rr * np.cos(a), PIEZO_C[1] + rr * np.sin(a), 1.6, Z_REAR - 5, Z_REAR + 1))
    # 螺丝孔 + 沉头
    for (x, y) in BOSSES:
        sub.append(cyl(x, y, SCREW_CLEAR, Z_REAR - 5, Z_REAR + 5))
        sub.append(cyl(x, y, SCREW_HEAD_D, Z_REAR - 5, Z_REAR - COVER_T + SCREW_HEAD_DEPTH))
    # 背面刻一个猫爪印
    paw = [Point(0, -14).buffer(5.2).union(Point(0, -16.2).buffer(4.2))]
    for (x, y, rr) in ((-6.0, -7.0, 2.1), (-2.2, -4.6, 2.2), (2.2, -4.6, 2.2), (6.0, -7.0, 2.1)):
        paw.append(Point(x, y).buffer(rr))
    sub.append(prism(unary_union(paw), Z_REAR - 5, Z_REAR - COVER_T + 0.5))

    c = cov + m3.Manifold.batch_boolean(add, m3.OpType.Add)
    c = c - m3.Manifold.batch_boolean(sub, m3.OpType.Add)
    return c


# ---------------------------------------------------------------- 按键（键帽 + 凸缘 + 按杆，一体）
def key_part(k):
    x, dx, dy = KEYS[k]
    cap = cap_outline(k)
    r = 0.08
    minx, miny, maxx, maxy = cap.bounds
    xs = np.arange(minx - 1, maxx + 1 + r, r)
    ys = np.arange(miny - 1, maxy + 1 + r, r)
    zs = np.arange(-FRONT - 0.5, CAP_PROUD + 0.5, r)
    Z = zs[None, None, :]
    d = sdf2d(cap, xs, ys)[:, :, None]
    top = rounded_slab(d, Z, CAP_PROUD, -FRONT - 0.2, 1.1, 0.01)
    body = mesh_from_sdf(top.astype(np.float32), (xs[0], ys[0], zs[0]), r, 40_000)
    flange = prism(cap.buffer(FLANGE_EXTRA), -FRONT - FLANGE_T, -FRONT)
    stem_bottom = SW_TOP_Z + STEM_GAP
    stem = cyl(x, Y_SW, STEM_D, stem_bottom, -FRONT - FLANGE_T + 0.01, 48)
    part = body + flange + stem
    # 按杆底部做一个小凹坑，扣住开关按杆，不易滑
    part = part - cyl(x, Y_SW, 2.2, stem_bottom - 1, stem_bottom + 0.4, 32)
    return part


def ear_insert(side):
    p = inner_ear_polygon(side).buffer(-0.15, join_style=1)
    r = 0.1
    minx, miny, maxx, maxy = p.bounds
    xs = np.arange(minx - 1, maxx + 1 + r, r)
    ys = np.arange(miny - 1, maxy + 1 + r, r)
    zs = np.arange(-1.5, 1.2, r)
    Z = zs[None, None, :]
    f = rounded_slab(sdf2d(p, xs, ys)[:, :, None], Z, 0.6, -1.0, 0.6, 0.01)
    return mesh_from_sdf(f.astype(np.float32), (xs[0], ys[0], zs[0]), r, 30_000)


if __name__ == "__main__":
    assert not check(verbose=True), "布局检查没通过"
    os.makedirs(OUT, exist_ok=True)
    parts = {}
    parts["01_front_shell.stl"] = front_shell()
    parts["02_back_cover.stl"] = back_cover()
    parts["03_key_A_left_pad.stl"] = key_part("A")
    parts["04_key_B_nose.stl"] = key_part("B")
    parts["05_key_C_right_pad.stl"] = key_part("C")
    parts["06_ear_insert_L.stl"] = ear_insert("L")
    parts["07_ear_insert_R.stl"] = ear_insert("R")
    for name, man in parts.items():
        export(man, name)
