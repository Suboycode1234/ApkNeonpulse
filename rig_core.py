"""Centimeter/inch vertex-by-vertex polyhedron modeler, explicit quad/tri builder, and formal Joint Registry."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import math
from panda3d.core import NodePath

from geometry import _finalize_geom

CM = 0.01
INCH = 0.0254

_PART_CACHE: dict[tuple, tuple[NodePath, PartRecord]] = {}


def cm_to_in(v_cm: float) -> float:
    return v_cm / 2.54


def v_cm(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Convert centimeter coordinates (x, y, z) to Panda3D world units (meters)."""
    return (x * CM, y * CM, z * CM)


def v_in(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Convert inch coordinates (x, y, z) to Panda3D world units (meters)."""
    return (x * INCH, y * INCH, z * INCH)


def _v_sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_add(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _v_scale(a: tuple[float, float, float], s: float) -> tuple[float, float, float]:
    return (a[0] * s, a[1] * s, a[2] * s)


def _v_dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _v_cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_len(a: tuple[float, float, float]) -> float:
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _v_norm(
    a: tuple[float, float, float],
    fallback: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> tuple[float, float, float]:
    l = _v_len(a)
    if l < 1e-9:
        return fallback
    inv = 1.0 / l
    return (a[0] * inv, a[1] * inv, a[2] * inv)


@dataclass
class JointSpec:
    name: str
    parent: str | None
    offset_m: tuple[float, float, float]
    offset_cm: tuple[float, float, float]
    offset_in: tuple[float, float, float]
    dof: str = "H/P/R"
    limits_deg: str = "free"
    role: str = ""


@dataclass
class PartRecord:
    name: str
    joint: str
    vertices: int
    quads: int
    triangles: int
    bbox_cm: tuple[float, float, float]
    bbox_in: tuple[float, float, float]


def _subdivide_triangles(
    positions: list[tuple[float, float, float]],
    triangles: list[tuple[int, int, int]],
    iterations: int = 1,
    smooth_weight: float = 0.35,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    verts = list(positions)
    tris = list(triangles)
    for _ in range(max(0, iterations)):
        edge_mid: dict[tuple[int, int], int] = {}
        new_tris: list[tuple[int, int, int]] = []

        def midpoint(i0: int, i1: int) -> int:
            key = (i0, i1) if i0 < i1 else (i1, i0)
            idx = edge_mid.get(key)
            if idx is None:
                p0, p1 = verts[i0], verts[i1]
                idx = len(verts)
                verts.append(((p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5, (p0[2] + p1[2]) * 0.5))
                edge_mid[key] = idx
            return idx

        for a, b, c in tris:
            ab = midpoint(a, b)
            bc = midpoint(b, c)
            ca = midpoint(c, a)
            new_tris.append((a, ab, ca))
            new_tris.append((ab, b, bc))
            new_tris.append((ca, bc, c))
            new_tris.append((ab, bc, ca))

        if smooth_weight > 0.0:
            neighbors: list[set[int]] = [set() for _ in range(len(verts))]
            for a, b, c in new_tris:
                neighbors[a].update((b, c))
                neighbors[b].update((a, c))
                neighbors[c].update((a, b))
            smoothed: list[tuple[float, float, float]] = []
            w = min(0.85, max(0.0, smooth_weight))
            for idx, p in enumerate(verts):
                nbrs = neighbors[idx]
                if not nbrs:
                    smoothed.append(p)
                    continue
                ax = sum(verts[n][0] for n in nbrs) / len(nbrs)
                ay = sum(verts[n][1] for n in nbrs) / len(nbrs)
                az = sum(verts[n][2] for n in nbrs) / len(nbrs)
                smoothed.append((p[0] + (ax - p[0]) * w, p[1] + (ay - p[1]) * w, p[2] + (az - p[2]) * w))
            verts = smoothed
        tris = new_tris
    return verts, tris


def _auto_uvs(positions: list[tuple[float, float, float]]) -> list[tuple[float, float]]:
    if not positions:
        return []
    zs = [p[2] for p in positions]
    z_min = min(zs)
    z_span = max(1e-4, max(zs) - z_min)
    uvs = []
    for x, y, z in positions:
        u = (math.atan2(y, x) / (2.0 * math.pi)) + 0.5
        v = (z - z_min) / z_span
        uvs.append((u, v))
    return uvs


def _signed_volume(positions: list[tuple[float, float, float]], triangles: list[tuple[int, int, int]]) -> float:
    vol6 = 0.0
    for a, b, c in triangles:
        p0, p1, p2 = positions[a], positions[b], positions[c]
        vol6 += _v_dot(p0, _v_cross(p1, p2))
    return vol6 / 6.0


def build_poly_mesh(
    name: str,
    vertices_m: list[tuple[float, float, float]],
    quads: list[tuple[int, int, int, int]] | None = None,
    triangles: list[tuple[int, int, int]] | None = None,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    emissive: bool = False,
    smooth: bool = False,
    two_sided: bool = False,
    subdiv: int = 0,
    auto_orient: bool = False,
    cache_key: tuple | None = None,
) -> tuple[NodePath, PartRecord]:
    """Compile explicit vertices, corners, quads, and triangles into a Panda3D NodePath & PartRecord."""
    if cache_key is not None and cache_key in _PART_CACHE:
        proto_np, proto_rec = _PART_CACHE[cache_key]
        np = proto_np.copyTo(NodePath())
        np.setName(name)
        return np, replace(proto_rec, name=name)

    quad_list = list(quads or ())
    tri_list = list(triangles or ())
    for a, b, c, d in quad_list:
        tri_list.append((a, b, c))
        tri_list.append((a, c, d))

    verts = list(vertices_m)
    if auto_orient and verts and tri_list:
        if _signed_volume(verts, tri_list) < 0.0:
            tri_list = [(a, c, b) for (a, b, c) in tri_list]

    if subdiv > 0 and tri_list:
        verts, tri_list = _subdivide_triangles(verts, tri_list, iterations=subdiv, smooth_weight=0.35)

    valid_tris: list[tuple[int, int, int]] = []
    face_norms: list[tuple[float, float, float]] = []
    for a, b, c in tri_list:
        p0, p1, p2 = verts[a], verts[b], verts[c]
        cr = _v_cross(_v_sub(p1, p0), _v_sub(p2, p0))
        if _v_len(cr) > 1e-11:
            valid_tris.append((a, b, c))
            face_norms.append(cr)

    if not valid_tris or not verts:
        empty_rec = PartRecord(name=name, joint="", vertices=0, quads=0, triangles=0, bbox_cm=(0.0, 0.0, 0.0), bbox_in=(0.0, 0.0, 0.0))
        return NodePath(name), empty_rec

    xs = [p[0] for p in verts]
    ys = [p[1] for p in verts]
    zs = [p[2] for p in verts]
    dx_cm = (max(xs) - min(xs)) * 100.0
    dy_cm = (max(ys) - min(ys)) * 100.0
    dz_cm = (max(zs) - min(zs)) * 100.0
    bbox_cm = (round(dx_cm, 2), round(dy_cm, 2), round(dz_cm, 2))
    bbox_in = (round(cm_to_in(dx_cm), 2), round(cm_to_in(dy_cm), 2), round(cm_to_in(dz_cm), 2))

    uvs = _auto_uvs(verts)
    if smooth:
        accum = [[0.0, 0.0, 0.0] for _ in range(len(verts))]
        for (a, b, c), fn in zip(valid_tris, face_norms):
            for idx in (a, b, c):
                accum[idx][0] += fn[0]
                accum[idx][1] += fn[1]
                accum[idx][2] += fn[2]
        packed_verts = []
        for idx, pos in enumerate(verts):
            n = _v_norm((accum[idx][0], accum[idx][1], accum[idx][2]))
            packed_verts.append((pos, n, uvs[idx]))
        geom_np = _finalize_geom(name, packed_verts, valid_tris, color=color, emissive=emissive, two_sided=two_sided)
        vert_count = len(verts)
    else:
        flat_verts = []
        flat_tris = []
        for (a, b, c), fn in zip(valid_tris, face_norms):
            n = _v_norm(fn)
            base = len(flat_verts)
            flat_verts.append((verts[a], n, uvs[a]))
            flat_verts.append((verts[b], n, uvs[b]))
            flat_verts.append((verts[c], n, uvs[c]))
            flat_tris.append((base, base + 1, base + 2))
        geom_np = _finalize_geom(name, flat_verts, flat_tris, color=color, emissive=emissive, two_sided=two_sided)
        vert_count = len(verts)

    rec = PartRecord(
        name=name,
        joint="",
        vertices=vert_count,
        quads=len(quad_list) * (4 ** subdiv) if subdiv > 0 else len(quad_list),
        triangles=len(valid_tris),
        bbox_cm=bbox_cm,
        bbox_in=bbox_in,
    )
    if cache_key is not None:
        _PART_CACHE[cache_key] = (geom_np, rec)
        np = geom_np.copyTo(NodePath())
        np.setName(name)
        return np, replace(rec, name=name)
    return geom_np, rec


def _combine_records(name: str, recs: list[PartRecord]) -> PartRecord:
    if not recs:
        return PartRecord(name=name, joint="", vertices=0, quads=0, triangles=0, bbox_cm=(0.0, 0.0, 0.0), bbox_in=(0.0, 0.0, 0.0))
    verts = sum(r.vertices for r in recs)
    quads = sum(r.quads for r in recs)
    tris = sum(r.triangles for r in recs)
    bx = max(r.bbox_cm[0] for r in recs)
    by = max(r.bbox_cm[1] for r in recs)
    bz = max(r.bbox_cm[2] for r in recs)
    return PartRecord(
        name=name,
        joint="",
        vertices=verts,
        quads=quads,
        triangles=tris,
        bbox_cm=(round(bx, 2), round(by, 2), round(bz, 2)),
        bbox_in=(round(cm_to_in(bx), 2), round(cm_to_in(by), 2), round(cm_to_in(bz), 2)),
    )


def _loft_rings_cm(
    name: str,
    rings_cm: list[tuple],
    segments: int = 16,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    emissive: bool = False,
    smooth: bool = False,
    bevel_power: float = 0.88,
    ridge_amp: float = 0.0,
    ridge_freq: int = 0,
    subdiv: int = 0,
    cap_bottom: bool = True,
    cap_top: bool = True,
) -> tuple[NodePath, PartRecord]:
    """Explicitly place corner vertices & quads along centimeter cross-section rings."""
    key = (
        "loft_cm",
        tuple(tuple(round(float(x), 3) for x in r) for r in rings_cm),
        segments,
        tuple(round(c, 4) for c in color),
        emissive,
        smooth,
        round(bevel_power, 3),
        round(ridge_amp, 4),
        ridge_freq,
        subdiv,
        cap_bottom,
        cap_top,
    )
    if key in _PART_CACHE:
        proto, prec = _PART_CACHE[key]
        np = proto.copyTo(NodePath())
        np.setName(name)
        return np, replace(prec, name=name)

    norm_rings: list[tuple[float, float, float, float, float, float, float]] = []
    for r in rings_cm:
        if len(r) == 5:
            norm_rings.append((r[0], max(0.05, r[1]), max(0.05, r[2]), r[3], r[4], 1.0, 1.0))
        else:
            norm_rings.append((r[0], max(0.05, r[1]), max(0.05, r[2]), r[3], r[4], r[5], r[6]))

    verts: list[tuple[float, float, float]] = []
    quads: list[tuple[int, int, int, int]] = []
    tris: list[tuple[int, int, int]] = []
    stride = segments + 1

    for z_cm, rx_cm, ry_cm, cx_cm, cy_cm, f_sc, b_sc in norm_rings:
        for j in range(stride):
            theta = 2.0 * math.pi * (j / segments)
            ct = math.cos(theta)
            st = math.sin(theta)
            if abs(bevel_power - 1.0) > 1e-4:
                ct = math.copysign(abs(ct) ** bevel_power, ct)
                st = math.copysign(abs(st) ** bevel_power, st)
            mod = 1.0 + (ridge_amp * math.cos(ridge_freq * theta) if (ridge_amp != 0.0 and ridge_freq > 0) else 0.0)
            y_mult = f_sc if st >= 0.0 else b_sc
            verts.append(v_cm(cx_cm + rx_cm * ct * mod, cy_cm + ry_cm * st * mod * y_mult, z_cm))

    for i in range(len(norm_rings) - 1):
        for j in range(segments):
            a = i * stride + j
            b = i * stride + (j + 1)
            c = (i + 1) * stride + (j + 1)
            d = (i + 1) * stride + j
            quads.append((a, b, c, d))

    if cap_bottom and (norm_rings[0][1] > 0.1 or norm_rings[0][2] > 0.1):
        z0, _, _, cx0, cy0, _, _ = norm_rings[0]
        c_idx = len(verts)
        verts.append(v_cm(cx0, cy0, z0))
        for j in range(segments):
            tris.append((c_idx, j + 1, j))

    if cap_top and (norm_rings[-1][1] > 0.1 or norm_rings[-1][2] > 0.1):
        z1, _, _, cx1, cy1, _, _ = norm_rings[-1]
        c_idx = len(verts)
        verts.append(v_cm(cx1, cy1, z1))
        base = (len(norm_rings) - 1) * stride
        for j in range(segments):
            tris.append((c_idx, base + j, base + j + 1))

    return build_poly_mesh(
        name,
        verts,
        quads=quads,
        triangles=tris,
        color=color,
        emissive=emissive,
        smooth=smooth,
        subdiv=subdiv,
        cache_key=key,
    )


def make_beveled_plate_cm(
    name: str,
    corners_xz_cm: list[tuple[float, float]],
    depth_cm: float,
    chamfer_cm: float = 1.2,
    curve_x: float = 0.0,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    emissive: bool = False,
    smooth: bool = False,
    subdiv: int = 0,
) -> tuple[NodePath, PartRecord]:
    """Build an explicit 4-loop chamfered armor plate from exact XZ corner coordinates in cm."""
    key = (
        "plate_cm",
        tuple((round(x, 3), round(z, 3)) for x, z in corners_xz_cm),
        round(depth_cm, 3),
        round(chamfer_cm, 3),
        round(curve_x, 4),
        tuple(round(c, 4) for c in color),
        emissive,
        smooth,
        subdiv,
    )
    if key in _PART_CACHE:
        proto, prec = _PART_CACHE[key]
        np = proto.copyTo(NodePath())
        np.setName(name)
        return np, replace(prec, name=name)

    pts = list(corners_xz_cm)
    k = len(pts)
    area2 = sum(pts[i][0] * pts[(i + 1) % k][1] - pts[(i + 1) % k][0] * pts[i][1] for i in range(k))
    if area2 < 0.0:
        pts.reverse()

    cx = sum(p[0] for p in pts) / k
    cz = sum(p[1] for p in pts) / k
    ch = min(chamfer_cm, depth_cm * 0.42)

    outer_pts: list[tuple[float, float]] = []
    inner_pts: list[tuple[float, float]] = []
    for i in range(k):
        p_prev = pts[(i - 1) % k]
        p_cur = pts[i]
        p_next = pts[(i + 1) % k]
        e1x, e1z = p_cur[0] - p_prev[0], p_cur[1] - p_prev[1]
        e2x, e2z = p_next[0] - p_cur[0], p_next[1] - p_cur[1]
        l1 = max(1e-5, math.hypot(e1x, e1z))
        l2 = max(1e-5, math.hypot(e2x, e2z))
        mx = (e1z / l1) + (e2z / l2)
        mz = (-e1x / l1) + (-e2x / l2)
        ml = math.hypot(mx, mz)
        if ml < 1e-5:
            mx, mz = e1z / l1, -e1x / l1
        else:
            mx, mz = mx / ml, mz / ml
        outer_pts.append((p_cur[0] + mx * ch * 0.65, p_cur[1] + mz * ch * 0.65))
        inner_pts.append((p_cur[0] - mx * ch * 0.35, p_cur[1] - mz * ch * 0.35))

    hy = depth_cm * 0.5
    layers = [
        (inner_pts, -hy),
        (outer_pts, -hy + ch),
        (outer_pts, hy - ch),
        (inner_pts, hy),
    ]

    verts: list[tuple[float, float, float]] = []
    quads: list[tuple[int, int, int, int]] = []
    tris: list[tuple[int, int, int]] = []

    def warp_y(x_cm: float, y_cm: float) -> float:
        return y_cm - curve_x * (x_cm * x_cm) * CM

    for loop_pts, y0 in layers:
        for x_cm, z_cm in loop_pts:
            verts.append(v_cm(x_cm, warp_y(x_cm, y0), z_cm))

    for li in range(3):
        b0 = li * k
        b1 = (li + 1) * k
        for j in range(k):
            jn = (j + 1) % k
            quads.append((b0 + j, b0 + jn, b1 + jn, b1 + j))

    c_back = len(verts)
    verts.append(v_cm(cx, warp_y(cx, -hy), cz))
    for j in range(k):
        jn = (j + 1) % k
        tris.append((c_back, j, jn))

    c_front = len(verts)
    verts.append(v_cm(cx, warp_y(cx, hy), cz))
    top_base = 3 * k
    for j in range(k):
        jn = (j + 1) % k
        tris.append((c_front, top_base + jn, top_base + j))

    return build_poly_mesh(
        name,
        verts,
        quads=quads,
        triangles=tris,
        color=color,
        emissive=emissive,
        smooth=smooth,
        subdiv=subdiv,
        auto_orient=True,
        cache_key=key,
    )


def make_chamfered_limb_cm(
    name: str,
    length_cm: float,
    r_top_cm: float,
    r_mid_cm: float,
    r_bot_cm: float,
    color: tuple[float, float, float, float],
    armor_color: tuple[float, float, float, float],
    segments: int = 12,
    include_plate: bool = True,
) -> tuple[NodePath, PartRecord]:
    """Sculpt an octagonal chamfered limb shaft [0 .. -length_cm] plus beveled armor plate in cm."""
    root = NodePath(name)
    rings = [
        (-length_cm, r_bot_cm * 0.86, r_bot_cm * 0.86, 0.0, 0.0),
        (-length_cm * 0.84, r_bot_cm * 1.06, r_bot_cm * 1.06, 0.0, 0.5),
        (-length_cm * 0.48, r_mid_cm * 0.96, r_mid_cm * 1.08, 0.0, 1.0),
        (-length_cm * 0.16, r_top_cm * 1.06, r_top_cm * 1.08, 0.0, 0.5),
        (0.0, r_top_cm * 0.88, r_top_cm * 0.88, 0.0, 0.0),
    ]
    shaft, rec_s = _loft_rings_cm(
        f"{name}_shaft",
        rings,
        segments=segments,
        color=color,
        smooth=False,
        bevel_power=0.82,
        subdiv=1,
    )
    shaft.reparentTo(root)
    recs = [rec_s]

    if include_plate:
        plate, rec_p = make_beveled_plate_cm(
            f"{name}_guard",
            [
                (-r_bot_cm * 0.78, -length_cm * 0.86),
                (r_bot_cm * 0.78, -length_cm * 0.86),
                (r_top_cm * 0.96, -length_cm * 0.16),
                (0.0, -length_cm * 0.08),
                (-r_top_cm * 0.96, -length_cm * 0.16),
            ],
            depth_cm=max(2.0, r_mid_cm * 0.48),
            chamfer_cm=max(0.5, r_mid_cm * 0.10),
            curve_x=0.6,
            color=armor_color,
        )
        plate.setPos(0.0, r_mid_cm * 0.82 * CM, 0.0)
        plate.reparentTo(root)
        recs.append(rec_p)

    return root, _combine_records(name, recs)


def make_sculpted_torso_cm(
    name: str,
    height_cm: float,
    waist_w_cm: float,
    chest_w_cm: float,
    depth_cm: float,
    color: tuple[float, float, float, float],
    trim_color: tuple[float, float, float, float],
    crest_color: tuple[float, float, float, float],
    emissive_crest: bool = False,
    segments: int = 16,
    subdiv: int = 1,
) -> tuple[NodePath, PartRecord]:
    """Sculpt an asymmetric faceted torso cuirass with pectoral bevels, sternum & dorsal spine in cm."""
    root = NodePath(name)
    rings = [
        (0.0, waist_w_cm * 0.88, depth_cm * 0.78, 0.0, 0.0, 1.0, 1.0),
        (height_cm * 0.25, waist_w_cm * 1.02, depth_cm * 0.88, 0.0, 0.8, 1.05, 0.95),
        (height_cm * 0.56, chest_w_cm * 0.96, depth_cm * 1.04, 0.0, 1.6, 1.15, 0.92),
        (height_cm * 0.80, chest_w_cm * 1.04, depth_cm * 1.02, 0.0, 1.4, 1.12, 0.94),
        (height_cm, waist_w_cm * 0.62, depth_cm * 0.68, 0.0, 0.0, 1.0, 1.0),
    ]
    shell, rec_shell = _loft_rings_cm(
        f"{name}_shell",
        rings,
        segments=segments,
        color=color,
        smooth=False,
        bevel_power=0.80,
        ridge_amp=0.04,
        ridge_freq=6,
        subdiv=subdiv,
    )
    shell.reparentTo(root)
    recs = [rec_shell]

    # Front pectoral bevel plate
    pec, rec_pec = make_beveled_plate_cm(
        f"{name}_pectoral",
        [
            (-waist_w_cm * 0.72, height_cm * 0.28),
            (waist_w_cm * 0.72, height_cm * 0.28),
            (chest_w_cm * 0.86, height_cm * 0.62),
            (chest_w_cm * 0.58, height_cm * 0.88),
            (-chest_w_cm * 0.58, height_cm * 0.88),
            (-chest_w_cm * 0.86, height_cm * 0.62),
        ],
        depth_cm=depth_cm * 0.34,
        chamfer_cm=max(0.8, depth_cm * 0.07),
        curve_x=0.55,
        color=trim_color,
    )
    pec.setPos(0.0, depth_cm * 0.96 * CM, 0.0)
    pec.reparentTo(root)
    recs.append(rec_pec)

    # Sternum crest diamond
    sternum, rec_st = make_beveled_plate_cm(
        f"{name}_sternum",
        [
            (-waist_w_cm * 0.24, height_cm * 0.38),
            (waist_w_cm * 0.24, height_cm * 0.38),
            (waist_w_cm * 0.32, height_cm * 0.66),
            (0.0, height_cm * 0.84),
            (-waist_w_cm * 0.32, height_cm * 0.66),
        ],
        depth_cm=depth_cm * 0.20,
        chamfer_cm=max(0.5, depth_cm * 0.05),
        color=crest_color,
        emissive=emissive_crest,
    )
    sternum.setPos(0.0, depth_cm * 1.14 * CM, 0.0)
    sternum.reparentTo(root)
    recs.append(rec_st)

    # 3 Dorsal Spine vertebrae plates
    for idx in range(3):
        v_plate, rec_v = make_beveled_plate_cm(
            f"{name}_spine_{idx}",
            [
                (-waist_w_cm * 0.22, -height_cm * 0.08),
                (waist_w_cm * 0.22, -height_cm * 0.08),
                (waist_w_cm * 0.16, height_cm * 0.08),
                (-waist_w_cm * 0.16, height_cm * 0.08),
            ],
            depth_cm=depth_cm * 0.26,
            chamfer_cm=max(0.5, depth_cm * 0.05),
            color=trim_color,
        )
        v_plate.setPos(0.0, -depth_cm * 0.88 * CM, (height_cm * (0.22 + idx * 0.22)) * CM)
        v_plate.reparentTo(root)
        recs.append(rec_v)

    return root, _combine_records(name, recs)


def make_sculpted_helm_cm(
    name: str,
    width_cm: float,
    height_cm: float,
    depth_cm: float,
    primary_color: tuple[float, float, float, float],
    accent_color: tuple[float, float, float, float],
    style: str = "visor_knight",
    emissive_accent: bool = True,
    subdiv: int = 1,
) -> tuple[NodePath, PartRecord]:
    """Explicit centimeter-authored polyhedral helm / skull / visor with brow, cheek & jaw facets."""
    root = NodePath(name)
    hw, hd = width_cm * 0.5, depth_cm * 0.5

    # Explicit 16-vertex faceted cranium + cheek + jaw polyhedron in cm
    pts_cm = [
        # Bottom chin / neck ring (0..3)
        (-hw * 0.58, -hd * 0.65, -height_cm * 0.42),
        (hw * 0.58, -hd * 0.65, -height_cm * 0.42),
        (hw * 0.44, hd * 0.86, -height_cm * 0.38),
        (-hw * 0.44, hd * 0.86, -height_cm * 0.38),
        # Mid cheek / temple ring (4..9)
        (-hw * 0.96, -hd * 0.72, 0.0),
        (hw * 0.96, -hd * 0.72, 0.0),
        (hw * 1.02, hd * 0.32, 0.0),
        (hw * 0.62, hd * 1.06, 0.0),
        (-hw * 0.62, hd * 1.06, 0.0),
        (-hw * 1.02, hd * 0.32, 0.0),
        # Crown brow ridge ring (10..15)
        (-hw * 0.76, -hd * 0.76, height_cm * 0.42),
        (hw * 0.76, -hd * 0.76, height_cm * 0.42),
        (hw * 0.82, hd * 0.24, height_cm * 0.44),
        (hw * 0.48, hd * 0.92, height_cm * 0.46),
        (-hw * 0.48, hd * 0.92, height_cm * 0.46),
        (-hw * 0.82, hd * 0.24, height_cm * 0.44),
        # Apex crest peak (16..17)
        (0.0, -hd * 0.15, height_cm * 0.56),
        (0.0, hd * 0.35, height_cm * 0.58),
    ]
    verts = [v_cm(*p) for p in pts_cm]
    quads = [
        # Chin to mid cheeks
        (0, 1, 5, 4),
        (1, 2, 7, 5),  # right jaw cheek
        (2, 3, 8, 7),  # front jaw plate
        (3, 0, 4, 8),  # left jaw cheek
        # Mid cheeks to brow crown
        (4, 5, 11, 10),
        (5, 6, 12, 11),
        (6, 7, 13, 12),
        (7, 8, 14, 13),
        (8, 9, 15, 14),
        (9, 4, 10, 15),
        # Bottom closure
        (0, 3, 2, 1),
    ]
    tris = [
        (5, 7, 6),
        (4, 9, 8),
        # Apex roof triangles
        (10, 11, 16),
        (11, 12, 16),
        (12, 13, 17),
        (12, 17, 16),
        (13, 14, 17),
        (14, 15, 17),
        (15, 10, 16),
        (15, 16, 17),
    ]
    helm_np, rec_h = build_poly_mesh(
        f"{name}_cran",
        verts,
        quads=quads,
        triangles=tris,
        color=primary_color,
        emissive=(style in ("horned_skull", "golem_crest", "optic_diamond", "brute_helm", "mortar_dome", "titan_crown", "lich_skull", "seraph_helm", "reaper_mask", "archon_crown")),
        smooth=(style in ("mortar_dome", "seraph_helm", "lich_skull", "titan_crown")),
        subdiv=subdiv,
        auto_orient=True,
    )
    helm_np.reparentTo(root)
    recs = [rec_h]

    # Style-specific explicit brow/visor/eye lens details
    if style == "visor_knight":
        brow, rb = make_beveled_plate_cm(
            f"{name}_brow",
            [(-hw * 0.92, 0.0), (hw * 0.92, 0.0), (hw * 0.96, height_cm * 0.28), (0.0, height_cm * 0.36), (-hw * 0.96, height_cm * 0.28)],
            depth_cm=depth_cm * 0.35,
            chamfer_cm=1.0,
            curve_x=1.0,
            color=primary_color,
        )
        brow.setPos(0.0, hd * 0.92 * CM, (height_cm * 0.14) * CM)
        brow.reparentTo(root)
        recs.append(rb)

        lens, rl = _loft_rings_cm(
            f"{name}_lens",
            [(-1.0, hw * 0.42, hw * 0.42, 0.0, 0.0), (1.8, hw * 0.38, hw * 0.38, 0.0, 0.0)],
            segments=16,
            color=accent_color,
            emissive=True,
            smooth=True,
        )
        lens.setP(-90.0)
        lens.setPos(0.0, (hd * 1.08) * CM, (height_cm * 0.04) * CM)
        lens.reparentTo(root)
        recs.append(rl)

    elif style in ("hooded", "reaper_mask"):
        hood, rh = make_beveled_plate_cm(
            f"{name}_hood",
            [(-hw * 1.15, -height_cm * 0.18), (hw * 1.15, -height_cm * 0.18), (hw * 1.24, height_cm * 0.42), (0.0, height_cm * 0.72), (-hw * 1.24, height_cm * 0.42)],
            depth_cm=depth_cm * 0.85,
            chamfer_cm=1.8,
            curve_x=0.45,
            color=accent_color,
            emissive=False,
        )
        hood.setPos(0.0, -hd * 0.22 * CM, 0.0)
        hood.reparentTo(root)
        recs.append(rh)

    elif style in ("horned_skull", "brute_helm", "golem_crest", "titan_crown", "archon_crown"):
        crest, rc = make_beveled_plate_cm(
            f"{name}_crest",
            [(-hw * 0.40, 0.0), (hw * 0.40, 0.0), (hw * 0.56, height_cm * 0.55), (0.0, height_cm * 0.82), (-hw * 0.56, height_cm * 0.55)],
            depth_cm=depth_cm * 0.36,
            chamfer_cm=1.4,
            color=accent_color,
            emissive=emissive_accent,
        )
        crest.setPos(0.0, hd * 0.68 * CM, (height_cm * 0.12) * CM)
        crest.reparentTo(root)
        recs.append(rc)

    elif style == "optic_diamond":
        lens, rl = make_beveled_plate_cm(
            f"{name}_optic",
            [(-hw * 0.48, 0.0), (0.0, -height_cm * 0.24), (hw * 0.48, 0.0), (0.0, height_cm * 0.28)],
            depth_cm=4.0,
            chamfer_cm=1.0,
            color=accent_color,
            emissive=True,
        )
        lens.setPos(0.0, hd * 1.05 * CM, 0.0)
        lens.reparentTo(root)
        recs.append(rl)

    return root, _combine_records(name, recs)


def make_articulated_hand_cm(
    name: str,
    scale: float = 1.0,
    color: tuple[float, float, float, float] = (0.14, 0.38, 0.82, 1.0),
    accent_color: tuple[float, float, float, float] = (0.20, 0.94, 1.0, 1.0),
    emissive_accent: bool = True,
) -> tuple[NodePath, PartRecord]:
    """Explicit beveled palm + thumb + 4 finger blocks hanging from wrist along -Z in cm."""
    root = NodePath(name)
    palm, rec_palm = make_beveled_plate_cm(
        f"{name}_palm",
        [(-4.2 * scale, -8.5 * scale), (4.2 * scale, -8.5 * scale), (4.6 * scale, 0.0), (-4.6 * scale, 0.0)],
        depth_cm=4.4 * scale,
        chamfer_cm=0.8 * scale,
        color=color,
    )
    palm.reparentTo(root)
    recs = [rec_palm]

    knuckle, rec_kn = make_beveled_plate_cm(
        f"{name}_knuckle",
        [(-4.4 * scale, -9.8 * scale), (4.4 * scale, -9.8 * scale), (4.4 * scale, -6.5 * scale), (-4.4 * scale, -6.5 * scale)],
        depth_cm=3.2 * scale,
        chamfer_cm=0.6 * scale,
        color=accent_color,
        emissive=emissive_accent,
    )
    knuckle.setPos(0.0, 2.2 * scale * CM, 0.0)
    knuckle.reparentTo(root)
    recs.append(rec_kn)

    # Thumb + 4 explicit finger digits
    thumb, rec_th = make_beveled_plate_cm(
        f"{name}_thumb",
        [(-1.1 * scale, -5.2 * scale), (1.1 * scale, -5.2 * scale), (1.2 * scale, 0.0), (-1.2 * scale, 0.0)],
        depth_cm=2.2 * scale,
        chamfer_cm=0.4 * scale,
        color=color,
    )
    thumb.setPos(4.6 * scale * CM, 1.8 * scale * CM, -4.0 * scale * CM)
    thumb.setR(-32.0)
    thumb.reparentTo(root)
    recs.append(rec_th)

    for idx in range(4):
        fx = (-3.0 + idx * 2.0) * scale
        flen = (6.5 if idx in (1, 2) else 5.6) * scale
        finger, rec_f = make_beveled_plate_cm(
            f"{name}_f{idx}",
            [(-0.85 * scale, -flen), (0.85 * scale, -flen), (0.9 * scale, 0.0), (-0.9 * scale, 0.0)],
            depth_cm=2.0 * scale,
            chamfer_cm=0.35 * scale,
            color=color,
        )
        finger.setPos(fx * CM, 0.6 * scale * CM, -8.2 * scale * CM)
        finger.setP(18.0)
        finger.reparentTo(root)
        recs.append(rec_f)

    return root, _combine_records(name, recs)


def make_articulated_heel_cm(
    name: str,
    scale: float,
    color: tuple[float, float, float, float],
    trim_color: tuple[float, float, float, float],
) -> tuple[NodePath, PartRecord]:
    """Back ankle/heel chassis & spur of an armored boot (from ankle at Z=0 down -7 cm)."""
    root = NodePath(name)
    heel, rec_h = _loft_rings_cm(
        f"{name}_heel",
        [
            (-7.0 * scale, 7.8 * scale, 9.5 * scale, 0.0, 1.5 * scale),
            (-2.5 * scale, 8.6 * scale, 10.2 * scale, 0.0, 1.5 * scale),
            (3.0 * scale, 7.6 * scale, 8.8 * scale, 0.0, 0.5 * scale),
            (6.5 * scale, 6.4 * scale, 7.4 * scale, 0.0, 0.0),
        ],
        segments=12,
        color=color,
        bevel_power=0.80,
    )
    heel.reparentTo(root)

    spur, rec_s = make_beveled_plate_cm(
        f"{name}_spur",
        [(-4.8 * scale, -4.5 * scale), (4.8 * scale, -4.5 * scale), (3.2 * scale, 2.8 * scale), (-3.2 * scale, 2.8 * scale)],
        depth_cm=6.2 * scale,
        chamfer_cm=1.0 * scale,
        color=trim_color,
    )
    spur.setPos(0.0, -9.2 * scale * CM, -2.5 * scale * CM)
    spur.reparentTo(root)
    return root, _combine_records(name, [rec_h, rec_s])


def make_articulated_toe_cm(
    name: str,
    scale: float,
    color: tuple[float, float, float, float],
    trim_color: tuple[float, float, float, float],
) -> tuple[NodePath, PartRecord]:
    """Forward-hinging armored boot toe-cap extending forward (+Y) from metatarsal hinge."""
    root = NodePath(name)
    toe, rec_t = make_beveled_plate_cm(
        f"{name}_toecap",
        [
            (-7.2 * scale, -4.6 * scale),
            (7.2 * scale, -4.6 * scale),
            (5.4 * scale, 3.2 * scale),
            (-5.4 * scale, 3.2 * scale),
        ],
        depth_cm=13.0 * scale,
        chamfer_cm=1.5 * scale,
        color=trim_color,
    )
    toe.setPos(0.0, 7.0 * scale * CM, -1.5 * scale * CM)
    toe.reparentTo(root)

    sole, rec_so = make_beveled_plate_cm(
        f"{name}_tsole",
        [(-7.6 * scale, -2.2 * scale), (7.6 * scale, -2.2 * scale), (6.0 * scale, 0.0), (-6.0 * scale, 0.0)],
        depth_cm=13.5 * scale,
        chamfer_cm=0.8 * scale,
        color=color,
    )
    sole.setPos(0.0, 7.0 * scale * CM, -4.8 * scale * CM)
    sole.reparentTo(root)
    return root, _combine_records(name, [rec_t, rec_so])


def make_joint_housing_cm(
    name: str,
    radius_cm: float,
    color: tuple[float, float, float, float] = (0.14, 0.16, 0.22, 1.0),
    segments: int = 12,
) -> tuple[NodePath, PartRecord]:
    return _loft_rings_cm(
        name,
        [
            (-radius_cm, radius_cm * 0.28, radius_cm * 0.28, 0.0, 0.0),
            (-radius_cm * 0.62, radius_cm * 0.85, radius_cm * 0.85, 0.0, 0.0),
            (0.0, radius_cm, radius_cm, 0.0, 0.0),
            (radius_cm * 0.62, radius_cm * 0.85, radius_cm * 0.85, 0.0, 0.0),
            (radius_cm, radius_cm * 0.28, radius_cm * 0.28, 0.0, 0.0),
        ],
        segments=segments,
        color=color,
        smooth=True,
        subdiv=1,
    )


def make_armor_pauldron_cm(
    name: str,
    width_cm: float,
    height_cm: float,
    color: tuple[float, float, float, float],
    trim_color: tuple[float, float, float, float],
    spiked: bool = False,
    emissive_trim: bool = False,
) -> tuple[NodePath, PartRecord]:
    root = NodePath(name)
    shell, r_sh = _loft_rings_cm(
        f"{name}_shell",
        [
            (-height_cm * 0.55, width_cm * 0.82, width_cm * 0.76, 0.0, 0.0),
            (-height_cm * 0.12, width_cm * 1.02, width_cm * 0.96, 0.0, 1.8),
            (height_cm * 0.30, width_cm * 0.88, width_cm * 0.80, 0.0, 0.0),
            (height_cm * 0.56, width_cm * 0.45, width_cm * 0.42, 0.0, -1.5),
        ],
        segments=14,
        color=color,
        bevel_power=0.84,
    )
    shell.reparentTo(root)
    recs = [r_sh]

    crest, r_cr = make_beveled_plate_cm(
        f"{name}_crest",
        [
            (-width_cm * 0.52, -height_cm * 0.28),
            (width_cm * 0.52, -height_cm * 0.28),
            (width_cm * 0.66, height_cm * 0.16),
            (0.0, height_cm * 0.58),
            (-width_cm * 0.66, height_cm * 0.16),
        ],
        depth_cm=width_cm * 0.24,
        chamfer_cm=width_cm * 0.06,
        curve_x=0.35,
        color=trim_color,
        emissive=emissive_trim,
    )
    crest.setPos(0.0, width_cm * 0.56 * CM, 0.04)
    crest.reparentTo(root)
    recs.append(r_cr)

    if spiked:
        sp, r_sp = make_curved_blade_cm(
            f"{name}_spike",
            [
                (0.0, 0.0, height_cm * 0.35),
                (width_cm * 0.08, -width_cm * 0.05, height_cm * 0.72),
                (width_cm * 0.22, -width_cm * 0.14, height_cm * 1.15),
            ],
            [(width_cm * 0.24, width_cm * 0.22), (width_cm * 0.13, width_cm * 0.12), (1.0, 1.0)],
            segments=10,
            color=trim_color,
            emissive=emissive_trim,
            cross_shape="blade",
        )
        sp.reparentTo(root)
        recs.append(r_sp)

    return root, _combine_records(name, recs)


def make_curved_blade_cm(
    name: str,
    spine_cm: list[tuple[float, float, float]],
    radii_cm: list[tuple[float, float]],
    segments: int = 10,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    emissive: bool = False,
    smooth: bool = False,
    cap_start: bool = True,
    cap_end: bool = True,
    cross_shape: str = "blade",
) -> tuple[NodePath, PartRecord]:
    """Sweep an explicit vertex cross-section along 3D spine coordinates in centimeters."""
    key = (
        "blade_cm",
        tuple(tuple(round(v, 3) for v in p) for p in spine_cm),
        tuple((round(rx, 3), round(ry, 3)) for rx, ry in radii_cm),
        segments,
        tuple(round(c, 4) for c in color),
        emissive,
        smooth,
        cap_start,
        cap_end,
        cross_shape,
    )
    if key in _PART_CACHE:
        proto, prec = _PART_CACHE[key]
        np = proto.copyTo(NodePath())
        np.setName(name)
        return np, replace(prec, name=name)

    m = len(spine_cm)
    spine_m = [v_cm(*p) for p in spine_cm]
    tangents: list[tuple[float, float, float]] = []
    for i in range(m):
        if i == 0:
            t = _v_sub(spine_m[1], spine_m[0])
        elif i == m - 1:
            t = _v_sub(spine_m[-1], spine_m[-2])
        else:
            t = _v_sub(spine_m[i + 1], spine_m[i - 1])
        tangents.append(_v_norm(t, (0.0, 0.0, 1.0)))

    t0 = tangents[0]
    up = (0.0, 0.0, 1.0) if abs(t0[2]) < 0.90 else (1.0, 0.0, 0.0)
    n_vec = _v_norm(_v_sub(up, _v_scale(t0, _v_dot(up, t0))), (1.0, 0.0, 0.0))
    b_vec = _v_norm(_v_cross(t0, n_vec), (0.0, 1.0, 0.0))

    verts: list[tuple[float, float, float]] = []
    quads: list[tuple[int, int, int, int]] = []
    tris: list[tuple[int, int, int]] = []
    stride = segments + 1

    for i in range(m):
        ti = tangents[i]
        if i > 0:
            proj = _v_sub(n_vec, _v_scale(ti, _v_dot(n_vec, ti)))
            if _v_len(proj) < 1e-5:
                alt = (1.0, 0.0, 0.0) if abs(ti[0]) < 0.85 else (0.0, 1.0, 0.0)
                proj = _v_sub(alt, _v_scale(ti, _v_dot(alt, ti)))
            n_vec = _v_norm(proj, n_vec)
            b_vec = _v_norm(_v_cross(ti, n_vec), b_vec)

        rx = max(0.05, radii_cm[i][0]) * CM
        ry = max(0.05, radii_cm[i][1]) * CM
        center = spine_m[i]
        for j in range(stride):
            theta = 2.0 * math.pi * (j / segments)
            cx, cy = math.cos(theta), math.sin(theta)
            if cross_shape == "blade":
                cx = math.copysign(abs(cx) ** 1.45, cx)
                cy = math.copysign(abs(cy) ** 1.20, cy)
            elif cross_shape == "hex":
                cx = math.copysign(abs(cx) ** 0.72, cx)
                cy = math.copysign(abs(cy) ** 0.72, cy)
            offset = _v_add(_v_scale(n_vec, rx * cx), _v_scale(b_vec, ry * cy))
            verts.append(_v_add(center, offset))

    for i in range(m - 1):
        for j in range(segments):
            a = i * stride + j
            b = i * stride + (j + 1)
            c = (i + 1) * stride + (j + 1)
            d = (i + 1) * stride + j
            quads.append((a, b, c, d))

    if cap_start and (radii_cm[0][0] > 0.1 or radii_cm[0][1] > 0.1):
        c_idx = len(verts)
        verts.append(spine_m[0])
        for j in range(segments):
            tris.append((c_idx, j + 1, j))

    if cap_end and (radii_cm[-1][0] > 0.1 or radii_cm[-1][1] > 0.1):
        c_idx = len(verts)
        verts.append(spine_m[-1])
        base = (m - 1) * stride
        for j in range(segments):
            tris.append((c_idx, base + j, base + j + 1))

    return build_poly_mesh(
        name,
        verts,
        quads=quads,
        triangles=tris,
        color=color,
        emissive=emissive,
        smooth=smooth,
        cache_key=key,
    )


def make_wing_segment_cm(
    name: str,
    side_sign: float,
    length_cm: float,
    chord_cm: float,
    vane_color: tuple[float, float, float, float],
    spar_color: tuple[float, float, float, float],
) -> tuple[NodePath, PartRecord]:
    """Build one hinged wing segment along +side_sign*X from origin in cm."""
    root = NodePath(name)
    spar, r_sp = make_curved_blade_cm(
        f"{name}_spar",
        [(0.0, 0.0, 0.0), (side_sign * length_cm * 0.55, -2.5, 2.0), (side_sign * length_cm, -5.0, 3.0)],
        [(2.6, 3.4), (1.8, 2.6), (0.6, 0.8)],
        segments=8,
        color=spar_color,
        cross_shape="blade",
    )
    spar.reparentTo(root)

    vane, r_vn = make_beveled_plate_cm(
        f"{name}_vane",
        [
            (side_sign * 2.0, 0.0),
            (side_sign * length_cm * 0.96, 2.5),
            (side_sign * length_cm * 0.84, -chord_cm),
            (side_sign * 6.0, -chord_cm * 0.72),
        ],
        depth_cm=1.8,
        chamfer_cm=0.4,
        color=vane_color,
        emissive=True,
    )
    vane.setPos(0.0, -4.5 * CM, 1.0 * CM)
    vane.reparentTo(root)
    return root, _combine_records(name, [r_sp, r_vn])


def make_ring_torus_cm(
    name: str,
    radius_cm: float,
    tube_cm: float,
    color: tuple[float, float, float, float],
    major_seg: int = 28,
    minor_seg: int = 10,
    emissive: bool = True,
) -> tuple[NodePath, PartRecord]:
    """Construct a closed faceted/smooth torus ring in cm."""
    spine = [
        (radius_cm * math.cos(2.0 * math.pi * k / major_seg), radius_cm * math.sin(2.0 * math.pi * k / major_seg), 0.0)
        for k in range(major_seg + 1)
    ]
    return make_curved_blade_cm(
        name,
        spine,
        [(tube_cm, tube_cm)] * (major_seg + 1),
        segments=minor_seg,
        color=color,
        emissive=emissive,
        smooth=False,
        cap_start=False,
        cap_end=False,
        cross_shape="hex",
    )


def make_serrated_sawblade_cm(
    name: str,
    outer_r_cm: float = 45.0,
    inner_r_cm: float = 33.0,
    teeth: int = 18,
    thickness_cm: float = 6.5,
    hub_r_cm: float = 14.0,
    color: tuple[float, float, float, float] = (1.0, 0.62, 0.16, 1.0),
    hub_color: tuple[float, float, float, float] = (0.24, 0.18, 0.20, 1.0),
    emissive: bool = True,
) -> tuple[NodePath, PartRecord]:
    """Explicitly place vertex-by-vertex sawtooth corners, beveled flanks & quads in cm."""
    root = NodePath(name)
    key = ("saw_cm", outer_r_cm, inner_r_cm, teeth, thickness_cm, hub_r_cm, color, emissive)
    if key in _PART_CACHE:
        proto, prec = _PART_CACHE[key]
        disc_np = proto.copyTo(NodePath())
        disc_np.setName(f"{name}_disc")
        rec_d = replace(prec, name=f"{name}_disc")
    else:
        verts: list[tuple[float, float, float]] = []
        quads: list[tuple[int, int, int, int]] = []
        n_ring = teeth * 2
        hx = thickness_cm * 0.5
        ring_coords: list[tuple[float, float]] = []
        for t in range(teeth):
            a0 = 2.0 * math.pi * t / teeth
            a_tip = a0 + (2.0 * math.pi / teeth) * 0.32
            a_val = a0 + (2.0 * math.pi / teeth) * 0.72
            ring_coords.append((outer_r_cm * math.cos(a_tip), outer_r_cm * math.sin(a_tip)))
            ring_coords.append((inner_r_cm * math.cos(a_val), inner_r_cm * math.sin(a_val)))

        for py_cm, pz_cm in ring_coords:
            ang = math.atan2(pz_cm, py_cm)
            iy_cm, iz_cm = hub_r_cm * math.cos(ang), hub_r_cm * math.sin(ang)
            verts.append(v_cm(-hx, iy_cm, iz_cm))
            verts.append(v_cm(-hx * 0.32, py_cm, pz_cm))
            verts.append(v_cm(hx * 0.32, py_cm, pz_cm))
            verts.append(v_cm(hx, iy_cm, iz_cm))

        for j in range(n_ring):
            jn = (j + 1) % n_ring
            b0 = j * 4
            b1 = jn * 4
            quads.append((b0 + 0, b0 + 1, b1 + 1, b1 + 0))
            quads.append((b0 + 1, b0 + 2, b1 + 2, b1 + 1))
            quads.append((b0 + 2, b0 + 3, b1 + 3, b1 + 2))
            quads.append((b0 + 3, b0 + 0, b1 + 0, b1 + 3))

        disc_np, rec_d = build_poly_mesh(
            f"{name}_disc",
            verts,
            quads=quads,
            color=color,
            emissive=emissive,
            smooth=False,
            cache_key=key,
        )

    disc_np.reparentTo(root)
    hub, rec_h = _loft_rings_cm(
        f"{name}_hub",
        [
            (-thickness_cm * 0.72, hub_r_cm * 0.85, hub_r_cm * 0.85, 0.0, 0.0),
            (-thickness_cm * 0.45, hub_r_cm * 1.15, hub_r_cm * 1.15, 0.0, 0.0),
            (thickness_cm * 0.45, hub_r_cm * 1.15, hub_r_cm * 1.15, 0.0, 0.0),
            (thickness_cm * 0.72, hub_r_cm * 0.85, hub_r_cm * 0.85, 0.0, 0.0),
        ],
        segments=14,
        color=hub_color,
    )
    hub.setR(90.0)
    hub.reparentTo(root)
    return root, _combine_records(name, [rec_d, rec_h])


class RigAssembly:
    """Tracks every named joint (in cm & inches) and every polyhedral PartRecord for a character."""

    def __init__(
        self,
        model_name: str,
        category: str,
        parent: NodePath,
        height_cm: float,
    ) -> None:
        self.model_name = model_name
        self.category = category
        self.height_cm = height_cm
        self.root = NodePath(f"rig_{model_name}")
        self.root.reparentTo(parent)
        self.joints: dict[str, NodePath] = {}
        self.joint_specs: list[JointSpec] = []
        self.parts: list[PartRecord] = []

    def add_joint(
        self,
        name: str,
        parent_joint: str | None,
        offset_cm: tuple[float, float, float],
        dof: str = "H/P/R",
        limits_deg: str = "free",
        role: str = "",
        initial_hpr: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> NodePath:
        parent_np = self.joints[parent_joint] if parent_joint is not None else self.root
        j_np = NodePath(f"j_{self.model_name}_{name}")
        offset_m = v_cm(*offset_cm)
        j_np.setPos(*offset_m)
        if initial_hpr != (0.0, 0.0, 0.0):
            j_np.setHpr(*initial_hpr)
        j_np.reparentTo(parent_np)
        self.joints[name] = j_np
        self.joint_specs.append(
            JointSpec(
                name=name,
                parent=parent_joint,
                offset_m=offset_m,
                offset_cm=(round(offset_cm[0], 2), round(offset_cm[1], 2), round(offset_cm[2], 2)),
                offset_in=(
                    round(cm_to_in(offset_cm[0]), 2),
                    round(cm_to_in(offset_cm[1]), 2),
                    round(cm_to_in(offset_cm[2]), 2),
                ),
                dof=dof,
                limits_deg=limits_deg,
                role=role,
            )
        )
        return j_np

    def attach_part(
        self,
        joint_name: str,
        part_np: NodePath,
        record: PartRecord,
        pos_cm: tuple[float, float, float] = (0.0, 0.0, 0.0),
        hpr: tuple[float, float, float] = (0.0, 0.0, 0.0),
    ) -> NodePath:
        target = self.joints[joint_name]
        if pos_cm != (0.0, 0.0, 0.0):
            part_np.setPos(*v_cm(*pos_cm))
        if hpr != (0.0, 0.0, 0.0):
            part_np.setHpr(*hpr)
        part_np.reparentTo(target)
        self.parts.append(replace(record, joint=joint_name))
        return part_np

    def summary(self) -> dict:
        return {
            "model_name": self.model_name,
            "category": self.category,
            "height_cm": round(self.height_cm, 1),
            "height_in": round(cm_to_in(self.height_cm), 1),
            "joint_count": len(self.joint_specs),
            "part_count": len(self.parts),
            "vertices": sum(p.vertices for p in self.parts),
            "quads": sum(p.quads for p in self.parts),
            "triangles": sum(p.triangles for p in self.parts),
        }

    def format_markdown(self) -> str:
        s = self.summary()
        lines = [
            f"### {self.model_name} (`{self.category}`)",
            (
                f"- **Dimensions**: `{s['height_cm']} cm` (`{s['height_in']} in`) tall  |  "
                f"**Joints**: `{s['joint_count']}`  |  "
                f"**Geometry**: `{s['vertices']}` verts, `{s['quads']}` quads, `{s['triangles']}` triangles"
            ),
            "",
            "| Joint | Parent | Offset (cm) | Offset (in) | DOF | Limits (deg) | Role |",
            "|---|---|---|---|---|---|---|",
        ]
        for js in self.joint_specs:
            ocm = f"({js.offset_cm[0]:+.1f}, {js.offset_cm[1]:+.1f}, {js.offset_cm[2]:+.1f})"
            oin = f"({js.offset_in[0]:+.2f}, {js.offset_in[1]:+.2f}, {js.offset_in[2]:+.2f})"
            par = js.parent or "ROOT"
            lines.append(f"| `{js.name}` | `{par}` | `{ocm}` | `{oin}` | {js.dof} | {js.limits_deg} | {js.role} |")

        lines.extend(
            [
                "",
                "| Polyhedral Part | Attached Joint | Vertices | Quads | Triangles | BBox (cm) | BBox (in) |",
                "|---|---|---:|---:|---:|---|---|",
            ]
        )
        for pr in self.parts:
            bcm = f"{pr.bbox_cm[0]:.1f} x {pr.bbox_cm[1]:.1f} x {pr.bbox_cm[2]:.1f}"
            b_in = f"{pr.bbox_in[0]:.2f} x {pr.bbox_in[1]:.2f} x {pr.bbox_in[2]:.2f}"
            lines.append(
                f"| `{pr.name}` | `{pr.joint}` | {pr.vertices} | {pr.quads} | {pr.triangles} | `{bcm}` | `{b_in}` |"
            )
        lines.append("")
        return "\n".join(lines)
