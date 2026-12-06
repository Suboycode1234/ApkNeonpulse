"""High-poly procedural 3D primitives, sculpted dungeon props, Feedbacker arm & 5 viewmodels."""

from __future__ import annotations

import math
try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]
from panda3d.core import (
    ColorBlendAttrib,
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    NodePath,
    Point3,
    SamplerState,
    Texture,
    TransparencyAttrib,
    Vec3,
)

from textures import (
    load_baked_texture,
    make_blood_splatter_variants,
    make_crypt_ashlar,
    make_crypt_cobble,
    make_fluted_stone,
)


def _finalize_geom(
    name: str,
    vertices: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float]]],
    triangles: list[tuple[int, int, int]],
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    emissive: bool = False,
    two_sided: bool = False,
) -> NodePath:
    fmt = GeomVertexFormat.getV3n3t2()
    vdata = GeomVertexData(name, fmt, Geom.UHStatic)
    vdata.setNumRows(len(vertices))

    vw = GeomVertexWriter(vdata, "vertex")
    nw = GeomVertexWriter(vdata, "normal")
    tw = GeomVertexWriter(vdata, "texcoord")

    for pos, norm, uv in vertices:
        vw.addData3f(*pos)
        nw.addData3f(*norm)
        tw.addData2f(*uv)

    tris = GeomTriangles(Geom.UHStatic)
    for a, b, c in triangles:
        tris.addVertices(a, b, c)
    tris.closePrimitive()

    geom = Geom(vdata)
    geom.addPrimitive(tris)
    node = GeomNode(name)
    node.addGeom(geom)
    np = NodePath(node)
    np.setColorScale(*color)
    if color[3] < 0.999:
        np.setTransparency(TransparencyAttrib.MAlpha)
    if emissive:
        np.setLightOff(1)
    if two_sided:
        np.setTwoSided(True)
    return np


def make_sphere(
    name: str,
    radius: float,
    stacks: int = 12,
    slices: int = 20,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    emissive: bool = False,
) -> NodePath:
    """Create a smooth high-poly UV sphere centered at origin."""
    vertices = []
    triangles = []
    for i in range(stacks + 1):
        v = i / stacks
        phi = math.pi * v
        sp, cp = math.sin(phi), math.cos(phi)
        for j in range(slices + 1):
            u = j / slices
            theta = 2.0 * math.pi * u
            ct, st = math.cos(theta), math.sin(theta)
            nx, ny, nz = sp * ct, sp * st, cp
            vertices.append(((radius * nx, radius * ny, radius * nz), (nx, ny, nz), (u, 1.0 - v)))

    stride = slices + 1
    for i in range(stacks):
        for j in range(slices):
            a = i * stride + j
            b = (i + 1) * stride + j
            c = i * stride + (j + 1)
            d = (i + 1) * stride + (j + 1)
            if i > 0:
                triangles.append((a, b, d))
            if i < stacks - 1:
                triangles.append((a, d, c))

    return _finalize_geom(name, vertices, triangles, color=color, emissive=emissive)


def make_cylinder(
    name: str,
    r_bottom: float,
    r_top: float,
    height: float,
    segments: int = 20,
    caps: bool = True,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    uv_scale: float = 0.35,
    emissive: bool = False,
) -> NodePath:
    """Create a smooth cylinder/cone/frustum along Z in [-height/2, height/2]."""
    vertices = []
    triangles = []
    hz = height * 0.5
    dr = r_bottom - r_top
    norm_len = math.hypot(height, dr) or 1.0
    nz = dr / norm_len
    nr_scale = height / norm_len

    # Side surface
    base_side = len(vertices)
    for i in range(segments + 1):
        u = i / segments
        ang = 2.0 * math.pi * u
        ca, sa = math.cos(ang), math.sin(ang)
        norm = (ca * nr_scale, sa * nr_scale, nz)
        u_coord = u * 2.0 * math.pi * max(r_bottom, r_top) * uv_scale
        vertices.append(((r_bottom * ca, r_bottom * sa, -hz), norm, (u_coord, 0.0)))
        vertices.append(((r_top * ca, r_top * sa, hz), norm, (u_coord, height * uv_scale)))

    for i in range(segments):
        b0 = base_side + i * 2
        t0 = b0 + 1
        b1 = b0 + 2
        t1 = b0 + 3
        if r_bottom > 1e-5:
            triangles.append((b0, b1, t1))
        if r_top > 1e-5:
            triangles.append((b0, t1, t0))

    if caps and r_top > 1e-5:
        c_top = len(vertices)
        vertices.append(((0.0, 0.0, hz), (0.0, 0.0, 1.0), (0.5, 0.5)))
        ring_start = len(vertices)
        for i in range(segments + 1):
            ang = 2.0 * math.pi * i / segments
            ca, sa = math.cos(ang), math.sin(ang)
            vertices.append(((r_top * ca, r_top * sa, hz), (0.0, 0.0, 1.0), (0.5 + 0.5 * ca, 0.5 + 0.5 * sa)))
        for i in range(segments):
            triangles.append((c_top, ring_start + i, ring_start + i + 1))

    if caps and r_bottom > 1e-5:
        c_bot = len(vertices)
        vertices.append(((0.0, 0.0, -hz), (0.0, 0.0, -1.0), (0.5, 0.5)))
        ring_start = len(vertices)
        for i in range(segments + 1):
            ang = 2.0 * math.pi * i / segments
            ca, sa = math.cos(ang), math.sin(ang)
            vertices.append(((r_bottom * ca, r_bottom * sa, -hz), (0.0, 0.0, -1.0), (0.5 + 0.5 * ca, 0.5 + 0.5 * sa)))
        for i in range(segments):
            triangles.append((c_bot, ring_start + i + 1, ring_start + i))

    return _finalize_geom(name, vertices, triangles, color=color, emissive=emissive)


def make_capsule(
    name: str,
    radius: float,
    height: float,
    stacks: int = 6,
    slices: int = 18,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    emissive: bool = False,
) -> NodePath:
    """Create a smooth capsule centered at origin along Z."""
    cyl_h = max(0.0, height - 2.0 * radius)
    hz = cyl_h * 0.5
    vertices = []
    triangles = []

    # Ring angles from top pole (0) -> top equator (pi/2) -> bottom equator (pi/2) -> bottom pole (pi)
    ring_specs: list[tuple[float, float]] = []
    for i in range(stacks + 1):
        phi = (math.pi * 0.5) * (i / stacks)
        ring_specs.append((phi, hz))
    for i in range(stacks + 1):
        phi = (math.pi * 0.5) + (math.pi * 0.5) * (i / stacks)
        ring_specs.append((phi, -hz))

    total_rings = len(ring_specs)
    for r_idx, (phi, z_off) in enumerate(ring_specs):
        sp, cp = math.sin(phi), math.cos(phi)
        v_coord = r_idx / max(1, total_rings - 1)
        for j in range(slices + 1):
            u = j / slices
            theta = 2.0 * math.pi * u
            ct, st = math.cos(theta), math.sin(theta)
            nx, ny, nz = sp * ct, sp * st, cp
            vertices.append(((radius * nx, radius * ny, z_off + radius * nz), (nx, ny, nz), (u, 1.0 - v_coord)))

    stride = slices + 1
    for i in range(total_rings - 1):
        for j in range(slices):
            a = i * stride + j
            b = (i + 1) * stride + j
            c = i * stride + (j + 1)
            d = (i + 1) * stride + (j + 1)
            if i > 0:
                triangles.append((a, b, d))
            if i < total_rings - 2:
                triangles.append((a, d, c))

    return _finalize_geom(name, vertices, triangles, color=color, emissive=emissive)


def make_torus(
    name: str,
    major_r: float,
    minor_r: float,
    major_seg: int = 24,
    minor_seg: int = 12,
    color: tuple[float, float, float, float] = (0.2, 0.9, 1.0, 0.95),
    emissive: bool = True,
) -> NodePath:
    """Create a smooth 3D torus in the XY plane."""
    vertices = []
    triangles = []
    for i in range(major_seg + 1):
        u_frac = i / major_seg
        u = 2.0 * math.pi * u_frac
        cu, su = math.cos(u), math.sin(u)
        for j in range(minor_seg + 1):
            v_frac = j / minor_seg
            v = 2.0 * math.pi * v_frac
            cv, sv = math.cos(v), math.sin(v)
            ring_r = major_r + minor_r * cv
            x = ring_r * cu
            y = ring_r * su
            z = minor_r * sv
            nx, ny, nz = cv * cu, cv * su, sv
            vertices.append(((x, y, z), (nx, ny, nz), (u_frac * 4.0, v_frac)))

    stride = minor_seg + 1
    for i in range(major_seg):
        for j in range(minor_seg):
            a = i * stride + j
            b = (i + 1) * stride + j
            c = i * stride + (j + 1)
            d = (i + 1) * stride + (j + 1)
            triangles.append((a, b, d))
            triangles.append((a, d, c))

    return _finalize_geom(name, vertices, triangles, color=color, emissive=emissive)


def make_box(
    name: str,
    sx: float,
    sy: float,
    sz: float,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    uv_scale: float = 0.25,
    emissive: bool = False,
    subdiv: int = 1,
) -> NodePath:
    """Create a centered box spanning [-sx/2, sx/2] x [-sy/2, sy/2] x [-sz/2, sz/2]."""
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    vertices = []
    triangles = []
    n = max(1, int(subdiv))

    faces = [
        ((0, 0, 1), (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz), sx * uv_scale, sy * uv_scale),
        ((0, 0, -1), (-hx, hy, -hz), (hx, hy, -hz), (hx, -hy, -hz), (-hx, -hy, -hz), sx * uv_scale, sy * uv_scale),
        ((0, 1, 0), (hx, hy, -hz), (-hx, hy, -hz), (-hx, hy, hz), (hx, hy, hz), sx * uv_scale, sz * uv_scale),
        ((0, -1, 0), (-hx, -hy, -hz), (hx, -hy, -hz), (hx, -hy, hz), (-hx, -hy, hz), sx * uv_scale, sz * uv_scale),
        ((1, 0, 0), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz), (hx, -hy, hz), sy * uv_scale, sz * uv_scale),
        ((-1, 0, 0), (-hx, hy, -hz), (-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), sy * uv_scale, sz * uv_scale),
    ]

    for norm, p0, p1, p2, p3, u_max, v_max in faces:
        if n == 1:
            base_idx = len(vertices)
            vertices.append((p0, norm, (0.0, 0.0)))
            vertices.append((p1, norm, (u_max, 0.0)))
            vertices.append((p2, norm, (u_max, v_max)))
            vertices.append((p3, norm, (0.0, v_max)))
            triangles.append((base_idx, base_idx + 1, base_idx + 2))
            triangles.append((base_idx, base_idx + 2, base_idx + 3))
        else:
            base_idx = len(vertices)
            stride = n + 1
            for iy in range(stride):
                vf = iy / n
                for ix in range(stride):
                    uf = ix / n
                    x = (p0[0] * (1.0 - uf) + p1[0] * uf) * (1.0 - vf) + (p3[0] * (1.0 - uf) + p2[0] * uf) * vf
                    y = (p0[1] * (1.0 - uf) + p1[1] * uf) * (1.0 - vf) + (p3[1] * (1.0 - uf) + p2[1] * uf) * vf
                    z = (p0[2] * (1.0 - uf) + p1[2] * uf) * (1.0 - vf) + (p3[2] * (1.0 - uf) + p2[2] * uf) * vf
                    vertices.append(((x, y, z), norm, (uf * u_max, vf * v_max)))
            for iy in range(n):
                for ix in range(n):
                    a = base_idx + iy * stride + ix
                    b = a + 1
                    c = a + stride
                    d = c + 1
                    triangles.append((a, b, d))
                    triangles.append((a, d, c))

    return _finalize_geom(name, vertices, triangles, color=color, emissive=emissive)


def _add_face(
    vertices: list,
    triangles: list,
    pts: list[tuple[float, float, float]],
    uv_scale: float = 0.25,
) -> None:
    p0 = Vec3(*pts[0])
    p1 = Vec3(*pts[1])
    p2 = Vec3(*pts[2])
    n = (p1 - p0).cross(p2 - p0)
    if n.lengthSquared() > 1e-8:
        n.normalize()
    else:
        n = Vec3(0, 0, 1)
    norm = (n.x, n.y, n.z)

    t1 = p1 - p0
    if t1.lengthSquared() > 1e-8:
        t1.normalize()
    else:
        t1 = Vec3(1, 0, 0)
    t2 = n.cross(t1)
    t2.normalize()

    base_idx = len(vertices)
    for p in pts:
        d = Vec3(*p) - p0
        uv = (d.dot(t1) * uv_scale, d.dot(t2) * uv_scale)
        vertices.append((p, norm, uv))

    for i in range(1, len(pts) - 1):
        triangles.append((base_idx, base_idx + i, base_idx + i + 1))


def _add_outward_face(
    vertices: list,
    triangles: list,
    pts: list[tuple[float, float, float]],
    uv_scale: float = 0.25,
) -> None:
    p0 = Vec3(*pts[0])
    p1 = Vec3(*pts[1])
    p2 = Vec3(*pts[2])
    n = (p1 - p0).cross(p2 - p0)
    centroid = Vec3(0.0, 0.0, 0.0)
    for p in pts:
        centroid += Vec3(*p)
    centroid *= 1.0 / max(1, len(pts))
    ordered = list(reversed(pts)) if n.dot(centroid) < 0.0 else pts
    _add_face(vertices, triangles, ordered, uv_scale=uv_scale)


def make_beveled_box(
    name: str,
    sx: float,
    sy: float,
    sz: float,
    bevel: float = 0.005,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    uv_scale: float = 0.25,
    emissive: bool = False,
) -> NodePath:
    """Create a centered 26-face chamfered rectangular prism (44 triangles) with outward normals."""
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    b = max(0.0, min(bevel, hx * 0.42, hy * 0.42, hz * 0.42))
    if b <= 1e-6:
        return make_box(name, sx, sy, sz, color=color, uv_scale=uv_scale, emissive=emissive)

    ix, iy, iz = hx - b, hy - b, hz - b
    vertices: list = []
    triangles: list = []

    # 6 main flat faces inset by bevel along tangent axes
    main_faces = [
        [(hx, -iy, -iz), (hx, iy, -iz), (hx, iy, iz), (hx, -iy, iz)],
        [(-hx, iy, -iz), (-hx, -iy, -iz), (-hx, -iy, iz), (-hx, iy, iz)],
        [(ix, hy, -iz), (-ix, hy, -iz), (-ix, hy, iz), (ix, hy, iz)],
        [(-ix, -hy, -iz), (ix, -hy, -iz), (ix, -hy, iz), (-ix, -hy, iz)],
        [(-ix, -iy, hz), (ix, -iy, hz), (ix, iy, hz), (-ix, iy, hz)],
        [(-ix, iy, -hz), (ix, iy, -hz), (ix, -iy, -hz), (-ix, -iy, -hz)],
    ]
    for face in main_faces:
        _add_outward_face(vertices, triangles, face, uv_scale=uv_scale)

    # 12 edge-bevel strips (4 along each axis)
    for sy_s in (-1.0, 1.0):
        for sz_s in (-1.0, 1.0):
            _add_outward_face(
                vertices,
                triangles,
                [
                    (-ix, sy_s * hy, sz_s * iz),
                    (ix, sy_s * hy, sz_s * iz),
                    (ix, sy_s * iy, sz_s * hz),
                    (-ix, sy_s * iy, sz_s * hz),
                ],
                uv_scale=uv_scale,
            )
    for sx_s in (-1.0, 1.0):
        for sz_s in (-1.0, 1.0):
            _add_outward_face(
                vertices,
                triangles,
                [
                    (sx_s * hx, -iy, sz_s * iz),
                    (sx_s * hx, iy, sz_s * iz),
                    (sx_s * ix, iy, sz_s * hz),
                    (sx_s * ix, -iy, sz_s * hz),
                ],
                uv_scale=uv_scale,
            )
    for sx_s in (-1.0, 1.0):
        for sy_s in (-1.0, 1.0):
            _add_outward_face(
                vertices,
                triangles,
                [
                    (sx_s * hx, sy_s * iy, -iz),
                    (sx_s * hx, sy_s * iy, iz),
                    (sx_s * ix, sy_s * hy, iz),
                    (sx_s * ix, sy_s * hy, -iz),
                ],
                uv_scale=uv_scale,
            )

    # 8 corner chamfer triangles
    for sx_s in (-1.0, 1.0):
        for sy_s in (-1.0, 1.0):
            for sz_s in (-1.0, 1.0):
                _add_outward_face(
                    vertices,
                    triangles,
                    [
                        (sx_s * hx, sy_s * iy, sz_s * iz),
                        (sx_s * ix, sy_s * hy, sz_s * iz),
                        (sx_s * ix, sy_s * iy, sz_s * hz),
                    ],
                    uv_scale=uv_scale,
                )

    return _finalize_geom(name, vertices, triangles, color=color, emissive=emissive)


def make_square_ring(
    name: str,
    outer_w: float,
    outer_h: float,
    thickness: float,
    depth: float,
    bevel: float = 0.002,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    emissive: bool = False,
) -> NodePath:
    """Create a 4-sided beveled hollow square frame in XZ plane, extruded along Y."""
    ring = NodePath(name)
    z_off = (outer_h - thickness) * 0.5
    x_off = (outer_w - thickness) * 0.5
    side_h = max(0.002, outer_h - thickness * 1.15)

    for tag, zs in (("top", z_off), ("bot", -z_off)):
        bar = make_beveled_box(
            f"{name}_{tag}",
            outer_w,
            depth,
            thickness,
            bevel=bevel,
            color=color,
            emissive=emissive,
        )
        bar.setPos(0.0, 0.0, zs)
        bar.reparentTo(ring)

    for tag, xs in (("left", -x_off), ("right", x_off)):
        bar = make_beveled_box(
            f"{name}_{tag}",
            thickness,
            depth,
            side_h,
            bevel=bevel,
            color=color,
            emissive=emissive,
        )
        bar.setPos(xs, 0.0, 0.0)
        bar.reparentTo(ring)

    return ring


def make_ramp(
    name: str,
    min_x: float,
    max_x: float,
    min_y: float,
    max_y: float,
    z_low: float,
    z_high: float,
    axis: str,
    direction: int,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    uv_scale: float = 0.25,
) -> NodePath:
    """Create a wedge mesh matching Ramp collision geometry."""
    vertices: list = []
    triangles: list = []

    b0 = (min_x, min_y, z_low)
    b1 = (max_x, min_y, z_low)
    b2 = (max_x, max_y, z_low)
    b3 = (min_x, max_y, z_low)

    if axis == "y":
        if direction > 0:
            t2 = (max_x, max_y, z_high)
            t3 = (min_x, max_y, z_high)
            _add_face(vertices, triangles, [b0, b1, t2, t3], uv_scale)
            _add_face(vertices, triangles, [b2, b3, t3, t2], uv_scale)
            _add_face(vertices, triangles, [b3, b0, t3], uv_scale)
            _add_face(vertices, triangles, [b1, b2, t2], uv_scale)
            _add_face(vertices, triangles, [b3, b2, b1, b0], uv_scale)
        else:
            t0 = (min_x, min_y, z_high)
            t1 = (max_x, min_y, z_high)
            _add_face(vertices, triangles, [t0, t1, b2, b3], uv_scale)
            _add_face(vertices, triangles, [b0, b1, t1, t0], uv_scale)
            _add_face(vertices, triangles, [b3, b0, t0], uv_scale)
            _add_face(vertices, triangles, [b1, b2, t1], uv_scale)
            _add_face(vertices, triangles, [b3, b2, b1, b0], uv_scale)
    else:
        if direction > 0:
            t1 = (max_x, min_y, z_high)
            t2 = (max_x, max_y, z_high)
            _add_face(vertices, triangles, [b0, t1, t2, b3], uv_scale)
            _add_face(vertices, triangles, [b1, b2, t2, t1], uv_scale)
            _add_face(vertices, triangles, [b0, b1, t1], uv_scale)
            _add_face(vertices, triangles, [b2, b3, t2], uv_scale)
            _add_face(vertices, triangles, [b3, b2, b1, b0], uv_scale)
        else:
            t0 = (min_x, min_y, z_high)
            t3 = (min_x, max_y, z_high)
            _add_face(vertices, triangles, [t0, b1, b2, t3], uv_scale)
            _add_face(vertices, triangles, [b3, b0, t0, t3], uv_scale)
            _add_face(vertices, triangles, [b0, b1, t0], uv_scale)
            _add_face(vertices, triangles, [b2, b3, t3], uv_scale)
            _add_face(vertices, triangles, [b3, b2, b1, b0], uv_scale)

    return _finalize_geom(name, vertices, triangles, color=color, two_sided=True)


def make_octahedron(
    name: str,
    radius: float,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    emissive: bool = False,
) -> NodePath:
    """Create a smooth faceted crystal orb (upgraded to 16-slice sphere)."""
    return make_sphere(name, radius, stacks=8, slices=14, color=color, emissive=emissive)


def make_ring(
    name: str,
    inner_r: float,
    outer_r: float,
    segments: int = 28,
    color: tuple[float, float, float, float] = (0.2, 0.9, 1.0, 0.9),
) -> NodePath:
    """Create a sculpted 3D glowing torus ring in the XY plane."""
    major = (inner_r + outer_r) * 0.5
    minor = max(0.03, (outer_r - inner_r) * 0.5)
    return make_torus(name, major, minor, major_seg=segments, minor_seg=10, color=color, emissive=True)


def make_disc(
    name: str,
    radius: float,
    segments: int = 18,
    color: tuple[float, float, float, float] = (0.75, 0.04, 0.09, 0.92),
    emissive: bool = True,
) -> NodePath:
    vertices = []
    triangles = []
    norm = (0.0, 0.0, 1.0)
    vertices.append(((0.0, 0.0, 0.0), norm, (0.5, 0.5)))
    for i in range(segments):
        ang = 2.0 * math.pi * i / segments
        wobble = 1.0 + 0.14 * math.sin(i * 2.3) + 0.08 * math.cos(i * 4.1)
        r = radius * wobble
        x = r * math.cos(ang)
        y = r * math.sin(ang)
        vertices.append(((x, y, 0.0), norm, (0.5 + 0.5 * math.cos(ang), 0.5 + 0.5 * math.sin(ang))))

    for i in range(segments):
        next_i = ((i + 1) % segments) + 1
        triangles.append((0, i + 1, next_i))

    return _finalize_geom(name, vertices, triangles, color=color, emissive=emissive, two_sided=True)


def make_decal_quad(
    name: str,
    size: float,
    tex: Texture,
    color: tuple[float, float, float, float] = (0.92, 0.12, 0.15, 0.92),
    additive: bool = False,
) -> NodePath:
    hs = size * 0.5
    norm = (0.0, 0.0, 1.0)
    verts = [
        ((-hs, -hs, 0.0), norm, (0.0, 0.0)),
        ((hs, -hs, 0.0), norm, (1.0, 0.0)),
        ((hs, hs, 0.0), norm, (1.0, 1.0)),
        ((-hs, hs, 0.0), norm, (0.0, 1.0)),
    ]
    tris = [(0, 1, 2), (0, 2, 3)]
    np = _finalize_geom(name, verts, tris, color=color, emissive=True, two_sided=True)
    np.setTexture(tex)
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setDepthWrite(False)
    if additive:
        np.setAttrib(
            ColorBlendAttrib.make(
                ColorBlendAttrib.MAdd,
                ColorBlendAttrib.OIncomingAlpha,
                ColorBlendAttrib.OOne,
            )
        )
    return np


def make_fx_card(
    name: str,
    width: float,
    height: float,
    tex: Texture | None = None,
    color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    additive: bool = True,
    origin_bottom: bool = False,
) -> NodePath:
    """Create a vertical XZ quad card for billboarded or crossed-sheet fire/smoke/mist VFX."""
    hw = width * 0.5
    z0 = 0.0 if origin_bottom else -height * 0.5
    z1 = height if origin_bottom else height * 0.5
    norm = (0.0, -1.0, 0.0)
    verts = [
        ((-hw, 0.0, z0), norm, (0.0, 0.0)),
        ((hw, 0.0, z0), norm, (1.0, 0.0)),
        ((hw, 0.0, z1), norm, (1.0, 1.0)),
        ((-hw, 0.0, z1), norm, (0.0, 1.0)),
    ]
    tris = [(0, 1, 2), (0, 2, 3)]
    np = _finalize_geom(name, verts, tris, color=color, emissive=True, two_sided=True)
    if tex is not None:
        np.setTexture(tex)
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setDepthWrite(False)
    if additive:
        np.setAttrib(
            ColorBlendAttrib.make(
                ColorBlendAttrib.MAdd,
                ColorBlendAttrib.OIncomingAlpha,
                ColorBlendAttrib.OOne,
            )
        )
    return np


def make_flame_teardrop(
    name: str,
    radius: float,
    height: float,
    stacks: int = 10,
    slices: int = 16,
    color: tuple[float, float, float, float] = (1.0, 0.9, 0.4, 0.95),
    additive: bool = True,
) -> NodePath:
    """Create a smooth lathe-profiled pinched flame teardrop from z=0 to z=height."""
    vertices = []
    triangles = []
    for i in range(stacks + 1):
        v = i / stacks
        # Teardrop profile: swells near v=0.28 and tapers smoothly to a curved tip at v=1.0
        r_prof = math.sin(v * math.pi) * ((1.0 - v) ** 0.55) * 1.48
        r = max(0.002 if i in (0, stacks) else 0.005, radius * r_prof)
        z = v * height
        bend_x = math.sin(v * math.pi * 1.2) * radius * 0.16 * v
        for j in range(slices + 1):
            u = j / slices
            ang = 2.0 * math.pi * u
            ca, sa = math.cos(ang), math.sin(ang)
            nx, ny, nz = ca * 0.92, sa * 0.92, (0.38 if v > 0.4 else -0.35)
            n_len = math.hypot(nx, ny, nz) or 1.0
            vertices.append(
                ((bend_x + r * ca, r * sa, z), (nx / n_len, ny / n_len, nz / n_len), (u, v))
            )

    stride = slices + 1
    for i in range(stacks):
        for j in range(slices):
            a = i * stride + j
            b = (i + 1) * stride + j
            c = i * stride + (j + 1)
            d = (i + 1) * stride + (j + 1)
            triangles.append((a, b, d))
            triangles.append((a, d, c))

    np = _finalize_geom(name, vertices, triangles, color=color, emissive=True, two_sided=True)
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setDepthWrite(False)
    if additive:
        np.setAttrib(
            ColorBlendAttrib.make(
                ColorBlendAttrib.MAdd,
                ColorBlendAttrib.OIncomingAlpha,
                ColorBlendAttrib.OOne,
            )
        )
    return np


def make_fluted_shaft(
    name: str,
    r_bottom: float,
    r_top: float,
    height: float,
    flutes: int = 10,
    segments: int = 28,
    flute_depth: float = 0.065,
    color: tuple[float, float, float, float] = (0.94, 0.94, 0.98, 1.0),
    uv_scale: float = 0.35,
) -> NodePath:
    """Create a high-poly fluted stone column shaft along Z in [-height/2, height/2]."""
    vertices = []
    triangles = []
    hz = height * 0.5
    rings = 6
    for s in range(rings + 1):
        vf = s / rings
        z = -hz + vf * height
        r_base = r_bottom + (r_top - r_bottom) * vf
        # Taper flutes out smoothly near ends
        flute_mask = math.sin(vf * math.pi) ** 0.45
        for j in range(segments + 1):
            uf = j / segments
            ang = 2.0 * math.pi * uf
            groove = math.cos(ang * flutes)
            r = r_base * (1.0 - flute_depth * flute_mask * max(0.0, groove))
            ca, sa = math.cos(ang), math.sin(ang)
            tang_mod = -flute_depth * flute_mask * flutes * math.sin(ang * flutes) * 0.25
            nx = ca - sa * tang_mod
            ny = sa + ca * tang_mod
            n_len = math.hypot(nx, ny) or 1.0
            u_coord = uf * 2.0 * math.pi * max(r_bottom, r_top) * uv_scale
            vertices.append(((r * ca, r * sa, z), (nx / n_len, ny / n_len, 0.0), (u_coord, vf * height * uv_scale)))

    stride = segments + 1
    for s in range(rings):
        for j in range(segments):
            a = s * stride + j
            b = a + 1
            c = a + stride
            d = c + 1
            triangles.append((a, b, d))
            triangles.append((a, d, c))

    return _finalize_geom(name, vertices, triangles, color=color)


def make_column(
    name: str,
    radius: float,
    height: float,
    tex: Texture | None = None,
    trim_color: tuple[float, float, float, float] | None = None,
) -> NodePath:
    """Create a sculpted high-poly fluted stone column with stepped octagonal plinth, astragal rings & capital."""
    root = NodePath(name)

    # Stepped octagonal lower plinth + beveled upper plinth
    plinth_low = make_cylinder(f"{name}_plinth_lo", radius * 1.44, radius * 1.38, 0.48, segments=8, color=(0.82, 0.82, 0.86, 1.0))
    plinth_low.setPos(0, 0, 0.24)
    if tex is not None:
        plinth_low.setTexture(tex)
    plinth_low.reparentTo(root)

    base_plinth = make_cylinder(f"{name}_base", radius * 1.30, radius * 1.10, 0.68, segments=24, color=(0.90, 0.90, 0.94, 1.0))
    base_plinth.setPos(0, 0, 0.82)
    if tex is not None:
        base_plinth.setTexture(tex)
    base_plinth.reparentTo(root)

    shaft_h = max(1.2, height - 2.35)
    shaft = make_fluted_shaft(
        f"{name}_shaft",
        radius,
        radius * 0.92,
        shaft_h,
        flutes=10,
        segments=28,
        flute_depth=0.06,
        color=(0.95, 0.95, 0.98, 1.0),
    )
    shaft.setPos(0, 0, 1.16 + shaft_h * 0.5)
    if tex is not None:
        shaft.setTexture(tex)
    shaft.reparentTo(root)

    # Flared carved capital + octagonal abacus cap
    cap_neck = make_cylinder(f"{name}_cap_neck", radius * 0.96, radius * 1.24, 0.65, segments=24, color=(0.90, 0.90, 0.94, 1.0))
    cap_neck.setPos(0, 0, height - 0.85)
    if tex is not None:
        cap_neck.setTexture(tex)
    cap_neck.reparentTo(root)

    cap_top = make_cylinder(f"{name}_cap", radius * 1.36, radius * 1.42, 0.52, segments=8, color=(0.84, 0.84, 0.88, 1.0))
    cap_top.setPos(0, 0, height - 0.26)
    if tex is not None:
        cap_top.setTexture(tex)
    cap_top.reparentTo(root)

    ring_col = (0.32, 0.31, 0.36, 1.0)
    ring_b = make_torus(f"{name}_rb", radius * 1.08, 0.13, major_seg=24, minor_seg=10, color=ring_col, emissive=False)
    ring_b.setPos(0, 0, 1.16)
    ring_b.reparentTo(root)

    ring_t = make_torus(f"{name}_rt", radius * 1.00, 0.13, major_seg=24, minor_seg=10, color=ring_col, emissive=False)
    ring_t.setPos(0, 0, height - 1.18)
    ring_t.reparentTo(root)

    if trim_color is not None:
        glow_band = make_torus(f"{name}_glow", radius * 1.03, 0.055, major_seg=24, minor_seg=8, color=trim_color, emissive=True)
        glow_band.setPos(0, 0, 1.48)
        glow_band.reparentTo(root)
    return root


def make_broken_column(
    name: str,
    radius: float,
    intact_height: float,
    tex: Texture | None = None,
    seed: int = 0,
) -> NodePath:
    """Create a fractured fluted column stump with slanted broken top + fallen cylindrical drum."""
    root = NodePath(name)
    base_plinth = make_cylinder(f"{name}_base", radius * 1.32, radius * 1.12, 0.72, segments=8, color=(0.86, 0.86, 0.90, 1.0))
    base_plinth.setPos(0, 0, 0.36)
    if tex is not None:
        base_plinth.setTexture(tex)
    base_plinth.reparentTo(root)

    shaft_h = max(0.8, intact_height - 0.72)
    shaft = make_fluted_shaft(
        f"{name}_shaft", radius, radius * 0.95, shaft_h, flutes=10, segments=24, color=(0.92, 0.92, 0.96, 1.0)
    )
    shaft.setPos(0, 0, 0.72 + shaft_h * 0.5)
    if tex is not None:
        shaft.setTexture(tex)
    shaft.reparentTo(root)

    jagged_cap = make_rock_boulder(f"{name}_jagged", radius * 0.96, seed=seed + 41, tex=tex, color=(0.84, 0.83, 0.86, 1.0))
    jagged_cap.setScale(1.0, 1.0, 0.52)
    jagged_cap.setPos(0, 0, intact_height - 0.08)
    jagged_cap.reparentTo(root)

    drum = make_fluted_shaft(
        f"{name}_drum", radius * 0.92, radius * 0.90, radius * 1.65, flutes=10, segments=20, color=(0.88, 0.88, 0.92, 1.0)
    )
    if tex is not None:
        drum.setTexture(tex)
    drum.setPos(radius * 1.65, radius * 0.55, radius * 0.84)
    drum.setHpr(28.0 + (seed % 40), 86.0, 14.0)
    drum.reparentTo(root)
    return root


def make_gothic_arch(
    name: str,
    width: float,
    height: float,
    depth: float,
    tex: Texture | None = None,
    trim_tex: Texture | None = None,
    trim_color: tuple[float, float, float, float] | None = None,
) -> NodePath:
    """Create a sculpted stone gothic archway with pilasters, voussoir arch ring & keystone."""
    root = NodePath(name)
    hw = width * 0.5
    spring_z = height * 0.58
    arch_r = hw + 0.45

    for sx in (-1.0, 1.0):
        pilaster = make_box(f"{name}_pil_{int(sx)}", 1.15, depth + 0.55, spring_z, color=(0.88, 0.88, 0.92, 1.0), uv_scale=0.25)
        pilaster.setPos(sx * (hw + 0.52), 0.0, spring_z * 0.5)
        if tex is not None:
            pilaster.setTexture(tex)
        pilaster.reparentTo(root)

        cap = make_box(f"{name}_pcap_{int(sx)}", 1.45, depth + 0.82, 0.48, color=(0.76, 0.76, 0.82, 1.0), uv_scale=0.25)
        cap.setPos(sx * (hw + 0.52), 0.0, spring_z + 0.24)
        if trim_tex is not None:
            cap.setTexture(trim_tex)
        elif tex is not None:
            cap.setTexture(tex)
        cap.reparentTo(root)

    # Curved voussoir blocks forming the arch span
    segs = 11
    for i in range(segs):
        t = (i + 0.5) / segs
        ang = math.pi * t
        vx = math.cos(ang) * arch_r
        vz = spring_z + math.sin(ang) * (height - spring_z) * 0.92
        voussoir = make_box(f"{name}_v_{i}", 1.18, depth + 0.48, 1.05, color=(0.86, 0.86, 0.90, 1.0), uv_scale=0.25)
        voussoir.setPos(vx, 0.0, vz)
        voussoir.setR(90.0 - math.degrees(ang))
        if i == segs // 2 and trim_tex is not None:
            voussoir.setTexture(trim_tex)
            voussoir.setScale(1.22, 1.15, 1.32)
        elif tex is not None:
            voussoir.setTexture(tex)
        voussoir.reparentTo(root)

    if trim_color is not None:
        keystone_glow = make_box(f"{name}_k_glow", 0.55, depth + 0.68, 0.55, color=trim_color, emissive=True)
        keystone_glow.setPos(0.0, 0.0, spring_z + (height - spring_z) * 0.92)
        keystone_glow.reparentTo(root)
    return root


def make_ceiling_rib(
    name: str,
    span_x: float,
    base_z: float,
    rise_z: float,
    thickness: float = 0.85,
    tex: Texture | None = None,
) -> NodePath:
    """Create an overhead vaulted stone ceiling rib with wall corbel brackets."""
    root = NodePath(name)
    hx = span_x * 0.5
    segs = 10
    for i in range(segs):
        t0 = -1.0 + 2.0 * (i / segs)
        t1 = -1.0 + 2.0 * ((i + 1) / segs)
        tm = 0.5 * (t0 + t1)
        x0, x1 = t0 * hx, t1 * hx
        z0 = base_z + rise_z * (1.0 - t0 * t0)
        z1 = base_z + rise_z * (1.0 - t1 * t1)
        seg_len = math.hypot(x1 - x0, z1 - z0) + 0.18
        ang = math.degrees(math.atan2(z1 - z0, x1 - x0))
        rib = make_box(f"{name}_s{i}", seg_len, thickness, thickness * 1.1, color=(0.76, 0.76, 0.82, 1.0), uv_scale=0.24)
        rib.setPos(tm * hx, 0.0, 0.5 * (z0 + z1))
        rib.setR(-ang)
        if tex is not None:
            rib.setTexture(tex)
        rib.reparentTo(root)

    for sx in (-1.0, 1.0):
        corbel = make_box(f"{name}_corbel_{int(sx)}", 1.1, thickness * 1.25, 1.5, color=(0.68, 0.68, 0.74, 1.0), uv_scale=0.25)
        corbel.setPos(sx * (hx - 0.55), 0.0, base_z - 0.75)
        if tex is not None:
            corbel.setTexture(tex)
        corbel.reparentTo(root)
    return root


def make_beveled_platform(
    name: str,
    sx: float,
    sy: float,
    sz: float,
    top_tex: Texture | None,
    side_tex: Texture | None,
    trim_color: tuple[float, float, float, float] | None = None,
    color: tuple[float, float, float, float] = (0.94, 0.94, 0.98, 1.0),
) -> NodePath:
    """Create a multi-part beveled stone platform with distinct top cap, cornice & masonry body."""
    root = NodePath(name)
    cap_h = min(0.36, sz * 0.35)
    body_h = max(0.2, sz - cap_h)

    body = make_box(f"{name}_body", max(0.4, sx - 0.16), max(0.4, sy - 0.16), body_h, color=color, uv_scale=0.22)
    body.setPos(0.0, 0.0, body_h * 0.5)
    if side_tex is not None:
        body.setTexture(side_tex)
    body.reparentTo(root)

    cap = make_box(f"{name}_cap", sx + 0.12, sy + 0.12, cap_h, color=color, uv_scale=0.24)
    cap.setPos(0.0, 0.0, body_h + cap_h * 0.5)
    if top_tex is not None:
        cap.setTexture(top_tex)
    cap.reparentTo(root)

    if trim_color is not None:
        trim = make_box(f"{name}_trim", sx + 0.18, sy + 0.18, 0.12, color=trim_color, emissive=True)
        trim.setPos(0.0, 0.0, body_h)
        trim.reparentTo(root)
    return root


def make_rock_boulder(
    name: str,
    radius: float,
    seed: int = 1,
    tex: Texture | None = None,
    color: tuple[float, float, float, float] = (0.84, 0.82, 0.86, 1.0),
    stacks: int = 7,
    slices: int = 12,
) -> NodePath:
    """Create a faceted organic displaced stone boulder with flat-shaded vertex normals."""
    raw_pts: list[tuple[float, float, float]] = []
    p1 = (seed * 1.73) % 6.28
    p2 = (seed * 2.91) % 6.28
    p3 = (seed * 4.17) % 6.28

    for i in range(stacks + 1):
        v = i / stacks
        phi = math.pi * v
        sp, cp = math.sin(phi), math.cos(phi)
        for j in range(slices + 1):
            u = j / slices
            theta = 2.0 * math.pi * u
            ct, st = math.cos(theta), math.sin(theta)
            nx, ny, nz = sp * ct, sp * st, cp
            disp = (
                1.0
                + 0.22 * math.sin(nx * 3.1 + p1) * math.cos(ny * 2.7 + p2)
                + 0.14 * math.cos(nz * 4.3 + p3)
                + 0.09 * math.sin((nx + ny - nz) * 5.5 + p1)
            )
            r = radius * disp
            raw_pts.append((r * nx, r * ny, r * nz))

    vertices = []
    triangles = []
    stride = slices + 1
    for i in range(stacks):
        for j in range(slices):
            a = i * stride + j
            b = (i + 1) * stride + j
            c = i * stride + (j + 1)
            d = (i + 1) * stride + (j + 1)
            if i > 0:
                _add_face(vertices, triangles, [raw_pts[a], raw_pts[b], raw_pts[d]], uv_scale=0.55)
            if i < stacks - 1:
                _add_face(vertices, triangles, [raw_pts[a], raw_pts[d], raw_pts[c]], uv_scale=0.55)

    np = _finalize_geom(name, vertices, triangles, color=color)
    if tex is not None:
        np.setTexture(tex)
    return np


def make_rubble_pile(
    name: str,
    scale: float = 1.0,
    seed: int = 1,
    stone_tex: Texture | None = None,
    accent_tex: Texture | None = None,
) -> NodePath:
    """Create a non-colliding cluster of displaced boulders and tilted broken stone bricks."""
    root = NodePath(name)
    for k in range(6):
        ang = (k * 1.17 + seed * 0.73) % math.tau
        dist = (0.28 + (k % 3) * 0.34) * scale
        rad = (0.36 - (k % 3) * 0.07) * scale
        rock = make_rock_boulder(f"{name}_r{k}", rad, seed=seed * 17 + k, tex=stone_tex, color=(0.80, 0.78, 0.82, 1.0))
        rock.setScale(1.15, 0.92, 0.68 + (k % 2) * 0.18)
        rock.setPos(math.cos(ang) * dist, math.sin(ang) * dist, rad * 0.42)
        rock.setHpr((seed * 43 + k * 67) % 360, (k * 25) % 35, 0.0)
        rock.reparentTo(root)

    for b in range(3):
        ang = (b * 2.1 + seed * 1.3) % math.tau
        dist = (0.42 + b * 0.22) * scale
        slab = make_box(
            f"{name}_slab{b}",
            0.78 * scale,
            0.42 * scale,
            0.22 * scale,
            color=(0.74, 0.72, 0.76, 1.0),
            uv_scale=0.4,
        )
        slab.setTexture(accent_tex or stone_tex) if (accent_tex or stone_tex) is not None else None
        slab.setPos(math.cos(ang) * dist, math.sin(ang) * dist, 0.14 * scale)
        slab.setHpr((seed * 29 + b * 110) % 360, 14.0 - b * 9.0, 18.0 - b * 12.0)
        slab.reparentTo(root)
    return root


def make_skull_pile(name: str, seed: int = 1) -> NodePath:
    """Create a cluster of sculpted bone skulls & crossed bone shafts."""
    root = NodePath(name)
    bone_col = (0.84, 0.80, 0.72, 1.0)
    dark_col = (0.06, 0.04, 0.06, 1.0)

    for idx, (ox, oy, oz, yaw) in enumerate(
        [
            (0.0, 0.0, 0.16, 15.0),
            (-0.28, 0.20, 0.14, -42.0),
            (0.28, 0.16, 0.14, 58.0),
            (0.02, 0.10, 0.36, 8.0),
        ]
    ):
        sk = NodePath(f"{name}_sk{idx}")
        sk.setPos(ox, oy, oz)
        sk.setHpr(yaw + (seed * 37 + idx * 53) % 40, -10.0, 0.0)
        sk.reparentTo(root)

        cranium = make_sphere(f"{name}_cr{idx}", 0.15, stacks=6, slices=10, color=bone_col)
        cranium.setScale(0.95, 1.12, 0.92)
        cranium.reparentTo(sk)

        jaw = make_box(f"{name}_jw{idx}", 0.16, 0.12, 0.09, color=bone_col)
        jaw.setPos(0.0, 0.10, -0.07)
        jaw.reparentTo(sk)

        for ex in (-0.055, 0.055):
            eye = make_sphere(f"{name}_ey{idx}", 0.036, stacks=4, slices=6, color=dark_col)
            eye.setPos(ex, 0.145, 0.01)
            eye.reparentTo(sk)

    for b_idx, (bx, by, rot) in enumerate([(-0.18, -0.15, 32.0), (0.22, -0.12, -48.0), (0.0, 0.32, 85.0)]):
        bone = make_cylinder(f"{name}_bn{b_idx}", 0.032, 0.032, 0.62, segments=8, color=bone_col)
        bone.setPos(bx, by, 0.04)
        bone.setHpr(rot + seed * 19, 90.0, 0.0)
        bone.reparentTo(root)
    return root


def make_sarcophagus(
    name: str,
    tex: Texture | None,
    lid_tex: Texture | None,
    accent_color: tuple[float, float, float, float] = (0.95, 0.35, 0.20, 0.9),
) -> NodePath:
    """Create a carved stone tomb sarcophagus with stepped base, slightly crooked lid & trim."""
    root = NodePath(name)
    base = make_box(f"{name}_base", 2.4, 4.0, 0.42, color=(0.82, 0.80, 0.84, 1.0), uv_scale=0.25)
    base.setPos(0.0, 0.0, 0.21)
    if tex is not None:
        base.setTexture(tex)
    base.reparentTo(root)

    coffin = make_box(f"{name}_body", 1.9, 3.4, 1.05, color=(0.88, 0.86, 0.90, 1.0), uv_scale=0.28)
    coffin.setPos(0.0, 0.0, 0.42 + 0.525)
    if tex is not None:
        coffin.setTexture(tex)
    coffin.reparentTo(root)

    lid = make_box(f"{name}_lid", 2.05, 3.55, 0.28, color=(0.90, 0.88, 0.92, 1.0), uv_scale=0.28)
    lid.setPos(0.12, -0.06, 1.61)
    lid.setH(6.5)
    if lid_tex is not None:
        lid.setTexture(lid_tex)
    elif tex is not None:
        lid.setTexture(tex)
    lid.reparentTo(root)

    band = make_box(f"{name}_band", 2.08, 0.24, 0.32, color=accent_color, emissive=True)
    band.setPos(0.12, -0.06, 1.62)
    band.setH(6.5)
    band.reparentTo(root)
    return root


def make_iron_chain(name: str, length: float = 4.0, link_count: int = 8) -> NodePath:
    """Create a vertical hanging iron chain of alternating 3D torus links."""
    root = NodePath(name)
    step = length / max(1, link_count)
    link_col = (0.20, 0.20, 0.24, 1.0)
    for i in range(link_count):
        link = make_torus(f"{name}_l{i}", 0.16, 0.038, major_seg=12, minor_seg=6, color=link_col, emissive=False)
        link.setPos(0.0, 0.0, -step * (i + 0.5))
        link.setHpr(90.0 if i % 2 else 0.0, 90.0, 0.0)
        link.setScale(1.0, 1.35, 1.0)
        link.reparentTo(root)
    return root


def make_forge_anvil(name: str, tex: Texture | None = None) -> NodePath:
    """Create a sculpted heavy iron foundry anvil."""
    root = NodePath(name)
    iron = (0.34, 0.34, 0.38, 1.0)
    foot = make_box(f"{name}_foot", 1.25, 0.90, 0.34, color=iron, uv_scale=0.35)
    foot.setPos(0.0, 0.0, 0.17)
    if tex is not None:
        foot.setTexture(tex)
    foot.reparentTo(root)

    waist = make_box(f"{name}_waist", 0.72, 0.58, 0.58, color=iron, uv_scale=0.35)
    waist.setPos(0.0, 0.0, 0.63)
    if tex is not None:
        waist.setTexture(tex)
    waist.reparentTo(root)

    face = make_box(f"{name}_face", 1.48, 0.76, 0.36, color=(0.46, 0.45, 0.48, 1.0), uv_scale=0.35)
    face.setPos(0.0, 0.0, 1.08)
    if tex is not None:
        face.setTexture(tex)
    face.reparentTo(root)

    horn = make_cylinder(f"{name}_horn", 0.24, 0.03, 0.72, segments=12, color=(0.48, 0.44, 0.46, 1.0))
    horn.setR(-90.0)
    horn.setPos(1.06, 0.0, 1.08)
    horn.reparentTo(root)
    return root


def make_crucible_vat(name: str, tex: Texture | None, lava_tex: Texture | None) -> NodePath:
    """Create a glowing molten foundry crucible vat monument."""
    root = NodePath(name)
    rim = make_cylinder(f"{name}_rim", 2.4, 2.7, 1.75, segments=16, color=(0.46, 0.40, 0.42, 1.0), uv_scale=0.28)
    rim.setPos(0.0, 0.0, 0.875)
    if tex is not None:
        rim.setTexture(tex)
    rim.reparentTo(root)

    collar = make_torus(f"{name}_col", 2.65, 0.22, major_seg=20, minor_seg=8, color=(0.24, 0.22, 0.26, 1.0), emissive=False)
    collar.setPos(0.0, 0.0, 1.72)
    collar.reparentTo(root)

    magma = make_cylinder(f"{name}_magma", 2.32, 2.32, 0.16, segments=16, color=(1.0, 0.88, 0.76, 1.0), emissive=True)
    magma.setPos(0.0, 0.0, 1.66)
    if lava_tex is not None:
        magma.setTexture(lava_tex)
    magma.reparentTo(root)
    return root


def make_void_obelisk(
    name: str,
    height: float,
    tex: Texture | None,
    glow_color: tuple[float, float, float, float] = (0.72, 0.28, 1.0, 1.0),
) -> tuple[NodePath, NodePath]:
    """Create a tapered basalt obelisk with glowing core & floating shard ring node."""
    root = NodePath(name)
    ped = make_cylinder(f"{name}_ped", 1.85, 1.55, 0.85, segments=6, color=(0.76, 0.74, 0.86, 1.0))
    ped.setPos(0.0, 0.0, 0.425)
    if tex is not None:
        ped.setTexture(tex)
    ped.reparentTo(root)

    shaft_h = max(2.0, height - 1.8)
    spire = make_cylinder(f"{name}_spire", 1.28, 0.45, shaft_h, segments=6, color=(0.86, 0.84, 0.94, 1.0))
    spire.setPos(0.0, 0.0, 0.85 + shaft_h * 0.5)
    if tex is not None:
        spire.setTexture(tex)
    spire.reparentTo(root)

    tip = make_cylinder(f"{name}_tip", 0.45, 0.02, 1.15, segments=6, color=glow_color, emissive=True)
    tip.setPos(0.0, 0.0, height - 0.35)
    tip.reparentTo(root)

    shards = NodePath(f"{name}_shards")
    shards.setPos(0.0, 0.0, height * 0.72)
    shards.reparentTo(root)
    for k in range(4):
        ang = k * (math.pi * 0.5)
        sh = make_cylinder(f"{name}_sh{k}", 0.24, 0.04, 0.95, segments=5, color=glow_color, emissive=True)
        sh.setPos(math.cos(ang) * 1.65, math.sin(ang) * 1.65, (k % 2) * 0.35)
        sh.setHpr(math.degrees(ang), 18.0, 0.0)
        sh.reparentTo(shards)
    return root, shards


def make_cathedral_pew(
    name: str,
    length: float,
    tex: Texture | None,
    broken: bool = False,
) -> NodePath:
    """Create a dark carved wood & iron cathedral bench (intact or splintered)."""
    root = NodePath(name)
    col = (0.78, 0.74, 0.74, 1.0)
    seat = make_box(f"{name}_seat", length, 0.72, 0.16, color=col, uv_scale=0.35)
    seat.setPos(0.0, 0.0, 0.52)
    if tex is not None:
        seat.setTexture(tex)
    seat.reparentTo(root)

    back = make_box(f"{name}_back", length, 0.14, 0.82, color=col, uv_scale=0.35)
    back.setPos(0.0, -0.32, 0.92)
    back.setP(-8.0)
    if tex is not None:
        back.setTexture(tex)
    back.reparentTo(root)

    for sx in (-length * 0.44, length * 0.44):
        leg = make_box(f"{name}_leg", 0.18, 0.76, 0.86, color=(0.56, 0.54, 0.58, 1.0), uv_scale=0.35)
        leg.setPos(sx, 0.0, 0.43)
        if tex is not None:
            leg.setTexture(tex)
        leg.reparentTo(root)

    if broken:
        root.setHpr(16.0, 12.0, -18.0)
        root.setZ(0.24)
    return root


def make_blood_altar(
    name: str,
    tex: Texture | None,
    accent_color: tuple[float, float, float, float] = (1.0, 0.18, 0.28, 1.0),
) -> NodePath:
    """Create a stepped Gothic cathedral blood altar monument."""
    root = NodePath(name)
    for idx, (w, d, h, z) in enumerate([(8.2, 4.4, 0.45, 0.225), (6.6, 3.2, 0.45, 0.675)]):
        step = make_box(f"{name}_st{idx}", w, d, h, color=(0.86, 0.82, 0.86, 1.0), uv_scale=0.25)
        step.setPos(0.0, 0.0, z)
        if tex is not None:
            step.setTexture(tex)
        step.reparentTo(root)

    table = make_box(f"{name}_table", 4.2, 1.8, 1.15, color=(0.76, 0.70, 0.74, 1.0), uv_scale=0.28)
    table.setPos(0.0, 0.0, 1.48)
    if tex is not None:
        table.setTexture(tex)
    table.reparentTo(root)

    basin = make_box(f"{name}_basin", 3.4, 1.1, 0.14, color=accent_color, emissive=True)
    basin.setPos(0.0, 0.0, 2.08)
    basin.reparentTo(root)

    for sx in (-2.5, 2.5):
        spire = make_cylinder(f"{name}_sp_{int(sx)}", 0.36, 0.06, 3.6, segments=8, color=(0.78, 0.74, 0.78, 1.0))
        spire.setPos(sx, 0.0, 2.7)
        if tex is not None:
            spire.setTexture(tex)
        spire.reparentTo(root)
    return root


def make_sun_astrolabe(
    name: str,
    radius: float,
    gold_color: tuple[float, float, float, float] = (1.0, 0.86, 0.26, 0.96),
) -> NodePath:
    """Create a suspended multi-ring golden Solar Astrolabe centerpiece."""
    root = NodePath(name)
    orb = make_sphere(f"{name}_sun", radius * 0.34, stacks=10, slices=16, color=(1.0, 0.96, 0.65, 1.0), emissive=True)
    orb.reparentTo(root)
    r1 = make_torus(f"{name}_r1", radius, radius * 0.065, major_seg=28, minor_seg=8, color=gold_color, emissive=True)
    r1.reparentTo(root)
    r2 = make_torus(f"{name}_r2", radius * 0.76, radius * 0.055, major_seg=24, minor_seg=8, color=(1.0, 0.68, 0.18, 0.95), emissive=True)
    r2.setP(58.0)
    r2.reparentTo(root)
    r3 = make_torus(f"{name}_r3", radius * 0.54, radius * 0.045, major_seg=20, minor_seg=8, color=(1.0, 0.96, 0.55, 0.95), emissive=True)
    r3.setR(62.0)
    r3.reparentTo(root)
    return root


def make_blood_chest(
    name: str,
    accent_color: tuple[float, float, float, float] = (1.0, 0.18, 0.28, 1.0),
) -> NodePath:
    """Create a gothic iron-bound crimson reliquary chest with hinged lid & floating blood crystal."""
    root = NodePath(name)
    stone_col = (0.34, 0.30, 0.36, 1.0)
    iron_col = (0.18, 0.16, 0.20, 1.0)
    gold_col = (0.92, 0.72, 0.26, 1.0)
    body_col = (0.46, 0.08, 0.13, 1.0)

    plinth = make_box(f"{name}_plinth", 2.5, 1.85, 0.28, color=stone_col, uv_scale=0.35)
    plinth.setPos(0.0, 0.0, 0.14)
    plinth.reparentTo(root)

    body = make_box(f"{name}_body", 1.95, 1.25, 0.76, color=body_col, uv_scale=0.35)
    body.setPos(0.0, 0.0, 0.28 + 0.38)
    body.reparentTo(root)

    # Corner iron/gold straps & glowing blood rune band
    for sx in (-0.92, 0.92):
        strap = make_box(f"{name}_strap_{int(sx)}", 0.16, 1.32, 0.80, color=iron_col)
        strap.setPos(sx, 0.0, 0.66)
        strap.reparentTo(root)

    rune_band = make_box(f"{name}_rune", 2.02, 1.32, 0.12, color=accent_color, emissive=True)
    rune_band.setPos(0.0, 0.0, 0.78)
    rune_band.reparentTo(root)

    clasp = make_box(f"{name}_clasp", 0.26, 0.14, 0.26, color=gold_col, emissive=True)
    clasp.setPos(0.0, -0.64, 0.96)
    clasp.reparentTo(root)

    # Hinged lid pivoted at the back edge (y = +0.625, z = 1.04)
    lid_pivot = NodePath("chest_lid")
    lid_pivot.setPos(0.0, 0.625, 1.04)
    lid_pivot.reparentTo(root)

    lid_top = make_box(f"{name}_lid_top", 2.02, 1.30, 0.24, color=body_col)
    lid_top.setPos(0.0, -0.625, 0.12)
    lid_top.reparentTo(lid_pivot)

    lid_arch = make_cylinder(f"{name}_lid_arch", 0.56, 0.56, 1.98, segments=14, color=iron_col)
    lid_arch.setR(90.0)
    lid_arch.setScale(1.0, 1.0, 0.55)
    lid_arch.setPos(0.0, -0.625, 0.24)
    lid_arch.reparentTo(lid_pivot)

    core_glow = make_sphere(f"{name}_core_glow", 0.42, stacks=8, slices=14, color=accent_color, emissive=True)
    core_glow.setPos(0.0, 0.0, 0.98)
    core_glow.reparentTo(root)

    beacon = NodePath("chest_beacon")
    beacon.setPos(0.0, 0.0, 2.05)
    beacon.reparentTo(root)
    gem = make_sphere(f"{name}_gem", 0.28, stacks=8, slices=14, color=accent_color, emissive=True)
    gem.setScale(0.85, 0.85, 1.45)
    gem.reparentTo(beacon)
    halo = make_torus(f"{name}_halo", 0.54, 0.045, major_seg=20, minor_seg=8, color=gold_col, emissive=True)
    halo.setP(35.0)
    halo.reparentTo(beacon)
    return root


def make_blood_blade_mesh(
    name: str,
    color: tuple[float, float, float, float] = (1.0, 0.14, 0.28, 1.0),
) -> NodePath:
    """Create a swept curved crescent crimson blood blade projectile."""
    root = NodePath(name)
    core = make_sphere(f"{name}_core", 0.20, stacks=8, slices=12, color=(1.0, 0.90, 0.92, 1.0), emissive=True)
    core.reparentTo(root)
    for sx, ang in ((-1.0, 32.0), (1.0, -32.0)):
        wing = make_cylinder(f"{name}_w_{int(sx)}", 0.12, 0.015, 0.72, segments=10, color=color, emissive=True)
        wing.setHpr(ang, 90.0, 0.0)
        wing.setPos(sx * 0.28, -0.14, 0.0)
        wing.reparentTo(root)
    ring = make_torus(f"{name}_ring", 0.34, 0.045, major_seg=18, minor_seg=6, color=color, emissive=True)
    ring.setP(90.0)
    ring.reparentTo(root)
    return root


def make_blood_spire_mesh(
    name: str,
    radius: float = 1.6,
    height: float = 9.0,
    color: tuple[float, float, float, float] = (1.0, 0.08, 0.28, 0.92),
) -> NodePath:
    """Create a towering multi-faceted crystalline blood impaler spire."""
    root = NodePath(name)
    main_spire = make_cylinder(f"{name}_main", radius * 0.72, 0.04, height, segments=8, color=color, emissive=True)
    main_spire.setPos(0.0, 0.0, height * 0.5)
    main_spire.reparentTo(root)
    for i in range(5):
        ang = i * (math.tau / 5.0)
        sub = make_cylinder(f"{name}_sub_{i}", radius * 0.36, 0.02, height * 0.62, segments=6, color=(1.0, 0.35, 0.45, 0.9), emissive=True)
        sub.setPos(math.cos(ang) * radius * 0.55, math.sin(ang) * radius * 0.55, height * 0.28)
        sub.setHpr(math.degrees(ang), 18.0, 0.0)
        sub.reparentTo(root)
    ring = make_torus(f"{name}_ring", radius * 1.1, 0.16, major_seg=24, minor_seg=8, color=color, emissive=True)
    ring.setPos(0.0, 0.0, 0.25)
    ring.reparentTo(root)
    return root


def make_torch_fixture(
    name: str,
    flame_color: tuple[float, float, float] = (1.0, 0.38, 0.06),
    core_color: tuple[float, float, float] = (1.0, 0.90, 0.38),
    fire_tex_a: Texture | None = None,
    fire_tex_b: Texture | None = None,
    style: str = "brazier",
) -> NodePath:
    """Create a sculpted iron brazier, wall sconce, or hanging chandelier with additive licking fire VFX."""
    root = NodePath(name)
    iron_dark = (0.18, 0.17, 0.21, 1.0)
    iron_mid = (0.28, 0.27, 0.32, 1.0)

    if style == "sconce":
        backplate = make_box(f"{name}_plate", 0.36, 0.12, 0.68, color=iron_dark)
        backplate.setPos(0.0, -0.34, 0.96)
        backplate.reparentTo(root)
        arm = make_cylinder(f"{name}_arm", 0.07, 0.06, 0.48, segments=10, color=iron_mid)
        arm.setP(56.0)
        arm.setPos(0.0, -0.16, 1.02)
        arm.reparentTo(root)
        bowl = make_cylinder(f"{name}_bowl", 0.16, 0.34, 0.26, segments=14, color=iron_dark)
        bowl.setPos(0.0, 0.0, 1.18)
        bowl.reparentTo(root)
        flame_z = 1.28
    elif style == "chandelier":
        ring = make_torus(f"{name}_ring", 0.72, 0.08, major_seg=20, minor_seg=8, color=iron_dark, emissive=False)
        ring.setPos(0.0, 0.0, 1.05)
        ring.reparentTo(root)
        bowl = make_cylinder(f"{name}_bowl", 0.28, 0.48, 0.30, segments=16, color=iron_mid)
        bowl.setPos(0.0, 0.0, 1.12)
        bowl.reparentTo(root)
        chain = make_iron_chain(f"{name}_ch", length=2.4, link_count=5)
        chain.setPos(0.0, 0.0, 3.65)
        chain.reparentTo(root)
        flame_z = 1.26
    else:
        plinth = make_cylinder(f"{name}_plinth", 0.46, 0.40, 0.22, segments=8, color=(0.34, 0.33, 0.38, 1.0))
        plinth.setPos(0.0, 0.0, 0.11)
        plinth.reparentTo(root)
        pedestal = make_cylinder(f"{name}_ped", 0.30, 0.22, 0.88, segments=16, color=iron_mid)
        pedestal.setPos(0.0, 0.0, 0.65)
        pedestal.reparentTo(root)
        collar = make_torus(f"{name}_col", 0.26, 0.055, major_seg=16, minor_seg=8, color=iron_dark, emissive=False)
        collar.setPos(0.0, 0.0, 1.04)
        collar.reparentTo(root)
        bowl = make_cylinder(f"{name}_bowl", 0.24, 0.48, 0.34, segments=18, color=iron_dark)
        bowl.setPos(0.0, 0.0, 1.18)
        bowl.reparentTo(root)
        # 6 wrought-iron rim spikes
        for p_idx in range(6):
            pang = p_idx * (math.pi / 3.0)
            prong = make_cylinder(f"{name}_pr{p_idx}", 0.032, 0.01, 0.24, segments=6, color=iron_mid)
            prong.setPos(math.cos(pang) * 0.45, math.sin(pang) * 0.45, 1.38)
            prong.setHpr(math.degrees(pang), -16.0, 0.0)
            prong.reparentTo(root)
        flame_z = 1.30

    fr, fg, fb = flame_color
    cr, cg, cb = core_color
    mid_col = (min(1.0, fr * 0.62 + cr * 0.38), min(1.0, fg * 0.62 + cg * 0.38), min(1.0, fb * 0.62 + cb * 0.38))

    coals = make_sphere("flame_coals", 0.32, stacks=6, slices=14, color=(fr, max(0.08, fg * 0.85), max(0.04, fb * 0.75), 1.0), emissive=True)
    coals.setScale(1.0, 1.0, 0.34)
    coals.setPos(0.0, 0.0, flame_z - 0.04)
    coals.reparentTo(root)

    # Outer licking flame sheets (3 crossed textured additive cards if textures provided, else teardrop)
    outer_pivot = NodePath("flame_outer")
    outer_pivot.setPos(0.0, 0.0, flame_z)
    outer_pivot.reparentTo(root)
    if fire_tex_a is not None:
        for s_idx, h_ang in enumerate((0.0, 60.0, 120.0)):
            tex = fire_tex_a if s_idx % 2 == 0 else (fire_tex_b or fire_tex_a)
            card = make_fx_card(
                f"{name}_fcard_{s_idx}",
                0.86,
                1.18,
                tex=tex,
                color=(fr, fg, fb, 0.92),
                additive=True,
                origin_bottom=True,
            )
            card.setH(h_ang)
            card.reparentTo(outer_pivot)
    else:
        outer_flame = make_flame_teardrop(f"{name}_f1", 0.28, 0.88, color=(fr, fg, fb, 0.88), additive=True)
        outer_flame.reparentTo(outer_pivot)

    # Bright pinched volumetric inner core teardrop
    inner_pivot = NodePath("flame_inner")
    inner_pivot.setPos(0.0, 0.0, flame_z)
    inner_pivot.reparentTo(root)
    inner_flame = make_flame_teardrop(
        f"{name}_f2", 0.17, 0.62, stacks=8, slices=14, color=(cr, cg, cb, 0.96), additive=True
    )
    inner_flame.reparentTo(inner_pivot)
    inner_ember = make_sphere(
        f"{name}_f2_core",
        0.14,
        stacks=6,
        slices=10,
        color=(min(1.0, cr + 0.15), min(1.0, cg + 0.12), min(1.0, cb + 0.2), 1.0),
        emissive=True,
    )
    inner_ember.setPos(0.0, 0.0, 0.12)
    inner_ember.reparentTo(inner_pivot)

    # Secondary dancing fire tongues
    lick_a = NodePath("flame_lick_a")
    lick_a.setPos(-0.11, 0.06, flame_z)
    lick_a.reparentTo(root)
    if fire_tex_b is not None:
        la = make_fx_card(f"{name}_la", 0.44, 0.72, tex=fire_tex_b, color=(*mid_col, 0.86), additive=True, origin_bottom=True)
        la.setHpr(25.0, 0.0, 10.0)
        la.reparentTo(lick_a)
    else:
        la = make_flame_teardrop(f"{name}_la", 0.12, 0.52, color=(*mid_col, 0.84), additive=True)
        la.setR(9.0)
        la.reparentTo(lick_a)

    lick_b = NodePath("flame_lick_b")
    lick_b.setPos(0.11, -0.05, flame_z)
    lick_b.reparentTo(root)
    if fire_tex_a is not None:
        lb = make_fx_card(f"{name}_lb", 0.44, 0.72, tex=fire_tex_a, color=(*mid_col, 0.86), additive=True, origin_bottom=True)
        lb.setHpr(-35.0, 0.0, -10.0)
        lb.reparentTo(lick_b)
    else:
        lb = make_flame_teardrop(f"{name}_lb", 0.12, 0.52, color=(*mid_col, 0.84), additive=True)
        lb.setR(-10.0)
        lb.reparentTo(lick_b)

    halo = NodePath("flame_halo")
    halo.setPos(0.0, 0.0, flame_z + 0.34)
    halo.reparentTo(root)
    halo_outer = make_sphere(f"{name}_ho", 1.05, stacks=8, slices=12, color=(fr, fg, fb, 0.14), emissive=True)
    halo_outer.setTransparency(TransparencyAttrib.MAlpha)
    halo_outer.setDepthWrite(False)
    halo_outer.setAttrib(
        ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne)
    )
    halo_outer.reparentTo(halo)
    halo_inner = make_sphere(f"{name}_hi", 0.52, stacks=8, slices=12, color=(*mid_col, 0.22), emissive=True)
    halo_inner.setTransparency(TransparencyAttrib.MAlpha)
    halo_inner.setDepthWrite(False)
    halo_inner.setAttrib(
        ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne)
    )
    halo_inner.reparentTo(halo)
    return root


def make_coin(name: str = "coin") -> NodePath:
    """Create a smooth metallic golden Marksman coin."""
    root = NodePath(name)
    body = make_cylinder(f"{name}_body", 0.17, 0.17, 0.045, segments=20, color=(1.0, 0.88, 0.22, 1.0), emissive=True)
    body.setP(90.0)
    body.reparentTo(root)
    rim = make_torus(f"{name}_rim", 0.17, 0.028, major_seg=20, minor_seg=8, color=(1.0, 0.96, 0.58, 1.0), emissive=True)
    rim.setP(90.0)
    rim.reparentTo(root)
    return root


def make_explosive_barrel(name: str, tex: Texture | None = None) -> NodePath:
    """Create a high-poly cylindrical explosive barrel with iron hoops and glowing fuse cap."""
    root = NodePath(name)
    body = make_cylinder(f"{name}_body", 0.58, 0.58, 1.56, segments=22, color=(0.95, 0.88, 0.88, 1.0), uv_scale=0.5)
    if tex is not None:
        body.setTexture(tex)
    body.setPos(0, 0, 0.78)
    body.reparentTo(root)

    for idx, hz in enumerate((0.22, 0.78, 1.34)):
        hoop = make_torus(f"{name}_hoop_{idx}", 0.59, 0.045, major_seg=22, minor_seg=8, color=(0.18, 0.18, 0.22, 1.0), emissive=False)
        hoop.setPos(0, 0, hz)
        hoop.reparentTo(root)

    dome = make_sphere(f"{name}_dome", 0.54, stacks=6, slices=18, color=(0.24, 0.20, 0.22, 1.0))
    dome.setScale(1.0, 1.0, 0.28)
    dome.setPos(0, 0, 1.56)
    dome.reparentTo(root)

    cap = make_cylinder(f"{name}_cap", 0.22, 0.18, 0.18, segments=14, color=(1.0, 0.38, 0.1, 1.0), emissive=True)
    cap.setPos(0, 0, 1.72)
    cap.reparentTo(root)
    return root


def make_rocket_mesh(name: str = "player_rocket") -> NodePath:
    """Create a high-poly Hellfire missile mesh with nose cone, tail fins, and thruster glow."""
    root = NodePath(name)
    body = make_cylinder(f"{name}_body", 0.12, 0.12, 0.44, segments=16, color=(0.38, 0.36, 0.42, 1.0))
    body.setP(90.0)
    body.reparentTo(root)

    nose = make_cylinder(f"{name}_nose", 0.12, 0.01, 0.22, segments=16, color=(1.0, 0.38, 0.12, 1.0), emissive=True)
    nose.setP(90.0)
    nose.setPos(0, 0.33, 0)
    nose.reparentTo(root)

    flame = make_sphere(f"{name}_thruster", 0.13, stacks=8, slices=12, color=(1.0, 0.75, 0.22, 1.0), emissive=True)
    flame.setPos(0, -0.25, 0)
    flame.reparentTo(root)
    return root


def make_core_mesh(name: str = "eject_core") -> NodePath:
    """Create a glowing high-poly plasma core grenade wrapped in twin energy rings."""
    root = NodePath(name)
    orb = make_sphere(f"{name}_orb", 0.32, stacks=10, slices=16, color=(1.0, 0.35, 0.12, 1.0), emissive=True)
    orb.reparentTo(root)
    r1 = make_torus(f"{name}_r1", 0.38, 0.045, major_seg=18, minor_seg=8, color=(1.0, 0.85, 0.25, 1.0), emissive=True)
    r1.reparentTo(root)
    r2 = make_torus(f"{name}_r2", 0.38, 0.045, major_seg=18, minor_seg=8, color=(1.0, 0.52, 0.15, 1.0), emissive=True)
    r2.setP(65.0)
    r2.reparentTo(root)
    return root


def make_plasma_orb_mesh(name: str, radius: float, color: tuple[float, float, float, float]) -> NodePath:
    """Create a smooth high-poly enemy projectile sphere + halo ring."""
    root = NodePath(name)
    core = make_sphere(f"{name}_s", radius * 0.82, stacks=9, slices=14, color=color, emissive=True)
    core.reparentTo(root)
    halo = make_torus(f"{name}_h", radius * 0.95, radius * 0.18, major_seg=16, minor_seg=8, color=(1.0, 0.92, 0.65, 0.9), emissive=True)
    halo.setP(45.0)
    halo.reparentTo(root)
    return root


def make_feedbacker_arm() -> NodePath:
    """Create a high-poly beveled-square ULTRAKILL Feedbacker mechanical left punch arm."""
    root = NodePath("feedbacker_arm")
    steel_dark = (0.16, 0.20, 0.28, 1.0)
    steel_mid = (0.48, 0.56, 0.68, 1.0)
    blue_armor = (0.13, 0.42, 0.90, 1.0)
    blue_fist = (0.16, 0.52, 0.96, 1.0)
    cyan_glow = (0.28, 0.94, 1.0, 1.0)

    forearm = make_beveled_box("fb_forearm", 0.098, 0.28, 0.092, bevel=0.009, color=blue_armor)
    forearm.setPos(0.0, -0.02, 0.0)
    forearm.reparentTo(root)

    plate_top = make_beveled_box("fb_plate_top", 0.076, 0.24, 0.022, bevel=0.005, color=steel_dark)
    plate_top.setPos(0.0, -0.015, 0.048)
    plate_top.reparentTo(root)

    plate_bot = make_beveled_box("fb_plate_bot", 0.074, 0.23, 0.018, bevel=0.004, color=steel_dark)
    plate_bot.setPos(0.0, -0.015, -0.046)
    plate_bot.reparentTo(root)

    for tag, sx in (("l", -0.054), ("r", 0.054)):
        piston = make_beveled_box(f"fb_piston_{tag}", 0.020, 0.23, 0.022, bevel=0.004, color=steel_mid)
        piston.setPos(sx, 0.005, 0.024)
        piston.reparentTo(root)
        bracket = make_beveled_box(f"fb_bracket_{tag}", 0.026, 0.036, 0.034, bevel=0.004, color=steel_dark)
        bracket.setPos(sx, -0.06, 0.024)
        bracket.reparentTo(root)

    wrist = make_beveled_box("fb_wrist", 0.088, 0.052, 0.082, bevel=0.007, color=steel_dark)
    wrist.setPos(0.0, 0.138, 0.0)
    wrist.reparentTo(root)

    cuff = make_square_ring("fb_cuff", 0.118, 0.112, 0.015, 0.026, bevel=0.003, color=cyan_glow, emissive=True)
    cuff.setPos(0.0, 0.125, 0.0)
    cuff.reparentTo(root)

    fist = make_beveled_box("fb_fist", 0.116, 0.118, 0.102, bevel=0.010, color=blue_fist)
    fist.setPos(0.0, 0.215, 0.0)
    fist.reparentTo(root)

    thumb = make_beveled_box("fb_thumb", 0.042, 0.088, 0.044, bevel=0.006, color=blue_armor)
    thumb.setPos(0.068, 0.225, 0.018)
    thumb.setH(-12.0)
    thumb.reparentTo(root)

    for idx, fx in enumerate((-0.042, -0.014, 0.014, 0.042)):
        knuckle_blk = make_beveled_box(
            f"fb_finger_{idx}",
            0.024,
            0.042,
            0.066,
            bevel=0.004,
            color=steel_dark if idx % 2 == 0 else blue_armor,
        )
        knuckle_blk.setPos(fx, 0.272, -0.006)
        knuckle_blk.reparentTo(root)

    knuckle = make_beveled_box("fb_knuckle", 0.108, 0.032, 0.026, bevel=0.004, color=cyan_glow, emissive=True)
    knuckle.setPos(0.0, 0.282, 0.020)
    knuckle.reparentTo(root)
    return root


def make_muzzle_flash(
    name: str,
    scale: float = 1.0,
    color: tuple[float, float, float, float] = (1.0, 0.78, 0.25, 0.92),
) -> NodePath:
    """Create a crisp 3D crossed-blade emissive muzzle flash burst."""
    root = NodePath(name)
    root.setTransparency(TransparencyAttrib.MAlpha)
    root.setDepthWrite(False)

    blade_col = (color[0], color[1], color[2], min(0.95, color[3]))
    for i in range(3):
        blade = make_box(
            f"{name}_b{i}",
            0.34 * scale,
            0.03 * scale,
            0.075 * scale,
            color=blade_col,
            emissive=True,
        )
        blade.setR(i * 60.0)
        blade.setDepthWrite(False)
        blade.reparentTo(root)

    core = make_sphere(
        f"{name}_core",
        0.095 * scale,
        stacks=6,
        slices=10,
        color=(1.0, 0.98, 0.86, 0.96),
        emissive=True,
    )
    core.setDepthWrite(False)
    core.reparentTo(root)
    return root


def make_shell_casing(
    name: str,
    body_color: tuple[float, float, float, float] = (0.88, 0.72, 0.24, 1.0),
    tip_color: tuple[float, float, float, float] = (0.95, 0.82, 0.34, 1.0),
    is_shotgun: bool = False,
) -> NodePath:
    """Create a compact tumbling brass or crimson shotgun shell casing."""
    root = NodePath(name)
    if is_shotgun:
        hull = make_cylinder(f"{name}_hull", 0.022, 0.022, 0.085, segments=8, color=body_color, emissive=True)
        hull.setP(90.0)
        hull.setPos(0.0, 0.015, 0.0)
        hull.reparentTo(root)
        rim = make_cylinder(f"{name}_rim", 0.025, 0.025, 0.026, segments=8, color=tip_color, emissive=True)
        rim.setP(90.0)
        rim.setPos(0.0, -0.035, 0.0)
        rim.reparentTo(root)
    else:
        brass = make_cylinder(f"{name}_brass", 0.013, 0.012, 0.056, segments=8, color=body_color, emissive=True)
        brass.setP(90.0)
        brass.reparentTo(root)
        rim = make_cylinder(f"{name}_rim", 0.016, 0.016, 0.012, segments=8, color=tip_color, emissive=True)
        rim.setP(90.0)
        rim.setPos(0.0, -0.025, 0.0)
        rim.reparentTo(root)
    return root


def make_beam(
    start: Vec3,
    end: Vec3,
    thickness: float = 0.04,
    color: tuple[float, float, float, float] = (0.3, 0.95, 1.0, 0.95),
) -> NodePath:
    """Create an oriented smooth cylindrical hitscan beam from start to end."""
    delta = end - start
    length = max(0.05, delta.length())
    np = make_cylinder("beam", thickness * 0.65, thickness * 0.65, length, segments=8, caps=False, color=color, emissive=True)
    np.setP(90.0)
    wrapper = NodePath("beam_wrap")
    np.reparentTo(wrapper)
    wrapper.setTransparency(TransparencyAttrib.MAlpha)
    mid = (start + end) * 0.5
    wrapper.setPos(mid)
    direction = delta / length
    up = Vec3(0, 1, 0) if abs(direction.z) > 0.98 else Vec3(0, 0, 1)
    wrapper.lookAt(Point3(end), up)
    return wrapper


def make_viewmodel() -> tuple[NodePath, NodePath, NodePath]:
    return make_weapon_viewmodels()["smg"]


def make_weapon_viewmodels() -> dict[str, tuple[NodePath, NodePath, NodePath]]:
    """Build 5 high-poly beveled-square ULTRAKILL weapon viewmodels with intact core colors."""
    weapons: dict[str, tuple[NodePath, NodePath, NodePath]] = {}
    bore_dark = (0.03, 0.03, 0.04, 1.0)

    # ------------------------------------------------------------------
    # 1. Marksman Revolver (chunky square chamfered hand cannon + gold core)
    # ------------------------------------------------------------------
    rev_root = NodePath("vm_revolver")
    rev_grip_col = (0.12, 0.13, 0.17, 1.0)
    rev_steel_dark = (0.18, 0.20, 0.28, 1.0)
    rev_steel_mid = (0.34, 0.38, 0.48, 1.0)
    rev_gold = (1.0, 0.85, 0.18, 1.0)

    rev_grip = make_beveled_box("rev_grip", 0.042, 0.062, 0.125, bevel=0.006, color=rev_grip_col)
    rev_grip.setP(-20.0)
    rev_grip.setPos(0.0, -0.055, -0.048)
    rev_grip.reparentTo(rev_root)

    rev_grip_pommel = make_beveled_box("rev_pommel", 0.048, 0.068, 0.020, bevel=0.004, color=rev_steel_dark)
    rev_grip_pommel.setP(-20.0)
    rev_grip_pommel.setPos(0.0, -0.074, -0.102)
    rev_grip_pommel.reparentTo(rev_root)

    rev_guard = make_square_ring("rev_guard", 0.026, 0.042, 0.009, 0.055, bevel=0.002, color=rev_steel_dark)
    rev_guard.setH(90.0)
    rev_guard.setPos(0.0, -0.002, -0.032)
    rev_guard.reparentTo(rev_root)

    rev_frame = make_beveled_box("rev_frame", 0.058, 0.145, 0.052, bevel=0.006, color=rev_steel_dark)
    rev_frame.setPos(0.0, 0.015, -0.004)
    rev_frame.reparentTo(rev_root)

    rev_bridge = make_beveled_box("rev_bridge", 0.048, 0.135, 0.020, bevel=0.004, color=rev_steel_mid)
    rev_bridge.setPos(0.0, 0.020, 0.058)
    rev_bridge.reparentTo(rev_root)

    rev_hammer = make_beveled_box("rev_hammer", 0.022, 0.036, 0.030, bevel=0.004, color=rev_gold, emissive=True)
    rev_hammer.setP(22.0)
    rev_hammer.setPos(0.0, -0.062, 0.036)
    rev_hammer.reparentTo(rev_root)

    # Gold square energy cylinder inside core_pivot (preserves gold color!)
    rev_core_pivot = NodePath("rev_core_pivot")
    rev_core_pivot.setPos(0.0, 0.036, 0.026)
    rev_core_pivot.reparentTo(rev_root)

    rev_chamber = make_beveled_box("rev_chamber", 0.068, 0.076, 0.066, bevel=0.009, color=rev_gold, emissive=True)
    rev_chamber.reparentTo(rev_core_pivot)
    for idx, (rx, rz) in enumerate(((-0.029, 0.028), (0.029, 0.028), (-0.029, -0.028), (0.029, -0.028))):
        flute = make_beveled_box(f"rev_flute_{idx}", 0.016, 0.080, 0.016, bevel=0.003, color=rev_steel_dark)
        flute.setPos(rx, 0.0, rz)
        flute.reparentTo(rev_core_pivot)
    for tag, sx in (("l", -0.037), ("r", 0.037)):
        strip = make_beveled_box(f"rev_cell_{tag}", 0.008, 0.064, 0.022, bevel=0.002, color=(1.0, 0.94, 0.45, 1.0), emissive=True)
        strip.setPos(sx, 0.0, 0.0)
        strip.reparentTo(rev_core_pivot)

    rev_barrel = make_beveled_box("rev_barrel", 0.052, 0.215, 0.054, bevel=0.007, color=rev_steel_mid)
    rev_barrel.setPos(0.0, 0.175, 0.028)
    rev_barrel.reparentTo(rev_root)

    for idx in range(5):
        tooth = make_beveled_box(f"rev_rib_{idx}", 0.034, 0.024, 0.016, bevel=0.003, color=rev_steel_dark)
        tooth.setPos(0.0, 0.095 + idx * 0.038, 0.060)
        tooth.reparentTo(rev_root)

    rev_lug = make_beveled_box("rev_lug", 0.042, 0.165, 0.032, bevel=0.005, color=rev_steel_dark)
    rev_lug.setPos(0.0, 0.155, -0.008)
    rev_lug.reparentTo(rev_root)

    rev_collar = make_square_ring("rev_collar", 0.062, 0.064, 0.011, 0.032, bevel=0.003, color=rev_steel_dark)
    rev_collar.setPos(0.0, 0.268, 0.028)
    rev_collar.reparentTo(rev_root)

    rev_bore = make_beveled_box("rev_bore", 0.026, 0.014, 0.026, bevel=0.002, color=bore_dark)
    rev_bore.setPos(0.0, 0.284, 0.028)
    rev_bore.reparentTo(rev_root)

    rev_sight = make_square_ring("rev_sight", 0.044, 0.036, 0.007, 0.016, bevel=0.002, color=rev_gold, emissive=True)
    rev_sight.setPos(0.0, 0.042, 0.082)
    rev_sight.reparentTo(rev_root)
    rev_front_pip = make_beveled_box("rev_fpip", 0.010, 0.014, 0.016, bevel=0.002, color=rev_gold, emissive=True)
    rev_front_pip.setPos(0.0, 0.268, 0.066)
    rev_front_pip.reparentTo(rev_root)

    rev_muzzle = NodePath("rev_muzzle")
    rev_muzzle.setPos(0.0, 0.295, 0.028)
    rev_muzzle.reparentTo(rev_root)
    weapons["revolver"] = (rev_root, rev_muzzle, rev_core_pivot)

    # ------------------------------------------------------------------
    # 2. Core Eject Shotgun (preserve sg_rec, sg_bl, sg_br, sg_pump names!)
    # ------------------------------------------------------------------
    sg_root = NodePath("vm_shotgun")
    sg_rec_col = (0.16, 0.22, 0.20, 1.0)
    sg_armor_col = (0.23, 0.29, 0.27, 1.0)
    sg_brl_col = (0.36, 0.42, 0.46, 1.0)
    sg_pump_col = (0.19, 0.58, 0.36, 1.0)
    sg_core_col = (1.0, 0.48, 0.14, 1.0)

    sg_rec = make_beveled_box("sg_rec", 0.116, 0.225, 0.092, bevel=0.008, color=sg_rec_col)
    sg_rec.reparentTo(sg_root)

    sg_stock = make_beveled_box("sg_stock", 0.092, 0.085, 0.072, bevel=0.007, color=(0.12, 0.16, 0.15, 1.0))
    sg_stock.setPos(0.0, -0.115, -0.014)
    sg_stock.reparentTo(sg_root)

    for tag, sx in (("l", -0.062), ("r", 0.062)):
        cheek = make_beveled_box(f"sg_cheek_{tag}", 0.014, 0.165, 0.056, bevel=0.003, color=sg_armor_col)
        cheek.setPos(sx, 0.01, 0.002)
        cheek.reparentTo(sg_root)

    sg_rail = make_beveled_box("sg_rail", 0.092, 0.185, 0.014, bevel=0.003, color=sg_armor_col)
    sg_rail.setPos(0.0, 0.05, 0.050)
    sg_rail.reparentTo(sg_root)
    for idx in range(6):
        tooth = make_beveled_box(f"sg_tooth_{idx}", 0.064, 0.016, 0.012, bevel=0.002, color=(0.14, 0.18, 0.18, 1.0))
        tooth.setPos(0.0, -0.02 + idx * 0.032, 0.059)
        tooth.reparentTo(sg_root)

    sg_bl = make_beveled_box("sg_bl", 0.044, 0.28, 0.044, bevel=0.005, color=sg_brl_col)
    sg_bl.setPos(-0.029, 0.150, 0.030)
    sg_bl.reparentTo(sg_root)

    sg_br = make_beveled_box("sg_br", 0.044, 0.28, 0.044, bevel=0.005, color=sg_brl_col)
    sg_br.setPos(0.029, 0.150, 0.030)
    sg_br.reparentTo(sg_root)

    for idx in range(4):
        vent = make_beveled_box(f"sg_vent_{idx}", 0.096, 0.020, 0.012, bevel=0.002, color=(0.12, 0.14, 0.16, 1.0))
        vent.setPos(0.0, 0.115 + idx * 0.034, 0.052)
        vent.reparentTo(sg_root)

    sg_clamp = make_beveled_box("sg_clamp", 0.112, 0.034, 0.056, bevel=0.005, color=(0.18, 0.22, 0.25, 1.0))
    sg_clamp.setPos(0.0, 0.252, 0.028)
    sg_clamp.reparentTo(sg_root)

    sg_shroud = make_square_ring("sg_shroud", 0.116, 0.062, 0.011, 0.024, bevel=0.003, color=sg_armor_col)
    sg_shroud.setPos(0.0, 0.278, 0.030)
    sg_shroud.reparentTo(sg_root)

    sg_bore_l = make_beveled_box("sg_bore_l", 0.026, 0.012, 0.026, bevel=0.002, color=bore_dark)
    sg_bore_l.setPos(-0.029, 0.289, 0.030)
    sg_bore_l.reparentTo(sg_root)

    sg_bore_r = make_beveled_box("sg_bore_r", 0.026, 0.012, 0.026, bevel=0.002, color=bore_dark)
    sg_bore_r.setPos(0.029, 0.289, 0.030)
    sg_bore_r.reparentTo(sg_root)

    sg_pump = make_beveled_box("sg_pump", 0.096, 0.125, 0.046, bevel=0.006, color=sg_pump_col)
    sg_pump.setPos(0.0, 0.135, -0.022)
    sg_pump.reparentTo(sg_root)
    for idx in range(4):
        rib = make_beveled_box(f"sg_pumprib_{idx}", 0.102, 0.014, 0.036, bevel=0.002, color=(0.12, 0.36, 0.22, 1.0))
        rib.setPos(0.0, 0.095 + idx * 0.026, -0.024)
        rib.reparentTo(sg_root)

    sg_core_pivot = NodePath("sg_core_pivot")
    sg_core_pivot.setPos(0.0, 0.038, 0.062)
    sg_core_pivot.reparentTo(sg_root)
    sg_core = make_beveled_box("sg_core", 0.072, 0.082, 0.024, bevel=0.004, color=sg_core_col, emissive=True)
    sg_core.reparentTo(sg_core_pivot)
    for tag, cx in (("l", -0.022), ("r", 0.022)):
        cage = make_beveled_box(f"sg_cage_{tag}", 0.010, 0.086, 0.028, bevel=0.002, color=(0.14, 0.16, 0.18, 1.0))
        cage.setPos(cx, 0.0, 0.002)
        cage.reparentTo(sg_core_pivot)

    sg_rear_sight = make_square_ring("sg_rsight", 0.044, 0.028, 0.007, 0.016, bevel=0.002, color=sg_armor_col)
    sg_rear_sight.setPos(0.0, -0.055, 0.068)
    sg_rear_sight.reparentTo(sg_root)

    sg_sight = make_beveled_box("sg_sight", 0.014, 0.016, 0.020, bevel=0.003, color=(1.0, 0.65, 0.2, 1.0), emissive=True)
    sg_sight.setPos(0.0, 0.275, 0.066)
    sg_sight.reparentTo(sg_root)

    sg_muzzle = NodePath("sg_muzzle")
    sg_muzzle.setPos(0.0, 0.305, 0.030)
    sg_muzzle.reparentTo(sg_root)
    weapons["shotgun"] = (sg_root, sg_muzzle, sg_core_pivot)

    # ------------------------------------------------------------------
    # 3. Plasma SMG / Twin-Rail Nailgun (chunky square coils & twin square barrels)
    # ------------------------------------------------------------------
    smg_root = NodePath("vm_smg")
    smg_chassis_col = (0.14, 0.18, 0.26, 1.0)
    smg_steel_col = (0.28, 0.36, 0.48, 1.0)
    smg_dark_col = (0.09, 0.12, 0.18, 1.0)
    smg_cyan = (0.18, 0.94, 1.0, 1.0)

    smg_body = make_beveled_box("smg_body", 0.094, 0.245, 0.082, bevel=0.008, color=smg_chassis_col)
    smg_body.setPos(0.0, 0.005, 0.005)
    smg_body.reparentTo(smg_root)

    smg_stock = make_beveled_box("smg_stock", 0.080, 0.065, 0.068, bevel=0.006, color=smg_dark_col)
    smg_stock.setPos(0.0, -0.115, 0.002)
    smg_stock.reparentTo(smg_root)

    smg_grip = make_beveled_box("smg_grip", 0.042, 0.056, 0.105, bevel=0.005, color=smg_dark_col)
    smg_grip.setP(-18.0)
    smg_grip.setPos(0.0, -0.065, -0.055)
    smg_grip.reparentTo(smg_root)

    for idx in range(4):
        for side_tag, sx in (("l", -0.050), ("r", 0.050)):
            gill = make_beveled_box(f"smg_gill_{side_tag}_{idx}", 0.012, 0.022, 0.038, bevel=0.002, color=smg_steel_col)
            gill.setPos(sx, -0.045 + idx * 0.036, 0.012)
            gill.reparentTo(smg_root)

    smg_toprail = make_beveled_box("smg_toprail", 0.054, 0.21, 0.018, bevel=0.003, color=smg_steel_col)
    smg_toprail.setPos(0.0, 0.02, 0.052)
    smg_toprail.reparentTo(smg_root)

    smg_holo = make_square_ring("smg_holo", 0.048, 0.038, 0.008, 0.022, bevel=0.002, color=smg_cyan, emissive=True)
    smg_holo.setPos(0.0, 0.01, 0.078)
    smg_holo.reparentTo(smg_root)

    for tag, sx in (("l", -0.026), ("r", 0.026)):
        brl = make_beveled_box(f"smg_b_{tag}", 0.030, 0.215, 0.030, bevel=0.004, color=smg_steel_col)
        brl.setPos(sx, 0.165, 0.016)
        brl.reparentTo(smg_root)
        bore = make_beveled_box(f"smg_bore_{tag}", 0.016, 0.010, 0.016, bevel=0.002, color=bore_dark)
        bore.setPos(sx, 0.273, 0.016)
        bore.reparentTo(smg_root)

    smg_muzzle_blk = make_square_ring("smg_muzzle_blk", 0.098, 0.052, 0.012, 0.024, bevel=0.003, color=smg_dark_col)
    smg_muzzle_blk.setPos(0.0, 0.258, 0.016)
    smg_muzzle_blk.reparentTo(smg_root)

    for idx, ry in enumerate((0.115, 0.175, 0.232)):
        ring = make_square_ring(f"smg_coil_{idx}", 0.092, 0.068, 0.011, 0.018, bevel=0.003, color=smg_cyan, emissive=True)
        ring.setPos(0.0, ry, 0.016)
        ring.reparentTo(smg_root)

    smg_core_pivot = NodePath("smg_core_pivot")
    smg_core_pivot.setPos(0.0, 0.065, -0.056)
    smg_core_pivot.reparentTo(smg_root)
    smg_mag = make_beveled_box("smg_mag", 0.062, 0.082, 0.068, bevel=0.006, color=smg_dark_col)
    smg_mag.reparentTo(smg_core_pivot)
    for tag, sx in (("l", -0.033), ("r", 0.033)):
        cell = make_beveled_box(f"smg_cell_{tag}", 0.010, 0.066, 0.044, bevel=0.002, color=smg_cyan, emissive=True)
        cell.setPos(sx, 0.0, -0.004)
        cell.reparentTo(smg_core_pivot)

    smg_muzzle = NodePath("smg_muzzle")
    smg_muzzle.setPos(0.0, 0.285, 0.016)
    smg_muzzle.reparentTo(smg_root)
    weapons["smg"] = (smg_root, smg_muzzle, smg_core_pivot)

    # ------------------------------------------------------------------
    # 4. Malicious Railcannon (heavy square accelerator rails & magenta coils)
    # ------------------------------------------------------------------
    rail_root = NodePath("vm_rail")
    rail_body_col = (0.19, 0.14, 0.25, 1.0)
    rail_armor_col = (0.31, 0.26, 0.42, 1.0)
    rail_dark_col = (0.11, 0.09, 0.16, 1.0)
    rail_mag = (1.0, 0.26, 0.76, 1.0)

    rail_body = make_beveled_box("rail_body", 0.118, 0.235, 0.102, bevel=0.009, color=rail_body_col)
    rail_body.setPos(0.0, 0.0, 0.006)
    rail_body.reparentTo(rail_root)

    rail_rear = make_beveled_box("rail_rear", 0.096, 0.080, 0.088, bevel=0.007, color=rail_dark_col)
    rail_rear.setPos(0.0, -0.108, 0.002)
    rail_rear.reparentTo(rail_root)

    for tag, sx in (("l", -0.064), ("r", 0.064)):
        cowl = make_beveled_box(f"rail_cowl_{tag}", 0.018, 0.195, 0.072, bevel=0.004, color=rail_armor_col)
        cowl.setPos(sx, 0.015, 0.010)
        cowl.reparentTo(rail_root)

    rail_optic = make_square_ring("rail_optic", 0.056, 0.040, 0.009, 0.026, bevel=0.002, color=rail_mag, emissive=True)
    rail_optic.setPos(0.0, -0.015, 0.078)
    rail_optic.reparentTo(rail_root)

    for tag, sx in (("l", -0.038), ("r", 0.038)):
        r_tube = make_beveled_box(f"rail_tube_{tag}", 0.028, 0.355, 0.048, bevel=0.005, color=rail_armor_col)
        r_tube.setPos(sx, 0.20, 0.022)
        r_tube.reparentTo(rail_root)
        prong = make_beveled_box(f"rail_prong_{tag}", 0.022, 0.055, 0.034, bevel=0.004, color=rail_dark_col)
        prong.setPos(sx, 0.375, 0.022)
        prong.reparentTo(rail_root)

    for idx in range(5):
        fin = make_beveled_box(f"rail_fin_{idx}", 0.114, 0.018, 0.016, bevel=0.003, color=rail_dark_col)
        fin.setPos(0.0, 0.125 + idx * 0.045, 0.056)
        fin.reparentTo(rail_root)

    for idx, ry in enumerate((0.105, 0.175, 0.245, 0.315)):
        rcoil = make_square_ring(f"rail_c_{idx}", 0.110, 0.088, 0.012, 0.018, bevel=0.003, color=rail_mag, emissive=True)
        rcoil.setPos(0.0, ry, 0.022)
        rcoil.reparentTo(rail_root)

    rail_core_pivot = NodePath("rail_core_pivot")
    rail_core_pivot.setPos(0.0, 0.085, 0.046)
    rail_core_pivot.reparentTo(rail_root)
    rail_cap = make_beveled_box("rail_cap", 0.054, 0.115, 0.044, bevel=0.006, color=rail_mag, emissive=True)
    rail_cap.reparentTo(rail_core_pivot)
    for tag, cx in (("l", -0.032), ("r", 0.032)):
        strut = make_beveled_box(f"rail_strut_{tag}", 0.012, 0.120, 0.050, bevel=0.002, color=rail_dark_col)
        strut.setPos(cx, 0.0, 0.002)
        strut.reparentTo(rail_core_pivot)

    rail_muzzle = NodePath("rail_muzzle")
    rail_muzzle.setPos(0.0, 0.385, 0.022)
    rail_muzzle.reparentTo(rail_root)
    weapons["rail"] = (rail_root, rail_muzzle, rail_core_pivot)

    # ------------------------------------------------------------------
    # 5. Hellfire Rocket Launcher (heavy military square box-launcher)
    # ------------------------------------------------------------------
    rl_root = NodePath("vm_rocket")
    rl_olive = (0.24, 0.21, 0.18, 1.0)
    rl_iron = (0.34, 0.30, 0.28, 1.0)
    rl_dark = (0.14, 0.13, 0.12, 1.0)
    rl_orange = (0.86, 0.34, 0.10, 1.0)
    rl_glow = (1.0, 0.50, 0.08, 1.0)

    rl_tube = make_beveled_box("rl_tube", 0.130, 0.36, 0.130, bevel=0.011, color=rl_olive)
    rl_tube.setPos(0.0, 0.06, 0.012)
    rl_tube.reparentTo(rl_root)

    for idx, (cx, cz) in enumerate(((-0.060, 0.072), (0.060, 0.072), (-0.060, -0.048), (0.060, -0.048))):
        crail = make_beveled_box(f"rl_rail_{idx}", 0.018, 0.34, 0.018, bevel=0.003, color=rl_iron)
        crail.setPos(cx, 0.06, cz)
        crail.reparentTo(rl_root)

    for idx, ry in enumerate((-0.025, 0.080, 0.185)):
        r_ring = make_square_ring(f"rl_hr_{idx}", 0.156, 0.156, 0.016, 0.026, bevel=0.004, color=rl_iron)
        r_ring.setPos(0.0, ry, 0.012)
        r_ring.reparentTo(rl_root)

    rl_bell = make_square_ring("rl_bell", 0.172, 0.172, 0.026, 0.056, bevel=0.005, color=rl_orange)
    rl_bell.setPos(0.0, 0.262, 0.012)
    rl_bell.reparentTo(rl_root)

    rl_bore = make_beveled_box("rl_bore", 0.104, 0.014, 0.104, bevel=0.004, color=bore_dark)
    rl_bore.setPos(0.0, 0.244, 0.012)
    rl_bore.reparentTo(rl_root)

    rl_warhead = make_beveled_box("rl_warhead", 0.054, 0.045, 0.054, bevel=0.012, color=rl_orange)
    rl_warhead.setPos(0.0, 0.262, 0.012)
    rl_warhead.reparentTo(rl_root)

    rl_sight_box = make_beveled_box("rl_sight_box", 0.058, 0.092, 0.042, bevel=0.005, color=rl_dark)
    rl_sight_box.setPos(0.0, 0.04, 0.098)
    rl_sight_box.reparentTo(rl_root)
    rl_lens = make_square_ring("rl_lens", 0.046, 0.036, 0.008, 0.018, bevel=0.002, color=rl_glow, emissive=True)
    rl_lens.setPos(0.0, 0.088, 0.098)
    rl_lens.reparentTo(rl_root)

    rl_grip = make_beveled_box("rl_grip", 0.044, 0.062, 0.090, bevel=0.005, color=rl_dark)
    rl_grip.setP(-12.0)
    rl_grip.setPos(0.0, 0.02, -0.088)
    rl_grip.reparentTo(rl_root)

    rl_core_pivot = NodePath("rl_core_pivot")
    rl_core_pivot.setPos(-0.080, 0.075, 0.032)
    rl_core_pivot.reparentTo(rl_root)
    rl_cell = make_beveled_box("rl_cell", 0.034, 0.115, 0.048, bevel=0.005, color=rl_glow, emissive=True)
    rl_cell.reparentTo(rl_core_pivot)
    for tag, cy in (("f", 0.038), ("b", -0.038)):
        strap = make_beveled_box(f"rl_strap_{tag}", 0.038, 0.016, 0.054, bevel=0.003, color=rl_dark)
        strap.setPos(0.0, cy, 0.0)
        strap.reparentTo(rl_core_pivot)

    rl_muzzle = NodePath("rl_muzzle")
    rl_muzzle.setPos(0.0, 0.305, 0.012)
    rl_muzzle.reparentTo(rl_root)
    weapons["rocket"] = (rl_root, rl_muzzle, rl_core_pivot)

    return weapons


def make_weapon_pickup_mesh(
    weapon_key: str,
    color: tuple[float, float, float, float] = (0.2, 0.95, 1.0, 1.0),
) -> NodePath:
    """Create a scaled-up square beveled world pickup weapon silhouette."""
    root = NodePath(f"wp_mesh_{weapon_key}")
    dark = (0.14, 0.16, 0.22, 1.0)
    steel = (0.34, 0.38, 0.48, 1.0)

    if weapon_key == "smg":
        body = make_beveled_box("wpm_smg_body", 0.28, 0.85, 0.26, bevel=0.025, color=steel)
        body.setPos(0.0, -0.10, 0.0)
        body.reparentTo(root)
        for sx in (-0.085, 0.085):
            brl = make_beveled_box("wpm_smg_brl", 0.095, 0.65, 0.095, bevel=0.015, color=steel)
            brl.setPos(sx, 0.36, 0.04)
            brl.reparentTo(root)
        for ry in (0.20, 0.40, 0.60):
            coil = make_square_ring("wpm_smg_coil", 0.30, 0.22, 0.036, 0.055, bevel=0.008, color=color, emissive=True)
            coil.setPos(0.0, ry, 0.04)
            coil.reparentTo(root)
        mag = make_beveled_box("wpm_smg_mag", 0.18, 0.24, 0.24, bevel=0.02, color=color, emissive=True)
        mag.setPos(0.0, -0.02, -0.20)
        mag.reparentTo(root)
    elif weapon_key == "rocket":
        tube = make_beveled_box("wpm_rl_tube", 0.38, 1.15, 0.38, bevel=0.035, color=(0.24, 0.21, 0.18, 1.0))
        tube.reparentTo(root)
        for ry in (-0.34, 0.0, 0.32):
            collar = make_square_ring("wpm_rl_collar", 0.45, 0.45, 0.048, 0.08, bevel=0.01, color=dark)
            collar.setPos(0.0, ry, 0.0)
            collar.reparentTo(root)
        bell = make_square_ring("wpm_rl_bell", 0.50, 0.50, 0.075, 0.16, bevel=0.015, color=color, emissive=True)
        bell.setPos(0.0, 0.56, 0.0)
        bell.reparentTo(root)
        cell = make_beveled_box("wpm_rl_cell", 0.12, 0.36, 0.16, bevel=0.018, color=color, emissive=True)
        cell.setPos(-0.24, 0.05, 0.05)
        cell.reparentTo(root)
    else:
        body = make_beveled_box("wpm_rail_body", 0.34, 0.72, 0.30, bevel=0.028, color=dark)
        body.setPos(0.0, -0.18, 0.0)
        body.reparentTo(root)
        for sx in (-0.12, 0.12):
            rail = make_beveled_box("wpm_rail_r", 0.085, 1.05, 0.15, bevel=0.016, color=steel)
            rail.setPos(sx, 0.28, 0.04)
            rail.reparentTo(root)
        for ry in (0.08, 0.30, 0.52, 0.72):
            coil = make_square_ring("wpm_rail_coil", 0.34, 0.27, 0.040, 0.055, bevel=0.01, color=color, emissive=True)
            coil.setPos(0.0, ry, 0.04)
            coil.reparentTo(root)
        cap = make_beveled_box("wpm_rail_cap", 0.16, 0.36, 0.14, bevel=0.02, color=color, emissive=True)
        cap.setPos(0.0, -0.05, 0.14)
        cap.reparentTo(root)
    return root


def _array_to_texture(name: str, img: np.ndarray, pixelated: bool = True) -> Texture:
    """Convert an HxWx3 or HxWx4 uint8 numpy array into a Panda3D Texture."""
    h, w, ch = img.shape
    tex = Texture(name)
    if ch == 4:
        tex.setup2dTexture(w, h, Texture.TUnsignedByte, Texture.FRgba8)
        tex.setRamImageAs(img.tobytes(), "RGBA")
        tex.setWrapU(SamplerState.WMClamp)
        tex.setWrapV(SamplerState.WMClamp)
    else:
        tex.setup2dTexture(w, h, Texture.TUnsignedByte, Texture.FRgb8)
        tex.setRamImageAs(img.tobytes(), "RGB")
        tex.setWrapU(SamplerState.WMRepeat)
        tex.setWrapV(SamplerState.WMRepeat)

    if pixelated:
        tex.setMinfilter(SamplerState.FTNearest)
        tex.setMagfilter(SamplerState.FTNearest)
    else:
        tex.setMinfilter(SamplerState.FTLinearMipmapLinear)
        tex.setMagfilter(SamplerState.FTLinear)
        tex.setAnisotropicDegree(4)
    return tex


def make_blood_splatter_texture(size: int = 128, seed: int = 7) -> Texture:
    variants = make_blood_splatter_variants(size)
    return variants[seed % len(variants)]


def make_barrel_texture(size: int = 64) -> Texture:
    baked = load_baked_texture("barrel_tex", pixelated=False, wrap_clamp=False)
    if baked is not None:
        return baked
    img = np.zeros((size, size, 3), dtype=np.uint8)
    img[:, :] = (165, 24, 24)
    img[:8, :] = (36, 36, 42)
    img[-8:, :] = (36, 36, 42)
    for y in range(24, 40):
        for x in range(size):
            if ((x + y) // 6) % 2 == 0:
                img[y, x] = (245, 175, 25)
            else:
                img[y, x] = (28, 24, 28)
    return _array_to_texture("barrel_tex", img, pixelated=False)


def make_stone_floor_texture(size: int = 128) -> Texture:
    return make_crypt_cobble(size)


def make_stone_wall_texture(size: int = 128) -> Texture:
    return make_crypt_ashlar(size)


def make_pillar_texture(size: int = 128) -> Texture:
    return make_fluted_stone(size)


def make_boss_floor_texture(size: int = 128) -> Texture:
    from textures import make_cathedral_crimson_tile
    return make_cathedral_crimson_tile(size)


def make_grid_texture(size: int = 64, **kwargs) -> Texture:
    return make_stone_floor_texture(size=size)


def make_panel_texture(size: int = 64, **kwargs) -> Texture:
    return make_stone_wall_texture(size=size)


def make_jumppad_texture(size: int = 64) -> Texture:
    baked = load_baked_texture("jumppad_tex", pixelated=True, wrap_clamp=False)
    if baked is not None:
        return baked
    img = np.zeros((size, size, 3), dtype=np.uint8)
    img[:, :] = (32, 30, 38)
    c = size // 2
    for y in range(size):
        for x in range(size):
            d = max(abs(x - c), abs(y - c))
            if d > c - 4:
                img[y, x] = (255, 185, 40)
            elif (d // 6) % 2 == 0:
                img[y, x] = (40, 225, 245)
            else:
                img[y, x] = (36, 34, 44)
    return _array_to_texture("jumppad_tex", img, pixelated=True)
