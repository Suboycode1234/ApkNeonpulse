"""Procedural 128x128 seamless stone, architectural, and VFX texture library."""

from __future__ import annotations

import math
from pathlib import Path
import sys
from panda3d.core import Filename, PNMImage, SamplerState, Texture, VirtualFileSystem

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

_BAKING_TEXTURES = False


def load_baked_texture(
    name: str,
    pixelated: bool = False,
    wrap_clamp: bool = False,
) -> Texture | None:
    """Load a pre-baked PNG texture from assets/textures (disk or Panda3D VFS) without NumPy."""
    if _BAKING_TEXTURES:
        return None
    pnm = PNMImage()
    loaded = False
    roots: list[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        roots.append(Path(sys._MEIPASS))
    roots.append(Path(__file__).resolve().parent)
    roots.append(Path.cwd())

    for root in roots:
        cand = root / "assets" / "textures" / f"{name}.png"
        if cand.is_file():
            if pnm.read(Filename.fromOsSpecific(str(cand))):
                loaded = True
                break

    if not loaded:
        vfs = VirtualFileSystem.getGlobalPtr()
        for rel in (f"assets/textures/{name}.png", f"/assets/textures/{name}.png", f"textures/{name}.png"):
            fn = Filename(rel)
            if vfs.exists(fn):
                data = vfs.readFile(fn, True)
                if data and pnm.read(Filename(f"{name}.png"), data):
                    loaded = True
                    break

    if not loaded:
        return None

    tex = Texture(f"baked_{name}")
    tex.load(pnm)
    wrap = SamplerState.WMClamp if wrap_clamp else SamplerState.WMRepeat
    tex.setWrapU(wrap)
    tex.setWrapV(wrap)
    if pixelated:
        tex.setMinfilter(SamplerState.FTNearest)
        tex.setMagfilter(SamplerState.FTNearest)
    else:
        tex.setMinfilter(SamplerState.FTLinearMipmapLinear)
        tex.setMagfilter(SamplerState.FTLinear)
        tex.setAnisotropicDegree(4)
    return tex


def array_to_texture(
    name: str,
    img: np.ndarray,
    pixelated: bool = False,
    wrap_clamp: bool | None = None,
) -> Texture:
    """Convert an HxWx3 or HxWx4 uint8 numpy array into a Panda3D Texture."""
    h, w, ch = img.shape
    tex = Texture(name)
    if ch == 4:
        tex.setup2dTexture(w, h, Texture.TUnsignedByte, Texture.FRgba8)
        tex.setRamImageAs(np.ascontiguousarray(img).tobytes(), "RGBA")
        clamp = True if wrap_clamp is None else wrap_clamp
    else:
        tex.setup2dTexture(w, h, Texture.TUnsignedByte, Texture.FRgb8)
        tex.setRamImageAs(np.ascontiguousarray(img).tobytes(), "RGB")
        clamp = False if wrap_clamp is None else wrap_clamp

    wrap = SamplerState.WMClamp if clamp else SamplerState.WMRepeat
    tex.setWrapU(wrap)
    tex.setWrapV(wrap)

    if pixelated:
        tex.setMinfilter(SamplerState.FTNearest)
        tex.setMagfilter(SamplerState.FTNearest)
    else:
        tex.setMinfilter(SamplerState.FTLinearMipmapLinear)
        tex.setMagfilter(SamplerState.FTLinear)
        tex.setAnisotropicDegree(4)
    return tex


def _fbm_grid(size: int, seed: int, octaves: tuple[int, ...] = (2, 4, 8, 16)) -> np.ndarray:
    """Deterministic tileable multi-octave smooth value noise in [0, 1]."""
    rng = np.random.default_rng(seed)
    acc = np.zeros((size, size), dtype=np.float32)
    weight_sum = 0.0
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)

    for idx, freq in enumerate(octaves):
        amp = 0.5 ** idx
        grid = rng.uniform(0.0, 1.0, size=(freq, freq)).astype(np.float32)
        fx = (xx / size) * freq
        fy = (yy / size) * freq
        x0 = np.floor(fx).astype(np.int32) % freq
        y0 = np.floor(fy).astype(np.int32) % freq
        x1 = (x0 + 1) % freq
        y1 = (y0 + 1) % freq
        tx = fx - np.floor(fx)
        ty = fy - np.floor(fy)
        tx = tx * tx * (3.0 - 2.0 * tx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        c00 = grid[y0, x0]
        c10 = grid[y0, x1]
        c01 = grid[y1, x0]
        c11 = grid[y1, x1]
        nx0 = c00 * (1.0 - tx) + c10 * tx
        nx1 = c01 * (1.0 - tx) + c11 * tx
        acc += (nx0 * (1.0 - ty) + nx1 * ty) * amp
        weight_sum += amp

    return acc / max(1e-6, weight_sum)


def _apply_stone_grain(
    base_rgb: np.ndarray,
    noise_a: np.ndarray,
    noise_b: np.ndarray,
    contrast: float = 26.0,
) -> np.ndarray:
    delta = (noise_a - 0.5) * contrast + (noise_b - 0.5) * (contrast * 0.55)
    out = base_rgb.astype(np.float32) + delta[:, :, None]
    return np.clip(out, 0.0, 255.0)


def _add_masonry_bevel(
    img: np.ndarray,
    rows: int,
    cols: int,
    mortar_rgb: tuple[float, float, float],
    bevel_strength: float = 22.0,
    seed: int = 11,
    stagger: bool = True,
) -> np.ndarray:
    """Draw staggered beveled stone masonry blocks with mortar joints and subtle per-block tint."""
    h, w, _ = img.shape
    rng = np.random.default_rng(seed)
    row_h = h // rows
    col_w = w // cols
    out = img.copy()

    for r in range(rows):
        y0 = r * row_h
        y1 = h if r == rows - 1 else (r + 1) * row_h
        x_off = (col_w // 2) if (stagger and r % 2 == 1) else 0
        for c in range(cols):
            tint = rng.uniform(-10.0, 10.0)
            xs = (c * col_w + x_off) % w
            xe = xs + col_w
            if xe <= w:
                out[y0:y1, xs:xe] += tint
                out[y0 : y0 + 2, xs:xe] = mortar_rgb
                out[y0 + 2 : min(y1, y0 + 4), xs:xe] += bevel_strength
                out[max(y0, y1 - 2) : y1, xs:xe] -= bevel_strength * 0.75
                out[y0:y1, xs : xs + 2] = mortar_rgb
                out[y0:y1, xs + 2 : min(xe, xs + 4)] += bevel_strength * 0.65
                out[y0:y1, max(xs, xe - 2) : xe] -= bevel_strength * 0.55
            else:
                part1 = w - xs
                out[y0:y1, xs:w] += tint
                out[y0:y1, 0 : col_w - part1] += tint
                out[y0 : y0 + 2, xs:w] = mortar_rgb
                out[y0 : y0 + 2, 0 : col_w - part1] = mortar_rgb
                out[y0 + 2 : min(y1, y0 + 4), xs:w] += bevel_strength
                out[y0 + 2 : min(y1, y0 + 4), 0 : col_w - part1] += bevel_strength
                out[y0:y1, xs : min(w, xs + 2)] = mortar_rgb

    return np.clip(out, 0.0, 255.0)


def make_crypt_cobble(size: int = 128) -> Texture:
    baked = load_baked_texture("crypt_cobble", pixelated=False, wrap_clamp=False)
    if baked is not None:
        return baked
    n1 = _fbm_grid(size, 101, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 102, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (66.0, 64.0, 72.0)
    img = _apply_stone_grain(base, n1, n2, contrast=34.0)
    img = _add_masonry_bevel(img, rows=4, cols=4, mortar_rgb=(22.0, 20.0, 25.0), bevel_strength=20.0, seed=103)

    # Micro-cracks and damp moss flecks
    cracks = (np.abs(n1 - 0.52) < 0.014) & (n2 > 0.45)
    img[cracks] = img[cracks] * 0.45
    moss = (n1 > 0.68) & (n2 > 0.62)
    img[moss, 0] = img[moss, 0] * 0.65 + 14.0
    img[moss, 1] = img[moss, 1] * 0.72 + 28.0
    img[moss, 2] = img[moss, 2] * 0.65 + 12.0
    return array_to_texture("tex_crypt_cobble", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_crypt_ashlar(size: int = 128) -> Texture:
    baked = load_baked_texture("crypt_ashlar", pixelated=False, wrap_clamp=False)
    if baked is not None:
        return baked
    n1 = _fbm_grid(size, 201, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 202, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (76.0, 74.0, 82.0)
    img = _apply_stone_grain(base, n1, n2, contrast=30.0)
    img = _add_masonry_bevel(img, rows=4, cols=2, mortar_rgb=(24.0, 22.0, 28.0), bevel_strength=24.0, seed=203)
    # Soot darkening at top and base courses
    yy = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None, None]
    edge_dark = 0.74 + 0.26 * np.sin(yy * math.pi)
    img *= edge_dark
    return array_to_texture("tex_crypt_ashlar", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_mossy_brick(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 301, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 302, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (64.0, 68.0, 64.0)
    img = _apply_stone_grain(base, n1, n2, contrast=28.0)
    img = _add_masonry_bevel(img, rows=6, cols=4, mortar_rgb=(24.0, 30.0, 24.0), bevel_strength=16.0, seed=303)
    # Emerald lichen and vertical water streaks
    lichen = (n1 > 0.56) & (n2 > 0.52)
    img[lichen] = np.clip(img[lichen] * 0.55 + np.array([18.0, 48.0, 22.0]), 0, 255)
    streak = _fbm_grid(size, 304, (8, 16))
    drip = streak.mean(axis=0)[None, :, None]
    img *= 0.80 + 0.25 * drip
    return array_to_texture("tex_mossy_brick", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_fluted_stone(size: int = 128) -> Texture:
    baked = load_baked_texture("fluted_stone", pixelated=False, wrap_clamp=False)
    if baked is not None:
        return baked
    n1 = _fbm_grid(size, 401, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 402, (8, 16, 32))
    xx = np.linspace(0.0, 2.0 * math.pi * 8.0, size, endpoint=False, dtype=np.float32)
    flute = 0.5 + 0.5 * np.cos(xx)
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (70.0, 72.0, 80.0)
    img = _apply_stone_grain(base, n1, n2, contrast=22.0)
    img *= (0.68 + 0.42 * flute[None, :, None])
    # Dark iron collar bands near top and bottom
    img[14:20, :] = (30.0, 32.0, 38.0)
    img[20:22, :] = (118.0, 98.0, 74.0)
    img[-20:-14, :] = (30.0, 32.0, 38.0)
    img[-22:-20, :] = (118.0, 98.0, 74.0)
    return array_to_texture("tex_fluted_stone", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_obsidian_hex(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 501, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 502, (8, 16, 32))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    # Hexagonal / faceted tile lattice
    gx = xx / 32.0
    gy = yy / 27.7128
    row = np.floor(gy)
    fx = gx + (row % 2) * 0.5
    cx = np.floor(fx) + 0.5
    cy = row + 0.5
    dx = np.abs(fx - cx)
    dy = np.abs(gy - cy)
    hex_d = np.maximum(dx, dx * 0.5 + dy * 0.866)
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :] = (34.0, 42.0, 50.0)
    img = _apply_stone_grain(img, n1, n2, contrast=24.0)
    edge = hex_d > 0.465
    inner_bevel = (hex_d > 0.42) & (~edge)
    img[inner_bevel] += 18.0
    img[edge] = (14.0, 22.0, 28.0)
    # Subtle teal mineral veins
    vein = np.abs(n1 - 0.50) < 0.012
    img[vein] = (32.0, 128.0, 118.0)
    return array_to_texture("tex_obsidian_hex", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_bone_ossuary(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 601, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 602, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (50.0, 54.0, 62.0)
    img = _apply_stone_grain(base, n1, n2, contrast=24.0)
    img = _add_masonry_bevel(img, rows=4, cols=2, mortar_rgb=(18.0, 20.0, 25.0), bevel_strength=16.0, seed=603, stagger=False)

    # Recessed bone-packed ossuary niches inside alternate stone bands
    yy, xx = np.mgrid[0:size, 0:size]
    for r_y in (16, 80):
        for c_x in (32, 96):
            niche = (np.abs(xx - c_x) < 20) & (np.abs(yy - r_y) < 10)
            img[niche] = (24.0, 22.0, 26.0)
            # Packed pale skull/bone orbs inside niche
            for bx in (-11, 0, 11):
                d = (xx - (c_x + bx)) ** 2 + (yy - r_y) ** 2
                skull = d <= 26
                eye_l = (xx - (c_x + bx - 2)) ** 2 + (yy - (r_y + 1)) ** 2 <= 2
                eye_r = (xx - (c_x + bx + 2)) ** 2 + (yy - (r_y + 1)) ** 2 <= 2
                img[skull] = (158.0, 150.0, 132.0)
                img[eye_l | eye_r] = (16.0, 14.0, 18.0)

    return array_to_texture("tex_bone_ossuary", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_slate_shingle(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 701, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 702, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (56.0, 64.0, 76.0)
    img = _apply_stone_grain(base, n1, n2, contrast=28.0)
    img = _add_masonry_bevel(img, rows=8, cols=4, mortar_rgb=(20.0, 24.0, 30.0), bevel_strength=14.0, seed=703)
    # Chipped diagonal slate strata
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    strata = np.sin((xx + yy * 0.5) * (2.0 * math.pi / 16.0)) * 7.0
    img += strata[:, :, None]
    return array_to_texture("tex_slate_shingle", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_foundry_grate(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 801, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 802, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (46.0, 42.0, 44.0)
    img = _apply_stone_grain(base, n1, n2, contrast=20.0)
    yy, xx = np.mgrid[0:size, 0:size]
    frame = (xx % 32 < 4) | (yy % 32 < 4) | (xx % 32 > 27) | (yy % 32 > 27)
    slot = ((xx % 8) >= 5) & ((yy % 16) >= 3) & ((yy % 16) <= 12) & (~frame)
    img[slot] = (145.0, 46.0, 12.0)
    img[slot] += (n1[slot, None] * 65.0)
    img[frame] = (62.0, 56.0, 58.0)
    # Rivets at plate corners
    for ry in range(6, size, 32):
        for rx in range(6, size, 32):
            for ox, oy in ((0, 0), (20, 0), (0, 20), (20, 20)):
                riv = ((xx - (rx + ox)) ** 2 + (yy - (ry + oy)) ** 2) <= 4
                img[riv] = (108.0, 96.0, 88.0)
    return array_to_texture("tex_foundry_grate", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_slag_brick(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 901, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 902, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (64.0, 42.0, 38.0)
    img = _apply_stone_grain(base, n1, n2, contrast=26.0)
    img = _add_masonry_bevel(img, rows=6, cols=3, mortar_rgb=(24.0, 16.0, 14.0), bevel_strength=18.0, seed=903)
    # Glowing hairline magma cracks
    magma = (np.abs(n1 - 0.48) < 0.015) & (n2 > 0.48)
    img[magma] = (235.0, 92.0, 18.0)
    return array_to_texture("tex_slag_brick", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_smelter_plate(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 1001, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 1002, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (74.0, 56.0, 48.0)
    img = _apply_stone_grain(base, n1, n2, contrast=22.0)
    img = _add_masonry_bevel(img, rows=2, cols=2, mortar_rgb=(22.0, 18.0, 18.0), bevel_strength=24.0, seed=1003, stagger=False)
    yy, xx = np.mgrid[0:size, 0:size]
    seam = (xx % 64 < 3) | (yy % 64 < 3)
    img[seam] = (28.0, 22.0, 22.0)
    # Copper-orange tempered stripe
    img[60:68, :] = (138.0, 74.0, 32.0)
    return array_to_texture("tex_smelter_plate", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_void_marble(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 1101, (2, 4, 8, 16))
    n2 = _fbm_grid(size, 1102, (4, 8, 16, 32))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    marble = np.abs(np.sin((xx + yy) * (math.pi / 32.0) + n1 * 5.2))
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :, 0] = 26.0 + 36.0 * (1.0 - marble) + n2 * 14.0
    img[:, :, 1] = 20.0 + 22.0 * (1.0 - marble) + n2 * 10.0
    img[:, :, 2] = 44.0 + 62.0 * (1.0 - marble) + n2 * 18.0
    # Luminous violet fractures + etched border
    fract = marble < 0.06
    img[fract] = (158.0, 68.0, 240.0)
    img[:2, :] = (16.0, 12.0, 28.0)
    img[:, :2] = (16.0, 12.0, 28.0)
    return array_to_texture("tex_void_marble", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_monolith_basalt(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 1201, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 1202, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (38.0, 34.0, 54.0)
    img = _apply_stone_grain(base, n1, n2, contrast=26.0)
    # Tall vertical basalt slabs
    for x in (0, 32, 64, 96):
        img[:, x : x + 2] = (16.0, 14.0, 24.0)
        img[:, x + 2 : x + 4] += 18.0
    # Glowing vertical rune channels
    yy, xx = np.mgrid[0:size, 0:size]
    rune = ((xx == 16) | (xx == 80)) & ((yy % 16) >= 3) & ((yy % 16) <= 12)
    img[rune] = (168.0, 82.0, 255.0)
    return array_to_texture("tex_monolith_basalt", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_cathedral_crimson_tile(size: int = 128) -> Texture:
    baked = load_baked_texture("cathedral_crimson_tile", pixelated=False, wrap_clamp=False)
    if baked is not None:
        return baked
    n1 = _fbm_grid(size, 1301, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 1302, (8, 16, 32))
    yy, xx = np.mgrid[0:size, 0:size]
    u = ((xx + yy) // 32) % 2
    v = ((xx - yy + size * 2) // 32) % 2
    checker = (u ^ v) == 0
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[checker] = (118.0, 108.0, 102.0)  # Weathered ivory marble
    img[~checker] = (78.0, 20.0, 28.0)    # Deep blood burgundy
    img = _apply_stone_grain(img, n1, n2, contrast=24.0)
    # Muted gold border grid
    border = (xx % 64 < 2) | (yy % 64 < 2)
    img[border] = (142.0, 104.0, 48.0)
    return array_to_texture("tex_cathedral_crimson_tile", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_gothic_tracery_wall(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 1401, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 1402, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (62.0, 56.0, 62.0)
    img = _apply_stone_grain(base, n1, n2, contrast=24.0)
    img = _add_masonry_bevel(img, rows=4, cols=2, mortar_rgb=(24.0, 20.0, 24.0), bevel_strength=16.0, seed=1403)
    yy, xx = np.mgrid[0:size, 0:size]
    # Recessed gothic pointed-arch tracery relief
    for cx in (32, 96):
        dx = np.abs(xx - cx)
        arch_top = 24 + (dx * dx) // 22
        panel = (dx < 18) & (yy >= arch_top) & (yy <= 112)
        rib = (dx >= 16) & (dx <= 19) & (yy >= arch_top - 3) & (yy <= 114)
        img[panel] *= 0.68
        img[rib] += 26.0
    return array_to_texture("tex_gothic_tracery_wall", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_stained_rose_trim(size: int = 128) -> Texture:
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    img = np.zeros((size, size, 3), dtype=np.float32)
    cx = xx % 64.0 - 32.0
    cy = yy - 64.0
    rad = np.sqrt(cx * cx + cy * cy)
    ang = np.arctan2(cy, cx)
    petal = (np.sin(ang * 6.0) > 0.0) ^ ((rad // 14.0) % 2 == 0)
    img[petal] = (210.0, 42.0, 54.0)
    img[~petal] = (235.0, 145.0, 38.0)
    lead = (np.abs(np.sin(ang * 6.0)) < 0.14) | ((rad % 14.0) < 1.8) | (np.abs(cx) > 28.0)
    img[lead] = (22.0, 18.0, 24.0)
    return array_to_texture("tex_stained_rose_trim", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_solar_travertine(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 1501, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 1502, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (146.0, 126.0, 92.0)
    img = _apply_stone_grain(base, n1, n2, contrast=28.0)
    img = _add_masonry_bevel(img, rows=4, cols=2, mortar_rgb=(76.0, 62.0, 42.0), bevel_strength=22.0, seed=1503)
    # Gilded carved frieze line
    img[12:16, :] = (214.0, 174.0, 68.0)
    img[-16:-12, :] = (214.0, 174.0, 68.0)
    return array_to_texture("tex_solar_travertine", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_gilded_mosaic(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 1601, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 1602, (8, 16, 32))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = size * 0.5
    dist = np.sqrt((xx - c) ** 2 + (yy - c) ** 2)
    ang = np.arctan2(yy - c, xx - c)
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :] = (132.0, 114.0, 82.0)
    img = _apply_stone_grain(img, n1, n2, contrast=20.0)
    sunburst = ((dist < 44.0) & (np.sin(ang * 8.0) > 0.2)) | ((dist > 34.0) & (dist < 40.0))
    img[sunburst] = (224.0, 184.0, 64.0)
    border = (xx < 4) | (xx > size - 5) | (yy < 4) | (yy > size - 5)
    img[border] = (196.0, 154.0, 52.0)
    return array_to_texture("tex_gilded_mosaic", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_vault_ceiling(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 1701, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 1702, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (42.0, 40.0, 48.0)
    img = _apply_stone_grain(base, n1, n2, contrast=20.0)
    yy, xx = np.mgrid[0:size, 0:size]
    coffer_outer = (xx % 64 >= 8) & (xx % 64 <= 55) & (yy % 64 >= 8) & (yy % 64 <= 55)
    coffer_inner = (xx % 64 >= 14) & (xx % 64 <= 49) & (yy % 64 >= 14) & (yy % 64 <= 49)
    img[coffer_outer] *= 0.78
    img[coffer_inner] *= 0.68
    rib = (xx % 64 < 4) | (yy % 64 < 4)
    img[rib] += 18.0
    return array_to_texture("tex_vault_ceiling", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_rubble_rock(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 1801, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 1802, (8, 16, 32))
    base = np.zeros((size, size, 3), dtype=np.float32)
    base[:, :] = (74.0, 72.0, 76.0)
    img = _apply_stone_grain(base, n1, n2, contrast=44.0)
    fracture = np.abs(n1 - n2) < 0.045
    img[fracture] *= 0.55
    return array_to_texture("tex_rubble_rock", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_weathered_wood_iron(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 1901, (4, 8, 16, 32))
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    grain = np.sin(yy * 0.45 + n1 * 4.5) * 12.0
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :, 0] = 68.0 + grain
    img[:, :, 1] = 44.0 + grain * 0.7
    img[:, :, 2] = 30.0 + grain * 0.5
    plank_gap = (yy.astype(np.int32) % 32) < 2
    img[plank_gap] = (20.0, 14.0, 10.0)
    iron_band = (xx.astype(np.int32) % 64) < 6
    img[iron_band] = (44.0, 46.0, 54.0)
    return array_to_texture("tex_weathered_wood_iron", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_lava_magma(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 2001, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 2002, (8, 16, 32))
    t = np.clip(n1 * 0.65 + n2 * 0.35, 0.0, 1.0)
    img = np.zeros((size, size, 3), dtype=np.float32)
    crust = t < 0.44
    hot = t >= 0.44
    img[crust] = (46.0, 24.0, 20.0)
    heat = (t[hot] - 0.44) / 0.56
    img[hot, 0] = 215.0 + 40.0 * heat
    img[hot, 1] = 52.0 + 170.0 * (heat ** 1.4)
    img[hot, 2] = 8.0 + 60.0 * (heat ** 2.2)
    return array_to_texture("tex_lava_magma", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_blood_carpet(size: int = 128) -> Texture:
    n1 = _fbm_grid(size, 2101, (4, 8, 16, 32))
    n2 = _fbm_grid(size, 2102, (8, 16, 32))
    yy, xx = np.mgrid[0:size, 0:size]
    img = np.zeros((size, size, 3), dtype=np.float32)
    img[:, :] = (92.0, 14.0, 22.0)
    img = _apply_stone_grain(img, n1, n2, contrast=26.0)
    gold_trim = ((xx >= 6) & (xx <= 11)) | ((xx >= size - 12) & (xx <= size - 7))
    img[gold_trim] = (176.0, 134.0, 44.0)
    edge_grime = (xx < 6) | (xx > size - 7)
    img[edge_grime] = (34.0, 10.0, 14.0)
    return array_to_texture("tex_blood_carpet", np.clip(img, 0, 255).astype(np.uint8), pixelated=False)


def make_blood_splatter_variants(size: int = 128) -> list[Texture]:
    """Generate or load 4 distinct 128x128 organic RGBA blood decals (burst, smear, pool, spatter)."""
    baked_variants: list[Texture] = []
    for v_idx in range(4):
        bt = load_baked_texture(f"blood_decal_{v_idx}", pixelated=False, wrap_clamp=True)
        if bt is None:
            break
        baked_variants.append(bt)
    if len(baked_variants) == 4:
        return baked_variants

    variants: list[Texture] = []
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = size * 0.5

    for v_idx, seed in enumerate((7, 19, 31, 47)):
        rng = np.random.default_rng(seed)
        n = _fbm_grid(size, seed + 100, (4, 8, 16))
        img = np.zeros((size, size, 4), dtype=np.uint8)
        dx = xx - c
        dy = yy - c
        if v_idx == 1:
            # Directional velocity smear
            dx *= 0.62
            dy *= 1.35
        dist = np.sqrt(dx * dx + dy * dy)
        ang = np.arctan2(dy, dx)

        if v_idx == 0:
            # Radial burst with jagged tendrils
            lobe = 24.0 + 11.0 * np.sin(ang * 6.0 + 0.4) + 7.5 * np.cos(ang * 11.0 - 1.1) + (n - 0.5) * 18.0
            mask = dist < lobe
            sat_count = 26
        elif v_idx == 1:
            # Directional smear + trailing drops
            lobe = 20.0 + 8.0 * np.sin(ang * 4.0 + 0.9) + (n - 0.5) * 16.0
            mask = dist < lobe
            sat_count = 22
        elif v_idx == 2:
            # Heavy glossy arterial pool
            lobe = 32.0 + 6.5 * np.sin(ang * 3.0 - 0.3) + 4.5 * np.cos(ang * 7.0) + (n - 0.5) * 14.0
            mask = dist < lobe
            sat_count = 16
        else:
            # Fine scattered spatter spray
            lobe = 14.0 + 6.0 * np.sin(ang * 5.0) + (n - 0.5) * 14.0
            mask = dist < lobe
            sat_count = 34

        for _ in range(sat_count):
            a = rng.uniform(0.0, math.tau)
            r_off = rng.uniform(16.0, size * 0.44)
            sx = c + math.cos(a) * r_off
            sy = c + math.sin(a) * r_off
            rad = rng.uniform(2.2, 6.2)
            mask |= ((xx - sx) ** 2 + (yy - sy) ** 2) <= (rad * rad)

        # Dark coagulated center transitioning to wet bright crimson edge
        core_depth = np.clip(1.0 - dist / (size * 0.34), 0.0, 1.0)
        red = 185.0 - 68.0 * core_depth + (n - 0.5) * 32.0
        green = 8.0 + 6.0 * (1.0 - core_depth)
        blue = 12.0 + 6.0 * (1.0 - core_depth)

        img[mask, 0] = np.clip(red[mask], 70, 235).astype(np.uint8)
        img[mask, 1] = np.clip(green[mask], 2, 24).astype(np.uint8)
        img[mask, 2] = np.clip(blue[mask], 4, 28).astype(np.uint8)
        alpha = np.where(mask, np.clip(215.0 + 35.0 * core_depth, 170, 248), 0.0)
        img[:, :, 3] = alpha.astype(np.uint8)
        variants.append(array_to_texture(f"blood_decal_v{v_idx}", img, pixelated=False, wrap_clamp=True))

    return variants


def make_blood_mist_texture(size: int = 128) -> Texture:
    baked = load_baked_texture("blood_mist", pixelated=False, wrap_clamp=True)
    if baked is not None:
        return baked
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = size * 0.5
    n = _fbm_grid(size, 3301, (4, 8, 16))
    dist = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (size * 0.48)
    falloff = np.clip(1.0 - dist + (n - 0.5) * 0.35, 0.0, 1.0) ** 1.7
    img = np.zeros((size, size, 4), dtype=np.uint8)
    img[:, :, 0] = np.clip(145.0 + 65.0 * n, 0, 255).astype(np.uint8)
    img[:, :, 1] = 8
    img[:, :, 2] = 14
    img[:, :, 3] = np.clip(falloff * 215.0, 0, 255).astype(np.uint8)
    return array_to_texture("tex_blood_mist", img, pixelated=False, wrap_clamp=True)


def make_fire_flame_textures(size: int = 128) -> tuple[Texture, Texture]:
    """Generate or load two 128x128 white-hot licking flame-tongue alpha sprites."""
    fa = load_baked_texture("fire_flame_a", pixelated=False, wrap_clamp=True)
    fb = load_baked_texture("fire_flame_b", pixelated=False, wrap_clamp=True)
    if fa is not None and fb is not None:
        return fa, fb
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    # Note: image row 0 is bottom in Panda3D setRamImageAs? Let's make symmetric vertical flame
    # centered horizontally and rising from bottom (y=0) to top (y=size-1)
    u = (xx - size * 0.5) / (size * 0.45)
    v = yy / float(size - 1)
    textures: list[Texture] = []

    for idx, seed in enumerate((4101, 4102)):
        n = _fbm_grid(size, seed, (4, 8, 16))
        sway = math.sin(idx * 1.4) * 0.14 + (n - 0.5) * 0.42 * v
        width = 0.66 * (1.0 - v ** 0.72) + 0.08
        radial = np.abs(u - sway) / np.maximum(0.06, width)
        tongue = 1.0 - radial
        # Taper cleanly at bottom and top
        vert_mask = np.clip(v / 0.14, 0.0, 1.0) * np.clip((1.0 - v) / 0.18, 0.0, 1.0)
        alpha = np.clip(tongue * (0.75 + 0.55 * n), 0.0, 1.0) * vert_mask
        core = np.clip((1.0 - radial * 1.45) * (1.0 - v * 0.72), 0.0, 1.0)

        img = np.zeros((size, size, 4), dtype=np.uint8)
        img[:, :, 0] = np.clip(225.0 + 30.0 * core, 0, 255).astype(np.uint8)
        img[:, :, 1] = np.clip(185.0 + 70.0 * core, 0, 255).astype(np.uint8)
        img[:, :, 2] = np.clip(150.0 + 105.0 * core, 0, 255).astype(np.uint8)
        img[:, :, 3] = np.clip((alpha ** 1.15) * 245.0, 0, 255).astype(np.uint8)
        textures.append(array_to_texture(f"tex_fire_flame_{idx}", img, pixelated=False, wrap_clamp=True))

    return textures[0], textures[1]


def make_ember_sprite_texture(size: int = 64) -> Texture:
    baked = load_baked_texture("ember_sprite", pixelated=False, wrap_clamp=True)
    if baked is not None:
        return baked
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = size * 0.5
    dist = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (size * 0.48)
    glow = np.clip(1.0 - dist, 0.0, 1.0) ** 2.1
    img = np.zeros((size, size, 4), dtype=np.uint8)
    img[:, :, 0] = 255
    img[:, :, 1] = np.clip(210.0 + 45.0 * glow, 0, 255).astype(np.uint8)
    img[:, :, 2] = np.clip(160.0 + 95.0 * glow, 0, 255).astype(np.uint8)
    img[:, :, 3] = np.clip(glow * 255.0, 0, 255).astype(np.uint8)
    return array_to_texture("tex_ember_sprite", img, pixelated=False, wrap_clamp=True)


def make_smoke_wisp_texture(size: int = 128) -> Texture:
    baked = load_baked_texture("smoke_wisp", pixelated=False, wrap_clamp=True)
    if baked is not None:
        return baked
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = size * 0.5
    n = _fbm_grid(size, 4301, (3, 6, 12))
    dist = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / (size * 0.46)
    alpha = np.clip(1.0 - dist + (n - 0.48) * 0.42, 0.0, 1.0) ** 1.65
    img = np.zeros((size, size, 4), dtype=np.uint8)
    shade = np.clip(64.0 + 52.0 * n, 36, 130).astype(np.uint8)
    img[:, :, 0] = shade
    img[:, :, 1] = shade
    img[:, :, 2] = np.clip(shade.astype(np.int16) + 6, 0, 255).astype(np.uint8)
    img[:, :, 3] = np.clip(alpha * 195.0, 0, 255).astype(np.uint8)
    return array_to_texture("tex_smoke_wisp", img, pixelated=False, wrap_clamp=True)


def make_rune_circle_texture(size: int = 128) -> Texture:
    baked = load_baked_texture("rune_circle", pixelated=False, wrap_clamp=True)
    if baked is not None:
        return baked
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = size * 0.5
    dx = xx - c
    dy = yy - c
    dist = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    ring_outer = (dist >= 52.0) & (dist <= 57.0)
    ring_mid = (dist >= 37.0) & (dist <= 40.5)
    ring_inner = (dist >= 16.0) & (dist <= 19.0)
    ticks = (dist >= 41.0) & (dist <= 51.0) & (np.abs(np.sin(ang * 12.0)) > 0.84)
    spokes = (dist >= 19.0) & (dist <= 37.0) & (np.abs(np.sin(ang * 4.0)) > 0.94)
    mask = ring_outer | ring_mid | ring_inner | ticks | spokes
    img = np.zeros((size, size, 4), dtype=np.uint8)
    img[mask, 0] = 255
    img[mask, 1] = 245
    img[mask, 2] = 235
    img[mask, 3] = 230
    return array_to_texture("tex_rune_circle", img, pixelated=False, wrap_clamp=True)


_WORLD_GENERATORS = {
    "crypt_cobble": make_crypt_cobble,
    "crypt_ashlar": make_crypt_ashlar,
    "mossy_brick": make_mossy_brick,
    "fluted_stone": make_fluted_stone,
    "obsidian_hex": make_obsidian_hex,
    "bone_ossuary": make_bone_ossuary,
    "slate_shingle": make_slate_shingle,
    "foundry_grate": make_foundry_grate,
    "slag_brick": make_slag_brick,
    "smelter_plate": make_smelter_plate,
    "void_marble": make_void_marble,
    "monolith_basalt": make_monolith_basalt,
    "cathedral_crimson_tile": make_cathedral_crimson_tile,
    "gothic_tracery_wall": make_gothic_tracery_wall,
    "stained_rose_trim": make_stained_rose_trim,
    "solar_travertine": make_solar_travertine,
    "gilded_mosaic": make_gilded_mosaic,
    "vault_ceiling": make_vault_ceiling,
    "rubble_rock": make_rubble_rock,
    "weathered_wood_iron": make_weathered_wood_iron,
    "lava_magma": make_lava_magma,
    "blood_carpet": make_blood_carpet,
}


class TextureLibrary:
    """Cached repository of procedural dungeon materials and VFX textures."""

    def __init__(self) -> None:
        self._world_cache: dict[str, Texture] = {}
        self.blood_decals: list[Texture] = make_blood_splatter_variants(128)
        self.blood_mist: Texture = make_blood_mist_texture(128)
        self.fire_flame_a, self.fire_flame_b = make_fire_flame_textures(128)
        self.ember_sprite: Texture = make_ember_sprite_texture(64)
        self.smoke_wisp: Texture = make_smoke_wisp_texture(128)
        self.rune_circle: Texture = make_rune_circle_texture(128)

    def get(self, key: str) -> Texture:
        if key not in self._world_cache:
            baked = load_baked_texture(key, pixelated=False, wrap_clamp=False)
            if baked is not None:
                self._world_cache[key] = baked
            else:
                gen = _WORLD_GENERATORS.get(key)
                if gen is None:
                    raise KeyError(f"Unknown dungeon texture key: {key!r}")
                self._world_cache[key] = gen(128)
        return self._world_cache[key]
