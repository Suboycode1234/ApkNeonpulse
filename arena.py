"""6-Biome Retro Stone Dungeon with handcrafted unique rooms, sculpted architecture, debris & fire VFX."""

from __future__ import annotations

from dataclasses import dataclass
import math
import sys

from panda3d.core import (
    AmbientLight,
    ColorBlendAttrib,
    DirectionalLight,
    Fog,
    NodePath,
    PointLight,
    TransparencyAttrib,
    Vec3,
    Vec4,
)

from geometry import (
    make_beveled_platform,
    make_blood_altar,
    make_box,
    make_broken_column,
    make_cathedral_pew,
    make_ceiling_rib,
    make_column,
    make_crucible_vat,
    make_cylinder,
    make_decal_quad,
    make_forge_anvil,
    make_gothic_arch,
    make_iron_chain,
    make_jumppad_texture,
    make_ramp,
    make_ring,
    make_rock_boulder,
    make_rubble_pile,
    make_sarcophagus,
    make_skull_pile,
    make_sun_astrolabe,
    make_torch_fixture,
    make_torus,
    make_void_obelisk,
)
from textures import TextureLibrary


@dataclass(frozen=True)
class AABB:
    min_x: float
    max_x: float
    min_y: float
    max_y: float
    min_z: float
    max_z: float
    tag: str = "wall"


@dataclass(frozen=True)
class Ramp:
    min_x: float
    max_x: float
    min_y: float
    max_y: float
    z_low: float
    z_high: float
    axis: str  # 'x' or 'y'
    direction: int

    def height_at(self, x: float, y: float, pad: float = 0.25) -> float | None:
        if (
            self.min_x - pad <= x <= self.max_x + pad
            and self.min_y - pad <= y <= self.max_y + pad
        ):
            if self.axis == "y":
                t = (y - self.min_y) / max(1e-5, self.max_y - self.min_y)
            else:
                t = (x - self.min_x) / max(1e-5, self.max_x - self.min_x)
            t = max(0.0, min(1.0, t))
            if self.direction < 0:
                t = 1.0 - t
            return self.z_low + t * (self.z_high - self.z_low)
        return None


@dataclass(frozen=True)
class JumpPad:
    x: float
    y: float
    z: float
    radius: float
    launch_z: float
    push_xy: Vec3


def _ray_aabb_hit(
    origin: Vec3, direction: Vec3, inv_dir: Vec3, box: AABB, max_dist: float
) -> tuple[float, Vec3] | None:
    """Slab method ray vs AABB returning (distance, outward surface normal)."""
    tx1 = (box.min_x - origin.x) * inv_dir.x
    tx2 = (box.max_x - origin.x) * inv_dir.x
    if tx1 <= tx2:
        t_x_min, t_x_max = tx1, tx2
        n_x = Vec3(-1.0, 0.0, 0.0)
    else:
        t_x_min, t_x_max = tx2, tx1
        n_x = Vec3(1.0, 0.0, 0.0)

    ty1 = (box.min_y - origin.y) * inv_dir.y
    ty2 = (box.max_y - origin.y) * inv_dir.y
    if ty1 <= ty2:
        t_y_min, t_y_max = ty1, ty2
        n_y = Vec3(0.0, -1.0, 0.0)
    else:
        t_y_min, t_y_max = ty2, ty1
        n_y = Vec3(0.0, 1.0, 0.0)

    tz1 = (box.min_z - origin.z) * inv_dir.z
    tz2 = (box.max_z - origin.z) * inv_dir.z
    if tz1 <= tz2:
        t_z_min, t_z_max = tz1, tz2
        n_z = Vec3(0.0, 0.0, -1.0)
    else:
        t_z_min, t_z_max = tz2, tz1
        n_z = Vec3(0.0, 0.0, 1.0)

    tmin = t_x_min
    hit_normal = n_x
    if t_y_min > tmin:
        tmin = t_y_min
        hit_normal = n_y
    if t_z_min > tmin:
        tmin = t_z_min
        hit_normal = n_z

    tmax = min(t_x_max, t_y_max, t_z_max)
    if tmax >= max(0.0, tmin) and tmin <= max_dist:
        return max(0.0, tmin), hit_normal
    return None


LEVEL_THEMES: list[dict] = [
    {
        "id": 1,
        "name": "THE ULTRA CRYPT",
        "rooms": ("ENTRANCE CRYPT", "HALL OF PILLARS", "CRIMSON SANCTUM"),
        "bg": (0.025, 0.02, 0.035),
        "ambient": (0.30, 0.28, 0.33),
        "dir_light": (0.38, 0.40, 0.52),
        "torch_light": (1.65, 0.88, 0.38),
        "flame": (1.0, 0.40, 0.06),
        "core": (1.0, 0.92, 0.42),
        "floor_tint": (0.96, 0.96, 0.98, 1.0),
        "wall_tint": (0.95, 0.94, 0.96, 1.0),
        "boss_floor_tint": (0.98, 0.94, 0.96, 1.0),
        "trim": (1.0, 0.58, 0.15, 0.9),
        "gate_1_color": (0.95, 0.20, 0.25, 0.65),
        "gate_2_color": (1.0, 0.25, 0.25, 0.65),
        "dais_color": (0.95, 0.18, 0.25, 0.88),
        "ceil_heights": (11.0, 11.5, 15.0),
        "r1_floor": "crypt_cobble",
        "r1_wall": "crypt_ashlar",
        "r1_accent": "blood_carpet",
        "r2_floor": "crypt_cobble",
        "r2_wall": "mossy_brick",
        "r2_accent": "fluted_stone",
        "r3_floor": "cathedral_crimson_tile",
        "r3_wall": "gothic_tracery_wall",
        "r3_accent": "fluted_stone",
        "pillar_tex": "fluted_stone",
        "ceil_tex": "vault_ceiling",
        "debris_tex": "rubble_rock",
    },
    {
        "id": 2,
        "name": "OBSIDIAN CATACOMBS",
        "rooms": ("BONE ANTECHAMBER", "CATWALK CHASM", "ARCANE OSSUARY"),
        "bg": (0.015, 0.032, 0.038),
        "ambient": (0.26, 0.32, 0.36),
        "dir_light": (0.30, 0.46, 0.52),
        "torch_light": (0.40, 1.54, 1.32),
        "flame": (0.14, 0.90, 0.74),
        "core": (0.68, 1.0, 0.96),
        "floor_tint": (0.86, 0.92, 0.96, 1.0),
        "wall_tint": (0.84, 0.90, 0.94, 1.0),
        "boss_floor_tint": (0.84, 0.94, 0.98, 1.0),
        "trim": (0.18, 0.95, 0.82, 0.9),
        "gate_1_color": (0.18, 0.88, 0.80, 0.65),
        "gate_2_color": (0.22, 0.95, 0.88, 0.65),
        "dais_color": (0.20, 0.92, 0.85, 0.90),
        "ceil_heights": (11.5, 13.0, 15.5),
        "r1_floor": "slate_shingle",
        "r1_wall": "bone_ossuary",
        "r1_accent": "obsidian_hex",
        "r2_floor": "obsidian_hex",
        "r2_wall": "slate_shingle",
        "r2_accent": "bone_ossuary",
        "r3_floor": "obsidian_hex",
        "r3_wall": "bone_ossuary",
        "r3_accent": "void_marble",
        "pillar_tex": "monolith_basalt",
        "ceil_tex": "vault_ceiling",
        "debris_tex": "rubble_rock",
    },
    {
        "id": 3,
        "name": "MOLTEN FOUNDRY",
        "rooms": ("SLAG ENTRY", "CRUCIBLE FLOOR", "INFERNAL KILN"),
        "bg": (0.045, 0.018, 0.012),
        "ambient": (0.36, 0.25, 0.21),
        "dir_light": (0.50, 0.34, 0.25),
        "torch_light": (1.90, 0.66, 0.18),
        "flame": (1.0, 0.32, 0.05),
        "core": (1.0, 0.86, 0.32),
        "floor_tint": (0.96, 0.86, 0.80, 1.0),
        "wall_tint": (0.92, 0.82, 0.76, 1.0),
        "boss_floor_tint": (1.0, 0.84, 0.76, 1.0),
        "trim": (1.0, 0.42, 0.08, 0.95),
        "gate_1_color": (1.0, 0.42, 0.10, 0.68),
        "gate_2_color": (1.0, 0.28, 0.08, 0.68),
        "dais_color": (1.0, 0.45, 0.12, 0.90),
        "ceil_heights": (12.0, 13.5, 17.0),
        "r1_floor": "foundry_grate",
        "r1_wall": "slag_brick",
        "r1_accent": "lava_magma",
        "r2_floor": "foundry_grate",
        "r2_wall": "smelter_plate",
        "r2_accent": "lava_magma",
        "r3_floor": "smelter_plate",
        "r3_wall": "slag_brick",
        "r3_accent": "lava_magma",
        "pillar_tex": "smelter_plate",
        "ceil_tex": "vault_ceiling",
        "debris_tex": "slag_brick",
    },
    {
        "id": 4,
        "name": "ABYSSAL CITADEL",
        "rooms": ("VOID THRESHOLD", "MONOLITH GALLERY", "THRONE OF THE VOID"),
        "bg": (0.028, 0.014, 0.048),
        "ambient": (0.30, 0.24, 0.38),
        "dir_light": (0.40, 0.30, 0.58),
        "torch_light": (1.32, 0.44, 1.86),
        "flame": (0.70, 0.22, 1.0),
        "core": (0.95, 0.74, 1.0),
        "floor_tint": (0.90, 0.86, 1.0, 1.0),
        "wall_tint": (0.86, 0.80, 0.98, 1.0),
        "boss_floor_tint": (0.92, 0.84, 1.0, 1.0),
        "trim": (0.76, 0.30, 1.0, 0.92),
        "gate_1_color": (0.72, 0.22, 1.0, 0.66),
        "gate_2_color": (0.88, 0.25, 1.0, 0.68),
        "dais_color": (0.78, 0.26, 1.0, 0.90),
        "ceil_heights": (12.0, 14.0, 16.5),
        "r1_floor": "void_marble",
        "r1_wall": "monolith_basalt",
        "r1_accent": "obsidian_hex",
        "r2_floor": "obsidian_hex",
        "r2_wall": "void_marble",
        "r2_accent": "monolith_basalt",
        "r3_floor": "void_marble",
        "r3_wall": "monolith_basalt",
        "r3_accent": "void_marble",
        "pillar_tex": "monolith_basalt",
        "ceil_tex": "vault_ceiling",
        "debris_tex": "rubble_rock",
    },
    {
        "id": 5,
        "name": "THE BLOOD CATHEDRAL",
        "rooms": ("NAVE OF BONES", "TRIAL OF THE CHOIR", "ALTAR OF ULTRAKILL"),
        "bg": (0.045, 0.012, 0.018),
        "ambient": (0.36, 0.22, 0.24),
        "dir_light": (0.50, 0.28, 0.32),
        "torch_light": (1.85, 0.32, 0.38),
        "flame": (0.98, 0.16, 0.24),
        "core": (1.0, 0.80, 0.48),
        "floor_tint": (0.96, 0.84, 0.86, 1.0),
        "wall_tint": (0.94, 0.82, 0.84, 1.0),
        "boss_floor_tint": (1.0, 0.82, 0.84, 1.0),
        "trim": (1.0, 0.20, 0.28, 0.92),
        "gate_1_color": (0.95, 0.12, 0.24, 0.68),
        "gate_2_color": (1.0, 0.16, 0.28, 0.70),
        "dais_color": (1.0, 0.18, 0.26, 0.92),
        "ceil_heights": (13.0, 14.5, 18.0),
        "r1_floor": "cathedral_crimson_tile",
        "r1_wall": "gothic_tracery_wall",
        "r1_accent": "blood_carpet",
        "r2_floor": "cathedral_crimson_tile",
        "r2_wall": "gothic_tracery_wall",
        "r2_accent": "weathered_wood_iron",
        "r3_floor": "cathedral_crimson_tile",
        "r3_wall": "gothic_tracery_wall",
        "r3_accent": "stained_rose_trim",
        "pillar_tex": "fluted_stone",
        "ceil_tex": "vault_ceiling",
        "debris_tex": "rubble_rock",
    },
    {
        "id": 6,
        "name": "SOLAR SANCTUM",
        "rooms": ("SUNLIT VESTIBULE", "HALL OF RADIANCE", "SOLAR ZENITH"),
        "bg": (0.040, 0.034, 0.018),
        "ambient": (0.38, 0.35, 0.26),
        "dir_light": (0.54, 0.48, 0.32),
        "torch_light": (1.90, 1.52, 0.58),
        "flame": (1.0, 0.80, 0.18),
        "core": (1.0, 0.98, 0.78),
        "floor_tint": (1.0, 0.96, 0.88, 1.0),
        "wall_tint": (0.98, 0.94, 0.86, 1.0),
        "boss_floor_tint": (1.0, 0.95, 0.84, 1.0),
        "trim": (1.0, 0.86, 0.26, 0.95),
        "gate_1_color": (1.0, 0.80, 0.22, 0.68),
        "gate_2_color": (1.0, 0.88, 0.28, 0.70),
        "dais_color": (1.0, 0.88, 0.24, 0.92),
        "ceil_heights": (12.5, 14.0, 17.5),
        "r1_floor": "gilded_mosaic",
        "r1_wall": "solar_travertine",
        "r1_accent": "fluted_stone",
        "r2_floor": "solar_travertine",
        "r2_wall": "gilded_mosaic",
        "r2_accent": "solar_travertine",
        "r3_floor": "gilded_mosaic",
        "r3_wall": "solar_travertine",
        "r3_accent": "stained_rose_trim",
        "pillar_tex": "solar_travertine",
        "ceil_tex": "vault_ceiling",
        "debris_tex": "rubble_rock",
    },
]


class Arena:
    """6-Biome Retro Stone Dungeon with distinct room architecture, procedural textures & fire VFX."""

    def __init__(self, base) -> None:
        self.base = base
        self.aabbs: list[AABB] = []
        self.ramps: list[Ramp] = []
        self.jump_pads: list[JumpPad] = []

        self.gate_nodes: dict[str, NodePath] = {}
        self.gate_aabbs: dict[str, AABB] = {}

        self.torch_positions: list[Vec3] = []
        self.torch_visuals: list[dict] = []
        self.nearest_torches: list[Vec3] = []
        self.torch_lights: list[tuple[PointLight, NodePath]] = []
        self.muzzle_light: PointLight | None = None
        self.muzzle_light_np: NodePath | None = None
        self.muzzle_flash_timer = 0.0

        self.animated_props: list[tuple[NodePath, str, float]] = []
        self.used_textures: set[str] = set()
        self.debris_count: int = 0

        self.amb_light: AmbientLight | None = None
        self.dir_light: DirectionalLight | None = None
        self.fog: Fog | None = None

        self.current_theme: dict = LEVEL_THEMES[0]
        self.ceil_heights: tuple[float, float, float] = (11.0, 11.5, 15.0)
        self.torch_light_color: tuple[float, float, float] = (1.65, 0.88, 0.38)
        self.flame_color: tuple[float, float, float] = (1.0, 0.40, 0.06)
        self.core_color: tuple[float, float, float] = (1.0, 0.92, 0.42)

        self.room_spawns: dict[str, list[Vec3]] = {"room1": [], "room2": [], "boss_pillars": []}
        self.barrel_spawns: dict[str, list[Vec3]] = {"room1": [], "room2": [], "boss": []}
        self.blood_chest_spawns: list[tuple[str, Vec3, str]] = []
        self.pickup_spots: dict[str, Vec3] = {
            "smg": Vec3(0.0, -25.5, 0.05),
            "rocket": Vec3(-15.5, 1.5, 0.05),
            "rail": Vec3(0.0, 10.5, 0.05),
        }
        self.spawn_points: list[Vec3] = []
        self.boss_spawn_pos = Vec3(0.0, 46.0, 0.05)
        self.portal_pos = Vec3(0.0, 59.0, 0.05)

        self.root: NodePath | None = None
        self.static_root: NodePath | None = None

        self.tex_lib = TextureLibrary()
        self.floor_tex = self.tex_lib.get("crypt_cobble")
        self.wall_tex = self.tex_lib.get("crypt_ashlar")
        self.pillar_tex = self.tex_lib.get("fluted_stone")
        self.boss_floor_tex = self.tex_lib.get("cathedral_crimson_tile")
        self.jumppad_tex = make_jumppad_texture(64)

        self._setup_lighting(base)
        self.load_level(1)

    def _tex(self, key: str):
        self.used_textures.add(key)
        return self.tex_lib.get(key)

    def _setup_lighting(self, base) -> None:
        base.setBackgroundColor(0.025, 0.02, 0.035, 1.0)
        # Keep OpenGL fixed-function pipeline on desktop (Linux Mesa/Wine Cg bug),
        # but enable Panda3D's GLSL ES shader generator on Android / OpenGL ES 2+ (pandagles2).
        pipe_type = base.pipe.getType().getName().lower() if getattr(base, "pipe", None) is not None else ""
        is_gles = sys.platform == "android" or hasattr(sys, "getandroidapilevel") or ("gles" in pipe_type)
        if is_gles:
            base.render.setShaderAuto()

        amb = AmbientLight("dungeon_ambient")
        amb.setColor(Vec4(0.30, 0.28, 0.33, 1.0))
        amb_np = base.render.attachNewNode(amb)
        base.render.setLight(amb_np)
        self.amb_light = amb

        key = DirectionalLight("dungeon_moon_fill")
        key.setColor(Vec4(0.38, 0.40, 0.52, 1.0))
        key_np = base.render.attachNewNode(key)
        key_np.setHpr(35, -65, 0)
        base.render.setLight(key_np)
        self.dir_light = key

        for i in range(6):
            pl = PointLight(f"torch_pl_{i}")
            pl.setColor(Vec4(1.60, 0.88, 0.38, 1.0))
            pl.setAttenuation(Vec3(1.0, 0.045, 0.008))
            pl_np = base.render.attachNewNode(pl)
            base.render.setLight(pl_np)
            self.torch_lights.append((pl, pl_np))

        ml = PointLight("muzzle_pl")
        ml.setColor(Vec4(0.0, 0.0, 0.0, 1.0))
        ml.setAttenuation(Vec3(1.0, 0.08, 0.02))
        ml_np = base.render.attachNewNode(ml)
        base.render.setLight(ml_np)
        self.muzzle_light = ml
        self.muzzle_light_np = ml_np

        fog = Fog("dungeon_fog")
        fog.setColor(0.025, 0.02, 0.035)
        fog.setExpDensity(0.0110)
        base.render.setFog(fog)
        self.fog = fog

    def trigger_muzzle_flash(self, pos: Vec3, color: tuple[float, float, float]) -> None:
        if self.muzzle_light is None or self.muzzle_light_np is None:
            return
        self.muzzle_light_np.setPos(pos)
        self.muzzle_light.setColor(Vec4(color[0] * 1.8, color[1] * 1.8, color[2] * 1.8, 1.0))
        self.muzzle_flash_timer = 0.07

    def update_lighting(self, player_pos: Vec3, dt: float, elapsed: float) -> None:
        if self.torch_visuals:
            for tv in self.torch_visuals:
                ph = tv["phase"]
                w1 = math.sin(elapsed * 8.5 + ph)
                w2 = math.cos(elapsed * 13.7 + ph * 1.3)
                w3 = math.sin(elapsed * 19.3 + ph * 0.7)

                flame_outer = tv["flame_outer"]
                if not flame_outer.isEmpty():
                    sz = 1.0 + 0.16 * w1 + 0.06 * w3
                    sxy = 1.0 - 0.06 * w1 + 0.04 * w2
                    flame_outer.setScale(sxy, sxy, sz)
                    flame_outer.setHpr(0.0, 5.5 * w2, 6.5 * w1)

                flame_inner = tv["flame_inner"]
                if not flame_inner.isEmpty():
                    isz = 1.0 + 0.14 * w2 + 0.07 * w3
                    isxy = 1.0 - 0.05 * w2
                    flame_inner.setScale(isxy, isxy, isz)
                    flame_inner.setHpr(0.0, 4.0 * w1, -4.5 * w2)

                lick_a = tv["flame_lick_a"]
                if not lick_a.isEmpty():
                    lick_a.setScale(0.95 + 0.1 * w1, 0.95 + 0.1 * w1, 0.98 + 0.30 * w2)
                    lick_a.setHpr(0.0, 12.0 * w1, 10.0 * w3)

                lick_b = tv["flame_lick_b"]
                if not lick_b.isEmpty():
                    lick_b.setScale(0.95 + 0.1 * w2, 0.95 + 0.1 * w2, 0.98 + 0.30 * (-w1))
                    lick_b.setHpr(0.0, -11.0 * w2, -11.0 * w1)

                halo = tv["flame_halo"]
                if not halo.isEmpty():
                    hs = 1.0 + 0.10 * w1 + 0.04 * w2
                    halo.setScale(hs)
                    halo.setAlphaScale(0.92 + 0.18 * w1 + 0.08 * w3)

                coals = tv["flame_coals"]
                if not coals.isEmpty():
                    glow = 0.94 + 0.12 * w2
                    fc = self.flame_color
                    coals.setColorScale(
                        fc[0] * glow,
                        max(0.08, fc[1] * 0.85) * glow,
                        max(0.04, fc[2] * 0.75) * glow,
                        1.0,
                    )

        for prop, kind, phase in self.animated_props:
            if prop.isEmpty():
                continue
            if kind == "astrolabe":
                prop.setH(elapsed * 22.0 + phase * 30.0)
                r2 = prop.find("*_r2")
                r3 = prop.find("*_r3")
                if not r2.isEmpty():
                    r2.setP(58.0 + elapsed * 36.0)
                if not r3.isEmpty():
                    r3.setR(62.0 - elapsed * 42.0)
            elif kind == "obelisk_shards":
                prop.setH(elapsed * 42.0 + phase * 45.0)
                prop.setZ(prop.getZ() + math.sin(elapsed * 2.4 + phase) * 0.0018)

        if self.torch_positions and self.torch_lights:
            nearest_tvs = sorted(
                self.torch_visuals,
                key=lambda tv: (tv["pos"].x - player_pos.x) ** 2 + (tv["pos"].y - player_pos.y) ** 2,
            )
            self.nearest_torches = [Vec3(tv["pos"]) for tv in nearest_tvs[:8]]
            tr, tg, tb = self.torch_light_color
            for idx, (pl, pl_np) in enumerate(self.torch_lights):
                tv = nearest_tvs[idx % len(nearest_tvs)]
                tp = tv["pos"]
                ph = tv["phase"]
                jx = 0.08 * math.sin(elapsed * 11.3 + ph)
                jy = 0.08 * math.cos(elapsed * 10.1 + ph * 1.4)
                jz = 0.10 * math.sin(elapsed * 14.5 + ph * 0.8)
                pl_np.setPos(tp.x + jx, tp.y + jy, tp.z + 1.72 + jz)
                flicker = 1.0 + 0.15 * math.sin(elapsed * 9.5 + ph) + 0.07 * math.cos(elapsed * 17.0 + ph * 1.2)
                pl.setColor(Vec4(tr * flicker, tg * flicker, tb * flicker, 1.0))

        if self.muzzle_flash_timer > 0.0:
            self.muzzle_flash_timer = max(0.0, self.muzzle_flash_timer - dt)
            if self.muzzle_flash_timer <= 0.0 and self.muzzle_light is not None:
                self.muzzle_light.setColor(Vec4(0.0, 0.0, 0.0, 1.0))

    def _add_block(
        self,
        name: str,
        cx: float,
        cy: float,
        cz_bottom: float,
        sx: float,
        sy: float,
        sz: float,
        tex=None,
        color: tuple[float, float, float, float] = (0.95, 0.94, 0.96, 1.0),
        trim_color: tuple[float, float, float, float] | None = None,
        tag: str = "wall",
        collide: bool = True,
        beveled: bool = False,
        top_tex=None,
        subdiv: int = 1,
    ) -> NodePath:
        parent = self.static_root if self.static_root is not None else self.root
        if beveled and sz >= 0.8:
            box = make_beveled_platform(
                name,
                sx,
                sy,
                sz,
                top_tex=top_tex or tex or self.floor_tex,
                side_tex=tex or self.wall_tex,
                trim_color=trim_color,
                color=color,
            )
            box.setPos(cx, cy, cz_bottom)
            box.reparentTo(parent)
        else:
            box = make_box(name, sx, sy, sz, color=color, uv_scale=0.22, subdiv=subdiv)
            box.setTexture(tex or self.wall_tex)
            box.setPos(cx, cy, cz_bottom + sz * 0.5)
            box.reparentTo(parent)
            if trim_color is not None:
                trim = make_box(f"{name}_trim", sx + 0.08, sy + 0.08, 0.16, color=trim_color, emissive=True)
                trim.setPos(cx, cy, cz_bottom + sz - 0.18)
                trim.reparentTo(parent)

        if collide:
            self.aabbs.append(
                AABB(
                    cx - sx * 0.5,
                    cx + sx * 0.5,
                    cy - sy * 0.5,
                    cy + sy * 0.5,
                    cz_bottom,
                    cz_bottom + sz,
                    tag=tag,
                )
            )
        return box

    def _add_ramp(
        self,
        name: str,
        min_x: float,
        max_x: float,
        min_y: float,
        max_y: float,
        z_low: float,
        z_high: float,
        axis: str,
        direction: int,
        tex=None,
    ) -> None:
        parent = self.static_root if self.static_root is not None else self.root
        ramp_np = make_ramp(
            name, min_x, max_x, min_y, max_y, z_low, z_high, axis, direction, color=(0.94, 0.92, 0.96, 1.0), uv_scale=0.24
        )
        ramp_np.setTexture(tex or self.floor_tex)
        ramp_np.reparentTo(parent)
        self.ramps.append(Ramp(min_x, max_x, min_y, max_y, z_low, z_high, axis, direction))

    def _add_column(
        self,
        name: str,
        cx: float,
        cy: float,
        radius: float,
        height: float,
        tex=None,
        trim_color: tuple[float, float, float, float] | None = None,
    ) -> None:
        parent = self.static_root if self.static_root is not None else self.root
        col_np = make_column(name, radius, height, tex=tex or self.pillar_tex, trim_color=trim_color)
        col_np.setPos(cx, cy, 0.0)
        col_np.reparentTo(parent)
        self.aabbs.append(
            AABB(
                cx - radius,
                cx + radius,
                cy - radius,
                cy + radius,
                0.0,
                height,
                tag="cover",
            )
        )

    def _add_broken_column(
        self,
        name: str,
        cx: float,
        cy: float,
        radius: float,
        intact_height: float,
        tex=None,
        seed: int = 1,
    ) -> None:
        parent = self.static_root if self.static_root is not None else self.root
        col_np = make_broken_column(name, radius, intact_height, tex=tex or self.pillar_tex, seed=seed)
        col_np.setPos(cx, cy, 0.0)
        col_np.reparentTo(parent)
        self.aabbs.append(
            AABB(
                cx - radius,
                cx + radius,
                cy - radius,
                cy + radius,
                0.0,
                intact_height,
                tag="cover",
            )
        )
        self.debris_count += 1

    def _add_rubble(self, name: str, x: float, y: float, z: float = 0.0, scale: float = 1.0, seed: int = 1, tex=None, accent_tex=None) -> None:
        parent = self.static_root if self.static_root is not None else self.root
        rp = make_rubble_pile(name, scale=scale, seed=seed, stone_tex=tex or self._tex("rubble_rock"), accent_tex=accent_tex)
        rp.setPos(x, y, z)
        rp.reparentTo(parent)
        self.debris_count += 1

    def _add_boulder(self, name: str, x: float, y: float, z: float = 0.0, radius: float = 0.65, seed: int = 1, tex=None) -> None:
        parent = self.static_root if self.static_root is not None else self.root
        b = make_rock_boulder(name, radius=radius, seed=seed, tex=tex or self._tex("rubble_rock"))
        b.setScale(1.2, 0.95, 0.72)
        b.setPos(x, y, z + radius * 0.38)
        b.setHpr((seed * 57) % 360, 12.0, 0.0)
        b.reparentTo(parent)
        self.debris_count += 1

    def _add_skulls(self, name: str, x: float, y: float, z: float = 0.0, seed: int = 1) -> None:
        parent = self.static_root if self.static_root is not None else self.root
        sk = make_skull_pile(name, seed=seed)
        sk.setPos(x, y, z)
        sk.setH((seed * 73) % 360)
        sk.reparentTo(parent)
        self.debris_count += 1

    def _add_chain(self, name: str, x: float, y: float, ceil_z: float, length: float = 4.2) -> None:
        parent = self.static_root if self.static_root is not None else self.root
        ch = make_iron_chain(name, length=length, link_count=max(5, int(length * 2)))
        ch.setPos(x, y, ceil_z)
        ch.reparentTo(parent)

    def _add_jump_pad(self, idx: int, x: float, y: float, launch_z: float, push_xy: Vec3) -> None:
        parent = self.static_root if self.static_root is not None else self.root
        pad = JumpPad(x=x, y=y, z=0.0, radius=1.65, launch_z=launch_z, push_xy=Vec3(push_xy))
        self.jump_pads.append(pad)

        stone_rim = make_cylinder(f"jpad_rim_{idx}", 1.85, 1.70, 0.16, segments=8, color=(0.45, 0.44, 0.50, 1.0))
        stone_rim.setTexture(self.pillar_tex)
        stone_rim.setPos(x, y, 0.08)
        stone_rim.reparentTo(parent)

        base_disc = make_cylinder(f"jpad_base_{idx}", 1.50, 1.38, 0.20, segments=22, color=(1.0, 1.0, 1.0, 1.0), emissive=True)
        base_disc.setTexture(self.jumppad_tex)
        base_disc.setPos(x, y, 0.10)
        base_disc.reparentTo(parent)

        halo = make_torus(f"jpad_ring_{idx}", 1.52, 0.14, major_seg=24, minor_seg=10, color=(1.0, 0.82, 0.18, 0.96))
        halo.setPos(x, y, 0.24)
        halo.reparentTo(parent)

    def _add_torch(self, idx: int, x: float, y: float, z: float = 0.0, style: str = "brazier", yaw: float = 0.0) -> None:
        fixture = make_torch_fixture(
            f"torch_{idx}",
            flame_color=self.flame_color,
            core_color=self.core_color,
            fire_tex_a=self.tex_lib.fire_flame_a,
            fire_tex_b=self.tex_lib.fire_flame_b,
            style=style,
        )
        fixture.setPos(x, y, z)
        if yaw:
            fixture.setH(yaw)
        fixture.reparentTo(self.root)
        pos = Vec3(x, y, z)
        self.torch_positions.append(pos)
        self.torch_visuals.append(
            {
                "pos": pos,
                "phase": idx * 1.37,
                "flame_outer": fixture.find("flame_outer"),
                "flame_inner": fixture.find("flame_inner"),
                "flame_lick_a": fixture.find("flame_lick_a"),
                "flame_lick_b": fixture.find("flame_lick_b"),
                "flame_halo": fixture.find("flame_halo"),
                "flame_coals": fixture.find("flame_coals"),
            }
        )

    def _add_gate(self, tag: str, cx: float, cy: float, width: float, height: float, color: tuple[float, float, float, float]) -> None:
        node = make_box(f"gate_{tag}", width, 0.7, height, color=color, emissive=True)
        node.setPos(cx, cy, height * 0.5)
        node.reparentTo(self.root)
        aabb = AABB(cx - width * 0.5, cx + width * 0.5, cy - 0.4, cy + 0.4, 0.0, height, tag=tag)
        self.gate_nodes[tag] = node
        self.gate_aabbs[tag] = aabb

    def open_gate(self, tag: str) -> None:
        aabb = self.gate_aabbs.get(tag)
        if aabb is not None and aabb in self.aabbs:
            self.aabbs.remove(aabb)
        node = self.gate_nodes.get(tag)
        if node is not None:
            node.hide()

    def close_boss_seal(self) -> None:
        aabb = self.gate_aabbs.get("boss_seal")
        if aabb is not None and aabb not in self.aabbs:
            self.aabbs.append(aabb)
        node = self.gate_nodes.get("boss_seal")
        if node is not None:
            node.show()

    def reset_gates(self) -> None:
        for tag in ("gate_1", "gate_2"):
            aabb = self.gate_aabbs.get(tag)
            if aabb is not None and aabb not in self.aabbs:
                self.aabbs.append(aabb)
            node = self.gate_nodes.get(tag)
            if node is not None:
                node.show()
        seal_aabb = self.gate_aabbs.get("boss_seal")
        if seal_aabb is not None and seal_aabb in self.aabbs:
            self.aabbs.remove(seal_aabb)
        seal_node = self.gate_nodes.get("boss_seal")
        if seal_node is not None:
            seal_node.hide()

    def load_level(self, floor_num: int) -> dict:
        """Tear down previous floor geometry and construct one of 6 unique handcrafted dungeon levels."""
        theme = LEVEL_THEMES[(floor_num - 1) % len(LEVEL_THEMES)]
        self.current_theme = theme
        self.ceil_heights = theme["ceil_heights"]
        self.torch_light_color = theme["torch_light"]
        self.flame_color = theme["flame"]
        self.core_color = theme["core"]

        self.used_textures.clear()
        self.debris_count = 0
        self.animated_props.clear()
        self.blood_chest_spawns.clear()

        self.floor_tex = self._tex(theme["r1_floor"])
        self.wall_tex = self._tex(theme["r1_wall"])
        self.pillar_tex = self._tex(theme["pillar_tex"])
        self.boss_floor_tex = self._tex(theme["r3_floor"])

        if self.root is not None:
            self.root.removeNode()
        self.root = NodePath("dungeon_root")
        self.root.reparentTo(self.base.render)

        self.static_root = NodePath("dungeon_static")
        self.static_root.reparentTo(self.root)

        self.aabbs.clear()
        self.ramps.clear()
        self.jump_pads.clear()
        self.gate_nodes.clear()
        self.gate_aabbs.clear()
        self.torch_positions.clear()
        self.torch_visuals.clear()
        self.nearest_torches.clear()

        bg = theme["bg"]
        self.base.setBackgroundColor(bg[0], bg[1], bg[2], 1.0)
        if self.amb_light is not None:
            a = theme["ambient"]
            self.amb_light.setColor(Vec4(a[0], a[1], a[2], 1.0))
        if self.dir_light is not None:
            dl = theme["dir_light"]
            self.dir_light.setColor(Vec4(dl[0], dl[1], dl[2], 1.0))
        if self.fog is not None:
            self.fog.setColor(bg[0], bg[1], bg[2])

        self._build_outer_shell(theme)
        level_id = theme["id"]
        if level_id == 1:
            self._build_level_1(theme)
        elif level_id == 2:
            self._build_level_2(theme)
        elif level_id == 3:
            self._build_level_3(theme)
        elif level_id == 4:
            self._build_level_4(theme)
        elif level_id == 5:
            self._build_level_5(theme)
        else:
            self._build_level_6(theme)

        if self.static_root is not None:
            self.static_root.flattenStrong()

        self.spawn_points = self.room_spawns["room1"]
        self.reset_gates()
        return theme

    def _build_outer_shell(self, theme: dict) -> None:
        c1, c2, c3 = theme["ceil_heights"]
        ft = theme["floor_tint"]
        wt = theme["wall_tint"]
        bft = theme["boss_floor_tint"]
        trim = theme["trim"]

        r1_floor_tex = self._tex(theme["r1_floor"])
        r2_floor_tex = self._tex(theme["r2_floor"])
        r3_floor_tex = self._tex(theme["r3_floor"])
        r1_wall_tex = self._tex(theme["r1_wall"])
        r2_wall_tex = self._tex(theme["r2_wall"])
        r3_wall_tex = self._tex(theme["r3_wall"])
        ceil_tex = self._tex(theme["ceil_tex"])
        trim_tex = self._tex(theme["pillar_tex"])

        f1 = make_box("floor_crypt", 34.0, 36.0, 1.0, color=ft, uv_scale=0.26, subdiv=8)
        f1.setTexture(r1_floor_tex)
        f1.setPos(0.0, -39.0, -0.5)
        f1.reparentTo(self.static_root)

        f2 = make_box("floor_hall", 42.0, 36.0, 1.0, color=ft, uv_scale=0.25, subdiv=8)
        f2.setTexture(r2_floor_tex)
        f2.setPos(0.0, -4.0, -0.5)
        f2.reparentTo(self.static_root)

        f3 = make_box("floor_boss", 54.0, 54.0, 1.0, color=bft, uv_scale=0.24, subdiv=8)
        f3.setTexture(r3_floor_tex)
        f3.setPos(0.0, 40.0, -0.5)
        f3.reparentTo(self.static_root)

        self._add_block("ceil_1", 0.0, -39.0, c1, 36.0, 36.0, 1.0, tex=ceil_tex, color=wt, tag="ceiling", subdiv=4)
        self._add_block("ceil_2", 0.0, -4.0, c2, 44.0, 36.0, 1.0, tex=ceil_tex, color=wt, tag="ceiling", subdiv=4)
        self._add_block("ceil_3", 0.0, 40.0, c3, 56.0, 54.0, 1.0, tex=ceil_tex, color=wt, tag="ceiling", subdiv=4)

        # Room 1 walls + carved stone baseboard plinths
        self._add_block("r1_south", 0.0, -57.0, 0.0, 36.0, 2.0, c1 + 0.5, tex=r1_wall_tex, color=wt, tag="wall", subdiv=6)
        self._add_block("r1_west", -17.0, -39.0, 0.0, 2.0, 36.0, c1 + 0.5, tex=r1_wall_tex, color=wt, tag="wall", subdiv=6)
        self._add_block("r1_east", 17.0, -39.0, 0.0, 2.0, 36.0, c1 + 0.5, tex=r1_wall_tex, color=wt, tag="wall", subdiv=6)
        self._add_block("r1_base_w", -15.85, -39.0, 0.0, 0.45, 34.0, 0.65, tex=trim_tex, color=wt, collide=False)
        self._add_block("r1_base_e", 15.85, -39.0, 0.0, 0.45, 34.0, 0.65, tex=trim_tex, color=wt, collide=False)

        # Gate 1 wall + sculpted gothic arch
        self._add_block("arch1_w", -13.5, -22.0, 0.0, 17.0, 2.0, max(c1, c2) + 0.5, tex=r1_wall_tex, color=wt, tag="wall", subdiv=4)
        self._add_block("arch1_e", 13.5, -22.0, 0.0, 17.0, 2.0, max(c1, c2) + 0.5, tex=r1_wall_tex, color=wt, tag="wall", subdiv=4)
        self._add_block("arch1_top", 0.0, -22.0, 7.5, 10.0, 2.0, max(c1, c2) - 7.0, tex=r1_wall_tex, color=wt, tag="wall")
        arch1 = make_gothic_arch("gothic_arch_1", 10.0, 7.6, 2.0, tex=trim_tex, trim_tex=r2_wall_tex, trim_color=trim)
        arch1.setPos(0.0, -22.0, 0.0)
        arch1.reparentTo(self.static_root)
        self._add_gate("gate_1", 0.0, -22.0, 10.0, 7.5, theme["gate_1_color"])

        # Room 2 walls + carved stone baseboards
        self._add_block("r2_west", -21.0, -4.0, 0.0, 2.0, 36.0, c2 + 0.5, tex=r2_wall_tex, color=wt, tag="wall", subdiv=6)
        self._add_block("r2_east", 21.0, -4.0, 0.0, 2.0, 36.0, c2 + 0.5, tex=r2_wall_tex, color=wt, tag="wall", subdiv=6)
        self._add_block("r2_base_w", -19.85, -4.0, 0.0, 0.45, 34.0, 0.72, tex=trim_tex, color=wt, collide=False)
        self._add_block("r2_base_e", 19.85, -4.0, 0.0, 0.45, 34.0, 0.72, tex=trim_tex, color=wt, collide=False)

        # Gate 2 wall + sculpted gothic arch
        self._add_block("arch2_w", -17.0, 14.0, 0.0, 22.0, 2.0, c3 + 0.5, tex=r2_wall_tex, color=wt, tag="wall", subdiv=4)
        self._add_block("arch2_e", 17.0, 14.0, 0.0, 22.0, 2.0, c3 + 0.5, tex=r2_wall_tex, color=wt, tag="wall", subdiv=4)
        self._add_block("arch2_top", 0.0, 14.0, 8.5, 12.0, 2.0, c3 - 8.0, tex=r2_wall_tex, color=wt, tag="wall")
        arch2 = make_gothic_arch("gothic_arch_2", 12.0, 8.6, 2.0, tex=trim_tex, trim_tex=r3_wall_tex, trim_color=trim)
        arch2.setPos(0.0, 14.0, 0.0)
        arch2.reparentTo(self.static_root)
        self._add_gate("gate_2", 0.0, 14.0, 12.0, 8.5, theme["gate_2_color"])
        self._add_gate("boss_seal", 0.0, 14.0, 12.0, 8.5, (0.95, 0.12, 0.35, 0.72))

        # Room 3 walls + baseboards
        self._add_block("r3_west", -27.0, 40.0, 0.0, 2.0, 54.0, c3 + 0.5, tex=r3_wall_tex, color=wt, tag="wall", subdiv=6)
        self._add_block("r3_east", 27.0, 40.0, 0.0, 2.0, 54.0, c3 + 0.5, tex=r3_wall_tex, color=wt, tag="wall", subdiv=6)
        self._add_block("r3_north", 0.0, 67.0, 0.0, 56.0, 2.0, c3 + 0.5, tex=r3_wall_tex, color=wt, tag="wall", subdiv=6)
        self._add_block("r3_base_w", -25.85, 40.0, 0.0, 0.5, 52.0, 0.85, tex=trim_tex, color=wt, collide=False)
        self._add_block("r3_base_e", 25.85, 40.0, 0.0, 0.5, 52.0, 0.85, tex=trim_tex, color=wt, collide=False)

        # Overhead curved vaulted stone ribs across all 3 rooms
        for idx, ry in enumerate((-48.0, -34.0)):
            rib1 = make_ceiling_rib(f"r1_rib_{idx}", 32.0, c1 - 2.6, 2.4, thickness=0.85, tex=trim_tex)
            rib1.setPos(0.0, ry, 0.0)
            rib1.reparentTo(self.static_root)
        for idx, ry in enumerate((-13.0, 4.0)):
            rib2 = make_ceiling_rib(f"r2_rib_{idx}", 40.0, c2 - 2.8, 2.6, thickness=0.95, tex=trim_tex)
            rib2.setPos(0.0, ry, 0.0)
            rib2.reparentTo(self.static_root)
        for idx, ry in enumerate((25.0, 40.0, 55.0)):
            rib3 = make_ceiling_rib(f"r3_rib_{idx}", 52.0, c3 - 3.4, 3.2, thickness=1.1, tex=trim_tex)
            rib3.setPos(0.0, ry, 0.0)
            rib3.reparentTo(self.static_root)

        # Stepped octagonal Boss Dais with glowing arcane rune sigil
        dais_stone = make_cylinder("boss_dais_stone", 4.3, 4.0, 0.08, segments=8, color=(0.55, 0.54, 0.60, 1.0))
        dais_stone.setTexture(trim_tex)
        dais_stone.setPos(self.boss_spawn_pos.x, self.boss_spawn_pos.y, 0.04)
        dais_stone.reparentTo(self.static_root)

        sigil = make_decal_quad("boss_dais_sigil", 7.4, self.tex_lib.rune_circle, color=theme["dais_color"], additive=True)
        sigil.setPos(self.boss_spawn_pos.x, self.boss_spawn_pos.y, 0.09)
        sigil.reparentTo(self.static_root)

        dais_ring = make_ring("boss_dais_ring", 3.3, 3.8, segments=32, color=theme["dais_color"])
        dais_ring.setPos(self.boss_spawn_pos.x, self.boss_spawn_pos.y, 0.10)
        dais_ring.reparentTo(self.static_root)

    def _add_standard_torches(self, balcony_raise: bool = False, extra_sconces: bool = True) -> None:
        torch_coords = [
            (-13.5, -52.0, "brazier", 0.0), (13.5, -52.0, "brazier", 0.0),
            (-13.5, -26.0, "brazier", 0.0), (13.5, -26.0, "brazier", 0.0),
            (-17.5, -18.0, "brazier", 0.0), (17.5, -18.0, "brazier", 0.0),
            (-17.5, 10.0, "brazier", 0.0), (17.5, 10.0, "brazier", 0.0),
            (-23.0, 20.0, "brazier", 0.0), (23.0, 20.0, "brazier", 0.0),
            (-23.0, 40.0, "brazier", 0.0), (23.0, 40.0, "brazier", 0.0),
            (-23.0, 61.0, "brazier", 0.0), (23.0, 61.0, "brazier", 0.0),
        ]
        if extra_sconces:
            torch_coords.extend([
                (-15.5, -39.0, "sconce", -90.0), (15.5, -39.0, "sconce", 90.0),
                (-19.5, -4.0, "sconce", -90.0), (19.5, -4.0, "sconce", 90.0),
            ])
        for idx, (tx, ty, style, yaw) in enumerate(torch_coords):
            tz = 4.5 if (balcony_raise and abs(tx) > 20.0 and abs(ty - 40.0) < 2.0) else (2.4 if style == "sconce" else 0.0)
            self._add_torch(idx, tx, ty, tz, style=style, yaw=yaw)

    def _build_level_1(self, theme: dict) -> None:
        """Floor 1: The Ultra Crypt — Cobble crypt, shattered column, sarcophagi, mossy hall & crimson sanctum."""
        c1, c2, c3 = theme["ceil_heights"]
        trim = theme["trim"]
        r1_accent = self._tex(theme["r1_accent"])
        r2_wall = self._tex(theme["r2_wall"])
        r3_wall = self._tex(theme["r3_wall"])
        rubble_tex = self._tex(theme["debris_tex"])

        # Room 1: Tattered crimson carpet aisle + 3 intact columns + 1 broken column + 2 sarcophagi + rubble/skulls
        carpet = make_box("r1_carpet", 4.2, 30.0, 0.04, color=(0.95, 0.90, 0.92, 1.0), uv_scale=0.32)
        carpet.setTexture(r1_accent)
        carpet.setPos(0.0, -39.0, 0.02)
        carpet.reparentTo(self.static_root)

        for idx, (px, py) in enumerate([(-8.5, -43.0), (8.5, -43.0), (-8.5, -31.0)]):
            self._add_column(f"r1_pillar_{idx}", px, py, 1.5, c1, trim_color=trim)
        self._add_broken_column("r1_pillar_broken", 8.5, -31.0, 1.5, 4.4, tex=self.pillar_tex, seed=7)

        for idx, (sx, sy) in enumerate([(-5.2, -37.0), (5.2, -37.0)]):
            sar = make_sarcophagus(f"r1_sarc_{idx}", r2_wall, self.pillar_tex, accent_color=trim)
            sar.setPos(sx, sy, 0.0)
            sar.reparentTo(self.static_root)
            self.aabbs.append(AABB(sx - 1.2, sx + 1.2, sy - 2.0, sy + 2.0, 0.0, 1.85, tag="cover"))
            self.debris_count += 1

        for idx, (rx, ry, sc) in enumerate([(-13.8, -46.0, 1.2), (13.8, -34.0, 1.3), (-14.0, -28.5, 1.0), (10.5, -49.5, 1.1)]):
            self._add_rubble(f"r1_rub_{idx}", rx, ry, scale=sc, seed=10 + idx, tex=rubble_tex)
        for idx, (kx, ky) in enumerate([(-14.5, -52.5), (14.5, -52.5), (-14.5, -33.0), (14.2, -26.5)]):
            self._add_skulls(f"r1_sk_{idx}", kx, ky, seed=20 + idx)

        # Room 2: Mossy Brick Hall of Pillars — beveled central dais, ramps, chains & mossy rubble
        self._add_block("r2_dais", 0.0, -4.0, 0.0, 10.0, 10.0, 2.5, tex=r2_wall, top_tex=self._tex(theme["r2_floor"]), trim_color=trim, tag="platform", beveled=True)
        self._add_ramp("r2_ramp_s", -3.0, 3.0, -16.0, -9.0, 0.0, 2.5, axis="y", direction=+1, tex=self._tex(theme["r2_floor"]))
        self._add_ramp("r2_ramp_n", -3.0, 3.0, 1.0, 8.0, 0.0, 2.5, axis="y", direction=-1, tex=self._tex(theme["r2_floor"]))
        for idx, (px, py) in enumerate([(-12.5, -13.0), (12.5, -13.0), (-12.5, 5.0), (12.5, 5.0)]):
            self._add_column(f"r2_pillar_{idx}", px, py, 1.7, c2, trim_color=trim)
            self._add_chain(f"r2_ch_{idx}", px * 0.72, py, c2, length=3.8)
        for idx, (rx, ry) in enumerate([(-18.0, -16.0), (18.0, -16.0), (-18.0, 9.0), (18.0, 9.0)]):
            self._add_rubble(f"r2_rub_{idx}", rx, ry, scale=1.25, seed=30 + idx, tex=rubble_tex, accent_tex=r2_wall)
        self._add_jump_pad(0, -10.5, -4.0, 17.5, Vec3(6.5, 0.0, 0.0))
        self._add_jump_pad(1, 10.5, -4.0, 17.5, Vec3(-6.5, 0.0, 0.0))

        # Room 3: Crimson Sanctum — colossal pillars, beveled battlements, chains & battle debris
        boss_pillars = [Vec3(-13.5, 30.0, 0.05), Vec3(13.5, 30.0, 0.05), Vec3(-13.5, 50.0, 0.05), Vec3(13.5, 50.0, 0.05)]
        for idx, p in enumerate(boss_pillars):
            self._add_column(f"r3_pillar_{idx}", p.x, p.y, 2.0, c3, trim_color=trim)
            self._add_rubble(f"r3_prub_{idx}", p.x + (2.1 if p.x < 0 else -2.1), p.y, scale=0.95, seed=40 + idx, tex=rubble_tex)
        self._add_block("r3_balcony_e", 22.5, 40.0, 3.5, 6.5, 16.0, 1.0, tex=r3_wall, top_tex=self._tex(theme["r3_floor"]), trim_color=trim, tag="platform", beveled=True)
        self._add_block("r3_balcony_w", -22.5, 40.0, 3.5, 6.5, 16.0, 1.0, tex=r3_wall, top_tex=self._tex(theme["r3_floor"]), trim_color=trim, tag="platform", beveled=True)
        for idx, (cx, cy) in enumerate([(-19.0, 26.0), (19.0, 26.0), (-19.0, 54.0), (19.0, 54.0)]):
            self._add_chain(f"r3_ch_{idx}", cx, cy, c3, length=5.2)
            self._add_skulls(f"r3_sk_{idx}", cx * 1.15, cy, seed=50 + idx)
        self._add_jump_pad(2, 15.0, 40.0, 19.5, Vec3(6.8, 0.0, 0.0))
        self._add_jump_pad(3, -15.0, 40.0, 19.5, Vec3(-6.8, 0.0, 0.0))
        self._add_jump_pad(4, 0.0, 22.0, 18.5, Vec3(0.0, 8.5, 0.0))
        self._add_jump_pad(5, 0.0, 58.0, 18.5, Vec3(0.0, -8.5, 0.0))

        self._add_standard_torches(balcony_raise=True, extra_sconces=True)
        self.room_spawns = {
            "room1": [
                Vec3(-11.5, -30.0, 0.05), Vec3(11.5, -30.0, 0.05),
                Vec3(-11.5, -38.0, 0.05), Vec3(11.5, -38.0, 0.05),
                Vec3(0.0, -28.0, 0.05), Vec3(0.0, -34.0, 0.05),
            ],
            "room2": [
                Vec3(-15.5, -14.0, 0.05), Vec3(15.5, -14.0, 0.05),
                Vec3(-15.5, 6.0, 0.05), Vec3(15.5, 6.0, 0.05),
                Vec3(0.0, -4.0, 2.55), Vec3(-7.0, 10.0, 0.05), Vec3(7.0, 10.0, 0.05),
            ],
            "boss_pillars": boss_pillars,
        }
        self.barrel_spawns = {
            "room1": [Vec3(-6.5, -33.5, 0.0), Vec3(6.5, -33.5, 0.0), Vec3(0.0, -40.5, 0.0)],
            "room2": [Vec3(-9.0, -12.0, 0.0), Vec3(9.0, -12.0, 0.0), Vec3(-9.0, 4.0, 0.0), Vec3(9.0, 4.0, 0.0)],
            "boss": [Vec3(-10.0, 34.0, 0.0), Vec3(10.0, 34.0, 0.0), Vec3(-10.0, 46.0, 0.0), Vec3(10.0, 46.0, 0.0)],
        }
        self.pickup_spots = {
            "smg": Vec3(0.0, -25.5, 0.05),
            "rocket": Vec3(-15.5, 1.5, 0.05),
            "rail": Vec3(0.0, 10.5, 0.05),
        }

    def _build_level_2(self, theme: dict) -> None:
        """Floor 2: Obsidian Catacombs — Bone niches, central bastion, elevated slate catwalks & arcane ossuary."""
        c1, c2, c3 = theme["ceil_heights"]
        trim = theme["trim"]
        bone_tex = self._tex(theme["r1_wall"])
        slate_tex = self._tex(theme["r1_floor"])
        obs_tex = self._tex(theme["r2_floor"])
        void_tex = self._tex(theme["r3_accent"])
        rubble_tex = self._tex(theme["debris_tex"])

        # Room 1: Bone Antechamber — central bastion + 4 basalt columns + skull shrines + cracked coffins
        self._add_block("r1_wall_c", 0.0, -37.0, 0.0, 6.2, 2.4, 3.2, tex=bone_tex, top_tex=obs_tex, trim_color=trim, tag="cover", beveled=True)
        for idx, (px, py) in enumerate([(-9.5, -45.0), (9.5, -45.0), (-9.5, -29.0)]):
            self._add_column(f"r1_p_{idx}", px, py, 1.4, c1, trim_color=trim)
        self._add_broken_column("r1_p_brk", 9.5, -29.0, 1.4, 3.8, tex=self.pillar_tex, seed=18)
        for idx, (sx, sy) in enumerate([(-13.2, -37.0), (13.2, -37.0)]):
            sar = make_sarcophagus(f"r2_sar_{idx}", bone_tex, slate_tex, accent_color=trim)
            sar.setPos(sx, sy, 0.0)
            sar.reparentTo(self.static_root)
            self._add_skulls(f"r2_sk_{idx}", sx, sy - 2.6, seed=60 + idx)
        for idx, (rx, ry) in enumerate([(-14.0, -49.0), (14.0, -49.0), (-14.0, -25.0), (14.0, -25.0)]):
            self._add_rubble(f"r2_rub_{idx}", rx, ry, scale=1.15, seed=70 + idx, tex=rubble_tex)
        self._add_jump_pad(0, 0.0, -42.5, 16.0, Vec3(0.0, 6.0, 0.0))

        # Room 2: Catwalk Chasm — obsidian hex floor, elevated slate catwalks + skybridge, chasm piers & boulder falls
        self._add_block("r2_cat_w", -13.5, -4.0, 2.5, 6.0, 24.0, 0.9, tex=bone_tex, top_tex=slate_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_block("r2_cat_e", 13.5, -4.0, 2.5, 6.0, 24.0, 0.9, tex=bone_tex, top_tex=slate_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_block("r2_bridge", 0.0, -4.0, 2.5, 21.0, 4.4, 0.9, tex=obs_tex, top_tex=slate_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_ramp("r2_ramp_sw", -16.0, -11.0, -20.5, -16.0, 0.0, 3.4, axis="y", direction=+1, tex=slate_tex)
        self._add_ramp("r2_ramp_ne", 11.0, 16.0, 8.0, 12.5, 0.0, 3.4, axis="y", direction=-1, tex=slate_tex)
        self._add_column("r2_col_n", 0.0, 5.5, 1.6, c2, trim_color=trim)
        self._add_column("r2_col_s", 0.0, -13.5, 1.6, c2, trim_color=trim)
        for idx, (bx, by) in enumerate([(-18.0, -10.0), (18.0, 2.0), (-7.0, -18.0), (7.0, 10.0)]):
            self._add_boulder(f"r2_bld_{idx}", bx, by, radius=0.85, seed=80 + idx, tex=obs_tex)
            self._add_chain(f"r2_ch_{idx}", bx * 0.75, by, c2, length=4.5)
        self._add_jump_pad(1, -6.5, -12.0, 18.0, Vec3(0.0, 7.0, 0.0))
        self._add_jump_pad(2, 6.5, 4.0, 18.0, Vec3(0.0, -7.0, 0.0))

        # Room 3: Arcane Ossuary — void-marble inlays, elevated ossuary galleries, bone piles & obsidian boulders
        boss_pillars = [Vec3(-14.0, 28.0, 0.05), Vec3(14.0, 28.0, 0.05), Vec3(-14.0, 52.0, 0.05), Vec3(14.0, 52.0, 0.05)]
        for idx, p in enumerate(boss_pillars):
            self._add_column(f"r3_pillar_{idx}", p.x, p.y, 1.9, c3, trim_color=trim)
            self._add_skulls(f"r3_sk_{idx}", p.x + (2.0 if p.x < 0 else -2.0), p.y, seed=90 + idx)
        self._add_block("r3_ossuary_w", -20.0, 40.0, 3.0, 5.5, 22.0, 0.9, tex=bone_tex, top_tex=void_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_block("r3_ossuary_e", 20.0, 40.0, 3.0, 5.5, 22.0, 0.9, tex=bone_tex, top_tex=void_tex, trim_color=trim, tag="platform", beveled=True)
        for idx, (rx, ry) in enumerate([(-23.0, 24.0), (23.0, 24.0), (-23.0, 56.0), (23.0, 56.0)]):
            self._add_rubble(f"r3_rub_{idx}", rx, ry, scale=1.3, seed=100 + idx, tex=obs_tex)
        self._add_jump_pad(3, -10.0, 40.0, 19.0, Vec3(-8.5, 0.0, 0.0))
        self._add_jump_pad(4, 10.0, 40.0, 19.0, Vec3(8.5, 0.0, 0.0))
        self._add_jump_pad(5, 0.0, 21.0, 18.0, Vec3(0.0, 9.0, 0.0))

        self._add_standard_torches(balcony_raise=False, extra_sconces=True)
        self.room_spawns = {
            "room1": [
                Vec3(-12.5, -31.0, 0.05), Vec3(12.5, -31.0, 0.05),
                Vec3(-12.5, -39.0, 0.05), Vec3(12.5, -39.0, 0.05),
                Vec3(-5.0, -28.0, 0.05), Vec3(5.0, -28.0, 0.05),
            ],
            "room2": [
                Vec3(-13.5, -4.0, 3.45), Vec3(13.5, -4.0, 3.45), Vec3(0.0, -4.0, 3.45),
                Vec3(-6.0, -13.0, 0.05), Vec3(6.0, -13.0, 0.05),
                Vec3(-6.0, 5.0, 0.05), Vec3(6.0, 5.0, 0.05),
            ],
            "boss_pillars": boss_pillars,
        }
        self.barrel_spawns = {
            "room1": [Vec3(-6.5, -32.0, 0.0), Vec3(6.5, -32.0, 0.0), Vec3(0.0, -41.5, 0.0)],
            "room2": [Vec3(-8.0, -9.5, 0.0), Vec3(8.0, -9.5, 0.0), Vec3(-8.0, 1.5, 0.0), Vec3(8.0, 1.5, 0.0)],
            "boss": [Vec3(-9.5, 33.0, 0.0), Vec3(9.5, 33.0, 0.0), Vec3(-9.5, 48.0, 0.0), Vec3(9.5, 48.0, 0.0)],
        }
        self.pickup_spots = {"smg": Vec3(0.0, -25.5, 0.05), "rocket": Vec3(-13.5, -4.0, 3.45), "rail": Vec3(0.0, 10.5, 0.05)}

    def _build_level_3(self, theme: dict) -> None:
        """Floor 3: Molten Foundry — Magma channels, iron anvils, central crucible vat & roaring kiln."""
        c1, c2, c3 = theme["ceil_heights"]
        trim = theme["trim"]
        grate_tex = self._tex(theme["r1_floor"])
        slag_tex = self._tex(theme["r1_wall"])
        plate_tex = self._tex(theme["r2_wall"])
        lava_tex = self._tex(theme["r1_accent"])

        # Room 1: Slag Entry — magma channels with stone curbs, 4 anvil bunkers + sculpted iron anvils + slag debris
        for idx, (px, py) in enumerate([(-6.5, -41.0), (6.5, -41.0), (-6.5, -32.0), (6.5, -32.0)]):
            self._add_block(f"r1_anvil_{idx}", px, py, 0.0, 2.8, 2.8, 2.4, tex=plate_tex, top_tex=grate_tex, trim_color=trim, tag="cover", beveled=True)
            if idx % 2 == 0:
                anvil = make_forge_anvil(f"r1_f_anvil_{idx}", tex=plate_tex)
                anvil.setPos(px, py, 2.4)
                anvil.reparentTo(self.static_root)
                self.debris_count += 1
        for sx in (-12.5, 12.5):
            channel = make_box("lava_strip", 2.0, 28.0, 0.08, color=(1.0, 0.92, 0.85, 1.0), emissive=True, uv_scale=0.32)
            channel.setTexture(lava_tex)
            channel.setPos(sx, -39.0, 0.04)
            channel.reparentTo(self.static_root)
            for cx_off in (-1.15, 1.15):
                self._add_block("lava_curb", sx + cx_off, -39.0, 0.0, 0.35, 28.2, 0.24, tex=slag_tex, collide=False)
        for idx, (rx, ry) in enumerate([(-14.8, -48.0), (14.8, -48.0), (-14.8, -28.0), (14.8, -28.0)]):
            self._add_rubble(f"r1_slag_{idx}", rx, ry, scale=1.2, seed=110 + idx, tex=slag_tex)

        # Room 2: Crucible Floor — twin smelter decks, central glowing Crucible Vat, gantry chains & volcanic boulders
        self._add_block("r2_smelt_w", -11.0, -4.0, 0.0, 7.0, 16.0, 2.8, tex=plate_tex, top_tex=grate_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_block("r2_smelt_e", 11.0, -4.0, 0.0, 7.0, 16.0, 2.8, tex=plate_tex, top_tex=grate_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_ramp("r2_ramp_w", -14.0, -8.0, -18.0, -12.0, 0.0, 2.8, axis="y", direction=+1, tex=grate_tex)
        self._add_ramp("r2_ramp_e", 8.0, 14.0, 4.0, 10.0, 0.0, 2.8, axis="y", direction=-1, tex=grate_tex)
        self._add_block("r2_anvil_c", 0.0, -4.0, 0.0, 4.6, 4.6, 0.6, tex=slag_tex, top_tex=plate_tex, trim_color=trim, tag="cover", beveled=True)
        vat = make_crucible_vat("r2_crucible", tex=plate_tex, lava_tex=lava_tex)
        vat.setPos(0.0, -4.0, 0.6)
        vat.reparentTo(self.static_root)
        self.aabbs.append(AABB(-2.4, 2.4, -6.4, -1.6, 0.0, 2.35, tag="cover"))
        for idx, (cx, cy) in enumerate([(-5.0, -15.0), (5.0, -15.0), (-5.0, 7.0), (5.0, 7.0)]):
            self._add_chain(f"r2_chain_{idx}", cx, cy, c2, length=5.0)
            self._add_boulder(f"r2_slagb_{idx}", cx * 3.4, cy, radius=0.78, seed=120 + idx, tex=slag_tex)
        self._add_jump_pad(0, 0.0, -12.0, 19.0, Vec3(0.0, 8.0, 0.0))
        self._add_jump_pad(1, 0.0, 4.0, 19.0, Vec3(0.0, -8.0, 0.0))

        # Room 3: Infernal Kiln — perimeter magma troughs, heavy chimney columns, furnace decks & scorched rubble
        boss_pillars = [Vec3(-13.0, 29.0, 0.05), Vec3(13.0, 29.0, 0.05), Vec3(-13.0, 51.0, 0.05), Vec3(13.0, 51.0, 0.05)]
        for idx, p in enumerate(boss_pillars):
            self._add_column(f"r3_pillar_{idx}", p.x, p.y, 2.1, c3, tex=plate_tex, trim_color=trim)
            self._add_rubble(f"r3_rub_{idx}", p.x + (2.3 if p.x < 0 else -2.3), p.y, scale=1.1, seed=130 + idx, tex=slag_tex)
        for sx in (-21.5, 21.5):
            pit = make_box("r3_magma_pit", 4.5, 44.0, 0.08, color=(1.0, 0.92, 0.85, 1.0), emissive=True, uv_scale=0.28)
            pit.setTexture(lava_tex)
            pit.setPos(sx, 40.0, 0.04)
            pit.reparentTo(self.static_root)
        self._add_block("r3_furnace_w", -21.5, 40.0, 4.0, 7.0, 18.0, 1.0, tex=slag_tex, top_tex=grate_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_block("r3_furnace_e", 21.5, 40.0, 4.0, 7.0, 18.0, 1.0, tex=slag_tex, top_tex=grate_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_jump_pad(2, -13.0, 40.0, 20.5, Vec3(-8.0, 0.0, 0.0))
        self._add_jump_pad(3, 13.0, 40.0, 20.5, Vec3(8.0, 0.0, 0.0))
        self._add_jump_pad(4, 0.0, 22.0, 19.5, Vec3(0.0, 9.0, 0.0))
        self._add_jump_pad(5, 0.0, 57.5, 19.5, Vec3(0.0, -9.0, 0.0))

        self._add_standard_torches(balcony_raise=False, extra_sconces=True)
        self.room_spawns = {
            "room1": [
                Vec3(-10.5, -30.0, 0.05), Vec3(10.5, -30.0, 0.05),
                Vec3(-10.5, -38.0, 0.05), Vec3(10.5, -38.0, 0.05),
                Vec3(0.0, -34.0, 0.05), Vec3(0.0, -27.5, 0.05),
            ],
            "room2": [
                Vec3(-11.0, -4.0, 2.85), Vec3(11.0, -4.0, 2.85),
                Vec3(-16.5, -14.0, 0.05), Vec3(16.5, -14.0, 0.05),
                Vec3(-16.5, 6.0, 0.05), Vec3(16.5, 6.0, 0.05),
                Vec3(0.0, 8.0, 0.05),
            ],
            "boss_pillars": boss_pillars,
        }
        self.barrel_spawns = {
            "room1": [Vec3(-3.0, -36.5, 0.0), Vec3(3.0, -36.5, 0.0), Vec3(0.0, -30.0, 0.0)],
            "room2": [Vec3(-4.5, -11.0, 0.0), Vec3(4.5, -11.0, 0.0), Vec3(-4.5, 3.0, 0.0), Vec3(4.5, 3.0, 0.0)],
            "boss": [Vec3(-9.0, 34.5, 0.0), Vec3(9.0, 34.5, 0.0), Vec3(-9.0, 47.0, 0.0), Vec3(9.0, 47.0, 0.0)],
        }
        self.pickup_spots = {"smg": Vec3(0.0, -25.5, 0.05), "rocket": Vec3(-11.0, -4.0, 2.85), "rail": Vec3(0.0, 10.5, 0.05)}

    def _build_level_4(self, theme: dict) -> None:
        """Floor 4: Abyssal Citadel — Void obelisks with floating shards, ascending ziggurat tiers & 6-monolith throne."""
        c1, c2, c3 = theme["ceil_heights"]
        trim = theme["trim"]
        void_tex = self._tex(theme["r1_floor"])
        basalt_tex = self._tex(theme["r1_wall"])
        obs_tex = self._tex(theme["r2_floor"])
        rubble_tex = self._tex(theme["debris_tex"])

        # Room 1: Void Threshold — 3 towering Void Obelisks (keep center aisle clear enough, stagger them)
        for idx, (px, py) in enumerate([(-7.5, -42.0), (7.5, -34.0), (-5.5, -31.0)]):
            ob, shards = make_void_obelisk(f"r1_obelisk_{idx}", 8.2, tex=basalt_tex, glow_color=trim)
            ob.setPos(px, py, 0.0)
            ob.reparentTo(self.root)
            self.animated_props.append((shards, "obelisk_shards", idx * 1.1))
            self.aabbs.append(AABB(px - 1.35, px + 1.35, py - 1.35, py + 1.35, 0.0, 8.2, tag="cover"))
            self._add_rubble(f"r1_vrub_{idx}", px + (2.4 if px < 0 else -2.4), py, scale=1.1, seed=140 + idx, tex=basalt_tex)
        self._add_boulder("r1_vbld", 12.5, -46.0, radius=0.85, seed=145, tex=obs_tex)
        self._add_jump_pad(0, -10.5, -32.0, 17.5, Vec3(6.5, 0.0, 0.0))

        # Room 2: Monolith Gallery — ascending two-tier void marble ziggurat, flanking monolith columns & floating shards
        self._add_block("r2_tier1", 0.0, -11.0, 0.0, 14.0, 7.0, 2.0, tex=basalt_tex, top_tex=void_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_block("r2_tier2", 0.0, 2.0, 0.0, 14.0, 8.0, 4.0, tex=basalt_tex, top_tex=void_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_ramp("r2_ramp_t1", -3.0, 3.0, -18.5, -14.5, 0.0, 2.0, axis="y", direction=+1, tex=void_tex)
        self._add_ramp("r2_ramp_t2", -3.0, 3.0, -7.5, -2.0, 2.0, 4.0, axis="y", direction=+1, tex=void_tex)
        for idx, (px, py) in enumerate([(-13.5, -11.0), (13.5, -11.0), (-13.5, 4.0), (13.5, 4.0)]):
            self._add_column(f"r2_p_{idx}", px, py, 1.6, c2, tex=basalt_tex, trim_color=trim)
            self._add_rubble(f"r2_rub_{idx}", px + (-3.2 if px < 0 else 3.2), py, scale=1.2, seed=150 + idx, tex=rubble_tex)
        self._add_jump_pad(1, -13.5, -4.0, 20.0, Vec3(8.0, 3.0, 0.0))
        self._add_jump_pad(2, 13.5, -4.0, 20.0, Vec3(-8.0, 3.0, 0.0))

        # Room 3: Throne of the Void — 6-pillar monolith ring, central Void Throne dais & flanking obelisks
        boss_pillars = [Vec3(-14.5, 26.0, 0.05), Vec3(14.5, 26.0, 0.05), Vec3(-14.5, 54.0, 0.05), Vec3(14.5, 54.0, 0.05)]
        for idx, p in enumerate(boss_pillars + [Vec3(-17.5, 40.0, 0.05), Vec3(17.5, 40.0, 0.05)]):
            self._add_column(f"r3_pillar_{idx}", p.x, p.y, 1.85, c3, tex=basalt_tex, trim_color=trim)
        for idx, (ox, oy) in enumerate([(-21.5, 32.0), (21.5, 32.0), (-21.5, 48.0), (21.5, 48.0)]):
            ob, shards = make_void_obelisk(f"r3_ob_{idx}", 9.5, tex=basalt_tex, glow_color=trim)
            ob.setPos(ox, oy, 0.0)
            ob.reparentTo(self.root)
            self.animated_props.append((shards, "obelisk_shards", idx * 1.5))
            self._add_rubble(f"r3_rub_{idx}", ox, oy - 3.0, scale=1.15, seed=160 + idx, tex=obs_tex)
        self._add_block("r3_throne_step", 0.0, 40.0, 0.0, 8.5, 8.5, 1.4, tex=basalt_tex, top_tex=void_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_jump_pad(3, 0.0, 23.0, 19.5, Vec3(0.0, 9.5, 0.0))
        self._add_jump_pad(4, -10.5, 40.0, 19.5, Vec3(0.0, 0.0, 0.0))
        self._add_jump_pad(5, 10.5, 40.0, 19.5, Vec3(0.0, 0.0, 0.0))

        self._add_standard_torches(balcony_raise=False, extra_sconces=True)
        self.room_spawns = {
            "room1": [
                Vec3(-12.0, -30.0, 0.05), Vec3(12.0, -30.0, 0.05),
                Vec3(-12.0, -40.0, 0.05), Vec3(12.0, -40.0, 0.05),
                Vec3(-5.0, -28.0, 0.05), Vec3(5.0, -28.0, 0.05),
            ],
            "room2": [
                Vec3(-4.0, -11.0, 2.05), Vec3(4.0, -11.0, 2.05),
                Vec3(-4.0, 2.0, 4.05), Vec3(4.0, 2.0, 4.05),
                Vec3(-16.5, -14.0, 0.05), Vec3(16.5, -14.0, 0.05),
                Vec3(0.0, 9.5, 0.05),
            ],
            "boss_pillars": boss_pillars,
        }
        self.barrel_spawns = {
            "room1": [Vec3(-4.0, -33.0, 0.0), Vec3(4.0, -43.0, 0.0), Vec3(11.0, -34.0, 0.0)],
            "room2": [Vec3(-9.5, -15.0, 0.0), Vec3(9.5, -15.0, 0.0), Vec3(-9.5, 8.0, 0.0), Vec3(9.5, 8.0, 0.0)],
            "boss": [Vec3(-8.5, 32.0, 0.0), Vec3(8.5, 32.0, 0.0), Vec3(-8.5, 50.0, 0.0), Vec3(8.5, 50.0, 0.0)],
        }
        self.pickup_spots = {"smg": Vec3(0.0, -25.5, 0.05), "rocket": Vec3(-15.5, 1.5, 0.05), "rail": Vec3(0.0, 10.5, 0.05)}

    def _build_level_5(self, theme: dict) -> None:
        """Floor 5: The Blood Cathedral — Crimson aisle, shattered wooden pews, stained-glass lancets, chandelier & Blood Altar."""
        c1, c2, c3 = theme["ceil_heights"]
        trim = theme["trim"]
        tile_tex = self._tex(theme["r1_floor"])
        gothic_tex = self._tex(theme["r1_wall"])
        carpet_tex = self._tex(theme["r1_accent"])
        wood_tex = self._tex(theme["r2_accent"])
        rose_tex = self._tex(theme["r3_accent"])
        rubble_tex = self._tex(theme["debris_tex"])

        # Room 1: Nave of Bones — 6 Gothic columns, crimson carpet runner, wooden pews, stained-glass wall lancets
        nave_carpet = make_box("r1_nave_carpet", 4.6, 32.0, 0.04, color=(1.0, 0.92, 0.92, 1.0), uv_scale=0.30)
        nave_carpet.setTexture(carpet_tex)
        nave_carpet.setPos(0.0, -39.0, 0.02)
        nave_carpet.reparentTo(self.static_root)

        for idx, (px, py) in enumerate([(-8.0, -46.0), (8.0, -46.0), (-8.0, -37.0), (8.0, -37.0), (-8.0, -28.0), (8.0, -28.0)]):
            self._add_column(f"r1_nave_{idx}", px, py, 1.35, c1, trim_color=trim)
        for idx, (sx, sy, brk) in enumerate([(-12.2, -43.0, False), (12.2, -43.0, True), (-12.2, -33.0, True), (12.2, -33.0, False)]):
            pew = make_cathedral_pew(f"r1_pew_{idx}", 3.6, tex=wood_tex, broken=brk)
            pew.setPos(sx, sy, 0.0)
            pew.reparentTo(self.static_root)
            self.debris_count += 1
        for idx, wy in enumerate((-45.0, -33.0)):
            for sx in (-15.7, 15.7):
                lancet = make_box(f"r1_rose_{idx}_{int(sx)}", 0.14, 2.8, 5.8, color=(1.0, 0.90, 0.92, 1.0), emissive=True, uv_scale=0.35)
                lancet.setTexture(rose_tex)
                lancet.setPos(sx, wy, 5.8)
                lancet.reparentTo(self.static_root)
        for idx, (rx, ry) in enumerate([(-14.0, -51.0), (14.0, -51.0), (-14.0, -26.0), (14.0, -26.0)]):
            self._add_rubble(f"r1_crub_{idx}", rx, ry, scale=1.1, seed=170 + idx, tex=rubble_tex)

        # Room 2: Trial of the Choir — Twin choir lofts, Blood Lectern, hanging iron chandelier brazier, shattered pews
        self._add_block("r2_choir_w", -14.5, -4.0, 0.0, 8.0, 20.0, 3.2, tex=gothic_tex, top_tex=tile_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_block("r2_choir_e", 14.5, -4.0, 0.0, 8.0, 20.0, 3.2, tex=gothic_tex, top_tex=tile_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_ramp("r2_ramp_cw", -10.5, -4.5, -6.5, -1.5, 0.0, 3.2, axis="x", direction=-1, tex=tile_tex)
        self._add_ramp("r2_ramp_ce", 4.5, 10.5, -6.5, -1.5, 0.0, 3.2, axis="x", direction=+1, tex=tile_tex)
        self._add_block("r2_lectern", 0.0, -13.0, 0.0, 5.0, 3.2, 2.2, tex=gothic_tex, top_tex=tile_tex, trim_color=trim, tag="cover", beveled=True)
        for idx, (rx, ry) in enumerate([(-7.0, -17.0), (7.0, -17.0), (-7.0, 9.0), (7.0, 9.0)]):
            self._add_rubble(f"r2_crub_{idx}", rx, ry, scale=1.15, seed=180 + idx, tex=rubble_tex)
            self._add_skulls(f"r2_csk_{idx}", rx * 0.7, ry, seed=185 + idx)
        self._add_jump_pad(0, 0.0, -4.0, 19.5, Vec3(0.0, 6.0, 0.0))

        # Room 3: Altar of ULTRAKILL — 4 Gothic columns, 4 Belfry Overlooks, stained-glass rose windows & sculpted Blood Altar
        boss_pillars = [Vec3(-12.5, 31.0, 0.05), Vec3(12.5, 31.0, 0.05), Vec3(-12.5, 50.0, 0.05), Vec3(12.5, 50.0, 0.05)]
        for idx, p in enumerate(boss_pillars):
            self._add_column(f"r3_pillar_{idx}", p.x, p.y, 2.0, c3, trim_color=trim)
        for idx, (bx, by) in enumerate([(-21.0, 26.0), (21.0, 26.0), (-21.0, 54.0), (21.0, 54.0)]):
            self._add_block(f"r3_belfry_{idx}", bx, by, 4.0, 7.5, 10.0, 1.0, tex=gothic_tex, top_tex=tile_tex, trim_color=trim, tag="platform", beveled=True)
            self._add_rubble(f"r3_brub_{idx}", bx * 0.85, by + (5.5 if by < 40 else -5.5), scale=1.2, seed=190 + idx, tex=rubble_tex)
        for idx, wy in enumerate((28.0, 40.0, 52.0)):
            for sx in (-25.7, 25.7):
                lancet = make_box(f"r3_rose_{idx}_{int(sx)}", 0.16, 3.6, 7.6, color=(1.0, 0.88, 0.90, 1.0), emissive=True, uv_scale=0.3)
                lancet.setTexture(rose_tex)
                lancet.setPos(sx, wy, 7.8)
                lancet.reparentTo(self.static_root)
        altar = make_blood_altar("r3_blood_altar", tex=gothic_tex, accent_color=trim)
        altar.setPos(0.0, 63.2, 0.0)
        altar.reparentTo(self.static_root)
        self.aabbs.append(AABB(-4.1, 4.1, 61.0, 65.4, 0.0, 2.1, tag="cover"))

        self._add_jump_pad(1, -15.5, 26.0, 20.5, Vec3(-6.0, 0.0, 0.0))
        self._add_jump_pad(2, 15.5, 26.0, 20.5, Vec3(6.0, 0.0, 0.0))
        self._add_jump_pad(3, -15.5, 54.0, 20.5, Vec3(-6.0, 0.0, 0.0))
        self._add_jump_pad(4, 15.5, 54.0, 20.5, Vec3(6.0, 0.0, 0.0))
        self._add_jump_pad(5, 0.0, 21.0, 19.0, Vec3(0.0, 10.0, 0.0))

        self._add_standard_torches(balcony_raise=False, extra_sconces=True)
        # Overhead hanging chandelier brazier in Trial of the Choir
        self._add_torch(len(self.torch_visuals), 0.0, -4.0, c2 - 3.8, style="chandelier")

        self.room_spawns = {
            "room1": [
                Vec3(-12.5, -32.0, 0.05), Vec3(12.5, -32.0, 0.05),
                Vec3(-12.5, -42.0, 0.05), Vec3(12.5, -42.0, 0.05),
                Vec3(0.0, -34.0, 0.05), Vec3(0.0, -27.5, 0.05),
            ],
            "room2": [
                Vec3(-14.5, -8.0, 3.25), Vec3(14.5, -8.0, 3.25),
                Vec3(-14.5, 2.0, 3.25), Vec3(14.5, 2.0, 3.25),
                Vec3(0.0, 4.0, 0.05), Vec3(-6.0, 9.0, 0.05), Vec3(6.0, 9.0, 0.05),
            ],
            "boss_pillars": boss_pillars,
        }
        self.barrel_spawns = {
            "room1": [Vec3(-3.5, -35.0, 0.0), Vec3(3.5, -35.0, 0.0), Vec3(0.0, -42.5, 0.0)],
            "room2": [Vec3(-7.0, -14.0, 0.0), Vec3(7.0, -14.0, 0.0), Vec3(-7.0, 6.0, 0.0), Vec3(7.0, 6.0, 0.0)],
            "boss": [Vec3(-9.0, 35.0, 0.0), Vec3(9.0, 35.0, 0.0), Vec3(-9.0, 47.0, 0.0), Vec3(9.0, 47.0, 0.0)],
        }
        self.pickup_spots = {"smg": Vec3(0.0, -25.5, 0.05), "rocket": Vec3(-14.5, -4.0, 3.25), "rail": Vec3(0.0, 10.5, 0.05)}
        self.blood_chest_spawns = [
            ("room1", Vec3(0.0, -39.5, 0.05), "crimson_storm"),
            ("room2", Vec3(14.5, -4.0, 3.25), "sanguine_overdrive"),
            ("boss", Vec3(0.0, 54.5, 0.05), "apocalypse_spire"),
        ]

    def _build_level_6(self, theme: dict) -> None:
        """Floor 6: Solar Sanctum — Gilded mosaic, travertine ruins, floating sky-platforms & monumental rotating Solar Astrolabes."""
        c1, c2, c3 = theme["ceil_heights"]
        trim = theme["trim"]
        mosaic_tex = self._tex(theme["r1_floor"])
        trav_tex = self._tex(theme["r1_wall"])
        fluted_tex = self._tex(theme["r1_accent"])
        rose_tex = self._tex(theme["r3_accent"])
        rubble_tex = self._tex(theme["debris_tex"])

        # Room 1: Sunlit Vestibule — gilded fluted sun-pillars, broken travertine ruin column & sandstone rubble
        for idx, (px, py) in enumerate([(-6.0, -42.0), (6.0, -42.0), (-11.0, -32.0)]):
            self._add_column(f"r1_sun_{idx}", px, py, 1.45, c1, tex=fluted_tex, trim_color=trim)
        self._add_broken_column("r1_sun_brk", 11.0, -32.0, 1.45, 4.2, tex=fluted_tex, seed=201)
        for idx, (rx, ry) in enumerate([(-13.8, -48.0), (13.8, -48.0), (-13.8, -26.0), (13.8, -26.0)]):
            self._add_rubble(f"r1_srub_{idx}", rx, ry, scale=1.2, seed=210 + idx, tex=trav_tex, accent_tex=rubble_tex)
        self._add_jump_pad(0, 0.0, -36.5, 17.0, Vec3(0.0, 7.5, 0.0))

        # Room 2: Hall of Radiance — 4 sky-platforms, central Sun Dais, overhead rotating Solar Astrolabe & rubble
        for idx, (px, py) in enumerate([(-12.5, -12.5), (12.5, -12.5), (-12.5, 4.5), (12.5, 4.5)]):
            self._add_block(f"r2_sky_{idx}", px, py, 3.0, 7.5, 7.5, 0.9, tex=trav_tex, top_tex=mosaic_tex, trim_color=trim, tag="platform", beveled=True)
        self._add_block("r2_sun_dais", 0.0, -4.0, 0.0, 7.0, 7.0, 1.6, tex=trav_tex, top_tex=mosaic_tex, trim_color=trim, tag="platform", beveled=True)
        astro_r2 = make_sun_astrolabe("r2_astrolabe", 3.2, gold_color=trim)
        astro_r2.setPos(0.0, -4.0, c2 - 3.6)
        astro_r2.reparentTo(self.root)
        self.animated_props.append((astro_r2, "astrolabe", 0.0))
        for idx, (rx, ry) in enumerate([(-17.5, -18.0), (17.5, -18.0), (-17.5, 10.0), (17.5, 10.0)]):
            self._add_rubble(f"r2_srub_{idx}", rx, ry, scale=1.25, seed=220 + idx, tex=rubble_tex, accent_tex=trav_tex)
        self._add_jump_pad(1, -6.5, -12.5, 19.5, Vec3(-6.0, 0.0, 0.0))
        self._add_jump_pad(2, 6.5, -12.5, 19.5, Vec3(6.0, 0.0, 0.0))
        self._add_jump_pad(3, -6.5, 4.5, 19.5, Vec3(-6.0, 0.0, 0.0))
        self._add_jump_pad(4, 6.5, 4.5, 19.5, Vec3(6.0, 0.0, 0.0))

        # Room 3: Solar Zenith — 4 gilded fluted columns, sunlit amber lancet panels, stepped Solar Altar & Zenith Astrolabe
        boss_pillars = [Vec3(-15.0, 28.0, 0.05), Vec3(15.0, 28.0, 0.05), Vec3(-15.0, 52.0, 0.05), Vec3(15.0, 52.0, 0.05)]
        for idx, p in enumerate(boss_pillars):
            self._add_column(f"r3_pillar_{idx}", p.x, p.y, 1.9, c3, tex=fluted_tex, trim_color=trim)
            self._add_rubble(f"r3_srub_{idx}", p.x + (2.4 if p.x < 0 else -2.4), p.y, scale=1.1, seed=230 + idx, tex=trav_tex, accent_tex=rubble_tex)
        for idx, wy in enumerate((28.0, 40.0, 52.0)):
            for sx in (-25.7, 25.7):
                lancet = make_box(f"r3_sun_lancet_{idx}_{int(sx)}", 0.16, 3.6, 7.6, color=(1.0, 0.92, 0.56, 1.0), emissive=True, uv_scale=0.3)
                lancet.setTexture(rose_tex)
                lancet.setPos(sx, wy, 7.6)
                lancet.reparentTo(self.static_root)
        self._add_block("r3_sun_altar", 0.0, 37.0, 0.0, 10.0, 5.0, 1.2, tex=trav_tex, top_tex=mosaic_tex, trim_color=trim, tag="platform", beveled=True)
        astro_r3 = make_sun_astrolabe("r3_zenith_astrolabe", 4.8, gold_color=trim)
        astro_r3.setPos(0.0, 40.0, c3 - 4.4)
        astro_r3.reparentTo(self.root)
        self.animated_props.append((astro_r3, "astrolabe", 1.5))
        self._add_jump_pad(5, 0.0, 23.0, 21.0, Vec3(0.0, 10.0, 0.0))

        self._add_standard_torches(balcony_raise=False, extra_sconces=True)
        self.room_spawns = {
            "room1": [
                Vec3(-11.5, -40.0, 0.05), Vec3(11.5, -40.0, 0.05),
                Vec3(-5.0, -30.0, 0.05), Vec3(5.0, -30.0, 0.05),
                Vec3(0.0, -28.0, 0.05), Vec3(-12.5, -26.5, 0.05),
            ],
            "room2": [
                Vec3(-12.5, -12.5, 3.95), Vec3(12.5, -12.5, 3.95),
                Vec3(-12.5, 4.5, 3.95), Vec3(12.5, 4.5, 3.95),
                Vec3(0.0, -4.0, 1.65), Vec3(-16.0, -4.0, 0.05), Vec3(16.0, -4.0, 0.05),
            ],
            "boss_pillars": boss_pillars,
        }
        self.barrel_spawns = {
            "room1": [Vec3(-6.0, -35.0, 0.0), Vec3(6.0, -35.0, 0.0), Vec3(0.0, -43.5, 0.0)],
            "room2": [Vec3(-7.0, -4.0, 0.0), Vec3(7.0, -4.0, 0.0), Vec3(0.0, -14.0, 0.0), Vec3(0.0, 6.0, 0.0)],
            "boss": [Vec3(-10.0, 33.5, 0.0), Vec3(10.0, 33.5, 0.0), Vec3(-10.0, 48.5, 0.0), Vec3(10.0, 48.5, 0.0)],
        }
        self.pickup_spots = {"smg": Vec3(0.0, -25.5, 0.05), "rocket": Vec3(-15.5, 1.5, 0.05), "rail": Vec3(0.0, 10.5, 0.05)}

    def get_ceiling_z(self, y: float) -> float:
        c1, c2, c3 = self.ceil_heights
        if y >= 14.0:
            return c3
        if y >= -22.0:
            return c2
        return c1

    def check_jump_pad(self, x: float, y: float, z: float) -> JumpPad | None:
        for pad in self.jump_pads:
            if abs(z - pad.z) <= 1.05:
                dx = x - pad.x
                dy = y - pad.y
                if dx * dx + dy * dy <= pad.radius * pad.radius:
                    return pad
        return None

    def check_wall_contact(self, x: float, y: float, z: float, radius: float, height: float) -> Vec3 | None:
        """Return outward horizontal wall normal if cylinder is touching a wall/pillar."""
        probe_r = radius + 0.45
        body_min_z = z + 0.45
        body_max_z = z + height

        for box in self.aabbs:
            if box.tag == "ceiling":
                continue
            if body_max_z <= box.min_z or body_min_z >= box.max_z:
                continue
            cx = max(box.min_x, min(x, box.max_x))
            cy = max(box.min_y, min(y, box.max_y))
            dx = x - cx
            dy = y - cy
            d2 = dx * dx + dy * dy
            if 1e-6 < d2 <= probe_r * probe_r:
                d = math.sqrt(d2)
                return Vec3(dx / d, dy / d, 0.0)
        return None

    def resolve_horizontal(
        self, x: float, y: float, z: float, radius: float, height: float
    ) -> tuple[float, float]:
        body_min_z = z + 0.45
        body_max_z = z + height

        for box in self.aabbs:
            if box.tag == "ceiling":
                continue
            if body_max_z <= box.min_z or body_min_z >= box.max_z:
                continue
            cx = max(box.min_x, min(x, box.max_x))
            cy = max(box.min_y, min(y, box.max_y))
            dx = x - cx
            dy = y - cy
            dist_sq = dx * dx + dy * dy
            if dist_sq < radius * radius:
                if dist_sq > 1e-8:
                    dist = math.sqrt(dist_sq)
                    push = radius - dist
                    x += (dx / dist) * push
                    y += (dy / dist) * push
                else:
                    pen_left = x - box.min_x
                    pen_right = box.max_x - x
                    pen_bot = y - box.min_y
                    pen_top = box.max_y - y
                    m = min(pen_left, pen_right, pen_bot, pen_top)
                    if m == pen_left:
                        x = box.min_x - radius
                    elif m == pen_right:
                        x = box.max_x + radius
                    elif m == pen_bot:
                        y = box.min_y - radius
                    else:
                        y = box.max_y + radius

        x = max(-26.0 + radius, min(26.0 - radius, x))
        y = max(-56.0 + radius, min(66.0 - radius, y))
        return x, y

    def get_floor_z(self, x: float, y: float, current_z: float, radius: float) -> float:
        best_z = 0.0

        for box in self.aabbs:
            if box.tag in ("wall", "ceiling", "gate_1", "gate_2", "boss_seal"):
                continue
            if (
                box.min_x - radius * 0.6 <= x <= box.max_x + radius * 0.6
                and box.min_y - radius * 0.6 <= y <= box.max_y + radius * 0.6
            ):
                if box.max_z <= current_z + 0.65 and box.max_z > best_z:
                    best_z = box.max_z

        for ramp in self.ramps:
            rz = ramp.height_at(x, y, pad=radius * 0.5)
            if rz is not None and rz <= current_z + 0.85 and rz > best_z:
                best_z = rz

        return best_z

    def raycast_hit(self, origin: Vec3, direction: Vec3, max_dist: float) -> tuple[float, Vec3 | None]:
        """Return (closest_dist, hit_surface_normal) up to max_dist."""
        best = max_dist
        best_normal: Vec3 | None = None

        inv_dir = Vec3(
            1.0 / direction.x if abs(direction.x) > 1e-8 else 1e9,
            1.0 / direction.y if abs(direction.y) > 1e-8 else 1e9,
            1.0 / direction.z if abs(direction.z) > 1e-8 else 1e9,
        )

        if direction.z < -1e-6 and origin.z > 0.0:
            t_floor = -origin.z / direction.z
            if 0.0 <= t_floor < best:
                best = t_floor
                best_normal = Vec3(0.0, 0.0, 1.0)

        for box in self.aabbs:
            hit = _ray_aabb_hit(origin, direction, inv_dir, box, best)
            if hit is not None and hit[0] < best:
                best = hit[0]
                best_normal = hit[1]

        return best, best_normal

    def raycast(self, origin: Vec3, direction: Vec3, max_dist: float) -> float:
        """Return closest distance along ray to any AABB or floor z=0, up to max_dist."""
        return self.raycast_hit(origin, direction, max_dist)[0]
