"""High-poly dungeon enemies, 3 Boss classes, Coins, Core Grenades, Barrels, Explosions & FreshBloodShower."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from panda3d.core import (
    CardMaker,
    NodePath,
    Point3,
    TransparencyAttrib,
    Vec3,
)

from geometry import (
    make_barrel_texture,
    make_beam,
    make_beveled_box,
    make_blood_blade_mesh,
    make_blood_chest,
    make_blood_spire_mesh,
    make_blood_splatter_texture,
    make_box,
    make_capsule,
    make_coin,
    make_core_mesh,
    make_cylinder,
    make_decal_quad,
    make_disc,
    make_explosive_barrel,
    make_fx_card,
    make_muzzle_flash,
    make_plasma_orb_mesh,
    make_rock_boulder,
    make_rocket_mesh,
    make_shell_casing,
    make_sphere,
    make_square_ring,
    make_torus,
    make_weapon_pickup_mesh,
)
from textures import (
    make_blood_mist_texture,
    make_blood_splatter_variants,
    make_ember_sprite_texture,
    make_fire_flame_textures,
    make_smoke_wisp_texture,
)
from models import (
    animate_boss_rig,
    animate_enemy_rig,
    build_boss_rig,
    build_enemy_rig,
)


BLOOD_ABILITIES: dict[str, dict] = {
    "crimson": {
        "name": "BLOOD LANCE",
        "short": "LANCE",
        "color": (0.96, 0.10, 0.18, 1.0),
        "source": "Crimson Blood",
        "desc": "Piercing arterial spear + lifesteal",
    },
    "ichor": {
        "name": "BOILING NOVA",
        "short": "NOVA",
        "color": (1.0, 0.44, 0.10, 1.0),
        "source": "Ichor Blood",
        "desc": "Superheated radial blast + projectile clear",
    },
    "void": {
        "name": "VOID RIFT",
        "short": "RIFT",
        "color": (0.76, 0.18, 1.0, 1.0),
        "source": "Void Blood",
        "desc": "Gravitational singularity + stun implosion",
    },
    "arc": {
        "name": "SANGUINE CHAIN",
        "short": "CHAIN",
        "color": (0.20, 0.92, 1.0, 1.0),
        "source": "Arc Blood",
        "desc": "Branching blood-lightning + dash refill",
    },
    "crimson_storm": {
        "name": "BLOOD STORM",
        "short": "STORM",
        "color": (1.0, 0.14, 0.34, 1.0),
        "source": "Cathedral Chest",
        "desc": "Volley of homing crimson blood blades",
    },
    "sanguine_overdrive": {
        "name": "BLOOD FRENZY",
        "short": "FRENZY",
        "color": (1.0, 0.22, 0.16, 1.0),
        "source": "Cathedral Chest",
        "desc": "Overdrive fire rate, speed & lifesteal",
    },
    "apocalypse_spire": {
        "name": "CATHEDRAL IMPALER",
        "short": "IMPALER",
        "color": (1.0, 0.08, 0.28, 1.0),
        "source": "Cathedral Chest",
        "desc": "Colossal crimson spire + 3 blood fountains",
    },
}

ENEMY_BLOOD_TYPE: dict[str, str] = {
    "striker": "crimson",
    "rusher": "crimson",
    "berserker": "crimson",
    "drone": "ichor",
    "bomber": "ichor",
    "heavy": "void",
    "sniper": "arc",
}

BOSS_BLOOD_TYPE: dict[str, str] = {
    "iron_warden": "crimson",
    "doom_architect": "crimson",
    "crimson_seraph": "ichor",
    "chrono_lich": "void",
    "void_reaper": "void",
    "solar_archon": "arc",
}


def ray_vs_sphere(origin: Vec3, direction: Vec3, center: Vec3, radius: float) -> float | None:
    """Return closest positive distance along unit ray to sphere, or None."""
    oc = origin - center
    b = oc.dot(direction)
    c = oc.dot(oc) - radius * radius
    disc = b * b - c
    if disc < 0.0:
        return None
    sq = math.sqrt(disc)
    t = -b - sq
    if t >= 0.0:
        return t
    t2 = -b + sq
    if t2 >= 0.0:
        return t2
    return None


@dataclass
class Spark:
    node: NodePath
    vel: Vec3
    life: float
    max_life: float
    bounces: bool = False
    grow_rate: float = 0.0
    gravity: float = -22.0
    drag: float = 0.0
    sway_amp: float = 0.0
    sway_freq: float = 0.0
    sway_phase: float = 0.0
    base_alpha: float = 1.0
    shrink: bool = True
    align_velocity: bool = False
    stamp_blood_on_bounce: bool = False
    stamp_blood_color: tuple[float, float, float, float] | None = None


@dataclass
class AmbientMote:
    node: NodePath
    pos: Vec3
    base_vel: Vec3
    phase: float
    base_alpha: float
    warm: bool = False


@dataclass
class Gib:
    node: NodePath
    vel: Vec3
    spin: Vec3
    life: float
    max_life: float
    trail_blood: bool = False
    trail_cd: float = 0.0


@dataclass
class BeamVFX:
    node: NodePath
    life: float
    max_life: float


@dataclass
class ShockwaveVFX:
    node: NodePath
    max_radius: float
    life: float
    max_life: float
    base_color: tuple[float, float, float, float]


@dataclass
class ExplosionLayer:
    node: NodePath
    start_scale: float
    end_scale: float
    life: float
    max_life: float
    base_alpha: float
    spin_rate: float = 0.0


class VFXManager:
    """Manages beams, smooth spherical/torus explosions, blood spray/mist, decals, and gibs."""

    def __init__(self, base) -> None:
        self.root = NodePath("vfx_root")
        self.root.reparentTo(base.render)
        self.atmosphere_root = NodePath("vfx_atmosphere")
        self.atmosphere_root.reparentTo(base.render)
        self.blood_decals = make_blood_splatter_variants(128)
        self.blood_tex_a = self.blood_decals[0]
        self.blood_tex_b = self.blood_decals[1]
        self.blood_mist_tex = make_blood_mist_texture(128)
        self.fire_flame_tex_a, self.fire_flame_tex_b = make_fire_flame_textures(128)
        self.ember_tex = make_ember_sprite_texture(64)
        self.smoke_wisp_tex = make_smoke_wisp_texture(128)

        self.beams: list[BeamVFX] = []
        self.sparks: list[Spark] = []
        self.gibs: list[Gib] = []
        self.shockwaves: list[ShockwaveVFX] = []
        self.explosions: list[ExplosionLayer] = []
        self.decals: list[NodePath] = []
        self.max_decals = 130
        self.max_sparks = 320
        self.max_gibs = 90

        self.torch_emit_cd = 0.0
        self.smoke_emit_cd = 0.0
        self.pad_emit_cd = 0.0
        self.portal_emit_cd = 0.0
        self.wind_streak_cd = 0.0
        self._smoke_torch_idx = 0

        # Pre-allocate 52 reusable atmospheric air dust motes & pale ash specks
        self.air_motes: list[AmbientMote] = []
        for i in range(52):
            warm = (i % 3 != 0)
            col = (1.0, 0.85, 0.58, 1.0) if warm else (0.76, 0.80, 0.90, 1.0)
            rad = random.uniform(0.026, 0.054)
            mote = make_sphere(f"air_mote_{i}", rad, stacks=3, slices=6, color=col, emissive=True)
            mote.setTransparency(TransparencyAttrib.MAlpha)
            mote.setDepthWrite(False)
            pos = Vec3(
                random.uniform(-16.0, 16.0),
                random.uniform(-54.0, -24.0),
                random.uniform(0.4, 9.0),
            )
            mote.setPos(pos)
            mote.reparentTo(self.atmosphere_root)
            vel = Vec3(
                random.uniform(-0.35, 0.35),
                random.uniform(-0.35, 0.35),
                random.uniform(0.08, 0.36),
            )
            self.air_motes.append(
                AmbientMote(
                    node=mote,
                    pos=pos,
                    base_vel=vel,
                    phase=random.uniform(0.0, math.tau),
                    base_alpha=random.uniform(0.16, 0.34),
                    warm=warm,
                )
            )

    def _append_spark(self, spark: Spark, priority: bool = False) -> None:
        if len(self.sparks) >= self.max_sparks:
            if priority:
                oldest = self.sparks.pop(0)
                oldest.node.removeNode()
            else:
                spark.node.removeNode()
                return
        self.sparks.append(spark)

    def spawn_beam(
        self,
        start: Vec3,
        end: Vec3,
        color: tuple[float, float, float, float] = (0.3, 0.95, 1.0, 0.95),
        thickness: float = 0.04,
        duration: float = 0.10,
    ) -> None:
        node = make_beam(start, end, thickness=thickness, color=color)
        node.reparentTo(self.root)
        self.beams.append(BeamVFX(node=node, life=duration, max_life=duration))

    def spawn_sparks(
        self,
        pos: Vec3,
        color: tuple[float, float, float, float] = (1.0, 0.8, 0.25, 1.0),
        count: int = 8,
        speed: float = 8.0,
        bounces: bool = False,
    ) -> None:
        for _ in range(count):
            s = make_sphere("spark", 0.08, stacks=5, slices=8, color=color, emissive=True)
            s.setTransparency(TransparencyAttrib.MAlpha)
            s.setPos(pos)
            s.reparentTo(self.root)
            v = Vec3(random.uniform(-1.0, 1.0), random.uniform(-1.0, 1.0), random.uniform(0.15, 1.2))
            if v.lengthSquared() > 1e-5:
                v.normalize()
            v *= random.uniform(0.45 * speed, speed)
            life = random.uniform(0.18, 0.42)
            self._append_spark(Spark(node=s, vel=v, life=life, max_life=life, bounces=bounces), priority=True)

    def spawn_blood_burst(
        self,
        pos: Vec3,
        direction: Vec3 | None = None,
        count: int = 14,
        color: tuple[float, float, float, float] | None = None,
    ) -> None:
        """Spawn elongated arterial blood streaks, mist puffs & ground-stamping droplets."""
        bc = color
        for i in range(count):
            bright = i % 3 == 0
            if bc is not None:
                mul = random.uniform(0.88, 1.15) if bright else random.uniform(0.55, 0.80)
                col = (
                    min(1.0, bc[0] * mul),
                    min(1.0, bc[1] * mul),
                    min(1.0, bc[2] * mul),
                    0.96,
                )
            else:
                col = (
                    random.uniform(0.84, 1.0) if bright else random.uniform(0.46, 0.72),
                    0.02 if bright else 0.01,
                    0.05 if bright else 0.03,
                    0.96,
                )
            rad = random.uniform(0.045, 0.085)
            streak_len = random.uniform(0.22, 0.44)
            s = make_capsule("blood_streak", rad, streak_len, stacks=4, slices=8, color=col, emissive=True)
            s.setP(90.0)
            wrap = NodePath("blood_drop_wrap")
            s.reparentTo(wrap)
            wrap.setTransparency(TransparencyAttrib.MAlpha)
            wrap.setPos(pos + Vec3(random.uniform(-0.28, 0.28), random.uniform(-0.28, 0.28), 0.18))
            wrap.reparentTo(self.root)

            if direction is not None and i % 2 == 0:
                v = direction * random.uniform(6.0, 14.0) + Vec3(
                    random.uniform(-4.5, 4.5), random.uniform(-4.5, 4.5), random.uniform(2.2, 7.2)
                )
            else:
                v = Vec3(random.uniform(-8.5, 8.5), random.uniform(-8.5, 8.5), random.uniform(2.8, 10.5))
            if v.lengthSquared() > 1e-4:
                wrap.lookAt(wrap.getPos() + v)
            life = random.uniform(0.32, 0.65)
            self._append_spark(
                Spark(
                    node=wrap,
                    vel=v,
                    life=life,
                    max_life=life,
                    bounces=True,
                    align_velocity=True,
                    stamp_blood_on_bounce=(i % 5 == 0),
                    stamp_blood_color=bc,
                ),
                priority=True,
            )

        # Fine rapid arterial droplets
        dot_col = bc if bc is not None else (0.94, 0.04, 0.08, 0.94)
        for _ in range(max(3, count // 3)):
            dot = make_sphere("blood_fine", random.uniform(0.05, 0.09), stacks=4, slices=6, color=dot_col, emissive=True)
            dot.setTransparency(TransparencyAttrib.MAlpha)
            dot.setPos(pos + Vec3(random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), 0.22))
            dot.reparentTo(self.root)
            v = Vec3(random.uniform(-6.5, 6.5), random.uniform(-6.5, 6.5), random.uniform(1.8, 7.5))
            self._append_spark(Spark(node=dot, vel=v, life=0.32, max_life=0.32, bounces=False), priority=True)

        # Volumetric billboarded blood mist puffs
        mist_col = (bc[0] * 0.85, bc[1] * 0.85, bc[2] * 0.85, 0.58) if bc is not None else (0.72, 0.03, 0.06, 0.58)
        for _ in range(5):
            mist_sz = random.uniform(0.75, 1.15)
            mist = make_fx_card(
                "blood_mist_card",
                mist_sz,
                mist_sz,
                tex=self.blood_mist_tex,
                color=mist_col,
                additive=False,
            )
            mist.setBillboardPointEye()
            mist.setPos(pos + Vec3(random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), 0.3))
            mist.reparentTo(self.root)
            v = Vec3(random.uniform(-2.2, 2.2), random.uniform(-2.2, 2.2), random.uniform(0.8, 2.4))
            self._append_spark(
                Spark(
                    node=mist,
                    vel=v,
                    life=0.44,
                    max_life=0.44,
                    grow_rate=1.8,
                    gravity=1.4,
                    drag=2.0,
                    base_alpha=0.58,
                ),
                priority=True,
            )

    def spawn_blood_spray(self, pos: Vec3, count: int = 12, color: tuple[float, float, float, float] | None = None) -> None:
        self.spawn_blood_burst(pos, direction=None, count=count, color=color)

    def spawn_blood_decal(
        self,
        pos: Vec3,
        normal: Vec3,
        size: float = 1.8,
        color: tuple[float, float, float, float] | None = None,
    ) -> None:
        """Stamp a persistent high-res organic blood splatter onto floor/wall/pillar."""
        tex = random.choice(self.blood_decals)
        if color is not None:
            col = (color[0], color[1], color[2], 0.92)
        else:
            col = (
                random.uniform(0.78, 0.98),
                random.uniform(0.04, 0.09),
                random.uniform(0.06, 0.12),
                0.92,
            )
        decal = make_decal_quad("blood_decal", size, tex, color=col)
        decal.setPos(pos + normal * 0.045)

        if normal.z > 0.9:
            decal.setHpr(random.uniform(0.0, 360.0), 0.0, 0.0)
        elif normal.z < -0.9:
            decal.setHpr(random.uniform(0.0, 360.0), 180.0, 0.0)
        else:
            yaw = math.degrees(math.atan2(-normal.x, normal.y))
            decal.setHpr(yaw, -90.0, random.uniform(0.0, 360.0))

        decal.reparentTo(self.root)
        self.decals.append(decal)
        while len(self.decals) > self.max_decals:
            old = self.decals.pop(0)
            old.removeNode()

    def spawn_blood_spire(
        self,
        pos: Vec3,
        radius: float = 2.0,
        height: float = 10.0,
        color: tuple[float, float, float, float] = (1.0, 0.08, 0.28, 0.92),
    ) -> None:
        """Erupt a crystalline Cathedral Impaler blood spire at target position."""
        spire = make_blood_spire_mesh("cathedral_spire", radius=radius, height=height, color=color)
        spire.setTransparency(TransparencyAttrib.MAlpha)
        spire.setPos(pos)
        spire.reparentTo(self.root)
        self.explosions.append(
            ExplosionLayer(spire, start_scale=0.18, end_scale=1.18, life=0.58, max_life=0.58, base_alpha=0.95)
        )
        self.spawn_shockwave(pos, max_radius=radius * 4.5, color=color, duration=0.45)
        self.spawn_blood_burst(pos + Vec3(0, 0, 1.0), count=22, color=color)

    def spawn_stone_debris(
        self,
        pos: Vec3,
        normal: Vec3 | None = None,
        count: int = 6,
        color: tuple[float, float, float, float] = (0.58, 0.56, 0.62, 1.0),
    ) -> None:
        """Spawn chipped stone fragments and dust puffs on bullet impacts or slams."""
        n = Vec3(normal) if normal is not None else Vec3(0.0, 0.0, 1.0)
        for i in range(count):
            chip = make_rock_boulder("stone_chip", random.uniform(0.06, 0.13), seed=i + 13, color=color, stacks=4, slices=6)
            chip.setTransparency(TransparencyAttrib.MAlpha)
            chip.setPos(pos + n * 0.08)
            chip.reparentTo(self.root)
            vel = n * random.uniform(3.0, 6.8) + Vec3(
                random.uniform(-3.6, 3.6), random.uniform(-3.6, 3.6), random.uniform(1.0, 5.0)
            )
            spin = Vec3(random.uniform(-540, 540), random.uniform(-540, 540), random.uniform(-540, 540))
            life = random.uniform(0.45, 0.85)
            self._append_gib(Gib(node=chip, vel=vel, spin=spin, life=life, max_life=life, trail_blood=False))
        self.spawn_dust_puff(pos + n * 0.08, count=max(2, count // 2), speed=2.4, color=(0.62, 0.60, 0.58, 0.34))

    def _append_gib(self, gib: Gib) -> None:
        while len(self.gibs) >= self.max_gibs:
            old = self.gibs.pop(0)
            old.node.removeNode()
        self.gibs.append(gib)

    def spawn_explosion(
        self,
        pos: Vec3,
        radius: float = 6.0,
        style: str = "fire",
    ) -> None:
        """High-poly multi-layered explosion (smooth sphere core + fireball + 3D torus shockwaves + smoke + embers)."""
        if style == "nuke":
            core_col = (1.0, 0.88, 1.0, 0.98)
            shell_col = (1.0, 0.25, 0.65, 0.92)
            ring_col = (1.0, 0.45, 0.9, 0.96)
            ember_col = (1.0, 0.55, 0.92, 1.0)
            smoke_count = 14
            ember_count = 24
        elif style == "parry":
            core_col = (1.0, 1.0, 0.88, 0.98)
            shell_col = (1.0, 0.78, 0.15, 0.92)
            ring_col = (1.0, 0.92, 0.35, 0.96)
            ember_col = (1.0, 0.92, 0.4, 1.0)
            smoke_count = 7
            ember_count = 16
        elif style == "barrel":
            core_col = (1.0, 0.96, 0.78, 0.98)
            shell_col = (1.0, 0.32, 0.08, 0.92)
            ring_col = (1.0, 0.52, 0.12, 0.95)
            ember_col = (1.0, 0.62, 0.14, 1.0)
            smoke_count = 10
            ember_count = 20
        else:
            core_col = (1.0, 0.98, 0.85, 0.98)
            shell_col = (1.0, 0.44, 0.08, 0.90)
            ring_col = (1.0, 0.62, 0.16, 0.94)
            ember_col = (1.0, 0.72, 0.2, 1.0)
            smoke_count = 8
            ember_count = 16

        core = make_sphere("exp_core", 1.0, stacks=10, slices=16, color=core_col, emissive=True)
        core.setTransparency(TransparencyAttrib.MAlpha)
        core.setPos(pos)
        core.reparentTo(self.root)
        self.explosions.append(
            ExplosionLayer(core, start_scale=0.4, end_scale=radius * 0.55, life=0.14, max_life=0.14, base_alpha=0.98)
        )

        shell = make_sphere("exp_shell", 1.0, stacks=10, slices=18, color=shell_col, emissive=True)
        shell.setTransparency(TransparencyAttrib.MAlpha)
        shell.setPos(pos)
        shell.reparentTo(self.root)
        self.explosions.append(
            ExplosionLayer(shell, start_scale=0.6, end_scale=radius * 0.88, life=0.36, max_life=0.36, base_alpha=0.90)
        )

        self.spawn_shockwave(pos, max_radius=radius, color=ring_col, duration=0.36)
        diag_ring = make_torus("exp_diag_ring", 0.92, 0.08, major_seg=28, minor_seg=8, color=ring_col, emissive=True)
        diag_ring.setTransparency(TransparencyAttrib.MAlpha)
        diag_ring.setPos(pos)
        diag_ring.setHpr(random.uniform(0, 360), 42.0, 22.0)
        diag_ring.setScale(0.4)
        diag_ring.reparentTo(self.root)
        self.shockwaves.append(
            ShockwaveVFX(node=diag_ring, max_radius=radius * 0.95, life=0.32, max_life=0.32, base_color=ring_col)
        )

        for _ in range(smoke_count):
            smk = make_sphere("exp_smoke", 0.35, stacks=6, slices=10, color=(0.14, 0.13, 0.15, 0.72), emissive=True)
            smk.setTransparency(TransparencyAttrib.MAlpha)
            smk.setDepthWrite(False)
            smk.setPos(pos + Vec3(random.uniform(-radius * 0.25, radius * 0.25), random.uniform(-radius * 0.25, radius * 0.25), 0.2))
            smk.reparentTo(self.root)
            v = Vec3(random.uniform(-3.5, 3.5), random.uniform(-3.5, 3.5), random.uniform(3.0, 7.0))
            self._append_spark(Spark(node=smk, vel=v, life=0.72, max_life=0.72, grow_rate=2.2, gravity=2.0), priority=True)

        self.spawn_sparks(pos, color=ember_col, count=ember_count, speed=15.0, bounces=True)

    def spawn_muzzle_vfx(
        self,
        pos: Vec3,
        forward: Vec3,
        color: tuple[float, float, float] = (1.0, 0.78, 0.25),
        scale: float = 1.0,
        smoke: bool = True,
    ) -> None:
        """Spawn a crisp 3D muzzle flash star burst plus optional wisps of gunsmoke."""
        flash = make_muzzle_flash("muzzle_flash", scale=scale, color=(color[0], color[1], color[2], 0.94))
        flash.setPos(pos + forward * 0.05)
        flash.lookAt(pos + forward * 2.0)
        flash.setR(random.uniform(0.0, 180.0))
        flash.reparentTo(self.root)
        self.explosions.append(
            ExplosionLayer(flash, start_scale=1.0, end_scale=0.35, life=0.055, max_life=0.055, base_alpha=0.94, spin_rate=360.0)
        )

        if smoke:
            for _ in range(2):
                wisp = make_sphere("gun_smoke", 0.075 * scale, stacks=4, slices=8, color=(0.55, 0.54, 0.58, 0.25), emissive=True)
                wisp.setTransparency(TransparencyAttrib.MAlpha)
                wisp.setDepthWrite(False)
                wisp.setPos(pos + forward * 0.06)
                wisp.reparentTo(self.root)
                vel = forward * random.uniform(1.4, 2.8) + Vec3(
                    random.uniform(-0.7, 0.7), random.uniform(-0.7, 0.7), random.uniform(0.6, 1.4)
                )
                life = random.uniform(0.32, 0.48)
                self._append_spark(
                    Spark(
                        node=wisp,
                        vel=vel,
                        life=life,
                        max_life=life,
                        grow_rate=2.0,
                        gravity=1.2,
                        drag=2.2,
                        base_alpha=0.25,
                    )
                )

    def spawn_shell_casing(
        self,
        pos: Vec3,
        right_vec: Vec3,
        up_vec: Vec3,
        forward_vec: Vec3,
        player_vel: Vec3,
        is_shotgun: bool = False,
    ) -> None:
        """Eject a tumbling brass or crimson shell casing onto the dungeon floor."""
        if is_shotgun:
            body_col = (0.78, 0.12, 0.14, 1.0)
            tip_col = (0.95, 0.78, 0.26, 1.0)
        else:
            body_col = (0.88, 0.72, 0.24, 1.0)
            tip_col = (0.98, 0.86, 0.38, 1.0)
        casing = make_shell_casing("shell_casing", body_color=body_col, tip_color=tip_col, is_shotgun=is_shotgun)
        casing.setTransparency(TransparencyAttrib.MAlpha)
        casing.setPos(pos)
        casing.lookAt(pos + forward_vec)
        casing.reparentTo(self.root)

        vel = (
            player_vel * 0.45
            + right_vec * random.uniform(3.4, 5.2)
            + up_vec * random.uniform(2.2, 3.6)
            + forward_vec * random.uniform(-0.6, 0.8)
        )
        spin = Vec3(
            random.uniform(-620.0, 620.0),
            random.uniform(-620.0, 620.0),
            random.uniform(-520.0, 520.0),
        )
        life = 1.15
        self._append_gib(Gib(node=casing, vel=vel, spin=spin, life=life, max_life=life, trail_blood=False))

    def spawn_dust_puff(
        self,
        pos: Vec3,
        count: int = 4,
        speed: float = 2.8,
        color: tuple[float, float, float, float] = (0.56, 0.52, 0.48, 0.30),
    ) -> None:
        """Spawn soft stone-dust puffs for landings, slides, wall jumps, and gate shatters."""
        for _ in range(count):
            sz = random.uniform(0.14, 0.24)
            puff = make_sphere("dust_puff", sz, stacks=4, slices=8, color=(color[0], color[1], color[2], 1.0), emissive=True)
            puff.setTransparency(TransparencyAttrib.MAlpha)
            puff.setDepthWrite(False)
            puff.setPos(pos + Vec3(random.uniform(-0.28, 0.28), random.uniform(-0.28, 0.28), random.uniform(0.02, 0.14)))
            puff.reparentTo(self.root)
            ang = random.uniform(0.0, math.tau)
            spd = random.uniform(0.45 * speed, speed)
            vel = Vec3(math.cos(ang) * spd, math.sin(ang) * spd, random.uniform(0.5, 1.5))
            life = random.uniform(0.32, 0.50)
            self._append_spark(
                Spark(
                    node=puff,
                    vel=vel,
                    life=life,
                    max_life=life,
                    grow_rate=1.6,
                    gravity=0.5,
                    drag=3.2,
                    base_alpha=color[3],
                )
            )

    def spawn_trail_particle(
        self,
        pos: Vec3,
        color: tuple[float, float, float, float],
        radius: float = 0.055,
        life: float = 0.24,
        vel: Vec3 | None = None,
        grow_rate: float = 0.0,
        gravity: float = 0.0,
        alpha: float = 0.85,
    ) -> None:
        """Spawn a lightweight trail ember or smoke speck for rockets, cores, coins, and bolts."""
        p = make_sphere("trail_dot", radius, stacks=4, slices=7, color=(color[0], color[1], color[2], 1.0), emissive=True)
        p.setTransparency(TransparencyAttrib.MAlpha)
        p.setDepthWrite(False)
        p.setPos(pos)
        p.reparentTo(self.root)
        v = Vec3(vel) if vel is not None else Vec3(
            random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(-0.15, 0.45)
        )
        self._append_spark(
            Spark(
                node=p,
                vel=v,
                life=life,
                max_life=life,
                grow_rate=grow_rate,
                gravity=gravity,
                drag=1.4,
                base_alpha=alpha,
            )
        )

    def spawn_gate_shatter(
        self,
        center: Vec3,
        width: float,
        height: float,
        color: tuple[float, float, float, float] = (1.0, 0.28, 0.32, 1.0),
    ) -> None:
        """Dramatic rune-shard & stone-dust burst when a dungeon gate unlocks."""
        self.spawn_shockwave(Vec3(center.x, center.y, 0.2), max_radius=width * 0.72, color=color, duration=0.4)
        self.spawn_dust_puff(Vec3(center.x, center.y, 0.25), count=8, speed=4.8, color=(0.54, 0.50, 0.55, 0.34))
        for _ in range(14):
            sx = random.uniform(-width * 0.44, width * 0.44)
            sz = random.uniform(0.4, height - 0.5)
            shard = make_box("gate_shard", random.uniform(0.18, 0.36), 0.14, random.uniform(0.22, 0.48), color=color, emissive=True)
            shard.setTransparency(TransparencyAttrib.MAlpha)
            shard.setPos(center.x + sx, center.y, sz)
            shard.reparentTo(self.root)
            vel = Vec3(sx * 1.1 + random.uniform(-3.0, 3.0), random.uniform(-6.0, 6.0), random.uniform(2.5, 8.5))
            spin = Vec3(random.uniform(-360.0, 360.0), random.uniform(-360.0, 360.0), random.uniform(-360.0, 360.0))
            life = random.uniform(0.65, 1.05)
            self._append_gib(Gib(node=shard, vel=vel, spin=spin, life=life, max_life=life, trail_blood=False))

        for _ in range(14):
            sp = Vec3(center.x + random.uniform(-width * 0.42, width * 0.42), center.y, random.uniform(0.6, height * 0.85))
            self.spawn_trail_particle(sp, color=color, radius=0.075, life=0.45, gravity=-9.0, alpha=0.92)

    def update_atmosphere(
        self,
        dt: float,
        elapsed: float,
        player_pos: Vec3,
        player_vel: Vec3,
        aim_dir: Vec3,
        flat_right: Vec3,
        arena,
        portal_pos: Vec3 | None = None,
        dashing: bool = False,
    ) -> None:
        """Animate floating dungeon dust motes, torch embers/smoke, pad runes, portal vortex & wind streaks."""
        nearest_torches = getattr(arena, "nearest_torches", None) or arena.torch_positions[:6]

        # 1. Floating Ambient Air Dust Motes around player
        vol_r = 20.0
        vol_r_sq = vol_r * vol_r
        for m in self.air_motes:
            drift_x = math.sin(elapsed * 0.72 + m.phase) * 0.28
            drift_y = math.cos(elapsed * 0.64 + m.phase * 1.3) * 0.28
            drift_z = math.sin(elapsed * 0.95 + m.phase * 0.7) * 0.14
            m.pos += (m.base_vel + Vec3(drift_x, drift_y, drift_z)) * dt

            dx = m.pos.x - player_pos.x
            dy = m.pos.y - player_pos.y
            ceil_z = arena.get_ceiling_z(m.pos.y) - 0.5
            if dx * dx + dy * dy > vol_r_sq or m.pos.z < 0.25 or m.pos.z > ceil_z:
                ang = random.uniform(0.0, math.tau)
                rad = random.uniform(2.5, vol_r * 0.92)
                nx = max(-25.0, min(25.0, player_pos.x + math.cos(ang) * rad))
                ny = max(-55.0, min(65.0, player_pos.y + math.sin(ang) * rad))
                local_ceil = arena.get_ceiling_z(ny) - 0.6
                nz = random.uniform(0.35, max(1.5, min(local_ceil, player_pos.z + 7.5)))
                m.pos.set(nx, ny, nz)
                dx = m.pos.x - player_pos.x
                dy = m.pos.y - player_pos.y

            m.node.setPos(m.pos)
            dist = math.sqrt(dx * dx + dy * dy)
            edge_fade = max(0.0, min(1.0, (vol_r - dist) / 5.0))
            twinkle = 0.72 + 0.28 * math.sin(elapsed * 2.2 + m.phase * 1.9)

            torch_boost = 1.0
            for tp in nearest_torches:
                td2 = (m.pos.x - tp.x) ** 2 + (m.pos.y - tp.y) ** 2 + (m.pos.z - (tp.z + 1.5)) ** 2
                if td2 < 30.25:  # within 5.5u of torch light
                    torch_boost = max(torch_boost, 1.0 + 0.95 * (1.0 - math.sqrt(td2) / 5.5))
            if torch_boost > 1.15:
                b = min(1.35, torch_boost * 0.85)
                m.node.setColorScale(1.0 * b, 0.82 * b, 0.50 * b, 1.0)
            elif m.warm:
                m.node.setColorScale(1.0, 0.85, 0.58, 1.0)
            else:
                m.node.setColorScale(0.76, 0.80, 0.90, 1.0)
            m.node.setAlphaScale(min(0.65, m.base_alpha * edge_fade * twinkle * torch_boost))

        # 2. Rising Glowing Torch Embers, Flame-Lick Wisps & Textured Smoke from closest torches
        if nearest_torches:
            fc = getattr(arena, "flame_color", (1.0, 0.38, 0.06))
            cc = getattr(arena, "core_color", (1.0, 0.90, 0.38))
            self.torch_emit_cd -= dt
            if self.torch_emit_cd <= 0.0:
                self.torch_emit_cd = 0.045
                for e_idx in range(3):
                    tp = random.choice(nearest_torches)
                    t_mix = random.uniform(0.15, 0.90)
                    col = (
                        fc[0] * (1.0 - t_mix) + cc[0] * t_mix,
                        fc[1] * (1.0 - t_mix) + cc[1] * t_mix,
                        fc[2] * (1.0 - t_mix) + cc[2] * t_mix,
                        0.95,
                    )
                    if e_idx == 0:
                        # Rising mini licking fire tongue off torch apex
                        w_sz = random.uniform(0.28, 0.44)
                        emb = make_fx_card(
                            "torch_fire_lick",
                            w_sz * 0.72,
                            w_sz,
                            tex=self.fire_flame_tex_a,
                            color=col,
                            additive=True,
                        )
                        emb.setBillboardPointEye()
                        emb.setPos(
                            tp.x + random.uniform(-0.14, 0.14),
                            tp.y + random.uniform(-0.14, 0.14),
                            tp.z + random.uniform(1.65, 1.98),
                        )
                        vel = Vec3(random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(1.6, 2.5))
                        life = random.uniform(0.28, 0.46)
                    else:
                        sz = random.uniform(0.10, 0.18)
                        emb = make_fx_card(
                            "torch_ember",
                            sz,
                            sz,
                            tex=self.ember_tex,
                            color=col,
                            additive=True,
                        )
                        emb.setBillboardPointEye()
                        emb.setPos(
                            tp.x + random.uniform(-0.24, 0.24),
                            tp.y + random.uniform(-0.24, 0.24),
                            tp.z + random.uniform(1.42, 1.78),
                        )
                        vel = Vec3(random.uniform(-0.55, 0.55), random.uniform(-0.55, 0.55), random.uniform(1.4, 2.6))
                        life = random.uniform(0.85, 1.60)
                    emb.reparentTo(self.root)
                    self._append_spark(
                        Spark(
                            node=emb,
                            vel=vel,
                            life=life,
                            max_life=life,
                            gravity=1.45,
                            drag=0.55,
                            sway_amp=1.05,
                            sway_freq=4.6,
                            sway_phase=random.uniform(0.0, math.tau),
                            base_alpha=0.95,
                        )
                    )

            self.smoke_emit_cd -= dt
            if self.smoke_emit_cd <= 0.0:
                self.smoke_emit_cd = 0.16
                tp = nearest_torches[self._smoke_torch_idx % len(nearest_torches)]
                self._smoke_torch_idx += 1
                s_sz = random.uniform(0.55, 0.85)
                smk = make_fx_card(
                    "torch_smoke",
                    s_sz,
                    s_sz,
                    tex=self.smoke_wisp_tex,
                    color=(0.24, 0.22, 0.24, 0.28),
                    additive=False,
                )
                smk.setBillboardPointEye()
                smk.setPos(
                    tp.x + random.uniform(-0.14, 0.14),
                    tp.y + random.uniform(-0.14, 0.14),
                    tp.z + 2.05,
                )
                smk.reparentTo(self.root)
                vel = Vec3(random.uniform(-0.28, 0.28), random.uniform(-0.28, 0.28), random.uniform(1.05, 1.65))
                life = random.uniform(1.35, 2.0)
                self._append_spark(
                    Spark(
                        node=smk,
                        vel=vel,
                        life=life,
                        max_life=life,
                        grow_rate=1.8,
                        gravity=0.9,
                        drag=0.95,
                        sway_amp=0.52,
                        sway_freq=2.3,
                        sway_phase=random.uniform(0.0, math.tau),
                        base_alpha=0.28,
                    )
                )

        # 3. Subtle Rising Rune Motes from nearby Jump Pads
        self.pad_emit_cd -= dt
        if self.pad_emit_cd <= 0.0:
            self.pad_emit_cd = 0.16
            for pad in arena.jump_pads:
                if (pad.x - player_pos.x) ** 2 + (pad.y - player_pos.y) ** 2 <= 26.0 * 26.0:
                    ang = random.uniform(0.0, math.tau)
                    r = random.uniform(0.35, 1.35)
                    col = (1.0, 0.84, 0.24, 1.0) if random.random() < 0.65 else (0.25, 0.92, 1.0, 1.0)
                    pm = make_sphere("pad_mote", 0.045, stacks=3, slices=6, color=col, emissive=True)
                    pm.setTransparency(TransparencyAttrib.MAlpha)
                    pm.setDepthWrite(False)
                    pm.setPos(pad.x + math.cos(ang) * r, pad.y + math.sin(ang) * r, pad.z + 0.22)
                    pm.reparentTo(self.root)
                    life = random.uniform(0.75, 1.2)
                    self._append_spark(
                        Spark(
                            node=pm,
                            vel=Vec3(0.0, 0.0, random.uniform(1.8, 2.8)),
                            life=life,
                            max_life=life,
                            gravity=0.6,
                            base_alpha=0.68,
                        )
                    )

        # 4. Boss Portal Swirling Vortex Particles
        if portal_pos is not None:
            self.portal_emit_cd -= dt
            if self.portal_emit_cd <= 0.0:
                self.portal_emit_cd = 0.06
                ang = elapsed * 3.5 + random.uniform(0.0, math.tau)
                r = random.uniform(1.1, 2.15)
                col = (0.3, 0.95, 1.0, 1.0) if random.random() < 0.55 else (0.85, 0.35, 1.0, 1.0)
                vm = make_sphere("portal_vortex", 0.065, stacks=4, slices=6, color=col, emissive=True)
                vm.setTransparency(TransparencyAttrib.MAlpha)
                vm.setDepthWrite(False)
                vm.setPos(portal_pos.x + math.cos(ang) * r, portal_pos.y + math.sin(ang) * r, portal_pos.z + 0.2)
                vm.reparentTo(self.root)
                tang = Vec3(-math.sin(ang), math.cos(ang), 0.0) * 2.4 + Vec3(0.0, 0.0, random.uniform(2.2, 3.4))
                self._append_spark(
                    Spark(node=vm, vel=tang, life=0.85, max_life=0.85, gravity=0.8, base_alpha=0.82)
                )

        # 5. Subtle High-Speed Air / Wind Streaks at peripheral screen edges
        self.wind_streak_cd -= dt
        spd = player_vel.length()
        if (dashing or spd > 19.5) and self.wind_streak_cd <= 0.0:
            self.wind_streak_cd = 0.028 if dashing else 0.065
            vel_dir = Vec3(player_vel)
            if vel_dir.lengthSquared() > 1e-4:
                vel_dir.normalize()
            else:
                vel_dir = Vec3(aim_dir)
            up_vec = flat_right.cross(aim_dir)
            if up_vec.lengthSquared() > 1e-5:
                up_vec.normalize()
            else:
                up_vec = Vec3(0.0, 0.0, 1.0)

            side = random.choice((-1.0, 1.0)) * random.uniform(1.4, 2.5)
            v_off = random.uniform(-0.85, 0.95)
            eye = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.6)
            front = eye + aim_dir * random.uniform(3.4, 5.2) + flat_right * side + up_vec * v_off
            tail = front - vel_dir * random.uniform(1.6, 2.8)
            col = (0.45, 0.96, 1.0, 0.36) if dashing else (0.78, 0.88, 0.98, 0.24)
            self.spawn_beam(front, tail, color=col, thickness=0.016, duration=0.10)

    def spawn_gibs(
        self,
        pos: Vec3,
        color: tuple[float, float, float, float],
        count: int = 14,
    ) -> None:
        """Spawn tumbling faceted gore/armor chunks and crimson bone shards when an enemy explodes."""
        for i in range(count):
            sz = random.uniform(0.14, 0.27)
            if i % 3 == 0:
                c = (random.uniform(0.65, 0.95), 0.04, 0.08, 1.0)
                g = make_capsule("gib_bone", sz * 0.42, sz * 1.5, stacks=4, slices=8, color=c, emissive=True)
            else:
                c = (
                    min(1.0, color[0] * random.uniform(0.85, 1.25)),
                    min(1.0, color[1] * random.uniform(0.85, 1.25)),
                    min(1.0, color[2] * random.uniform(0.85, 1.25)),
                    1.0,
                )
                g = make_rock_boulder("gib_chunk", sz * 0.85, seed=i + 5, color=c, stacks=4, slices=7)
            g.setTransparency(TransparencyAttrib.MAlpha)
            g.setPos(pos + Vec3(random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0.3, 1.3)))
            g.reparentTo(self.root)

            vel = Vec3(
                random.uniform(-10.5, 10.5),
                random.uniform(-10.5, 10.5),
                random.uniform(4.8, 13.5),
            )
            spin = Vec3(
                random.uniform(-440.0, 440.0),
                random.uniform(-440.0, 440.0),
                random.uniform(-440.0, 440.0),
            )
            life = random.uniform(0.75, 1.30)
            self._append_gib(Gib(node=g, vel=vel, spin=spin, life=life, max_life=life, trail_blood=(i % 2 == 0)))

    def spawn_shockwave(
        self,
        pos: Vec3,
        max_radius: float = 14.0,
        color: tuple[float, float, float, float] = (0.2, 0.95, 1.0, 0.85),
        duration: float = 0.35,
    ) -> None:
        ring = make_torus("shockwave_ring", 0.92, 0.08, major_seg=32, minor_seg=8, color=color, emissive=True)
        ring.setTransparency(TransparencyAttrib.MAlpha)
        ring.setPos(pos.x, pos.y, pos.z + 0.14)
        ring.setScale(0.3)
        ring.reparentTo(self.root)
        self.shockwaves.append(
            ShockwaveVFX(node=ring, max_radius=max_radius, life=duration, max_life=duration, base_color=color)
        )

    def update(self, dt: float) -> None:
        alive_beams = []
        for b in self.beams:
            b.life -= dt
            if b.life <= 0.0:
                b.node.removeNode()
            else:
                b.node.setAlphaScale(max(0.0, b.life / b.max_life))
                alive_beams.append(b)
        self.beams = alive_beams

        alive_sparks = []
        for s in self.sparks:
            s.life -= dt
            if s.life <= 0.0:
                s.node.removeNode()
            else:
                s.vel.z += s.gravity * dt
                if s.drag > 0.0:
                    damp = max(0.0, 1.0 - s.drag * dt)
                    s.vel.x *= damp
                    s.vel.y *= damp
                step_vel = Vec3(s.vel)
                if s.sway_amp > 0.0:
                    s.sway_phase += s.sway_freq * dt
                    step_vel.x += math.sin(s.sway_phase) * s.sway_amp
                    step_vel.y += math.cos(s.sway_phase * 0.83) * s.sway_amp
                p = s.node.getPos() + step_vel * dt
                if s.bounces and p.z < 0.08:
                    p.z = 0.08
                    if s.stamp_blood_on_bounce and s.vel.z < -2.2:
                        s.stamp_blood_on_bounce = False
                        self.spawn_blood_decal(
                            Vec3(p.x, p.y, 0.04),
                            Vec3(0.0, 0.0, 1.0),
                            size=random.uniform(0.65, 1.15),
                            color=s.stamp_blood_color,
                        )
                    s.vel.z = -s.vel.z * 0.38
                    s.vel.x *= 0.65
                    s.vel.y *= 0.65
                s.node.setPos(p)
                if s.align_velocity and step_vel.lengthSquared() > 0.2:
                    s.node.lookAt(Point3(p + step_vel))
                frac = max(0.0, s.life / s.max_life)
                if s.grow_rate > 0.0:
                    s.node.setScale(1.0 + (1.0 - frac) * s.grow_rate)
                elif s.shrink:
                    s.node.setScale(max(0.05, frac))
                s.node.setAlphaScale(frac * s.base_alpha)
                alive_sparks.append(s)
        self.sparks = alive_sparks

        alive_exp = []
        for ex in self.explosions:
            ex.life -= dt
            if ex.life <= 0.0:
                ex.node.removeNode()
            else:
                prog = 1.0 - (ex.life / ex.max_life)
                eased = 1.0 - (1.0 - prog) ** 2.2
                sc = ex.start_scale + (ex.end_scale - ex.start_scale) * eased
                ex.node.setScale(sc)
                if ex.spin_rate:
                    ex.node.setH(ex.node.getH() + ex.spin_rate * dt)
                ex.node.setAlphaScale((1.0 - prog) * ex.base_alpha)
                alive_exp.append(ex)
        self.explosions = alive_exp

        alive_gibs = []
        for g in self.gibs:
            g.life -= dt
            if g.life <= 0.0:
                g.node.removeNode()
            else:
                g.vel.z -= 28.0 * dt
                p = g.node.getPos() + g.vel * dt
                if p.z < 0.12:
                    p.z = 0.12
                    if g.vel.z < 0.0:
                        g.vel.z = -g.vel.z * 0.45
                        g.vel.x *= 0.72
                        g.vel.y *= 0.72
                g.node.setPos(p)
                g.node.setHpr(g.node.getHpr() + g.spin * dt)
                if g.trail_blood and g.vel.lengthSquared() > 6.0:
                    g.trail_cd -= dt
                    if g.trail_cd <= 0.0:
                        g.trail_cd = 0.09
                        self.spawn_trail_particle(
                            p,
                            color=(0.82, 0.03, 0.07, 0.88),
                            radius=0.05,
                            life=0.26,
                            gravity=-14.0,
                            alpha=0.82,
                        )
                frac = min(1.0, (g.life / g.max_life) * 1.4)
                g.node.setScale(max(0.05, frac))
                g.node.setAlphaScale(max(0.0, frac))
                alive_gibs.append(g)
        self.gibs = alive_gibs

        alive_sw = []
        for sw in self.shockwaves:
            sw.life -= dt
            if sw.life <= 0.0:
                sw.node.removeNode()
            else:
                prog = 1.0 - (sw.life / sw.max_life)
                eased = 1.0 - (1.0 - prog) ** 2
                r = 0.4 + eased * (sw.max_radius - 0.4)
                sw.node.setScale(r)
                sw.node.setAlphaScale((1.0 - prog) * sw.base_color[3])
                alive_sw.append(sw)
        self.shockwaves = alive_sw

    def clear(self) -> None:
        for lst in (self.beams, self.sparks, self.gibs, self.shockwaves, self.explosions):
            for item in lst:
                item.node.removeNode()
            lst.clear()
        for dec in self.decals:
            dec.removeNode()
        self.decals.clear()


class FreshBloodShower:
    """Short-lived active blood splatter spray from a just-killed/hit enemy.

    Standing physically inside the spraying blood heals HP and fills the typed Blood Gauge;
    once it stops spraying, only dried visual blood decals remain on the stone.
    """

    def __init__(
        self,
        pos: Vec3,
        radius: float = 5.5,
        heal_pool: float = 38.0,
        duration: float = 1.8,
        vfx: VFXManager | None = None,
        blood_type: str = "crimson",
    ) -> None:
        self.floor_pos = Vec3(pos.x, pos.y, pos.z)
        self.pos = Vec3(pos.x, pos.y, pos.z + 0.9)
        self.radius = radius
        self.heal_pool = heal_pool
        self.life = duration
        self.max_life = max(0.1, duration)
        self.blood_type = blood_type if blood_type in BLOOD_ABILITIES else "crimson"
        self.blood_color = BLOOD_ABILITIES[self.blood_type]["color"]
        self.spray_cd = 0.0
        self.age = 0.0
        self.alive = True
        self.aura_node: NodePath | None = None

        if vfx is not None:
            aura = NodePath("blood_shower_aura")
            aura.setPos(self.floor_pos.x, self.floor_pos.y, self.floor_pos.z + 0.06)
            rc = (self.blood_color[0], self.blood_color[1], self.blood_color[2], 0.78)
            ring = make_torus("bs_ring", radius * 0.42, 0.075, major_seg=24, minor_seg=8, color=rc, emissive=True)
            ring.setTransparency(TransparencyAttrib.MAlpha)
            ring.setDepthWrite(False)
            ring.reparentTo(aura)
            aura.reparentTo(vfx.root)
            self.aura_node = aura

    def destroy(self) -> None:
        if self.aura_node is not None:
            self.aura_node.removeNode()
            self.aura_node = None

    def update(self, dt: float, vfx: VFXManager) -> None:
        if not self.alive:
            return
        self.age += dt
        self.life -= dt
        if self.life <= 0.0 or self.heal_pool <= 0.2:
            self.alive = False
            self.destroy()
            return

        if self.aura_node is not None:
            pulse = 1.0 + 0.18 * math.sin(self.age * 10.5)
            self.aura_node.setScale(pulse, pulse, 1.0)
            self.aura_node.setAlphaScale(min(1.0, (self.life / self.max_life) * 1.4))

        self.spray_cd -= dt
        if self.spray_cd <= 0.0:
            self.spray_cd = 0.08
            vfx.spawn_blood_burst(self.pos, count=5, color=self.blood_color)

    def bathe(self, dt: float) -> float:
        """Absorb live spraying blood when standing right inside the fresh splatter."""
        if not self.alive:
            return 0.0
        amount = min(32.0 * dt, self.heal_pool)
        self.heal_pool -= amount
        if self.heal_pool <= 0.2:
            self.alive = False
            self.destroy()
        return amount


class BloodChest:
    """Reliquary Blood Chest in the Blood Cathedral that unlocks a Cathedral Blood Ability."""

    def __init__(self, parent: NodePath, pos: Vec3, ability_key: str) -> None:
        self.pos = Vec3(pos.x, pos.y, pos.z)
        self.ability_key = ability_key
        spec = BLOOD_ABILITIES.get(ability_key, BLOOD_ABILITIES["crimson_storm"])
        self.color = spec["color"]
        self.label = spec["name"]
        self.opened = False
        self.alive = True
        self.age = 0.0
        self.lid_angle = 0.0

        self.root = make_blood_chest(f"blood_chest_{ability_key}", accent_color=self.color)
        self.root.setPos(self.pos)
        self.root.reparentTo(parent)
        self.lid = self.root.find("chest_lid")
        self.beacon = self.root.find("chest_beacon")

    def open(self) -> str:
        if not self.opened:
            self.opened = True
            if not self.beacon.isEmpty():
                self.beacon.hide()
        return self.ability_key

    def update(self, dt: float) -> None:
        if not self.alive:
            return
        self.age += dt
        if not self.opened:
            if not self.beacon.isEmpty():
                self.beacon.setH(self.age * 115.0)
                self.beacon.setZ(2.05 + math.sin(self.age * 3.2) * 0.16)
        elif self.lid_angle > -105.0 and not self.lid.isEmpty():
            self.lid_angle = max(-105.0, self.lid_angle - 280.0 * dt)
            self.lid.setP(self.lid_angle)

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.root.removeNode()


class BloodBlade:
    """Homing crescent crimson blood blade launched by Blood Storm."""

    def __init__(
        self,
        parent: NodePath,
        pos: Vec3,
        vel: Vec3,
        damage: float,
        color: tuple[float, float, float, float] = (1.0, 0.14, 0.34, 1.0),
    ) -> None:
        self.pos = Vec3(pos)
        self.vel = Vec3(vel)
        self.damage = damage
        self.color = color
        self.radius = 0.42
        self.life = 3.2
        self.alive = True
        self.trail_cd = 0.0
        self.age = 0.0

        self.node = make_blood_blade_mesh("blood_blade", color=color)
        self.node.setPos(self.pos)
        if self.vel.lengthSquared() > 1e-4:
            self.node.lookAt(Point3(self.pos + self.vel))
        self.node.reparentTo(parent)

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.node.removeNode()


class Coin:
    """Marksman tossed coin for mid-air +RICOSHOT & +RAILCOIN auto-aim ricochets."""

    def __init__(self, parent: NodePath, pos: Vec3, vel: Vec3) -> None:
        self.pos = Vec3(pos)
        self.vel = Vec3(vel)
        self.radius = 1.05
        self.life = 4.0
        self.alive = True
        self.age = 0.0
        self.trail_cd = 0.0

        self.node = make_coin("marksman_coin")
        self.node.setPos(self.pos)
        self.node.reparentTo(parent)

    def update(self, dt: float, arena) -> None:
        if not self.alive:
            return
        self.age += dt
        self.life -= dt
        if self.life <= 0.0:
            self.destroy()
            return

        self.vel.z -= 21.0 * dt
        self.pos += self.vel * dt
        fz = arena.get_floor_z(self.pos.x, self.pos.y, self.pos.z, 0.25)
        if self.pos.z <= fz + 0.15:
            self.destroy()
            return

        self.node.setPos(self.pos)
        self.node.setHpr(self.age * 720.0, self.age * 420.0, 0.0)

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.node.removeNode()


class ExplosiveCore:
    """High-poly Core Eject grenade orb: detonates on impact or mid-air snipe."""

    def __init__(self, parent: NodePath, pos: Vec3, vel: Vec3) -> None:
        self.pos = Vec3(pos)
        self.vel = Vec3(vel)
        self.radius = 0.95
        self.life = 4.5
        self.alive = True
        self.trail_cd = 0.0

        self.node = make_core_mesh("eject_core")
        self.node.setPos(self.pos)
        self.node.reparentTo(parent)

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.node.removeNode()


class ExplosiveBarrel:
    """Destructible high-poly dungeon explosive barrel."""

    def __init__(self, parent: NodePath, pos: Vec3, tex=None) -> None:
        self.pos = Vec3(pos)
        self.radius = 0.85
        self.height = 1.75
        self.hp = 20.0
        self.alive = True
        self.is_boss = False

        if tex is None:
            tex = make_barrel_texture(64)
        self.node = make_explosive_barrel("exp_barrel", tex)
        self.node.setPos(self.pos)
        self.node.reparentTo(parent)

    def body_sphere(self) -> tuple[Vec3, float]:
        return Vec3(self.pos.x, self.pos.y, self.pos.z + 0.9), 0.95

    def take_damage(self, amount: float) -> bool:
        if not self.alive:
            return False
        self.hp -= amount
        if self.hp <= 0.0:
            self.destroy()
            return True
        return False

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.node.removeNode()


class WeaponPickup:
    """Floating rotating high-poly weapon pickup along the dungeon path."""

    PICKUP_COLORS = {
        "smg": (0.2, 0.95, 1.0, 1.0),
        "rocket": (1.0, 0.48, 0.12, 1.0),
        "rail": (1.0, 0.28, 0.92, 1.0),
    }

    PICKUP_LABELS = {
        "smg": "PLASMA SMG",
        "rocket": "HELLFIRE LAUNCHER",
        "rail": "MALICIOUS RAILCANNON",
    }

    def __init__(self, parent: NodePath, weapon_key: str, pos: Vec3) -> None:
        self.weapon_key = weapon_key
        self.label = self.PICKUP_LABELS.get(weapon_key, weapon_key.upper())
        self.pos = Vec3(pos.x, pos.y, pos.z)
        self.alive = True
        self.age = 0.0

        col = self.PICKUP_COLORS.get(weapon_key, (1.0, 1.0, 1.0, 1.0))
        self.root = NodePath(f"wpickup_{weapon_key}")
        self.root.setPos(self.pos)
        self.root.reparentTo(parent)

        ring = make_square_ring("wp_ring", 2.35, 2.35, 0.22, 0.16, bevel=0.04, color=col, emissive=True)
        ring.setP(90.0)
        ring.setPos(0, 0, 0.12)
        ring.reparentTo(self.root)

        self.spin_node = NodePath("wp_spin")
        self.spin_node.setPos(0, 0, 1.25)
        self.spin_node.reparentTo(self.root)

        mesh = make_weapon_pickup_mesh(weapon_key, col)
        mesh.reparentTo(self.spin_node)

        beacon = make_beveled_box("wp_gem", 0.28, 0.28, 0.28, bevel=0.045, color=(1.0, 0.95, 0.55, 1.0), emissive=True)
        beacon.setPos(0, 0, 0.56)
        beacon.setHpr(45.0, 35.0, 0.0)
        beacon.reparentTo(self.spin_node)

    def update(self, dt: float) -> None:
        if not self.alive:
            return
        self.age += dt
        self.spin_node.setH(self.age * 130.0)
        self.spin_node.setZ(1.2 + math.sin(self.age * 3.4) * 0.16)

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.root.removeNode()


class BossPortal:
    """Sculpted swirling descent portal spawned after slaying a Boss."""

    def __init__(self, parent: NodePath, pos: Vec3) -> None:
        self.pos = Vec3(pos.x, pos.y, pos.z)
        self.alive = True
        self.age = 0.0

        self.root = NodePath("boss_portal")
        self.root.setPos(self.pos)
        self.root.reparentTo(parent)

        disc = make_disc("portal_disc", 2.1, segments=24, color=(0.25, 0.85, 1.0, 0.72), emissive=True)
        disc.setPos(0, 0, 0.08)
        disc.reparentTo(self.root)

        self.ring_a = make_torus("portal_r1", 2.15, 0.16, major_seg=28, minor_seg=10, color=(0.3, 0.95, 1.0, 0.96))
        self.ring_a.setPos(0, 0, 0.18)
        self.ring_a.reparentTo(self.root)

        self.ring_b = make_torus("portal_r2", 1.5, 0.13, major_seg=24, minor_seg=10, color=(0.85, 0.35, 1.0, 0.96))
        self.ring_b.setPos(0, 0, 1.45)
        self.ring_b.setP(90.0)
        self.ring_b.reparentTo(self.root)

    def update(self, dt: float) -> None:
        if not self.alive:
            return
        self.age += dt
        self.ring_a.setH(self.age * 110.0)
        self.ring_b.setH(-self.age * 140.0)

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.root.removeNode()


class PlayerRocket:
    """High-poly Hellfire missile fired by Rocket Launcher / Projectile Boost."""

    def __init__(self, parent: NodePath, pos: Vec3, vel: Vec3) -> None:
        self.pos = Vec3(pos)
        self.vel = Vec3(vel)
        self.radius = 0.32
        self.life = 4.0
        self.alive = True
        self.trail_cd = 0.0

        self.node = make_rocket_mesh("player_rocket")
        self.node.setPos(self.pos)
        if self.vel.lengthSquared() > 1e-4:
            self.node.lookAt(self.pos + self.vel)
        self.node.reparentTo(parent)

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.node.removeNode()


class Projectile:
    """High-poly parryable enemy plasma sphere (supports ballistic mortar arcs & explosions)."""

    def __init__(
        self,
        parent: NodePath,
        pos: Vec3,
        vel: Vec3,
        damage: float = 7.0,
        radius: float = 0.36,
        color: tuple[float, float, float, float] = (1.0, 0.35, 0.2, 1.0),
        gravity: float = 0.0,
        explosive_radius: float = 0.0,
    ) -> None:
        self.pos = Vec3(pos)
        self.vel = Vec3(vel)
        self.damage = damage
        self.radius = radius
        self.life = 5.0
        self.alive = True
        self.friendly = False
        self.parryable = True
        self.trail_cd = 0.0
        self.gravity = gravity
        self.explosive_radius = explosive_radius

        self.node = make_plasma_orb_mesh("plasma_bolt", radius, color=color)
        self.node.setPos(self.pos)
        self.node.reparentTo(parent)

    def parry(self, new_dir: Vec3) -> None:
        self.friendly = True
        self.parryable = False
        self.gravity = 0.0
        self.vel = Vec3(new_dir) * 56.0
        self.damage = 120.0
        self.life = 4.0
        self.node.setColorScale(1.8, 1.6, 0.4, 1.0)
        self.node.setScale(1.45)

    def update(self, dt: float, world_scale: float, arena) -> bool:
        if not self.alive:
            return False
        step_dt = dt if self.friendly else dt * world_scale
        self.life -= step_dt
        if self.life <= 0.0:
            self.destroy()
            return False

        if self.gravity > 0.0 and not self.friendly:
            self.vel.z -= self.gravity * step_dt

        move = self.vel * step_dt
        dist = move.length()
        if dist > 1e-6:
            d = arena.raycast(self.pos, move / dist, dist)
            if d < dist - 1e-4:
                self.pos += (move / dist) * d
                self.destroy()
                return True

        self.pos += move
        if self.pos.z <= 0.08:
            self.destroy()
            return True
        self.node.setPos(self.pos)
        self.node.setHpr(self.node.getH() + 360.0 * step_dt, self.node.getP() + 200.0 * step_dt, 0.0)
        return False

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.node.removeNode()


ENEMY_STATS = {
    "striker": {
        "hp": 48.0,
        "speed": 7.0,
        "radius": 0.85,
        "height": 2.2,
        "score": 100,
        "color": (0.95, 0.22, 0.35, 1.0),
        "fire_cd": 1.95,
    },
    "rusher": {
        "hp": 34.0,
        "speed": 10.5,
        "radius": 0.78,
        "height": 1.8,
        "score": 90,
        "color": (1.0, 0.58, 0.12, 1.0),
        "fire_cd": 1.2,
    },
    "heavy": {
        "hp": 115.0,
        "speed": 4.8,
        "radius": 1.2,
        "height": 2.8,
        "score": 220,
        "color": (0.72, 0.28, 1.0, 1.0),
        "fire_cd": 2.6,
    },
    "sniper": {
        "hp": 44.0,
        "speed": 6.2,
        "radius": 0.82,
        "height": 2.3,
        "score": 140,
        "color": (0.22, 0.78, 1.0, 1.0),
        "fire_cd": 2.45,
    },
    "drone": {
        "hp": 38.0,
        "speed": 8.6,
        "radius": 0.85,
        "height": 1.6,
        "score": 120,
        "color": (1.0, 0.36, 0.16, 1.0),
        "fire_cd": 1.85,
    },
    "berserker": {
        "hp": 78.0,
        "speed": 9.6,
        "radius": 0.95,
        "height": 2.2,
        "score": 165,
        "color": (0.95, 0.14, 0.24, 1.0),
        "fire_cd": 1.05,
    },
    "bomber": {
        "hp": 68.0,
        "speed": 5.5,
        "radius": 1.0,
        "height": 2.3,
        "score": 155,
        "color": (0.82, 0.88, 0.18, 1.0),
        "fire_cd": 2.55,
    },
}


class Enemy:
    """High-poly articulated dungeon enemy across 7 archetypes with spherical joints, halos & aerial drones."""

    def __init__(self, parent: NodePath, kind: str, pos: Vec3, wave_scale: float = 1.0) -> None:
        stats = ENEMY_STATS[kind]
        self.kind = kind
        self.blood_type = ENEMY_BLOOD_TYPE.get(kind, "crimson")
        self.is_boss = False
        self.max_hp = stats["hp"] * wave_scale
        self.hp = self.max_hp
        self.speed = stats["speed"]
        self.radius = stats["radius"]
        self.height = stats["height"]
        self.score_value = stats["score"]
        self.base_color = stats["color"]
        self.fire_interval = stats["fire_cd"]

        self.pos = Vec3(pos)
        if kind == "drone" and self.pos.z < 2.0:
            self.pos.z = random.uniform(3.4, 4.6)
        self.vel = Vec3(0, 0, 0)
        self.kb_vel = Vec3(0, 0, 0)
        self.stun_timer = 0.0
        self.hit_flash = 0.0
        self.attack_cd = random.uniform(0.9, max(1.1, self.fire_interval))
        self.strafe_dir = random.choice((-1.0, 1.0))
        self.strafe_timer = random.uniform(1.0, 2.2)
        self.age = random.uniform(0.0, 6.28)
        self.charge_timer = 0.0
        self.lunge_timer = 0.0
        self.lunge_cd = random.uniform(1.5, 3.0)
        self.lunge_dir = Vec3(0, 1, 0)
        self.aim_lock_pos = Vec3(0, 0, 0)
        self.hover_base_z = self.pos.z if kind == "drone" else 0.0
        self.alive = True

        self.root = NodePath(f"enemy_{kind}")
        self.root.setPos(self.pos)
        self.root.reparentTo(parent)

        self.visual = NodePath("visual")
        self.visual.reparentTo(self.root)
        self._build_mesh()
        self._build_hp_bar()

    def _build_mesh(self) -> None:
        rig_root, self.rig = build_enemy_rig(self.kind, self.base_color)
        rig_root.reparentTo(self.visual)
        if "halo" in self.rig:
            self.halo = self.rig["halo"]
        if "saw_l" in self.rig:
            self.saw_l = self.rig["saw_l"]
        if "saw_r" in self.rig:
            self.saw_r = self.rig["saw_r"]

    def _build_hp_bar(self) -> None:
        self.hp_bar_root = NodePath("hp_bar")
        self.hp_bar_root.setPos(0, 0, self.height + 0.45)
        self.hp_bar_root.setBillboardPointEye()
        self.hp_bar_root.setLightOff(1)
        self.hp_bar_root.reparentTo(self.root)

        w = 1.4
        h = 0.16
        cm_bg = CardMaker("hp_bg")
        cm_bg.setFrame(-w * 0.5, w * 0.5, -h * 0.5, h * 0.5)
        bg = self.hp_bar_root.attachNewNode(cm_bg.generate())
        bg.setColor(0.06, 0.08, 0.12, 0.85)
        bg.setTransparency(TransparencyAttrib.MAlpha)

        cm_fg = CardMaker("hp_fg")
        cm_fg.setFrame(0.0, w - 0.06, -(h - 0.05) * 0.5, (h - 0.05) * 0.5)
        self.hp_fg = self.hp_bar_root.attachNewNode(cm_fg.generate())
        self.hp_fg.setPos(-(w - 0.06) * 0.5, -0.01, 0.0)
        self.hp_fg.setColor(1.0, 0.3, 0.35, 0.95)
        self.hp_fg.setTransparency(TransparencyAttrib.MAlpha)
        self.hp_bar_root.hide()

    def body_sphere(self) -> tuple[Vec3, float]:
        return Vec3(self.pos.x, self.pos.y, self.pos.z + self.height * 0.46), self.radius * 1.1

    def crit_sphere(self) -> tuple[Vec3, float]:
        if self.kind == "rusher":
            return Vec3(self.pos.x, self.pos.y, self.pos.z + 1.05), 0.52
        if self.kind == "heavy":
            return Vec3(self.pos.x, self.pos.y, self.pos.z + 2.38), 0.55
        if self.kind == "sniper":
            return Vec3(self.pos.x, self.pos.y, self.pos.z + 1.95), 0.48
        if self.kind == "drone":
            return Vec3(self.pos.x, self.pos.y, self.pos.z + 0.80), 0.55
        if self.kind == "berserker":
            return Vec3(self.pos.x, self.pos.y, self.pos.z + 1.85), 0.50
        if self.kind == "bomber":
            return Vec3(self.pos.x, self.pos.y, self.pos.z + 1.95), 0.56
        return Vec3(self.pos.x, self.pos.y, self.pos.z + 1.82), 0.46

    def take_damage(self, amount: float, impulse: Vec3 | None = None, stun: float = 0.0) -> bool:
        if not self.alive:
            return False
        self.hp -= amount
        self.hit_flash = 0.08
        if impulse is not None:
            self.kb_vel += impulse
        if stun > self.stun_timer:
            self.stun_timer = stun

        if self.hp <= 0.0:
            self.hp = 0.0
            self.destroy()
            return True

        self.hp_bar_root.show()
        frac = max(0.01, self.hp / self.max_hp)
        self.hp_fg.setScale(frac, 1.0, 1.0)
        return False

    def update(
        self,
        dt: float,
        world_scale: float,
        player_pos: Vec3,
        arena,
        spawn_projectile_cb,
        hurt_player_cb,
        vfx: VFXManager | None = None,
    ) -> None:
        if not self.alive:
            return

        step_dt = dt * world_scale
        self.age += step_dt

        if self.hit_flash > 0.0:
            self.hit_flash -= dt
            self.visual.setColorScale(2.8, 2.8, 2.8, 1.0)
        else:
            self.visual.clearColorScale()

        if self.stun_timer > 0.0:
            self.stun_timer = max(0.0, self.stun_timer - step_dt)

        to_player = player_pos - self.pos
        flat_to_player = Vec3(to_player.x, to_player.y, 0.0)
        flat_dist = flat_to_player.length()
        dir_xy = (flat_to_player / flat_dist) if flat_dist > 1e-4 else Vec3(0, 1, 0)

        move_xy = Vec3(0, 0, 0)
        if self.stun_timer <= 0.0:
            if self.kind == "rusher":
                move_xy = dir_xy * self.speed
                self.attack_cd -= step_dt
                if (player_pos - self.pos).length() < self.radius + 1.1 and self.attack_cd <= 0.0:
                    self.attack_cd = self.fire_interval
                    hurt_player_cb(9.0)
            elif self.kind == "striker":
                self.strafe_timer -= step_dt
                if self.strafe_timer <= 0.0:
                    self.strafe_timer = random.uniform(1.0, 2.0)
                    self.strafe_dir *= -1.0
                perp = Vec3(-dir_xy.y, dir_xy.x, 0.0) * self.strafe_dir
                if flat_dist > 18.0:
                    move_xy = dir_xy * self.speed + perp * (self.speed * 0.45)
                elif flat_dist < 10.0:
                    move_xy = -dir_xy * (self.speed * 0.7) + perp * (self.speed * 0.7)
                else:
                    move_xy = perp * (self.speed * 0.85)

                self.attack_cd -= step_dt
                if self.attack_cd <= 0.0 and flat_dist < 36.0:
                    self.attack_cd = self.fire_interval
                    muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 1.35)
                    target = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.3)
                    aim = target - muzzle
                    if aim.lengthSquared() > 1e-5:
                        aim.normalize()
                        spawn_projectile_cb(muzzle, aim * 17.5, 7.0, (1.0, 0.35, 0.2, 1.0))
            elif self.kind == "sniper":
                self.strafe_timer -= step_dt
                if self.strafe_timer <= 0.0:
                    self.strafe_timer = random.uniform(1.2, 2.4)
                    self.strafe_dir *= -1.0
                perp = Vec3(-dir_xy.y, dir_xy.x, 0.0) * self.strafe_dir
                if self.charge_timer > 0.0:
                    self.charge_timer -= step_dt
                    muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 1.45)
                    if vfx is not None:
                        vfx.spawn_beam(muzzle, self.aim_lock_pos, color=(0.3, 0.96, 1.0, 0.55), thickness=0.018, duration=0.04)
                    if self.charge_timer <= 0.0:
                        aim = self.aim_lock_pos - muzzle
                        if aim.lengthSquared() > 1e-5:
                            aim.normalize()
                            spawn_projectile_cb(muzzle, aim * 30.0, 11.0, (0.28, 0.96, 1.0, 1.0))
                else:
                    if flat_dist > 30.0:
                        move_xy = dir_xy * self.speed
                    elif flat_dist < 17.0:
                        move_xy = -dir_xy * (self.speed * 0.85) + perp * (self.speed * 0.5)
                    else:
                        move_xy = perp * (self.speed * 0.75)
                    self.attack_cd -= step_dt
                    if self.attack_cd <= 0.0 and flat_dist < 48.0:
                        self.attack_cd = self.fire_interval
                        self.charge_timer = 0.45
                        self.aim_lock_pos = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.25)
            elif self.kind == "drone":
                self.strafe_timer -= step_dt
                if self.strafe_timer <= 0.0:
                    self.strafe_timer = random.uniform(1.2, 2.2)
                    self.strafe_dir *= -1.0
                perp = Vec3(-dir_xy.y, dir_xy.x, 0.0) * self.strafe_dir
                radial = dir_xy * (self.speed * 0.5) if flat_dist > 16.0 else (-dir_xy * (self.speed * 0.4) if flat_dist < 8.5 else Vec3(0, 0, 0))
                move_xy = perp * (self.speed * 0.9) + radial
                self.attack_cd -= step_dt
                if self.attack_cd <= 0.0 and flat_dist < 38.0:
                    self.attack_cd = self.fire_interval
                    muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 0.8)
                    aim = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.25) - muzzle
                    if aim.lengthSquared() > 1e-5:
                        aim.normalize()
                        side = Vec3(-aim.y, aim.x, 0.0)
                        if side.lengthSquared() > 1e-5:
                            side.normalize()
                        for off in (-0.35, 0.35):
                            spawn_projectile_cb(muzzle + side * off, aim * 16.5, 6.0, (1.0, 0.48, 0.16, 1.0))
            elif self.kind == "berserker":
                if self.lunge_timer > 0.0:
                    self.lunge_timer -= step_dt
                    move_xy = self.lunge_dir * 20.5
                else:
                    move_xy = dir_xy * self.speed
                    self.lunge_cd -= step_dt
                    if self.lunge_cd <= 0.0 and 4.0 < flat_dist < 16.0:
                        self.lunge_cd = 3.6
                        self.lunge_timer = 0.55
                        self.lunge_dir = Vec3(dir_xy)
                        if vfx is not None:
                            vfx.spawn_sparks(self.pos + Vec3(0, 0, 1.1), color=(1.0, 0.45, 0.18, 1.0), count=6, speed=7.0)
                self.attack_cd -= step_dt
                if (player_pos - self.pos).length() < self.radius + 1.25 and self.attack_cd <= 0.0:
                    self.attack_cd = self.fire_interval
                    hurt_player_cb(11.0)
            elif self.kind == "bomber":
                self.strafe_timer -= step_dt
                if self.strafe_timer <= 0.0:
                    self.strafe_timer = random.uniform(1.4, 2.5)
                    self.strafe_dir *= -1.0
                perp = Vec3(-dir_xy.y, dir_xy.x, 0.0) * self.strafe_dir
                if flat_dist > 24.0:
                    move_xy = dir_xy * self.speed
                elif flat_dist < 11.0:
                    move_xy = -dir_xy * (self.speed * 0.7) + perp * (self.speed * 0.5)
                else:
                    move_xy = perp * (self.speed * 0.7)
                self.attack_cd -= step_dt
                if self.attack_cd <= 0.0 and flat_dist < 40.0:
                    self.attack_cd = self.fire_interval
                    muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 1.95)
                    vel = dir_xy * min(16.0, max(7.5, flat_dist * 0.58)) + Vec3(0.0, 0.0, 9.5 + flat_dist * 0.16)
                    spawn_projectile_cb(muzzle, vel, 10.0, (0.88, 0.94, 0.18, 1.0), gravity=18.0, explosive_radius=4.2)
            else:
                if flat_dist > 16.0:
                    move_xy = dir_xy * self.speed
                elif flat_dist < 9.0:
                    move_xy = -dir_xy * (self.speed * 0.45)
                else:
                    perp = Vec3(-dir_xy.y, dir_xy.x, 0.0) * self.strafe_dir
                    move_xy = perp * (self.speed * 0.6)

                self.attack_cd -= step_dt
                if self.attack_cd <= 0.0 and flat_dist < 38.0:
                    self.attack_cd = self.fire_interval
                    muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 1.6)
                    target = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.3)
                    base_aim = target - muzzle
                    if base_aim.lengthSquared() > 1e-5:
                        base_aim.normalize()
                        side = Vec3(-base_aim.y, base_aim.x, 0.0)
                        if side.lengthSquared() > 1e-5:
                            side.normalize()
                        for spread in (-0.15, 0.0, 0.15):
                            shot_dir = base_aim + side * spread
                            shot_dir.normalize()
                            spawn_projectile_cb(muzzle, shot_dir * 15.5, 7.0, (0.95, 0.35, 1.0, 1.0))

        nx = self.pos.x + (move_xy.x + self.kb_vel.x) * step_dt
        ny = self.pos.y + (move_xy.y + self.kb_vel.y) * step_dt
        nx, ny = arena.resolve_horizontal(nx, ny, self.pos.z, self.radius, self.height)

        if self.kind == "drone":
            ceil_lim = arena.get_ceiling_z(ny) - 1.4
            target_z = min(ceil_lim, max(2.8, self.hover_base_z + math.sin(self.age * 2.5) * 0.55))
            nz = self.pos.z + (target_z - self.pos.z) * min(1.0, step_dt * 4.5)
        else:
            self.vel.z += self.kb_vel.z
            self.kb_vel.z = 0.0
            self.vel.z -= 26.0 * step_dt
            nz = self.pos.z + self.vel.z * step_dt
            floor_z = arena.get_floor_z(nx, ny, self.pos.z, self.radius)
            if nz <= floor_z:
                nz = floor_z
                if self.vel.z < 0.0:
                    self.vel.z = 0.0

        decay = math.exp(-7.5 * step_dt)
        self.kb_vel.x *= decay
        self.kb_vel.y *= decay

        self.pos.set(nx, ny, nz)
        self.root.setPos(self.pos)

        yaw = math.degrees(math.atan2(-dir_xy.x, dir_xy.y))
        self.visual.setH(yaw)
        bob = math.sin(self.age * 4.5) * 0.05 if self.kind != "drone" else math.sin(self.age * 4.5) * 0.08
        self.visual.setZ(bob)
        move_spd = math.hypot(move_xy.x, move_xy.y)
        animate_enemy_rig(
            self.kind,
            self.rig,
            self.age,
            move_spd,
            charge_timer=self.charge_timer,
            lunge_timer=self.lunge_timer,
        )

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.root.removeNode()


BOSS_SPECS = {
    "iron_warden": {
        "name": "IRON WARDEN",
        "title": "JUGGERNAUT",
        "hp": 520.0,
        "speed": 4.6,
        "radius": 2.0,
        "height": 4.6,
        "score": 1500,
        "color": (0.82, 0.20, 0.25, 1.0),
    },
    "chrono_lich": {
        "name": "CHRONO LICH",
        "title": "ARCANE CASTER",
        "hp": 460.0,
        "speed": 5.8,
        "radius": 1.85,
        "height": 4.3,
        "score": 1800,
        "color": (0.58, 0.24, 1.0, 1.0),
    },
    "crimson_seraph": {
        "name": "CRIMSON SERAPH",
        "title": "AERIAL STRIKER",
        "hp": 500.0,
        "speed": 8.5,
        "radius": 1.9,
        "height": 4.2,
        "score": 2100,
        "color": (1.0, 0.68, 0.16, 1.0),
    },
    "void_reaper": {
        "name": "VOID REAPER",
        "title": "BLINK ASSASSIN",
        "hp": 540.0,
        "speed": 7.8,
        "radius": 1.85,
        "height": 4.3,
        "score": 2400,
        "color": (0.72, 0.20, 1.0, 1.0),
    },
    "doom_architect": {
        "name": "DOOM ARCHITECT",
        "title": "SIEGE COLOSSUS",
        "hp": 660.0,
        "speed": 4.2,
        "radius": 2.3,
        "height": 5.2,
        "score": 3000,
        "color": (0.92, 0.14, 0.22, 1.0),
    },
    "solar_archon": {
        "name": "SOLAR ARCHON",
        "title": "RADIANT OVERLORD",
        "hp": 620.0,
        "speed": 7.2,
        "radius": 2.0,
        "height": 4.5,
        "score": 3400,
        "color": (1.0, 0.84, 0.20, 1.0),
    },
}


class Boss:
    """High-poly multi-class Dungeon Boss across 6 distinct boss archetypes."""

    def __init__(
        self,
        parent: NodePath,
        boss_class: str,
        pos: Vec3,
        floor_scale: float = 1.0,
    ) -> None:
        spec = BOSS_SPECS[boss_class]
        self.boss_class = boss_class
        self.blood_type = BOSS_BLOOD_TYPE.get(boss_class, "crimson")
        self.name = spec["name"]
        self.title = spec["title"]
        self.is_boss = True
        self.max_hp = spec["hp"] * floor_scale
        self.hp = self.max_hp
        self.speed = spec["speed"]
        self.radius = spec["radius"]
        self.height = spec["height"]
        self.score_value = spec["score"]
        self.base_color = spec["color"]

        self.pos = Vec3(pos)
        self.kb_vel = Vec3(0, 0, 0)
        self.hit_flash = 0.0
        self.stun_timer = 0.0
        self.age = 0.0
        self.alive = True

        self.attack_cd = 1.4
        self.special_cd = 4.2
        self.stomp_windup = 0.0
        self.dive_timer = 0.0
        self.dive_dir = Vec3(0, -1, 0)
        self.blood_spill_accum = 0.0
        self.salvo_toggle = False
        self.hover_z = 4.2 if boss_class in ("crimson_seraph", "solar_archon") else 0.05

        self.root = NodePath(f"boss_{boss_class}")
        self.root.setPos(self.pos)
        self.root.reparentTo(parent)

        self.visual = NodePath("boss_visual")
        self.visual.reparentTo(self.root)
        self._build_mesh()

    def _build_mesh(self) -> None:
        rig_root, self.rig = build_boss_rig(self.boss_class, self.base_color)
        rig_root.reparentTo(self.visual)
        for rname in ("ring_1", "ring_2", "ring_3"):
            if rname in self.rig:
                setattr(self, rname, self.rig[rname])

    def body_sphere(self) -> tuple[Vec3, float]:
        return Vec3(self.pos.x, self.pos.y, self.pos.z + self.height * 0.48), self.radius * 1.15

    def crit_sphere(self) -> tuple[Vec3, float]:
        crit_z = {
            "iron_warden": 4.15,
            "chrono_lich": 3.55,
            "crimson_seraph": 3.65,
            "void_reaper": 3.65,
            "doom_architect": 4.25,
            "solar_archon": 3.75,
        }.get(self.boss_class, 3.65)
        return Vec3(self.pos.x, self.pos.y, self.pos.z + crit_z), 0.82

    def take_damage(
        self,
        amount: float,
        impulse: Vec3 | None = None,
        stun: float = 0.0,
        spill_blood_cb=None,
    ) -> bool:
        if not self.alive:
            return False
        self.hp -= amount
        self.hit_flash = 0.07
        if impulse is not None:
            self.kb_vel += impulse * 0.18
        if stun > 0.0:
            self.stun_timer = max(self.stun_timer, stun * 0.25)

        self.blood_spill_accum += amount
        if spill_blood_cb is not None and self.blood_spill_accum >= 65.0:
            self.blood_spill_accum -= 65.0
            spill_blood_cb(self.pos)

        if self.hp <= 0.0:
            self.hp = 0.0
            self.destroy()
            return True
        return False

    def update(
        self,
        dt: float,
        world_scale: float,
        player_pos: Vec3,
        arena,
        vfx: VFXManager,
        spawn_projectile_cb,
        hurt_player_cb,
        summon_minion_cb,
        stomp_shock_cb,
    ) -> None:
        if not self.alive:
            return

        step_dt = dt * world_scale
        self.age += step_dt

        if self.hit_flash > 0.0:
            self.hit_flash -= dt
            self.visual.setColorScale(2.4, 2.4, 2.4, 1.0)
        else:
            self.visual.clearColorScale()

        to_player = player_pos - self.pos
        flat = Vec3(to_player.x, to_player.y, 0.0)
        flat_dist = flat.length()
        dir_xy = (flat / flat_dist) if flat_dist > 1e-4 else Vec3(0, -1, 0)

        move_xy = Vec3(0, 0, 0)

        if self.boss_class == "iron_warden":
            if self.stomp_windup > 0.0:
                self.stomp_windup -= step_dt
                if self.stomp_windup <= 0.0:
                    stomp_shock_cb(self.pos, 14.0, 14.0)
            else:
                if flat_dist > 7.5:
                    move_xy = dir_xy * self.speed
                self.attack_cd -= step_dt
                if self.attack_cd <= 0.0:
                    self.attack_cd = 1.95
                    muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 2.7)
                    aim = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.3) - muzzle
                    if aim.lengthSquared() > 1e-5:
                        aim.normalize()
                        side = Vec3(-aim.y, aim.x, 0.0)
                        if side.lengthSquared() > 1e-5:
                            side.normalize()
                        for sp in (-0.24, -0.12, 0.0, 0.12, 0.24):
                            d = aim + side * sp
                            d.normalize()
                            spawn_projectile_cb(muzzle, d * 16.0, 8.0, (1.0, 0.28, 0.22, 1.0))

                self.special_cd -= step_dt
                if self.special_cd <= 0.0 and flat_dist < 16.0:
                    self.special_cd = 5.5
                    self.stomp_windup = 0.65
                    vfx.spawn_shockwave(self.pos, max_radius=5.0, color=(1.0, 0.35, 0.15, 0.9), duration=0.55)

        elif self.boss_class == "chrono_lich":
            perp = Vec3(-dir_xy.y, dir_xy.x, 0.0)
            move_xy = perp * (self.speed * 0.75)
            self.attack_cd -= step_dt
            if self.attack_cd <= 0.0:
                self.attack_cd = 2.1
                muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 2.4)
                for k in range(8):
                    ang = 2.0 * math.pi * k / 8.0 + self.age
                    d = Vec3(math.cos(ang), math.sin(ang), -0.04)
                    d.normalize()
                    spawn_projectile_cb(muzzle, d * 14.5, 8.0, (0.72, 0.32, 1.0, 1.0))

            self.special_cd -= step_dt
            if self.special_cd <= 0.0:
                self.special_cd = 5.5
                vfx.spawn_shockwave(self.pos, max_radius=6.0, color=(0.7, 0.3, 1.0, 0.9), duration=0.35)
                pillars = arena.room_spawns["boss_pillars"]
                choices = [p for p in pillars if (p - self.pos).length() > 8.0]
                if choices:
                    dest = random.choice(choices)
                    self.pos.set(dest.x * 0.75, dest.y, 0.05)
                vfx.spawn_shockwave(self.pos, max_radius=6.0, color=(0.35, 0.95, 1.0, 0.9), duration=0.35)
                summon_minion_cb(self.pos)

        elif self.boss_class == "crimson_seraph":
            if self.dive_timer > 0.0:
                self.dive_timer -= step_dt
                move_xy = self.dive_dir * (self.speed * 1.9)
                self.hover_z = max(1.2, self.hover_z - 5.5 * step_dt)
                if (player_pos - self.pos).length() < self.radius + 1.5:
                    hurt_player_cb(12.0)
                    self.dive_timer = 0.0
            else:
                self.hover_z += (4.4 + math.sin(self.age * 2.4) * 1.1 - self.hover_z) * min(1.0, step_dt * 3.0)
                perp = Vec3(-dir_xy.y, dir_xy.x, 0.0)
                move_xy = perp * self.speed + (dir_xy * 3.5 if flat_dist > 18.0 else Vec3(0, 0, 0))

                self.attack_cd -= step_dt
                if self.attack_cd <= 0.0:
                    self.attack_cd = 1.65
                    muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 2.0)
                    aim = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.2) - muzzle
                    if aim.lengthSquared() > 1e-5:
                        aim.normalize()
                        side = Vec3(-aim.y, aim.x, 0.0)
                        if side.lengthSquared() > 1e-5:
                            side.normalize()
                        for sp in (-0.12, 0.0, 0.12):
                            d = aim + side * sp
                            d.normalize()
                            spawn_projectile_cb(muzzle, d * 19.0, 8.0, (1.0, 0.85, 0.25, 1.0))

                self.special_cd -= step_dt
                if self.special_cd <= 0.0:
                    self.special_cd = 5.0
                    self.dive_timer = 1.1
                    self.dive_dir = Vec3(dir_xy.x, dir_xy.y, 0.0)

        elif self.boss_class == "void_reaper":
            perp = Vec3(-dir_xy.y, dir_xy.x, 0.0)
            move_xy = perp * (self.speed * 0.85) + (dir_xy * (self.speed * 0.55) if flat_dist > 14.0 else Vec3(0, 0, 0))
            self.attack_cd -= step_dt
            if self.attack_cd <= 0.0:
                self.attack_cd = 1.45
                muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 2.5)
                aim = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.25) - muzzle
                if aim.lengthSquared() > 1e-5:
                    aim.normalize()
                    side = Vec3(-aim.y, aim.x, 0.0)
                    if side.lengthSquared() > 1e-5:
                        side.normalize()
                    for sp in (-0.16, 0.0, 0.16):
                        d = aim + side * sp
                        d.normalize()
                        spawn_projectile_cb(muzzle, d * 21.0, 8.0, (0.88, 0.28, 1.0, 1.0))

            self.special_cd -= step_dt
            if self.special_cd <= 0.0:
                self.special_cd = 4.4
                vfx.spawn_shockwave(self.pos, max_radius=6.0, color=(0.75, 0.22, 1.0, 0.92), duration=0.35)
                flank = Vec3(-dir_xy.y, dir_xy.x, 0.0) * random.choice((-9.0, 9.0))
                bx = max(-22.0, min(22.0, player_pos.x + flank.x))
                by = max(19.0, min(62.0, player_pos.y + flank.y))
                self.pos.set(bx, by, 0.05)
                vfx.spawn_shockwave(self.pos, max_radius=6.5, color=(1.0, 0.35, 0.95, 0.95), duration=0.35)
                muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 2.5)
                aim = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.25) - muzzle
                if aim.lengthSquared() > 1e-5:
                    aim.normalize()
                    side = Vec3(-aim.y, aim.x, 0.0)
                    if side.lengthSquared() > 1e-5:
                        side.normalize()
                    for sp in (-0.30, -0.15, 0.0, 0.15, 0.30):
                        d = aim + side * sp
                        d.normalize()
                        spawn_projectile_cb(muzzle, d * 18.5, 9.0, (1.0, 0.35, 0.95, 1.0))

        elif self.boss_class == "doom_architect":
            enraged = self.hp < self.max_hp * 0.5
            rate_mult = 1.28 if enraged else 1.0
            if flat_dist > 9.0:
                move_xy = dir_xy * (self.speed * (1.2 if enraged else 1.0))

            self.attack_cd -= step_dt * rate_mult
            if self.attack_cd <= 0.0:
                self.attack_cd = 1.95
                self.salvo_toggle = not self.salvo_toggle
                muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 3.4)
                aim = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.3) - muzzle
                if aim.lengthSquared() > 1e-5:
                    aim.normalize()
                    side = Vec3(-aim.y, aim.x, 0.0)
                    if side.lengthSquared() > 1e-5:
                        side.normalize()
                    if self.salvo_toggle:
                        for sp in (-0.28, 0.0, 0.28):
                            vel = (dir_xy + side * sp) * min(17.5, max(8.0, flat_dist * 0.55)) + Vec3(0, 0, 9.5 + flat_dist * 0.15)
                            spawn_projectile_cb(
                                muzzle, vel, 10.0, (1.0, 0.62, 0.15, 1.0), gravity=16.0, explosive_radius=4.5
                            )
                    else:
                        for sp in (-0.26, -0.13, 0.0, 0.13, 0.26):
                            d = aim + side * sp
                            d.normalize()
                            spawn_projectile_cb(muzzle, d * 17.5, 8.0, (1.0, 0.24, 0.24, 1.0))

            self.special_cd -= step_dt * rate_mult
            if self.special_cd <= 0.0:
                self.special_cd = 5.2
                if enraged and flat_dist < 13.5:
                    stomp_shock_cb(self.pos, 13.5, 14.0)
                else:
                    muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 3.0)
                    vfx.spawn_shockwave(self.pos, max_radius=6.5, color=(1.0, 0.35, 0.18, 0.94), duration=0.4)
                    for k in range(10):
                        ang = 2.0 * math.pi * k / 10.0 + self.age
                        d = Vec3(math.cos(ang), math.sin(ang), -0.05)
                        d.normalize()
                        spawn_projectile_cb(muzzle, d * 15.0, 8.0, (1.0, 0.3, 0.2, 1.0))
                    summon_minion_cb(self.pos, kind="drone")

        else:
            # Solar Archon: hovering radiant overlord with 3 rotating gyro rings & starbursts
            self.hover_z += (3.8 + math.sin(self.age * 2.2) * 0.95 - self.hover_z) * min(1.0, step_dt * 3.0)
            perp = Vec3(-dir_xy.y, dir_xy.x, 0.0)
            move_xy = perp * (self.speed * 0.9) + (dir_xy * 3.2 if flat_dist > 17.0 else Vec3(0, 0, 0))

            self.attack_cd -= step_dt
            if self.attack_cd <= 0.0:
                self.attack_cd = 1.55
                self.salvo_toggle = not self.salvo_toggle
                muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 2.35)
                if self.salvo_toggle:
                    aim = Vec3(player_pos.x, player_pos.y, player_pos.z + 1.25) - muzzle
                    if aim.lengthSquared() > 1e-5:
                        aim.normalize()
                        side = Vec3(-aim.y, aim.x, 0.0)
                        if side.lengthSquared() > 1e-5:
                            side.normalize()
                        for sp in (-0.11, 0.0, 0.11):
                            d = aim + side * sp
                            d.normalize()
                            spawn_projectile_cb(muzzle, d * 22.0, 8.0, (1.0, 0.92, 0.30, 1.0))
                else:
                    for k in range(6):
                        ang = 2.0 * math.pi * k / 6.0 + self.age * 1.6
                        d = Vec3(math.cos(ang), math.sin(ang), -0.10)
                        d.normalize()
                        spawn_projectile_cb(muzzle, d * 16.0, 8.0, (1.0, 0.72, 0.18, 1.0))

            self.special_cd -= step_dt
            if self.special_cd <= 0.0:
                self.special_cd = 5.4
                self.pos.set(random.uniform(-6.0, 6.0), 44.0, self.hover_z)
                vfx.spawn_shockwave(self.pos, max_radius=8.0, color=(1.0, 0.92, 0.32, 0.96), duration=0.45)
                muzzle = Vec3(self.pos.x, self.pos.y, self.pos.z + 2.4)
                for k in range(12):
                    ang = 2.0 * math.pi * k / 12.0 + self.age
                    d = Vec3(math.cos(ang), math.sin(ang), -0.08)
                    d.normalize()
                    spawn_projectile_cb(muzzle, d * 15.5, 8.0, (1.0, 0.88, 0.25, 1.0))
                summon_minion_cb(self.pos, kind=random.choice(("sniper", "drone")))

        nx = self.pos.x + (move_xy.x + self.kb_vel.x) * step_dt
        ny = self.pos.y + (move_xy.y + self.kb_vel.y) * step_dt
        nx = max(-23.0, min(23.0, nx))
        ny = max(18.5, min(63.0, ny))
        nx, ny = arena.resolve_horizontal(nx, ny, self.pos.z, self.radius, self.height)

        nz = self.hover_z if self.boss_class in ("crimson_seraph", "solar_archon") else arena.get_floor_z(nx, ny, self.pos.z, self.radius)
        decay = math.exp(-7.5 * step_dt)
        self.kb_vel.x *= decay
        self.kb_vel.y *= decay

        self.pos.set(nx, ny, nz)
        self.root.setPos(self.pos)

        yaw = math.degrees(math.atan2(-dir_xy.x, dir_xy.y))
        self.visual.setH(yaw)
        move_spd = math.hypot(move_xy.x, move_xy.y)
        enraged = self.hp < self.max_hp * 0.5
        animate_boss_rig(
            self.boss_class,
            self.rig,
            self.age,
            move_spd,
            stomp_windup=self.stomp_windup,
            dive_timer=self.dive_timer,
            enraged=enraged,
        )
        if self.boss_class == "chrono_lich":
            self.visual.setZ(0.25 + math.sin(self.age * 3.5) * 0.18)
        elif self.boss_class == "void_reaper":
            self.visual.setZ(0.20 + math.sin(self.age * 4.0) * 0.16)

    def destroy(self) -> None:
        if self.alive:
            self.alive = False
            self.root.removeNode()
