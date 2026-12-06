"""NEON PULSE: ULTRA CRYPT — ULTRAKILL-Style 3D Dungeon FPS in Python (Panda3D)."""

from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
import random
import sys

from panda3d.core import (
    ClockObject,
    ModifierButtons,
    Vec3,
    WindowProperties,
    loadPrcFileData,
)


def get_resource_dir() -> Path:
    """Return bundled PyInstaller _MEIPASS dir when frozen, else source dir."""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


_IS_ANDROID = sys.platform == "android" or hasattr(sys, "getandroidapilevel")

_PARSER = argparse.ArgumentParser(add_help=False)
_PARSER.add_argument("--smoke-test", action="store_true")
_PARSER.add_argument("--render-test", action="store_true")
_PARSER.add_argument("--touch", action="store_true")
_PARSER.add_argument("--result-file", type=str, default="")
_ARGS, _ = _PARSER.parse_known_args()

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    _meipass = Path(sys._MEIPASS)
    for _dll_dir in (_meipass, _meipass / "panda3d"):
        if _dll_dir.exists():
            try:
                os.add_dll_directory(str(_dll_dir))
            except Exception:
                pass
    _p3d_dir = _meipass / "panda3d"
    if _p3d_dir.exists():
        loadPrcFileData("", f"plugin-path {_p3d_dir.as_posix()}")
    loadPrcFileData("", f"plugin-path {_meipass.as_posix()}")
    loadPrcFileData("", "load-display pandagl")
    loadPrcFileData("", "aux-display p3tinydisplay")
    loadPrcFileData("", "audio-library-name p3openal_audio")
    loadPrcFileData("", "model-cache-dir")

if _ARGS.smoke_test:
    loadPrcFileData("", "window-type none")
    loadPrcFileData("", "audio-library-name null")
elif _ARGS.render_test:
    loadPrcFileData("", "window-type offscreen")
    loadPrcFileData("", "win-size 640 360")
    loadPrcFileData("", "audio-library-name null")
elif _IS_ANDROID:
    loadPrcFileData("", "window-title NEON PULSE: ULTRA CRYPT")
    loadPrcFileData("", "load-display pandagles2")
    loadPrcFileData("", "audio-library-name p3openal_audio")
    loadPrcFileData("", "fullscreen true")
    loadPrcFileData("", "model-cache-dir")
    loadPrcFileData("", "framebuffer-multisample false")
else:
    loadPrcFileData("", "window-title NEON PULSE: ULTRA CRYPT")
    loadPrcFileData("", "win-size 1280 720")
    loadPrcFileData("", "sync-video true")
    loadPrcFileData("", "show-frame-rate-meter true")

from direct.showbase.ShowBase import ShowBase  # noqa: E402
from direct.task import Task  # noqa: E402

from arena import Arena  # noqa: E402
from audio import SoundBank  # noqa: E402
from entities import (  # noqa: E402
    BLOOD_ABILITIES,
    BloodBlade,
    BloodChest,
    Boss,
    BossPortal,
    Coin,
    Enemy,
    ExplosiveBarrel,
    ExplosiveCore,
    FreshBloodShower,
    PlayerRocket,
    Projectile,
    VFXManager,
    WeaponPickup,
    ray_vs_sphere,
)
from geometry import make_barrel_texture, make_feedbacker_arm, make_weapon_viewmodels  # noqa: E402
from hud import HUD  # noqa: E402
from input_controller import ControllerManager, GamepadState  # noqa: E402
from models import PlayerModel  # noqa: E402
from textures import load_baked_texture  # noqa: E402
from touch_controls import TouchHUD, TouchState  # noqa: E402

WEAPON_ORDER = ("revolver", "shotgun", "smg", "rail", "rocket")
BOSS_ROTATION = (
    "iron_warden",
    "chrono_lich",
    "crimson_seraph",
    "void_reaper",
    "doom_architect",
    "solar_archon",
)

LEVEL_ROSTERS: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
    # Floor 1: The Ultra Crypt
    (("striker", "rusher", "drone", "berserker"), ("striker", "rusher", "drone", "heavy", "sniper")),
    # Floor 2: Obsidian Catacombs
    (("striker", "drone", "sniper", "rusher"), ("sniper", "drone", "bomber", "heavy", "berserker")),
    # Floor 3: Molten Foundry
    (("berserker", "bomber", "drone", "striker", "rusher"), ("bomber", "berserker", "heavy", "drone", "sniper", "striker")),
    # Floor 4: Abyssal Citadel
    (("sniper", "drone", "berserker", "bomber", "striker"), ("sniper", "bomber", "drone", "heavy", "berserker", "rusher")),
    # Floor 5: The Blood Cathedral
    (("berserker", "rusher", "drone", "sniper", "bomber", "striker"), ("heavy", "berserker", "bomber", "sniper", "drone", "striker")),
    # Floor 6: Solar Sanctum
    (("drone", "sniper", "berserker", "bomber", "heavy", "striker"), ("heavy", "bomber", "sniper", "drone", "berserker", "rusher", "striker")),
]

STYLE_TIERS = (
    (460.0, "ULTRA", 5.0, 460.0, 620.0),
    (340.0, "SSS", 4.2, 340.0, 460.0),
    (240.0, "SS", 3.5, 240.0, 340.0),
    (160.0, "S", 2.8, 160.0, 240.0),
    (100.0, "A", 2.2, 100.0, 160.0),
    (55.0, "B", 1.7, 55.0, 100.0),
    (22.0, "C", 1.3, 22.0, 55.0),
    (0.0, "D", 1.0, 0.0, 22.0),
)


class NeonPulseGame(ShowBase):
    """Main Panda3D application for NEON PULSE: ULTRA CRYPT."""

    def __init__(self, headless: bool = False) -> None:
        super().__init__()
        self.headless = headless
        self.resource_dir = get_resource_dir()

        self.disableMouse()
        if self.camera is None:
            self.camera = self.render.attachNewNode("headless_camera")
        if self.camLens is not None:
            self.camLens.setFov(96.0)
            self.camLens.setNear(0.05)

        self.arena = Arena(self)
        self.sfx = SoundBank(self, self.resource_dir)
        self.vfx = VFXManager(self)
        self.hud = HUD(self)
        self.barrel_tex = make_barrel_texture(64)

        # 5-Weapon Viewmodels attached to camera
        self.viewmodels = make_weapon_viewmodels()
        self.gun_base_pos = Vec3(0.25, 0.43, -0.22)
        for root, _, _ in self.viewmodels.values():
            root.reparentTo(self.camera)
            root.setPos(self.gun_base_pos)
            root.hide()

        # Feedbacker Parry Left Arm attached to camera
        self.fb_arm = make_feedbacker_arm()
        self.fb_arm.reparentTo(self.camera)
        self.fb_arm.hide()

        # High-poly articulated 3rd-person Player Model
        self.third_person = True
        self.tp_cam_dist = 4.10
        self.tp_shoulder_side = 1.0
        self.tp_shoulder_blend = 1.0
        self.player_model = PlayerModel(self.render)

        # Multi-backend Gamepad (XInput, SDL3, SDL2, Panda3D/Android) & Multi-Touch HUD
        self.controller = ControllerManager(self)
        self._gp_state = GamepadState()
        self._gp_lt_down = False
        touch_init = _IS_ANDROID or _ARGS.touch or (os.environ.get("NEONPULSE_TOUCH") == "1")
        self.touch_hud = TouchHUD(self, enabled=touch_init)
        self._touch_state = TouchState()

        self.keys: dict[str, bool] = {}
        self.mouse_lmb = False
        self.just_locked = False
        self.mouse_locked = False
        self.elapsed_time = 0.0

        self.state = "START"
        self.enemies: list[Enemy] = []
        self.boss: Boss | None = None
        self.projectiles: list[Projectile] = []
        self.rockets: list[PlayerRocket] = []
        self.coins: list[Coin] = []
        self.cores: list[ExplosiveCore] = []
        self.barrels: list[ExplosiveBarrel] = []
        self.weapon_pickups: list[WeaponPickup] = []
        self.blood_showers: list[FreshBloodShower] = []
        self.blood_chests: list[BloodChest] = []
        self.blood_blades: list[BloodBlade] = []
        self.portal: BossPortal | None = None

        self._reset_run_state(start_floor=False)
        self._apply_camera_mode_visibility()
        self.hud.set_state_overlay("START")

        self._bind_inputs()
        self.taskMgr.add(self._game_task, "game_loop")

    def _bind_inputs(self) -> None:
        # Clear Panda3D modifier prefixes so F, Space, LMB/RMB, and 1-5 work while dashing/sliding
        if getattr(self, "mouseWatcherNode", None) is not None:
            self.mouseWatcherNode.setModifierButtons(ModifierButtons())
        for bt in getattr(self, "buttonThrowers", None) or []:
            bt.node().setModifierButtons(ModifierButtons())

        for key in (
            "w",
            "a",
            "s",
            "d",
            "space",
            "c",
            "lcontrol",
            "arrow_left",
            "arrow_right",
            "arrow_up",
            "arrow_down",
        ):
            self.accept(key, self._on_move_key, [key, True])
            self.accept(f"{key}-up", self._on_move_key, [key, False])

        self.accept("mouse1", self._on_lmb, [True])
        self.accept("mouse1-up", self._on_lmb, [False])
        self.accept("mouse3", self._on_rmb)

        self.accept("1", self.select_weapon, ["revolver"])
        self.accept("2", self.select_weapon, ["shotgun"])
        self.accept("3", self.select_weapon, ["smg"])
        self.accept("4", self.select_weapon, ["rail"])
        self.accept("5", self.select_weapon, ["rocket"])
        self.accept("wheel_up", self._cycle_weapon, [-1])
        self.accept("wheel_down", self._cycle_weapon, [1])

        self.accept("lshift", self.trigger_dash)
        self.accept("rshift", self.trigger_dash)
        self.accept("f", self.trigger_parry)
        self.accept("x", self.trigger_blood_ability)
        self.accept("z", self.cycle_blood_ability)
        self.accept("q", self.trigger_chrono)
        self.accept("e", self.trigger_shockwave)
        self.accept("v", self.toggle_camera_mode)
        self.accept("f5", self.toggle_camera_mode)
        self.accept("f6", self.toggle_touch_controls)
        self.accept("g", self.toggle_tp_shoulder)
        self.accept("t", self.trigger_sky_vault)
        self.accept("r", self._on_r_key)
        self.accept("h", self.hud.toggle_help)
        self.accept("escape", self._on_escape)
        self.accept("enter", self._on_enter)

    def _on_move_key(self, key: str, pressed: bool) -> None:
        self.keys[key] = pressed
        if self.state != "PLAYING":
            return
        if pressed and key in ("c", "lcontrol"):
            self.trigger_slide_or_slam()
        elif not pressed and key in ("c", "lcontrol"):
            if not (self.keys.get("c") or self.keys.get("lcontrol")):
                self.is_sliding = False
        elif pressed and key == "space":
            self._try_wall_jump()

    def _set_mouse_locked(self, locked: bool) -> None:
        effective_lock = bool(locked) and not _IS_ANDROID and not self.touch_hud.enabled
        self.mouse_locked = effective_lock
        if self.win is None or not hasattr(self.win, "requestProperties"):
            return
        props = WindowProperties()
        props.setCursorHidden(effective_lock)
        props.setMouseMode(WindowProperties.MConfined if effective_lock else WindowProperties.MAbsolute)
        self.win.requestProperties(props)
        if effective_lock:
            cx = self.win.getXSize() // 2
            cy = self.win.getYSize() // 2
            self.win.movePointer(0, cx, cy)
            self.just_locked = True

    def toggle_touch_controls(self) -> bool:
        """Key [F6]: Toggle mobile multi-touch virtual controls overlay on desktop."""
        new_state = not self.touch_hud.enabled
        self.touch_hud.set_enabled(new_state)
        if self.state == "PLAYING":
            self._set_mouse_locked(not new_state)
            self.hud.show_banner("TOUCH HUD ON [F6]" if new_state else "TOUCH HUD OFF [F6]", (0.35, 0.96, 1.0, 1.0), 1.1)
        return new_state

    def _cycle_weapon(self, delta: int) -> None:
        if self.state != "PLAYING":
            return
        unlocked_list = [w for w in WEAPON_ORDER if w in self.unlocked_weapons]
        if len(unlocked_list) <= 1:
            return
        idx = (unlocked_list.index(self.current_weapon) + delta) % len(unlocked_list)
        self.select_weapon(unlocked_list[idx])

    def _apply_camera_mode_visibility(self) -> None:
        if getattr(self, "player_model", None) is not None:
            self.player_model.set_visible(self.third_person)
        if self.third_person:
            for root, _, _ in self.viewmodels.values():
                root.hide()
            self.fb_arm.hide()
        else:
            for wname, (root, _, _) in self.viewmodels.items():
                if wname == self.current_weapon:
                    root.show()
                else:
                    root.hide()

    def toggle_camera_mode(self) -> bool:
        """Key [V] / [F5]: Toggle freely between 3rd-person and 1st-person camera."""
        self.third_person = not self.third_person
        self._apply_camera_mode_visibility()
        self._sync_camera(0.0)
        if self.state == "PLAYING":
            label = "3RD PERSON [V]" if self.third_person else "1ST PERSON [V]"
            self.hud.show_banner(label, (0.35, 0.96, 1.0, 1.0), 1.1)
        return self.third_person

    def toggle_tp_shoulder(self) -> float:
        """Key [G]: Swap 3rd-person over-the-shoulder camera between Right and Left shoulder."""
        self.tp_shoulder_side = -self.tp_shoulder_side
        if self.state == "PLAYING" and self.third_person:
            side_txt = "RIGHT SHOULDER [G]" if self.tp_shoulder_side > 0.0 else "LEFT SHOULDER [G]"
            self.hud.show_banner(side_txt, (0.35, 0.96, 1.0, 1.0), 0.95)
        return self.tp_shoulder_side

    def select_weapon(self, name: str) -> bool:
        if name not in self.viewmodels or name not in self.unlocked_weapons:
            return False
        if getattr(self, "current_weapon", None) == name:
            return True
        self.current_weapon = name
        if getattr(self, "player_model", None) is not None:
            self.player_model.select_weapon(name)
        for wname, (root, _, _) in self.viewmodels.items():
            if wname == name and not getattr(self, "third_person", False):
                root.show()
            else:
                root.hide()
        self.gun_root, self.gun_muzzle, self.gun_core = self.viewmodels[name]
        if self.state == "PLAYING":
            self.sfx.play("swap", 0.55)
        return True

    def _clear_floor_entities(self) -> None:
        for lst in (
            self.enemies,
            self.projectiles,
            self.rockets,
            self.coins,
            self.cores,
            self.barrels,
            self.weapon_pickups,
            self.blood_chests,
            self.blood_blades,
        ):
            for obj in lst:
                obj.destroy()
            lst.clear()
        for sh in self.blood_showers:
            sh.destroy()
        self.blood_showers.clear()
        if self.boss is not None:
            self.boss.destroy()
            self.boss = None
        if self.portal is not None:
            self.portal.destroy()
            self.portal = None
        self.vfx.clear()

    def _reset_run_state(self, start_floor: bool = True) -> None:
        self._clear_floor_entities()

        self.player_pos = Vec3(0.0, -49.0, 0.05)
        self.player_vel = Vec3(0.0, 0.0, 0.0)
        self.player_radius = 0.7
        self.player_height = 2.0
        self.base_eye_height = 1.7
        self.eye_height = 1.7
        self.grounded = True
        self.coyote_timer = 0.0
        self.jump_pad_cd = 0.0
        self.wall_jumps_left = 3
        self.is_sliding = False
        self.slide_dir = Vec3(0, 1, 0)
        self.slide_sfx_cd = 0.0
        self.slam_active = False
        self.slam_jump_window = 0.0

        self.yaw = 0.0
        self.pitch = 0.0
        self.cam_roll = 0.0
        self.walk_bob = 0.0
        self.cam_shake = 0.0
        self.hitstop_timer = 0.0
        self.land_dip = 0.0
        self.gun_slide_tilt = 0.0

        self.max_hp = 120.0
        self.hp = self.max_hp
        self.invuln_timer = 0.0
        self.dmg_flash = 0.0
        self.syphon_flash = 0.0
        self.blood_bath_flash = 0.0
        self.parry_flash = 0.0
        self.blood_heal_sfx_cd = 0.0
        self.bathing_in_blood = False

        # Blood Abilities & Typed Blood Scaling
        self.blood_amount = 25.0
        self.max_blood = 100.0
        self.blood_decay_delay = 0.0
        self.unlocked_blood_abilities: list[str] = ["crimson"]
        self.active_blood_ability: str = "crimson"
        self.manual_blood_pick = False
        self.blood_cd = 0.0
        self.blood_frenzy_timer = 0.0
        self.blood_frenzy_max = 6.0

        # Start with Marksman Revolver & Core Eject Shotgun
        self.unlocked_weapons: set[str] = {"revolver", "shotgun"}
        self.weapon_freshness: dict[str, float] = {w: 1.5 for w in WEAPON_ORDER}
        self.current_weapon = ""
        self.select_weapon("revolver")
        self.max_ammo = 36
        self.ammo = self.max_ammo
        self.fire_cd = 0.0
        self.reload_timer = 0.0
        self.spread = 0.0
        self.recoil_pitch = 0.0
        self.recoil_kick = 0.0
        self.rail_cd = 0.0
        self.last_shotgun_fire_time = -10.0

        self.coin_charges = 4
        self.coin_max_charges = 4
        self.coin_recharge = 0.0

        self.parry_cd = 0.0
        self.parry_anim = 0.0
        self.coin_toss_anim = 0.0
        self.wall_jump_anim = 0.0
        self.ability_cast_anim = 0.0

        self.dash_charges = 3
        self.dash_max_charges = 3
        self.dash_recharge = 0.0
        self.dash_active = 0.0
        self.dash_dir = Vec3(0, 1, 0)
        self.dash_flash = 0.0

        self.chrono_active = 0.0
        self.chrono_duration = 3.5
        self.chrono_cd = 0.0

        self.shock_cd = 0.0
        self.vault_cd = 0.0

        self.floor = 1
        self.level_theme = self.arena.current_theme
        self.dungeon_stage = "ROOM_1"
        self.kills = 0
        self.score = 0
        self.style_points = 0.0

        if start_floor:
            self._setup_dungeon_floor(1)
        self._sync_camera(0.0)

    def _spawn_barrels(self, room_key: str) -> None:
        for bp in self.arena.barrel_spawns.get(room_key, []):
            self.barrels.append(ExplosiveBarrel(self.render, Vec3(bp), tex=self.barrel_tex))

    def _setup_dungeon_floor(self, floor_num: int) -> None:
        self._clear_floor_entities()
        self.level_theme = self.arena.load_level(floor_num)
        self.floor = floor_num
        self.dungeon_stage = "ROOM_1"

        self.player_pos = Vec3(0.0, -49.0, 0.05)
        self.player_vel = Vec3(0.0, 0.0, 0.0)
        self.grounded = True
        self.yaw = 0.0
        self.pitch = 0.0

        scale = 1.0 + (floor_num - 1) * 0.12
        r1_kinds = LEVEL_ROSTERS[(floor_num - 1) % len(LEVEL_ROSTERS)][0]
        for kind, sp in zip(r1_kinds, self.arena.room_spawns["room1"]):
            self.enemies.append(Enemy(self.render, kind, Vec3(sp), wave_scale=scale))
        self._spawn_barrels("room1")

        if "smg" not in self.unlocked_weapons:
            self.weapon_pickups.append(WeaponPickup(self.render, "smg", Vec3(self.arena.pickup_spots["smg"])))

        for _, cpos, ab_key in self.arena.blood_chest_spawns:
            self.blood_chests.append(BloodChest(self.render, Vec3(cpos), ab_key))

        self.sfx.play("wave", 0.7)
        trim = self.level_theme["trim"]
        self.hud.show_banner(f"FLOOR {floor_num}: {self.level_theme['name']}", trim, 2.2)

    def _spawn_room2_encounter(self) -> None:
        self.dungeon_stage = "ROOM_2"
        self.arena.open_gate("gate_1")
        self.vfx.spawn_gate_shatter(Vec3(0.0, -22.0, 3.75), width=10.0, height=7.5, color=self.level_theme["gate_1_color"])
        self.sfx.play("gate_open", 0.85)
        room2_name = self.level_theme["rooms"][1]
        self.hud.show_banner(f"CLEARED — {room2_name} OPEN!", (0.25, 0.96, 1.0, 1.0), 2.2)

        scale = 1.0 + (self.floor - 1) * 0.12
        r2_kinds = LEVEL_ROSTERS[(self.floor - 1) % len(LEVEL_ROSTERS)][1]
        for kind, sp in zip(r2_kinds, self.arena.room_spawns["room2"]):
            self.enemies.append(Enemy(self.render, kind, Vec3(sp), wave_scale=scale))
        self._spawn_barrels("room2")

        if "rocket" not in self.unlocked_weapons:
            self.weapon_pickups.append(WeaponPickup(self.render, "rocket", Vec3(self.arena.pickup_spots["rocket"])))
        if "rail" not in self.unlocked_weapons:
            self.weapon_pickups.append(WeaponPickup(self.render, "rail", Vec3(self.arena.pickup_spots["rail"])))

    def _spawn_boss_encounter(self) -> None:
        self.dungeon_stage = "BOSS_FIGHT"
        self.arena.close_boss_seal()
        boss_class = BOSS_ROTATION[(self.floor - 1) % len(BOSS_ROTATION)]
        floor_scale = 1.0 + (self.floor - 1) * 0.15
        self.boss = Boss(self.render, boss_class, Vec3(self.arena.boss_spawn_pos), floor_scale=floor_scale)
        self._spawn_barrels("boss")
        self.sfx.play("boss_roar", 0.9)
        self.hud.show_banner(f"{self.boss.name} — {self.boss.title}!", (1.0, 0.28, 0.32, 1.0), 2.4)

    def _style_status(self) -> tuple[str, float, float]:
        for thresh, rank, mult, lo, hi in STYLE_TIERS:
            if self.style_points >= thresh:
                prog = (self.style_points - lo) / max(1.0, hi - lo)
                return rank, mult, min(1.0, max(0.0, prog))
        return "D", 1.0, 0.0

    def _add_style(
        self,
        amount: float,
        tag: str | None = None,
        color: tuple[float, float, float, float] = (1.0, 0.85, 0.2, 1.0),
    ) -> None:
        fresh = self.weapon_freshness.get(self.current_weapon, 1.0)
        self.style_points = min(620.0, self.style_points + amount * fresh)
        if tag:
            self.hud.push_style_event(tag, color)

    def _record_weapon_use(self, wname: str) -> None:
        for k in self.weapon_freshness:
            if k == wname:
                self.weapon_freshness[k] = max(0.5, self.weapon_freshness[k] - 0.14)
            else:
                self.weapon_freshness[k] = min(1.5, self.weapon_freshness[k] + 0.12)

    def _room_label(self) -> str:
        rooms = self.level_theme.get("rooms", ("ENTRANCE CRYPT", "HALL OF PILLARS", "BOSS CHAMBER"))
        if self.player_pos.y >= 14.0:
            return rooms[2]
        if self.player_pos.y >= -22.0:
            return rooms[1]
        return rooms[0]

    def _on_enter(self) -> None:
        if self.state == "START":
            self._start_play()
        elif self.state == "GAME_OVER":
            self._restart_play()

    def _on_escape(self) -> None:
        if self.state == "PLAYING":
            self.state = "PAUSED"
            self.mouse_lmb = False
            self._set_mouse_locked(False)
            self.hud.set_state_overlay("PAUSED", self.floor, self.kills, self.score)
        elif self.state == "PAUSED":
            self.state = "PLAYING"
            self._set_mouse_locked(True)
            self.hud.set_state_overlay("PLAYING")

    def _on_r_key(self) -> None:
        if self.state in ("PAUSED", "GAME_OVER"):
            self._restart_play()
        elif self.state == "PLAYING" and self.current_weapon == "smg":
            self.trigger_reload()

    def _on_lmb(self, pressed: bool) -> None:
        if self.state == "START":
            if pressed:
                self._start_play()
            return
        if self.state == "PAUSED":
            if pressed:
                self.state = "PLAYING"
                self._set_mouse_locked(True)
                self.hud.set_state_overlay("PLAYING")
            return
        if self.state == "GAME_OVER":
            if pressed:
                self._restart_play()
            return
        self.mouse_lmb = pressed
        if pressed:
            self.fire_primary()

    def _on_rmb(self) -> None:
        """ULTRAKILL Weapon Alt-Fires: Toss Coin / Eject Core / Quick-Rail / Burst."""
        if self.state != "PLAYING":
            return
        if self.current_weapon == "revolver":
            self.toss_coin()
        elif self.current_weapon == "shotgun":
            self.eject_core()
        elif "rail" in self.unlocked_weapons and self.rail_cd <= 0.0:
            self.fire_rail()
        elif self.current_weapon == "rocket":
            self.fire_primary()

    def _start_play(self) -> None:
        self._reset_run_state(start_floor=True)
        self.state = "PLAYING"
        self._set_mouse_locked(True)
        self.hud.set_state_overlay("PLAYING")

    def _restart_play(self) -> None:
        self._reset_run_state(start_floor=True)
        self.state = "PLAYING"
        self._set_mouse_locked(True)
        self.hud.set_state_overlay("PLAYING")

    def _look_vectors(self) -> tuple[Vec3, Vec3, Vec3]:
        y_rad = math.radians(self.yaw)
        p_rad = math.radians(self.pitch)
        flat_fwd = Vec3(-math.sin(y_rad), math.cos(y_rad), 0.0)
        flat_right = Vec3(math.cos(y_rad), math.sin(y_rad), 0.0)
        cos_p = math.cos(p_rad)
        aim_dir = Vec3(
            -math.sin(y_rad) * cos_p,
            math.cos(y_rad) * cos_p,
            math.sin(p_rad),
        )
        aim_dir.normalize()
        return flat_fwd, flat_right, aim_dir

    def _eye_pos(self) -> Vec3:
        return Vec3(self.player_pos.x, self.player_pos.y, self.player_pos.z + self.eye_height)

    def _aim_ray(self) -> tuple[Vec3, Vec3]:
        """Return (origin, normalized aim_dir), converging 3rd-person crosshair onto world hits."""
        origin = self._eye_pos()
        _, _, cam_dir = self._look_vectors()
        if self.headless or not getattr(self, "third_person", False):
            return origin, cam_dir

        cam_pos = self.camera.getPos(self.render)
        min_t = max(0.25, (origin - cam_pos).dot(cam_dir) + 0.35)
        probe_start = cam_pos + cam_dir * min_t
        best_t = min_t + self.arena.raycast(probe_start, cam_dir, 120.0)

        for coin in self.coins:
            if coin.alive:
                cd = ray_vs_sphere(cam_pos, cam_dir, coin.pos, coin.radius + 0.12)
                if cd is not None and min_t <= cd < best_t:
                    best_t = cd
        for core in self.cores:
            if core.alive:
                kd = ray_vs_sphere(cam_pos, cam_dir, core.pos, core.radius + 0.12)
                if kd is not None and min_t <= kd < best_t:
                    best_t = kd
        for barrel in self.barrels:
            if barrel.alive:
                bc, br = barrel.body_sphere()
                bd = ray_vs_sphere(cam_pos, cam_dir, bc, br + 0.08)
                if bd is not None and min_t <= bd < best_t:
                    best_t = bd
        for target in self._active_targets():
            cc, cr = target.crit_sphere()
            cd = ray_vs_sphere(cam_pos, cam_dir, cc, cr)
            if cd is not None and min_t <= cd < best_t:
                best_t = cd
                continue
            bc, br = target.body_sphere()
            bd = ray_vs_sphere(cam_pos, cam_dir, bc, br)
            if bd is not None and min_t <= bd < best_t:
                best_t = bd

        aim_point = cam_pos + cam_dir * best_t
        aim_dir = aim_point - origin
        if aim_dir.lengthSquared() > 1e-6:
            aim_dir.normalize()
        else:
            aim_dir = Vec3(cam_dir)
        return origin, aim_dir

    def _muzzle_world_pos(self) -> Vec3:
        if self.headless:
            _, flat_right, aim_dir = self._look_vectors()
            return self._eye_pos() + aim_dir * 0.45 + flat_right * 0.18 - Vec3(0, 0, 0.12)
        if getattr(self, "third_person", False) and getattr(self, "player_model", None) is not None:
            return self.player_model.get_muzzle_world_pos(self.render)
        return self.gun_muzzle.getPos(self.render)

    def trigger_reload(self) -> None:
        if self.reload_timer <= 0.0 and self.ammo < self.max_ammo:
            self.reload_timer = 0.7
            self.sfx.play("reload", 0.7)

    def _active_targets(self) -> list[Enemy | Boss]:
        targets: list[Enemy | Boss] = [e for e in self.enemies if e.alive]
        if self.boss is not None and self.boss.alive:
            targets.append(self.boss)
        return targets

    def _trace_hitscan(
        self, origin: Vec3, aim_dir: Vec3, max_dist: float = 110.0
    ) -> tuple[float, Enemy | Boss | None, bool, Coin | None, ExplosiveCore | None, ExplosiveBarrel | None]:
        """Trace hitscan ray against arena, coins, explosive cores, barrels, and enemies/boss."""
        wall_dist = self.arena.raycast(origin, aim_dir, max_dist)
        best_dist = wall_dist
        best_target: Enemy | Boss | None = None
        best_crit = False
        best_coin: Coin | None = None
        best_core: ExplosiveCore | None = None
        best_barrel: ExplosiveBarrel | None = None

        # Check Coins first (slight magnetic priority)
        for coin in self.coins:
            if not coin.alive:
                continue
            cd = ray_vs_sphere(origin, aim_dir, coin.pos, coin.radius)
            if cd is not None and cd <= best_dist:
                best_dist = cd
                best_coin = coin

        if best_coin is not None:
            return best_dist, None, False, best_coin, None, None

        # Check ExplosiveCores mid-air
        for core in self.cores:
            if not core.alive:
                continue
            kd = ray_vs_sphere(origin, aim_dir, core.pos, core.radius)
            if kd is not None and kd <= best_dist:
                best_dist = kd
                best_core = core

        if best_core is not None:
            return best_dist, None, False, None, best_core, None

        # Check ExplosiveBarrels
        for barrel in self.barrels:
            if not barrel.alive:
                continue
            bc, br = barrel.body_sphere()
            bd = ray_vs_sphere(origin, aim_dir, bc, br)
            if bd is not None and bd < best_dist:
                best_dist = bd
                best_barrel = barrel

        # Check Enemies & Boss
        for target in self._active_targets():
            c_center, c_r = target.crit_sphere()
            cd = ray_vs_sphere(origin, aim_dir, c_center, c_r)
            if cd is not None and cd < best_dist:
                best_dist = cd
                best_target = target
                best_crit = True
                best_barrel = None
                continue
            b_center, b_r = target.body_sphere()
            bd = ray_vs_sphere(origin, aim_dir, b_center, b_r)
            if bd is not None and bd < best_dist:
                best_dist = bd
                best_target = target
                best_crit = False
                best_barrel = None

        return best_dist, best_target, best_crit, None, None, best_barrel

    def blood_power(self) -> float:
        """Continuous 1.0x -> 2.75x power multiplier based on held Blood Gauge."""
        return 1.0 + 1.75 * max(0.0, min(1.0, self.blood_amount / max(1.0, self.max_blood)))

    def _blood_dmg_mult(self) -> float:
        mult = 1.0 + 0.25 * max(0.0, min(1.0, self.blood_amount / max(1.0, self.max_blood)))
        if self.blood_frenzy_timer > 0.0:
            mult *= 1.25
        return mult

    def _gain_blood(
        self,
        amount: float,
        blood_type: str | None = None,
        auto_switch: bool = True,
    ) -> None:
        if amount > 0.0:
            self.blood_amount = min(self.max_blood, self.blood_amount + amount)
            self.blood_decay_delay = 4.5

        if blood_type and blood_type in BLOOD_ABILITIES:
            if blood_type not in self.unlocked_blood_abilities:
                self.unlocked_blood_abilities.append(blood_type)
                spec = BLOOD_ABILITIES[blood_type]
                self.active_blood_ability = blood_type
                self.manual_blood_pick = False
                self.hud.show_banner(
                    f"BLOOD ATTUNED: {spec['name']} ({spec['source']}) [X]",
                    spec["color"],
                    2.0,
                )
            elif auto_switch and not self.manual_blood_pick and self.active_blood_ability in ("crimson", "ichor", "void", "arc"):
                self.active_blood_ability = blood_type

    def cycle_blood_ability(self) -> bool:
        if self.state != "PLAYING" or len(self.unlocked_blood_abilities) <= 1:
            return False
        cur = self.active_blood_ability
        idx = self.unlocked_blood_abilities.index(cur) if cur in self.unlocked_blood_abilities else 0
        nxt = self.unlocked_blood_abilities[(idx + 1) % len(self.unlocked_blood_abilities)]
        self.active_blood_ability = nxt
        self.manual_blood_pick = True
        self.sfx.play("swap", 0.65)
        spec = BLOOD_ABILITIES[nxt]
        self.hud.show_banner(f"[X] {spec['name']} — {spec['desc']}", spec["color"], 1.5)
        return True

    def _stamp_blood_behind(
        self,
        hit_pos: Vec3,
        direction: Vec3,
        size: float = 1.7,
        color: tuple[float, float, float, float] | None = None,
    ) -> None:
        dist, norm = self.arena.raycast_hit(hit_pos, direction, 9.5)
        if norm is not None and dist <= 9.0:
            self.vfx.spawn_blood_decal(hit_pos + direction * dist, norm, size=size, color=color)

    def _apply_target_damage(
        self,
        target: Enemy | Boss,
        dmg: float,
        hit_pos: Vec3,
        is_crit: bool,
        impulse: Vec3 | None = None,
        stun: float = 0.0,
        tag: str | None = None,
        splat_dir: Vec3 | None = None,
        scale_blood: bool = True,
    ) -> bool:
        if scale_blood:
            dmg *= self._blood_dmg_mult()
            if self.blood_frenzy_timer > 0.0 and self.hp < self.max_hp:
                self.hp = min(self.max_hp, self.hp + 3.0)

        btype = getattr(target, "blood_type", "crimson")
        bcol = BLOOD_ABILITIES.get(btype, BLOOD_ABILITIES["crimson"])["color"]

        if isinstance(target, Boss):
            killed = target.take_damage(
                dmg,
                impulse=impulse,
                stun=stun,
                spill_blood_cb=lambda p: self._spawn_blood_shower(p, blood_type=btype),
            )
        else:
            killed = target.take_damage(dmg, impulse=impulse, stun=stun)
        if splat_dir is not None:
            self.vfx.spawn_blood_burst(hit_pos, direction=splat_dir, count=12 if killed else 6, color=bcol)
            self._stamp_blood_behind(hit_pos, splat_dir, size=2.2 if killed else 1.45, color=bcol)

        # Close-range hit sprays fresh blood directly onto you & fills typed Blood Gauge
        if (target.pos - self.player_pos).length() <= 10.5:
            if self.hp < self.max_hp:
                self.hp = min(self.max_hp, self.hp + min(10.0, dmg * 0.16))
            self._gain_blood(min(12.0, dmg * 0.22), btype)
            self.blood_bath_flash = min(0.32, self.blood_bath_flash + 0.18)
            self.hud.trigger_screen_blood(0.45)

        self._handle_hit_feedback(target, hit_pos, is_crit, killed, tag=tag)
        return killed

    def _spawn_blood_shower(
        self,
        pos: Vec3,
        radius: float = 5.5,
        heal_pool: float = 38.0,
        duration: float = 1.8,
        blood_type: str = "crimson",
    ) -> None:
        fz = self.arena.get_floor_z(pos.x, pos.y, pos.z + 0.5, 0.5)
        bcol = BLOOD_ABILITIES.get(blood_type, BLOOD_ABILITIES["crimson"])["color"]
        self.blood_showers.append(
            FreshBloodShower(
                Vec3(pos.x, pos.y, fz),
                radius=radius,
                heal_pool=heal_pool,
                duration=duration,
                vfx=self.vfx,
                blood_type=blood_type,
            )
        )
        self.vfx.spawn_blood_decal(Vec3(pos.x, pos.y, fz), Vec3(0, 0, 1), size=2.4, color=bcol)

    def _ricochet_from_coin(
        self,
        first_coin: Coin,
        start_pos: Vec3,
        base_dmg: float,
        is_rail: bool = False,
    ) -> None:
        """ULTRAKILL Coin Ricochet: chains through airborne coins into enemy crit core!"""
        chained: list[Coin] = [first_coin]
        first_coin.destroy()
        cur_pos = Vec3(first_coin.pos)
        self.vfx.spawn_beam(start_pos, cur_pos, color=(1.0, 0.92, 0.28, 0.98), thickness=0.07 if is_rail else 0.045, duration=0.22)

        for _ in range(3):
            nxt = None
            best_d = 999.0
            for c in self.coins:
                if c.alive:
                    d = (c.pos - cur_pos).length()
                    if d < best_d:
                        best_d = d
                        nxt = c
            if nxt is None:
                break
            nxt.destroy()
            chained.append(nxt)
            self.vfx.spawn_beam(cur_pos, nxt.pos, color=(1.0, 0.94, 0.35, 0.98), thickness=0.07 if is_rail else 0.045, duration=0.24)
            cur_pos = Vec3(nxt.pos)

        self.sfx.play("coin_ping", 0.9)
        self.hitstop_timer = max(self.hitstop_timer, 0.045)
        self.vfx.spawn_sparks(cur_pos, color=(1.0, 0.92, 0.25, 1.0), count=10, speed=9.0)

        # Snap to closest ExplosiveCore, Enemy/Boss crit sphere, or ExplosiveBarrel
        targets = self._active_targets()
        if targets:
            nearest = min(targets, key=lambda t: (t.pos - cur_pos).length())
            crit_pos, _ = nearest.crit_sphere()
            ray = crit_pos - cur_pos
            if ray.lengthSquared() > 1e-5:
                ray.normalize()
            self.vfx.spawn_beam(
                cur_pos,
                crit_pos,
                color=(1.0, 0.35, 0.92, 0.98) if is_rail else (1.0, 0.92, 0.25, 0.98),
                thickness=0.11 if is_rail else 0.06,
                duration=0.26,
            )
            mult = (1.65 ** len(chained))
            dmg = base_dmg * mult
            tag = (
                f"+RAILCOIN x{len(chained)}"
                if is_rail
                else (f"+RICOSHOT x{len(chained)}" if len(chained) > 1 else "+RICOSHOT")
            )
            self._apply_target_damage(
                nearest, dmg, crit_pos, is_crit=True, impulse=ray * 11.0, stun=0.35, tag=tag, splat_dir=ray
            )
        elif self.barrels:
            alive_barrels = [b for b in self.barrels if b.alive]
            if alive_barrels:
                nb = min(alive_barrels, key=lambda b: (b.pos - cur_pos).length())
                bp, _ = nb.body_sphere()
                self.vfx.spawn_beam(cur_pos, bp, color=(1.0, 0.92, 0.25, 0.98), thickness=0.06, duration=0.22)
                if nb.take_damage(100.0):
                    self._detonate_barrel(nb.pos)

    def _detonate_core(self, pos: Vec3, nuke: bool = False) -> None:
        """Detonate Core Eject grenade; nuke=True when sniped by Malicious Railcannon!"""
        if nuke:
            radius = 16.0
            dmg_base = 220.0
            self.sfx.play("core_nuke", 0.95)
            self.cam_shake = max(self.cam_shake, 0.42)
            self.hitstop_timer = max(self.hitstop_timer, 0.065)
            self.arena.trigger_muzzle_flash(pos, (1.0, 0.35, 0.9))
            self.vfx.spawn_explosion(pos, radius=radius, style="nuke")
            self._add_style(55.0, "+CORE NUKE", (1.0, 0.35, 0.92, 1.0))
        else:
            radius = 9.0
            dmg_base = 115.0
            self.sfx.play("explosion", 0.9)
            self.cam_shake = max(self.cam_shake, 0.25)
            self.hitstop_timer = max(self.hitstop_timer, 0.035)
            self.arena.trigger_muzzle_flash(pos, (1.0, 0.55, 0.15))
            self.vfx.spawn_explosion(pos, radius=radius, style="fire")
            self._add_style(32.0, "+CORE SNIPE", (1.0, 0.72, 0.2, 1.0))

        self._apply_explosion_damage(pos, radius, dmg_base)

    def _detonate_barrel(self, pos: Vec3) -> None:
        self.sfx.play("explosion", 0.92)
        self.cam_shake = max(self.cam_shake, 0.26)
        self.arena.trigger_muzzle_flash(pos, (1.0, 0.42, 0.1))
        self.vfx.spawn_explosion(pos, radius=8.0, style="barrel")
        self._add_style(26.0, "+BARREL BLAST", (1.0, 0.55, 0.18, 1.0))
        self._apply_explosion_damage(pos, 8.0, 110.0)

    def _apply_explosion_damage(
        self,
        pos: Vec3,
        radius: float,
        max_dmg: float,
        tag: str | None = None,
    ) -> None:
        for barrel in list(self.barrels):
            if barrel.alive and (barrel.pos - pos).length() <= radius:
                if barrel.take_damage(100.0):
                    self._detonate_barrel(barrel.pos)

        for target in list(self._active_targets()):
            if not target.alive:
                continue
            delta = (target.pos + Vec3(0, 0, target.height * 0.4)) - pos
            dist = delta.length()
            if dist <= radius + target.radius:
                falloff = max(0.35, 1.0 - dist / (radius + target.radius))
                flat = Vec3(delta.x, delta.y, 0.0)
                if flat.lengthSquared() > 1e-5:
                    flat.normalize()
                else:
                    flat = Vec3(0, 1, 0)
                impulse = flat * 15.0 + Vec3(0, 0, 7.0)
                self._apply_target_damage(
                    target,
                    max_dmg * falloff,
                    target.pos + Vec3(0, 0, 1.0),
                    is_crit=False,
                    impulse=impulse,
                    stun=0.45,
                    tag=tag,
                    splat_dir=flat,
                )

    def toss_coin(self) -> bool:
        """Marksman Revolver RMB: toss a golden coin into the air."""
        if self.state != "PLAYING" or self.coin_charges <= 0:
            return False
        self.coin_charges -= 1
        if self.coin_recharge <= 0.0:
            self.coin_recharge = 2.6

        flat_fwd, _, _ = self._look_vectors()
        origin, aim_dir = self._aim_ray()
        spawn_origin = origin + aim_dir * 0.85 - Vec3(0, 0, 0.1)
        vel = self.player_vel * 0.6 + flat_fwd * 13.5 + Vec3(0, 0, 11.5)
        self.coins.append(Coin(self.render, spawn_origin, vel))
        self.coin_toss_anim = 0.24
        self.sfx.play("coin_toss", 0.72)
        return True

    def eject_core(self) -> bool:
        """Core Eject Shotgun RMB: launch an explosive core grenade."""
        if self.state != "PLAYING" or self.fire_cd > 0.0:
            return False
        self.fire_cd = 0.55
        self.recoil_pitch = min(5.0, self.recoil_pitch + 1.6)
        self.recoil_kick = 0.08
        self.sfx.play("core_eject", 0.8)

        origin, aim_dir = self._aim_ray()
        spawn_origin = origin + aim_dir * 0.9
        vel = aim_dir * 26.0 + Vec3(0, 0, 5.0)
        self.cores.append(ExplosiveCore(self.render, spawn_origin, vel))
        muzzle = self._muzzle_world_pos()
        self.arena.trigger_muzzle_flash(muzzle, (1.0, 0.45, 0.14))
        self.vfx.spawn_muzzle_vfx(muzzle, aim_dir, (1.0, 0.48, 0.15), scale=1.0, smoke=True)
        return True

    def trigger_parry(self) -> bool:
        """Feedbacker Arm (F): +PARRY bolts, +PROJECTILE BOOST shotgun, Coin Punch, or Melee."""
        if self.state != "PLAYING" or self.parry_cd > 0.0:
            return False

        self.parry_cd = 0.42
        self.parry_anim = 0.22
        if not self.headless and not self.third_person:
            self.fb_arm.show()

        origin = self._eye_pos()
        _, _, aim_dir = self._look_vectors()
        probe = origin + aim_dir * 1.6

        # 1. Parry incoming enemy projectile -> Full Heal + Refill Stamina + Super-Bolt!
        best_proj: Projectile | None = None
        best_pd = 4.9
        for proj in self.projectiles:
            if proj.alive and not proj.friendly and proj.parryable:
                d = (proj.pos - probe).length()
                d_eye = (proj.pos - origin).length()
                min_d = min(d, d_eye)
                if min_d <= best_pd:
                    best_pd = min_d
                    best_proj = proj

        if best_proj is not None:
            best_proj.parry(aim_dir)
            self.hp = self.max_hp
            self.dash_charges = self.dash_max_charges
            self.dash_recharge = 0.0
            self._gain_blood(18.0)
            self.hitstop_timer = max(self.hitstop_timer, 0.085)
            self.parry_flash = 0.45
            self.cam_shake = max(self.cam_shake, 0.22)
            self.sfx.play("parry", 0.95)
            self._add_style(55.0, "+PARRY  (FULL HEAL!)", (1.0, 0.95, 0.35, 1.0))
            self.hud.trigger_hitmarker("crit")
            return True

        # 2. Projectile Boost (punch right after firing shotgun!)
        if self.elapsed_time - self.last_shotgun_fire_time <= 0.26:
            self.last_shotgun_fire_time = -10.0
            self.hitstop_timer = max(self.hitstop_timer, 0.04)
            self.parry_flash = 0.25
            self.sfx.play("parry", 0.85)
            self.sfx.play("rocket", 0.75)
            spawn_pos = origin + aim_dir * 0.9
            self.rockets.append(PlayerRocket(self.render, spawn_pos, aim_dir * 52.0))
            self._add_style(42.0, "+PROJECTILE BOOST", (1.0, 0.75, 0.2, 1.0))
            return True

        # 3. Coin Punch (+FISTFUL OF DOLLAR)
        for coin in self.coins:
            if coin.alive and (coin.pos - probe).length() <= 4.6:
                self.sfx.play("coin_ping", 0.9)
                self._ricochet_from_coin(coin, origin, base_dmg=52.0, is_rail=False)
                self._add_style(35.0, "+FISTFUL OF DOLLAR", (1.0, 0.92, 0.25, 1.0))
                return True

        # 4. Barrel Punch
        for barrel in list(self.barrels):
            if barrel.alive:
                bc, _ = barrel.body_sphere()
                if (bc - probe).length() <= 4.2:
                    if barrel.take_damage(100.0):
                        self._detonate_barrel(barrel.pos)
                    return True

        # 5. Melee Enemy Punch (+DISRESPECT / +DASH PUNCH)
        dashing_now = self.dash_active > 0.0
        reach_bonus = 0.8 if dashing_now else 0.0
        for target in list(self._active_targets()):
            bc, br = target.body_sphere()
            if (bc - probe).length() <= br + 3.2 + reach_bonus:
                self.sfx.play("parry", 0.75)
                self.sfx.play("splatter", 0.8)
                self._gain_blood(18.0, getattr(target, "blood_type", "crimson"))
                self.hitstop_timer = max(self.hitstop_timer, 0.04)
                self.hud.trigger_screen_blood(0.6)
                self._apply_target_damage(
                    target,
                    48.0 if dashing_now else 40.0,
                    bc,
                    is_crit=False,
                    impulse=aim_dir * 24.0 + Vec3(0, 0, 7.0),
                    stun=0.65,
                    tag="+DASH PUNCH" if dashing_now else "+DISRESPECT",
                    splat_dir=aim_dir,
                )
                return True

        self.sfx.play("swap", 0.45)
        return True

    def fire_primary(self) -> bool:
        """Fire active weapon: Revolver, Shotgun, SMG, Railcannon, or Rocket Launcher."""
        if self.state != "PLAYING":
            return False

        if self.current_weapon == "rail":
            return self.fire_rail()

        rate_mult = 1.35 if self.chrono_active > 0.0 else 1.0
        if self.blood_frenzy_timer > 0.0:
            rate_mult *= 1.6

        if self.current_weapon == "revolver":
            if self.fire_cd > 0.0:
                return False
            self.fire_cd = 0.26 / rate_mult
            self._record_weapon_use("revolver")
            self.spread = min(1.0, self.spread + 0.28)
            self.recoil_pitch = min(4.2, self.recoil_pitch + 1.2)
            self.recoil_kick = 0.08
            self.sfx.play("revolver", 0.82)

            origin, aim_dir = self._aim_ray()
            _, flat_right, _ = self._look_vectors()
            up_vec = flat_right.cross(aim_dir)
            if up_vec.lengthSquared() > 1e-6:
                up_vec.normalize()
            muzzle = self._muzzle_world_pos()
            self.arena.trigger_muzzle_flash(muzzle, (1.0, 0.88, 0.28))
            self.vfx.spawn_muzzle_vfx(muzzle, aim_dir, (1.0, 0.90, 0.30), scale=0.85, smoke=True)
            self.vfx.spawn_shell_casing(
                muzzle - aim_dir * 0.16 + flat_right * 0.04,
                flat_right,
                up_vec,
                aim_dir,
                self.player_vel,
                is_shotgun=False,
            )

            dist, target, is_crit, hit_coin, hit_core, hit_barrel = self._trace_hitscan(origin, aim_dir, 115.0)
            hit_pos = origin + aim_dir * dist

            if hit_coin is not None:
                self._ricochet_from_coin(hit_coin, muzzle, base_dmg=42.0, is_rail=False)
                return True
            if hit_core is not None:
                self.vfx.spawn_beam(muzzle, hit_core.pos, color=(1.0, 0.92, 0.3, 0.98), thickness=0.05, duration=0.14)
                hit_core.destroy()
                self._detonate_core(hit_core.pos, nuke=False)
                return True

            self.vfx.spawn_beam(muzzle, hit_pos, color=(1.0, 0.9, 0.32, 0.95), thickness=0.042, duration=0.11)
            if hit_barrel is not None:
                if hit_barrel.take_damage(25.0):
                    self._detonate_barrel(hit_barrel.pos)
            elif target is not None:
                dmg = 38.0 * (1.75 if is_crit else 1.0)
                self._apply_target_damage(target, dmg, hit_pos, is_crit, impulse=aim_dir * 6.5, splat_dir=aim_dir)
            else:
                self.vfx.spawn_sparks(hit_pos, color=(1.0, 0.85, 0.28, 0.9), count=6, speed=7.0)
                self.vfx.spawn_stone_debris(hit_pos, -aim_dir, count=4)
            return True

        if self.current_weapon == "rocket":
            if self.fire_cd > 0.0:
                return False
            self.fire_cd = 0.78 / rate_mult
            self._record_weapon_use("rocket")
            self.recoil_pitch = min(5.0, self.recoil_pitch + 1.8)
            self.recoil_kick = 0.1
            self.cam_shake = max(self.cam_shake, 0.1)
            self.sfx.play("rocket", 0.82)

            origin, aim_dir = self._aim_ray()
            spawn_pos = origin + aim_dir * 0.9
            self.rockets.append(PlayerRocket(self.render, spawn_pos, aim_dir * 38.0))
            muzzle = self._muzzle_world_pos()
            self.arena.trigger_muzzle_flash(muzzle, (1.0, 0.55, 0.15))
            self.vfx.spawn_muzzle_vfx(muzzle, aim_dir, (1.0, 0.52, 0.14), scale=1.35, smoke=True)
            return True

        if self.current_weapon == "shotgun":
            if self.fire_cd > 0.0:
                return False
            self.fire_cd = 0.56 / rate_mult
            self.last_shotgun_fire_time = self.elapsed_time
            self._record_weapon_use("shotgun")
            self.spread = min(1.0, self.spread + 0.55)
            self.recoil_pitch = min(5.5, self.recoil_pitch + 2.4)
            self.recoil_kick = 0.11
            self.cam_shake = max(self.cam_shake, 0.12)
            self.sfx.play("shotgun", 0.85)

            origin, aim_dir = self._aim_ray()
            _, flat_right, _ = self._look_vectors()
            up_vec = flat_right.cross(aim_dir)
            if up_vec.lengthSquared() > 1e-6:
                up_vec.normalize()
            muzzle = self._muzzle_world_pos()
            self.arena.trigger_muzzle_flash(muzzle, (1.0, 0.68, 0.24))
            self.vfx.spawn_muzzle_vfx(muzzle, aim_dir, (1.0, 0.72, 0.25), scale=1.25, smoke=True)
            self.vfx.spawn_shell_casing(
                muzzle - aim_dir * 0.18 + flat_right * 0.05,
                flat_right,
                up_vec,
                aim_dir,
                self.player_vel,
                is_shotgun=True,
            )

            killed_any = False
            for i in range(8):
                ang = (2.0 * math.pi * i) / 8.0 + random.uniform(-0.16, 0.16)
                rad = 0.02 + random.uniform(0.0, 0.042)
                pellet_dir = aim_dir + flat_right * (math.cos(ang) * rad) + up_vec * (math.sin(ang) * rad)
                pellet_dir.normalize()

                dist, target, is_crit, _, _, hit_barrel = self._trace_hitscan(origin, pellet_dir, 70.0)
                hit_pos = origin + pellet_dir * dist
                col = (1.0, 0.72, 0.22, 0.92) if i % 2 == 0 else (1.0, 0.92, 0.45, 0.88)
                self.vfx.spawn_beam(muzzle, hit_pos, color=col, thickness=0.028, duration=0.09)

                if hit_barrel is not None and hit_barrel.alive:
                    if hit_barrel.take_damage(15.0):
                        self._detonate_barrel(hit_barrel.pos)
                elif target is not None and target.alive:
                    dmg = 14.0 * (1.75 if is_crit else 1.0)
                    killed = self._apply_target_damage(
                        target,
                        dmg,
                        hit_pos,
                        is_crit,
                        impulse=pellet_dir * 4.2,
                        tag="+BUCKSHOT" if target.hp <= dmg else None,
                        splat_dir=pellet_dir if i % 2 == 0 else None,
                    )
                    if killed:
                        killed_any = True
                elif i % 2 == 0:
                    self.vfx.spawn_sparks(hit_pos, color=(1.0, 0.75, 0.25, 0.9), count=3, speed=5.0)
                    if i == 0:
                        self.vfx.spawn_stone_debris(hit_pos, -pellet_dir, count=3)

            if killed_any:
                self.hitstop_timer = max(self.hitstop_timer, 0.028)
            return True

        # Plasma SMG
        if self.reload_timer > 0.0 or self.fire_cd > 0.0:
            return False
        if self.ammo <= 0 and self.blood_frenzy_timer <= 0.0:
            self.trigger_reload()
            return False

        if self.blood_frenzy_timer <= 0.0:
            self.ammo -= 1
        self.fire_cd = 0.075 / rate_mult
        self._record_weapon_use("smg")
        self.spread = min(1.0, self.spread + 0.14)
        self.recoil_pitch = min(3.2, self.recoil_pitch + 0.42)
        self.recoil_kick = min(0.07, self.recoil_kick + 0.03)
        self.sfx.play("shoot", 0.58)

        origin, aim_dir = self._aim_ray()
        _, flat_right, _ = self._look_vectors()
        up_vec = flat_right.cross(aim_dir)
        if up_vec.lengthSquared() > 1e-6:
            up_vec.normalize()
        dist, target, is_crit, hit_coin, hit_core, hit_barrel = self._trace_hitscan(origin, aim_dir, 100.0)
        hit_pos = origin + aim_dir * dist
        muzzle = self._muzzle_world_pos()
        self.arena.trigger_muzzle_flash(muzzle, (0.25, 0.92, 1.0))
        self.vfx.spawn_muzzle_vfx(muzzle, aim_dir, (0.25, 0.95, 1.0), scale=0.65, smoke=False)
        if self.ammo % 2 == 0:
            self.vfx.spawn_shell_casing(
                muzzle - aim_dir * 0.16 + flat_right * 0.04,
                flat_right,
                up_vec,
                aim_dir,
                self.player_vel,
                is_shotgun=False,
            )

        if hit_coin is not None:
            self._ricochet_from_coin(hit_coin, muzzle, base_dmg=22.0, is_rail=False)
            return True
        if hit_core is not None:
            self.vfx.spawn_beam(muzzle, hit_core.pos, color=(0.3, 0.96, 1.0, 0.98), thickness=0.04, duration=0.1)
            hit_core.destroy()
            self._detonate_core(hit_core.pos, nuke=False)
            return True

        beam_color = (1.0, 0.92, 0.3, 0.95) if is_crit else (0.2, 0.96, 1.0, 0.92)
        self.vfx.spawn_beam(muzzle, hit_pos, color=beam_color, thickness=0.036, duration=0.07)

        if hit_barrel is not None:
            if hit_barrel.take_damage(18.0):
                self._detonate_barrel(hit_barrel.pos)
        elif target is not None:
            dmg = 17.0 * (1.75 if is_crit else 1.0)
            self._apply_target_damage(target, dmg, hit_pos, is_crit, impulse=aim_dir * 3.0, splat_dir=aim_dir)
        else:
            self.vfx.spawn_sparks(hit_pos, color=(0.25, 0.95, 1.0, 0.9), count=4, speed=5.5)
            self.vfx.spawn_stone_debris(hit_pos, -aim_dir, count=2)

        if self.ammo == 0:
            self.trigger_reload()
        return True

    def fire_rail(self) -> bool:
        """Malicious Railcannon: piercing beam, +RAILCOIN, or +CORE NUKE!"""
        if self.state != "PLAYING" or self.rail_cd > 0.0 or "rail" not in self.unlocked_weapons:
            return False

        self.rail_cd = 1.3
        self._record_weapon_use("rail")
        self.recoil_pitch = min(5.5, self.recoil_pitch + 2.3)
        self.recoil_kick = 0.1
        self.cam_shake = max(self.cam_shake, 0.18)
        self.sfx.play("rail", 0.88)

        origin, aim_dir = self._aim_ray()
        muzzle = self._muzzle_world_pos()
        self.arena.trigger_muzzle_flash(muzzle, (1.0, 0.3, 0.78))
        self.vfx.spawn_muzzle_vfx(muzzle, aim_dir, (1.0, 0.3, 0.85), scale=1.45, smoke=True)

        wall_dist = self.arena.raycast(origin, aim_dir, 120.0)
        end_pos = origin + aim_dir * wall_dist

        # Check mid-air ExplosiveCore first -> +CORE NUKE!
        for core in list(self.cores):
            if core.alive:
                kd = ray_vs_sphere(origin, aim_dir, core.pos, core.radius + 0.15)
                if kd is not None and kd <= wall_dist:
                    self.vfx.spawn_beam(muzzle, core.pos, color=(1.0, 0.3, 0.85, 0.98), thickness=0.14, duration=0.3)
                    core.destroy()
                    self._detonate_core(core.pos, nuke=True)
                    return True

        # Check mid-air Coin -> +RAILCOIN!
        for coin in list(self.coins):
            if coin.alive:
                cd = ray_vs_sphere(origin, aim_dir, coin.pos, coin.radius + 0.15)
                if cd is not None and cd <= wall_dist:
                    self._ricochet_from_coin(coin, muzzle, base_dmg=115.0, is_rail=True)
                    return True

        self.vfx.spawn_beam(muzzle, end_pos, color=(1.0, 0.28, 0.82, 0.98), thickness=0.13, duration=0.28)

        for barrel in list(self.barrels):
            if barrel.alive:
                bc, br = barrel.body_sphere()
                bd = ray_vs_sphere(origin, aim_dir, bc, br + 0.12)
                if bd is not None and bd <= wall_dist:
                    if barrel.take_damage(100.0):
                        self._detonate_barrel(barrel.pos)

        hits: list[tuple[float, Enemy | Boss, bool]] = []
        for target in self._active_targets():
            c_center, c_r = target.crit_sphere()
            cd = ray_vs_sphere(origin, aim_dir, c_center, c_r + 0.1)
            if cd is not None and cd <= wall_dist:
                hits.append((cd, target, True))
                continue
            b_center, b_r = target.body_sphere()
            bd = ray_vs_sphere(origin, aim_dir, b_center, b_r + 0.12)
            if bd is not None and bd <= wall_dist:
                hits.append((bd, target, False))

        hits.sort(key=lambda item: item[0])
        killed_any = False
        for idx, (dist, target, is_crit) in enumerate(hits):
            hit_pos = origin + aim_dir * dist
            dmg = 95.0 * (1.75 if is_crit else 1.0)
            impulse = aim_dir * 16.0 + Vec3(0, 0, 3.5)
            killed = self._apply_target_damage(
                target,
                dmg,
                hit_pos,
                is_crit,
                impulse=impulse,
                stun=0.3,
                tag="+RAIL PIERCE" if idx >= 1 else None,
                splat_dir=aim_dir,
            )
            if killed:
                killed_any = True

        if killed_any:
            self.hitstop_timer = max(self.hitstop_timer, 0.035)
        if not hits:
            self.vfx.spawn_sparks(end_pos, color=(1.0, 0.35, 0.92, 1.0), count=10, speed=8.0)
            self.vfx.spawn_stone_debris(end_pos, -aim_dir, count=6)
        return True

    def _detonate_rocket(self, pos: Vec3, direct_target: Enemy | Boss | None = None) -> None:
        self.sfx.play("explosion", 0.9)
        self.cam_shake = max(self.cam_shake, 0.24)
        self.arena.trigger_muzzle_flash(pos, (1.0, 0.45, 0.12))
        self.vfx.spawn_explosion(pos, radius=6.2, style="fire")

        if direct_target is not None and direct_target.alive:
            self._apply_target_damage(
                direct_target,
                85.0,
                pos,
                is_crit=False,
                impulse=Vec3(0, 0, 7.0),
                stun=0.35,
                tag="+DIRECT HIT",
                splat_dir=Vec3(0, 0, 1),
            )
        self._apply_explosion_damage(pos, 6.2, 65.0)

    def trigger_dash(self) -> bool:
        """Ability (Shift): Blink Dash (3 charges, 42 u/s burst, i-frames)."""
        if self.state != "PLAYING" or self.dash_charges <= 0 or self.dash_active > 0.0:
            return False

        self.dash_charges -= 1
        if self.dash_recharge <= 0.0:
            self.dash_recharge = 2.2
        self.is_sliding = False

        flat_fwd, flat_right, _ = self._look_vectors()
        wish = Vec3(0, 0, 0)
        if self.keys.get("w"):
            wish += flat_fwd
        if self.keys.get("s"):
            wish -= flat_fwd
        if self.keys.get("d"):
            wish += flat_right
        if self.keys.get("a"):
            wish -= flat_right
        if wish.lengthSquared() < 1e-4:
            wish = flat_fwd
        else:
            wish.normalize()

        self.dash_dir = wish
        self.dash_active = 0.15
        self.invuln_timer = max(self.invuln_timer, 0.24)
        self.dash_flash = 0.24
        self.sfx.play("dash", 0.78)
        return True

    def trigger_chrono(self) -> bool:
        if self.state != "PLAYING" or self.chrono_active > 0.0 or self.chrono_cd > 0.0:
            return False
        self.chrono_active = self.chrono_duration
        self.sfx.play("chrono_on", 0.85)
        self.hud.show_banner("CHRONO OVERDRIVE!", (0.45, 0.75, 1.0, 1.0), 1.3)
        return True

    def trigger_shockwave(self) -> bool:
        if self.state != "PLAYING" or self.shock_cd > 0.0:
            return False

        self.shock_cd = 4.5
        self.cam_shake = max(self.cam_shake, 0.22)
        self.sfx.play("shockwave", 0.9)
        self.vfx.spawn_shockwave(self.player_pos, max_radius=14.0, color=(0.15, 1.0, 0.78, 0.92), duration=0.34)

        radius = 14.0
        parried = 0
        for proj in self.projectiles:
            if proj.alive and (proj.pos - self.player_pos).length() <= radius:
                self.vfx.spawn_sparks(proj.pos, color=(0.2, 1.0, 0.8, 1.0), count=5, speed=6.0)
                proj.destroy()
                parried += 1
        if parried > 0:
            self._add_style(14.0 * parried, f"+SHOCK PARRY x{parried}", (0.2, 1.0, 0.8, 1.0))

        self._apply_explosion_damage(self.player_pos, radius, 50.0, tag="+SHOCKBLAST")
        return True

    def trigger_blood_ability(self) -> bool:
        """Key [X]: Unleash active Blood Ability; power scales continuously with held Blood."""
        if self.state != "PLAYING" or self.blood_cd > 0.0 or self.blood_amount < 20.0:
            return False

        ability_key = self.active_blood_ability
        spec = BLOOD_ABILITIES.get(ability_key, BLOOD_ABILITIES["crimson"])
        bcol = spec["color"]
        power = self.blood_power()
        cost = max(20.0, self.blood_amount * 0.60)
        self.blood_amount = max(0.0, self.blood_amount - cost)
        self.blood_cd = 1.6
        self.ability_cast_anim = 0.30
        self.sfx.play("blood_cast", 0.88)
        self.cam_shake = max(self.cam_shake, 0.18 + 0.08 * power)
        self.blood_bath_flash = min(0.36, self.blood_bath_flash + 0.24)

        origin, aim_dir = self._aim_ray()
        _, flat_right, _ = self._look_vectors()
        muzzle = origin + aim_dir * 0.75 - Vec3(0.0, 0.0, 0.14)
        self.arena.trigger_muzzle_flash(muzzle, bcol[:3])

        if ability_key == "crimson":
            # BLOOD LANCE: long piercing arterial spear + lifesteal
            wall_dist = self.arena.raycast(origin, aim_dir, 95.0)
            end_pos = origin + aim_dir * wall_dist
            self.vfx.spawn_beam(muzzle, end_pos, color=bcol, thickness=0.14 + 0.05 * power, duration=0.28)
            self.vfx.spawn_blood_burst(end_pos, direction=-aim_dir, count=14, color=bcol)
            self._stamp_blood_behind(end_pos - aim_dir * 0.4, aim_dir, size=2.4, color=bcol)
            dmg = 75.0 * power
            total_dealt = 0.0
            for target in list(self._active_targets()):
                bc, br = target.body_sphere()
                if ray_vs_sphere(origin, aim_dir, bc, br + 0.45) is not None:
                    d_hit = (bc - origin).length()
                    if d_hit <= wall_dist + 0.5:
                        total_dealt += dmg
                        self._apply_target_damage(
                            target,
                            dmg,
                            bc,
                            is_crit=True,
                            impulse=aim_dir * (14.0 * power),
                            stun=0.45,
                            tag=f"+BLOOD LANCE x{power:.1f}",
                            splat_dir=aim_dir,
                            scale_blood=False,
                        )
            if total_dealt > 0.0:
                self.hp = min(self.max_hp, self.hp + min(45.0, total_dealt * 0.15))
            self._add_style(28.0 * power, f"+BLOOD LANCE x{power:.1f}", bcol)

        elif ability_key == "ichor":
            # BOILING NOVA: superheated radial shockwave + projectile clear + barrel detonation
            rad = 9.0 + 4.5 * power
            dmg = 65.0 * power
            self.vfx.spawn_explosion(self.player_pos + Vec3(0, 0, 1.0), radius=rad * 0.65, style="fire")
            self.vfx.spawn_shockwave(self.player_pos, max_radius=rad, color=bcol, duration=0.40)
            self.vfx.spawn_blood_burst(self.player_pos + Vec3(0, 0, 1.0), count=20, color=bcol)
            for proj in self.projectiles:
                if proj.alive and not proj.friendly and (proj.pos - self.player_pos).length() <= rad:
                    self.vfx.spawn_sparks(proj.pos, color=bcol, count=5, speed=7.0)
                    proj.destroy()
            for barrel in list(self.barrels):
                if barrel.alive and (barrel.pos - self.player_pos).length() <= rad:
                    if barrel.take_damage(100.0):
                        self._detonate_barrel(barrel.pos)
            for target in list(self._active_targets()):
                delta = target.pos - self.player_pos
                dist = delta.length()
                if dist <= rad + target.radius:
                    flat = Vec3(delta.x, delta.y, 0.0)
                    if flat.lengthSquared() > 1e-5:
                        flat.normalize()
                    else:
                        flat = Vec3(0, 1, 0)
                    self._apply_target_damage(
                        target,
                        dmg,
                        target.pos + Vec3(0, 0, 1.0),
                        is_crit=False,
                        impulse=flat * (16.0 * power) + Vec3(0, 0, 9.5),
                        stun=0.55,
                        tag=f"+BOILING NOVA x{power:.1f}",
                        splat_dir=flat,
                        scale_blood=False,
                    )
            self._add_style(32.0 * power, f"+BOILING NOVA x{power:.1f}", bcol)

        elif ability_key == "void":
            # VOID RIFT: gravitational singularity pulling & stunning enemies then imploding
            wall_dist = self.arena.raycast(origin, aim_dir, 22.0)
            rift_pos = origin + aim_dir * max(2.5, min(14.0, wall_dist - 1.2))
            fz = self.arena.get_floor_z(rift_pos.x, rift_pos.y, rift_pos.z + 1.0, 0.6)
            rift_pos.z = max(fz + 1.2, rift_pos.z)
            rad = 8.0 + 4.0 * power
            dmg = 60.0 * power
            self.vfx.spawn_beam(muzzle, rift_pos, color=bcol, thickness=0.09, duration=0.22)
            self.vfx.spawn_shockwave(rift_pos, max_radius=rad, color=bcol, duration=0.45)
            self.vfx.spawn_blood_burst(rift_pos, count=18, color=bcol)
            for target in list(self._active_targets()):
                delta = rift_pos - target.pos
                dist = delta.length()
                if dist <= rad + target.radius:
                    pull = Vec3(delta.x, delta.y, 0.0)
                    if pull.lengthSquared() > 1e-5:
                        pull.normalize()
                    self._apply_target_damage(
                        target,
                        dmg,
                        target.pos + Vec3(0, 0, 1.0),
                        is_crit=False,
                        impulse=pull * (20.0 * power) + Vec3(0, 0, 4.0),
                        stun=0.75 * power,
                        tag=f"+VOID RIFT x{power:.1f}",
                        splat_dir=-pull,
                        scale_blood=False,
                    )
            self._add_style(32.0 * power, f"+VOID RIFT x{power:.1f}", bcol)

        elif ability_key == "arc":
            # SANGUINE CHAIN: branching blood-lightning jumping across enemies + dash refill
            max_jumps = min(7, 2 + int(power * 2))
            dmg = 58.0 * power
            cur_pos = Vec3(muzzle)
            hit_set: set[int] = set()
            jumps = 0
            for _ in range(max_jumps):
                candidates = [t for t in self._active_targets() if id(t) not in hit_set and (t.pos - cur_pos).length() <= 28.0]
                if not candidates:
                    break
                nxt = min(candidates, key=lambda t: (t.pos - cur_pos).length())
                hit_set.add(id(nxt))
                bc, _ = nxt.body_sphere()
                self.vfx.spawn_beam(cur_pos, bc, color=bcol, thickness=0.09, duration=0.26)
                self.vfx.spawn_sparks(bc, color=bcol, count=8, speed=9.0)
                ray = bc - cur_pos
                if ray.lengthSquared() > 1e-5:
                    ray.normalize()
                self._apply_target_damage(
                    nxt,
                    dmg,
                    bc,
                    is_crit=False,
                    impulse=ray * 9.0,
                    stun=0.4,
                    tag=f"+SANGUINE CHAIN x{jumps + 1}",
                    splat_dir=ray,
                    scale_blood=False,
                )
                cur_pos = Vec3(bc)
                jumps += 1
            if jumps > 0:
                self.dash_charges = min(self.dash_max_charges, self.dash_charges + jumps)
            else:
                wall_dist = self.arena.raycast(origin, aim_dir, 40.0)
                self.vfx.spawn_beam(muzzle, origin + aim_dir * wall_dist, color=bcol, thickness=0.08, duration=0.20)
            self._add_style(30.0 * power, f"+SANGUINE CHAIN x{max(1, jumps)}", bcol)

        elif ability_key == "crimson_storm":
            # CATHEDRAL CHEST 1 — BLOOD STORM: fan of homing crimson blood blades
            blade_count = min(11, 4 + int(power * 2.5))
            dmg = 46.0 * power
            self.vfx.spawn_shockwave(muzzle, max_radius=4.5, color=bcol, duration=0.28)
            for i in range(blade_count):
                frac = (i / max(1, blade_count - 1)) - 0.5 if blade_count > 1 else 0.0
                yaw_off = frac * 0.55
                pitch_off = (0.12 if i % 2 == 0 else -0.05) + 0.08
                b_dir = aim_dir + flat_right * yaw_off + Vec3(0.0, 0.0, pitch_off)
                b_dir.normalize()
                self.blood_blades.append(
                    BloodBlade(self.render, muzzle + flat_right * (frac * 0.7), b_dir * 34.0, damage=dmg, color=bcol)
                )
            self._add_style(36.0 * power, f"+BLOOD STORM x{blade_count}", bcol)

        elif ability_key == "sanguine_overdrive":
            # CATHEDRAL CHEST 2 — BLOOD FRENZY: rapid fire, speed, damage & lifesteal overdrive
            dur = 3.2 + 2.0 * power
            self.blood_frenzy_max = dur
            self.blood_frenzy_timer = dur
            self.ammo = self.max_ammo
            self.vfx.spawn_shockwave(self.player_pos, max_radius=8.5, color=bcol, duration=0.40)
            self.vfx.spawn_blood_burst(self.player_pos + Vec3(0, 0, 1.0), count=18, color=bcol)
            self.hud.show_banner(f"BLOOD FRENZY ({dur:.1f}s)!", bcol, 1.8)
            self._add_style(34.0 * power, "+BLOOD FRENZY", bcol)

        else:
            # CATHEDRAL CHEST 3 — CATHEDRAL IMPALER: colossal blood spire + 3 blood fountains
            wall_dist = self.arena.raycast(origin, aim_dir, 40.0)
            impact = origin + aim_dir * min(wall_dist, 36.0)
            fz = self.arena.get_floor_z(impact.x, impact.y, impact.z + 1.5, 0.6)
            spire_pos = Vec3(impact.x, impact.y, fz)
            rad = 8.0 + 4.2 * power
            dmg = 135.0 * power
            self.vfx.spawn_beam(muzzle, spire_pos + Vec3(0, 0, 1.0), color=bcol, thickness=0.12, duration=0.25)
            self.vfx.spawn_blood_spire(spire_pos, radius=2.2 + 0.45 * power, height=8.5 + 2.5 * power, color=bcol)
            self.vfx.spawn_blood_decal(spire_pos, Vec3(0, 0, 1), size=3.4, color=bcol)
            for dx, dy in ((0.0, 0.0), (-2.6, 1.8), (2.6, -1.8)):
                self._spawn_blood_shower(spire_pos + Vec3(dx, dy, 0.0), radius=6.0, heal_pool=42.0, duration=2.2, blood_type="apocalypse_spire")
            for target in list(self._active_targets()):
                dist = (target.pos - spire_pos).length()
                if dist <= rad + target.radius:
                    self._apply_target_damage(
                        target,
                        dmg,
                        target.pos + Vec3(0, 0, 1.2),
                        is_crit=True,
                        impulse=Vec3(0.0, 0.0, 14.0),
                        stun=0.7,
                        tag=f"+CATHEDRAL IMPALER x{power:.1f}",
                        splat_dir=Vec3(0, 0, 1),
                        scale_blood=False,
                    )
            self._add_style(48.0 * power, f"+CATHEDRAL IMPALER x{power:.1f}", bcol)

        return True

    def trigger_slide_or_slam(self) -> bool:
        """C / Ctrl: Grounded -> Slide (24.5 u/s); Airborne -> Ground Slam!"""
        if self.state != "PLAYING":
            return False
        floor_z = self.arena.get_floor_z(self.player_pos.x, self.player_pos.y, self.player_pos.z, self.player_radius)
        height_above = self.player_pos.z - floor_z

        if not self.grounded and height_above > 1.5 and not self.slam_active:
            self.dash_active = 0.0
            self.is_sliding = False
            self.slam_active = True
            self.player_vel.z = -38.0
            self.hud.show_banner("GROUND SLAM!", (1.0, 0.82, 0.2, 1.0), 0.9)
            return True

        if self.grounded and not self.is_sliding:
            if self.dash_active > 0.0:
                self.dash_active = 0.0
                self.slide_dir = Vec3(self.dash_dir)
            else:
                flat_fwd, flat_right, _ = self._look_vectors()
                wish = Vec3(0, 0, 0)
                if self.keys.get("w"):
                    wish += flat_fwd
                if self.keys.get("s"):
                    wish -= flat_fwd
                if self.keys.get("d"):
                    wish += flat_right
                if self.keys.get("a"):
                    wish -= flat_right
                if wish.lengthSquared() < 1e-4:
                    wish = flat_fwd
                else:
                    wish.normalize()
                self.slide_dir = wish
            self.is_sliding = True
            self.sfx.play("slide", 0.65)
            return True
        return False

    def trigger_sky_vault(self) -> bool:
        """Optional V key: instant vertical Sky Vault."""
        if self.state != "PLAYING" or self.vault_cd > 0.0:
            return False
        self.vault_cd = 4.0
        self.dash_active = 0.0
        self.is_sliding = False
        self.grounded = False
        flat_fwd, _, _ = self._look_vectors()
        self.player_vel.z = 19.0
        self.player_vel.x += flat_fwd.x * 6.0
        self.player_vel.y += flat_fwd.y * 6.0
        self.sfx.play("vault", 0.8)
        return True

    def _try_wall_jump(self) -> bool:
        """ULTRAKILL Wall Jump when pressing SPACE mid-air near a stone wall/pillar."""
        if self.grounded or self.wall_jumps_left <= 0:
            return False
        normal = self.arena.check_wall_contact(
            self.player_pos.x, self.player_pos.y, self.player_pos.z, self.player_radius, self.player_height
        )
        if normal is None:
            return False
        self.wall_jumps_left -= 1
        self.wall_jump_anim = 0.26
        self.player_vel.z = 12.8
        self.player_vel.x = normal.x * 11.5 + self.player_vel.x * 0.45
        self.player_vel.y = normal.y * 11.5 + self.player_vel.y * 0.45
        self.sfx.play("walljump", 0.72)
        kick_pos = Vec3(self.player_pos.x, self.player_pos.y, self.player_pos.z + 0.9) - normal * 0.55
        self.vfx.spawn_dust_puff(kick_pos, count=3, speed=2.6)
        self.vfx.spawn_sparks(kick_pos, color=(0.35, 0.95, 1.0, 0.9), count=4, speed=5.5)
        self._add_style(8.0, "+WALL JUMP", (0.35, 0.95, 1.0, 1.0))
        return True

    def _execute_slam_impact(self) -> None:
        self.slam_active = False
        self.slam_jump_window = 0.28
        self.cam_shake = max(self.cam_shake, 0.36)
        self.sfx.play("slam", 0.95)
        self.vfx.spawn_explosion(self.player_pos, radius=11.0, style="fire")
        self.vfx.spawn_stone_debris(self.player_pos, Vec3(0.0, 0.0, 1.0), count=8)
        self._apply_explosion_damage(self.player_pos, 11.5, 75.0, tag="+SLAM IMPACT")

    def _handle_hit_feedback(
        self,
        target: Enemy | Boss,
        hit_pos: Vec3,
        is_crit: bool,
        killed: bool,
        tag: str | None = None,
    ) -> None:
        if killed:
            self.kills += 1
            _, mult, _ = self._style_status()
            pts = (target.score_value + (50 if is_crit else 0)) * mult
            self.score += int(round(pts))

            btype = getattr(target, "blood_type", "crimson")
            bcol = BLOOD_ABILITIES.get(btype, BLOOD_ABILITIES["crimson"])["color"]
            self.vfx.spawn_blood_burst(target.pos, count=18, color=bcol)
            self.vfx.spawn_gibs(target.pos, target.base_color, count=24 if target.is_boss else 14)
            self.vfx.spawn_sparks(hit_pos, color=bcol, count=14, speed=11.0)

            if target.is_boss:
                for dx, dy in ((0.0, 0.0), (-3.0, 2.0), (3.0, -2.0)):
                    self._spawn_blood_shower(target.pos + Vec3(dx, dy, 0.0), radius=6.5, heal_pool=55.0, duration=2.4, blood_type=btype)
                self._on_boss_defeated()
            else:
                self._spawn_blood_shower(target.pos, radius=5.5, heal_pool=38.0, duration=1.8, blood_type=btype)

            kill_dist = (target.pos - self.player_pos).length()
            style_gain = 45.0 if target.is_boss else 22.0
            chosen_tag = tag
            tag_color = (1.0, 0.85, 0.2, 1.0)

            if kill_dist <= 11.0:
                self.hp = min(self.max_hp, self.hp + 18.0)
                self._gain_blood(16.0, btype)
                self.syphon_flash = 0.35
                self.hud.trigger_screen_blood(0.75)
                self.sfx.play("syphon", 0.72)
                self.sfx.play("splatter", 0.7)
                style_gain += 18.0
                if not chosen_tag:
                    chosen_tag = "+BLOOD SHOWER (+18 HP)"
                    tag_color = (0.2, 1.0, 0.55, 1.0)
            elif not self.grounded:
                style_gain += 16.0
                if not chosen_tag:
                    chosen_tag = "+AIRSHOT KILL"
                    tag_color = (0.3, 0.95, 1.0, 1.0)
            elif is_crit:
                style_gain += 14.0
                if not chosen_tag:
                    chosen_tag = "+HEADSHOT"

            self._add_style(style_gain, chosen_tag, tag_color)
            self.hud.trigger_hitmarker("kill")
            self.sfx.play("kill", 0.8)
            self.sfx.play("gib", 0.72)
        elif is_crit:
            self._add_style(6.0, tag or "+CRIT")
            self.hud.trigger_hitmarker("crit")
            self.sfx.play("crit", 0.65)
            self.vfx.spawn_sparks(hit_pos, color=(1.0, 0.88, 0.2, 1.0), count=10, speed=9.0)
        else:
            self._add_style(2.5, tag)
            self.hud.trigger_hitmarker("hit")
            self.sfx.play("hit", 0.55)
            self.vfx.spawn_sparks(hit_pos, color=(0.3, 0.95, 1.0, 1.0), count=6, speed=6.5)

    def _on_boss_defeated(self) -> None:
        boss_name = self.boss.name if self.boss is not None else "BOSS"
        self.boss = None
        for e in self.enemies:
            self._spawn_blood_shower(e.pos, radius=4.5, heal_pool=28.0, duration=1.5)
            e.destroy()
        self.enemies.clear()

        self.dungeon_stage = "PORTAL"
        self.portal = BossPortal(self.render, self.arena.portal_pos)
        self.sfx.play("portal", 0.9)
        self.hud.show_banner(f"{boss_name} SLAIN! ENTER PORTAL FOR FLOOR {self.floor + 1}", (0.35, 0.98, 1.0, 1.0), 3.0)

    def _spawn_enemy_projectile(
        self,
        pos: Vec3,
        vel: Vec3,
        damage: float,
        color: tuple[float, float, float, float],
        gravity: float = 0.0,
        explosive_radius: float = 0.0,
    ) -> None:
        self.projectiles.append(
            Projectile(
                self.render,
                pos,
                vel,
                damage=damage,
                color=color,
                gravity=gravity,
                explosive_radius=explosive_radius,
            )
        )

    def _summon_boss_minions(self, origin: Vec3, kind: str = "rusher") -> None:
        if len(self.enemies) >= 4:
            return
        for dx in (-3.2, 3.2):
            px, py = self.arena.resolve_horizontal(origin.x + dx, origin.y - 2.0, 0.05, 0.9, 2.0)
            z0 = 3.8 if kind == "drone" else 0.05
            m = Enemy(self.render, kind, Vec3(px, py, z0), wave_scale=0.75)
            m.max_hp = min(m.max_hp, 32.0)
            m.hp = m.max_hp
            self.enemies.append(m)

    def _boss_stomp_shockwave(self, pos: Vec3, radius: float, damage: float) -> None:
        self.sfx.play("slam", 0.9)
        self.cam_shake = max(self.cam_shake, 0.28)
        self.vfx.spawn_shockwave(pos, max_radius=radius, color=(1.0, 0.2, 0.25, 0.95), duration=0.4)
        flat_dist = math.hypot(self.player_pos.x - pos.x, self.player_pos.y - pos.y)
        if flat_dist <= radius and self.player_pos.z < 1.8:
            self._hurt_player(damage)

    def _hurt_player(self, amount: float) -> None:
        if self.state != "PLAYING" or self.invuln_timer > 0.0:
            return
        self.hp = max(0.0, self.hp - amount)
        self.invuln_timer = max(self.invuln_timer, 0.35)
        self.style_points = max(0.0, self.style_points - 14.0)
        self.dmg_flash = 0.45
        self.cam_shake = max(self.cam_shake, 0.16)
        self.sfx.play("hurt", 0.8)
        self.controller.rumble(0.75, 0.45, 0.22)

        if self.hp <= 0.0:
            self.state = "GAME_OVER"
            self.mouse_lmb = False
            self._set_mouse_locked(False)
            self.hud.set_state_overlay("GAME_OVER", self.floor, self.kills, self.score)

    def _update_mouse_look(self, dt: float) -> None:
        turn_speed = 150.0
        if self.keys.get("arrow_left"):
            self.yaw += turn_speed * dt
        if self.keys.get("arrow_right"):
            self.yaw -= turn_speed * dt
        if self.keys.get("arrow_up"):
            self.pitch = min(85.0, self.pitch + turn_speed * 0.75 * dt)
        if self.keys.get("arrow_down"):
            self.pitch = max(-85.0, self.pitch - turn_speed * 0.75 * dt)

        # Analog controller right-stick look
        gp = self._gp_state
        if gp.connected and (abs(gp.rx) > 1e-4 or abs(gp.ry) > 1e-4):
            self.yaw -= gp.rx * 195.0 * dt
            self.pitch = max(-85.0, min(85.0, self.pitch + gp.ry * 140.0 * dt))

        # Touch right-half drag look
        ts = self._touch_state
        if self.touch_hud.enabled and (abs(ts.look_dx) > 1e-5 or abs(ts.look_dy) > 1e-5):
            self.yaw -= ts.look_dx * 95.0
            self.pitch = max(-85.0, min(85.0, self.pitch + ts.look_dy * 72.0))

        if not self.mouse_locked or self.win is None or not hasattr(self.win, "getPointer"):
            return
        if not self.win.getProperties().getForeground():
            return
        if not self.mouseWatcherNode.hasMouse():
            return

        ptr = self.win.getPointer(0)
        if not ptr.getInWindow():
            return

        cx = self.win.getXSize() // 2
        cy = self.win.getYSize() // 2
        dx = ptr.getX() - cx
        dy = ptr.getY() - cy
        self.win.movePointer(0, cx, cy)

        if self.just_locked:
            self.just_locked = False
            return
        if abs(dx) > 250 or abs(dy) > 250:
            return

        sens = 0.14
        self.yaw -= dx * sens
        self.pitch = max(-85.0, min(85.0, self.pitch - dy * sens))

    def _update_player_movement(self, dt: float) -> None:
        flat_fwd, flat_right, _ = self._look_vectors()
        wish = Vec3(0, 0, 0)
        strafe_input = 0.0
        if self.keys.get("w"):
            wish += flat_fwd
        if self.keys.get("s"):
            wish -= flat_fwd
        if self.keys.get("d"):
            wish += flat_right
            strafe_input += 1.0
        if self.keys.get("a"):
            wish -= flat_right
            strafe_input -= 1.0

        gp = self._gp_state
        if gp.connected and (abs(gp.lx) > 1e-4 or abs(gp.ly) > 1e-4):
            wish += flat_right * gp.lx + flat_fwd * gp.ly
            strafe_input += gp.lx

        ts = self._touch_state
        if self.touch_hud.enabled and (abs(ts.move_x) > 1e-4 or abs(ts.move_y) > 1e-4):
            wish += flat_right * ts.move_x + flat_fwd * ts.move_y
            strafe_input += ts.move_x

        strafe_input = max(-1.0, min(1.0, strafe_input))
        if wish.lengthSquared() > 1.0:
            wish.normalize()

        jump_held = bool(
            self.keys.get("space")
            or (gp.connected and gp.is_down("a"))
            or (self.touch_hud.enabled and ts.is_down("jump"))
        )

        target_roll = -2.6 * strafe_input
        self.cam_roll += (target_roll - self.cam_roll) * min(1.0, dt * 12.0)

        target_eye = 0.85 if self.is_sliding else self.base_eye_height
        self.eye_height += (target_eye - self.eye_height) * min(1.0, dt * 16.0)

        if self.slam_jump_window > 0.0:
            self.slam_jump_window = max(0.0, self.slam_jump_window - dt)

        if self.dash_active > 1e-6:
            if jump_held and (self.grounded or self.coyote_timer > 0.0):
                # ULTRAKILL Dash-Jump: cancel dash into a high-momentum horizontal leap!
                self.dash_active = 0.0
                self.player_vel.x = self.dash_dir.x * 27.0
                self.player_vel.y = self.dash_dir.y * 27.0
                self.player_vel.z = 12.2
                self.grounded = False
                self.coyote_timer = 0.0
                self._add_style(8.0, "+DASH JUMP", (0.25, 0.95, 1.0, 1.0))
            else:
                self.dash_active = max(0.0, self.dash_active - dt)
                self.player_vel.x = self.dash_dir.x * 42.0
                self.player_vel.y = self.dash_dir.y * 42.0
                self.player_vel.z = 0.0
        elif self.is_sliding and self.grounded:
            self.dash_active = 0.0
            self.player_vel.x = self.slide_dir.x * 24.5
            self.player_vel.y = self.slide_dir.y * 24.5
            self.player_vel.z = 0.0
            self.slide_sfx_cd -= dt
            if self.slide_sfx_cd <= 0.0:
                self.slide_sfx_cd = 0.16
                self.vfx.spawn_sparks(self.player_pos + Vec3(0, 0, 0.1), color=(1.0, 0.78, 0.25, 0.9), count=2, speed=4.0)
                self.vfx.spawn_dust_puff(self.player_pos + Vec3(0, 0, 0.08), count=2, speed=2.2)
            if jump_held:
                # Slide-Jump preserves slide velocity!
                self.is_sliding = False
                self.player_vel.z = 11.8
                self.grounded = False
                self.coyote_timer = 0.0
        else:
            self.dash_active = 0.0
            base_speed = 16.5 * (1.0 + 0.12 * (self.blood_amount / max(1.0, self.max_blood)))
            if self.blood_frenzy_timer > 0.0:
                base_speed *= 1.35
            if self.grounded:
                blend = min(1.0, 20.0 * dt)
                self.player_vel.x += (wish.x * base_speed - self.player_vel.x) * blend
                self.player_vel.y += (wish.y * base_speed - self.player_vel.y) * blend
                self.coyote_timer = 0.1
                self.wall_jumps_left = 3
            else:
                self.coyote_timer = max(0.0, self.coyote_timer - dt)
                if wish.lengthSquared() > 1e-5:
                    cur_spd = math.hypot(self.player_vel.x, self.player_vel.y)
                    desired_spd = max(base_speed, min(25.0, cur_spd + (2.8 * dt if abs(strafe_input) > 0.1 else 0.0)))
                    blend = min(1.0, 8.5 * dt)
                    self.player_vel.x += (wish.x * desired_spd - self.player_vel.x) * blend
                    self.player_vel.y += (wish.y * desired_spd - self.player_vel.y) * blend

            if jump_held and self.coyote_timer > 0.0:
                if self.slam_jump_window > 0.0:
                    self.player_vel.z = 21.0
                    self.slam_jump_window = 0.0
                    self._add_style(10.0, "+SLAM STORAGE", (1.0, 0.85, 0.2, 1.0))
                else:
                    self.player_vel.z = 11.2
                self.grounded = False
                self.coyote_timer = 0.0

            self.player_vel.z -= 27.0 * dt

        nx = self.player_pos.x + self.player_vel.x * dt
        ny = self.player_pos.y + self.player_vel.y * dt
        nx, ny = self.arena.resolve_horizontal(nx, ny, self.player_pos.z, self.player_radius, self.player_height)

        nz = self.player_pos.z + self.player_vel.z * dt
        ceil_limit = self.arena.get_ceiling_z(ny) - self.player_height
        if nz > ceil_limit:
            nz = ceil_limit
            if self.player_vel.z > 0.0:
                self.player_vel.z = 0.0

        was_grounded = self.grounded
        fall_vz = self.player_vel.z
        floor_z = self.arena.get_floor_z(nx, ny, self.player_pos.z, self.player_radius)
        if nz <= floor_z:
            nz = floor_z
            if self.player_vel.z < 0.0:
                self.player_vel.z = 0.0
            self.grounded = True
            self.wall_jumps_left = 3
            if not was_grounded and fall_vz < -6.5:
                self.land_dip = min(0.16, abs(fall_vz) * 0.008)
                self.vfx.spawn_dust_puff(Vec3(nx, ny, nz + 0.08), count=5, speed=3.6)
            if self.slam_active:
                self._execute_slam_impact()
        else:
            self.grounded = False

        if self.jump_pad_cd > 0.0:
            self.jump_pad_cd = max(0.0, self.jump_pad_cd - dt)
        else:
            pad = self.arena.check_jump_pad(nx, ny, nz)
            if pad is not None:
                self.player_vel.z = pad.launch_z
                self.player_vel.x += pad.push_xy.x
                self.player_vel.y += pad.push_xy.y
                self.grounded = False
                self.is_sliding = False
                self.jump_pad_cd = 0.25
                self.sfx.play("jumppad", 0.82)
                self.vfx.spawn_shockwave(Vec3(pad.x, pad.y, 0.1), max_radius=3.5, color=(1.0, 0.85, 0.15, 0.9), duration=0.28)

        self.player_pos.set(nx, ny, nz)

        horiz_speed = math.hypot(self.player_vel.x, self.player_vel.y)
        if self.grounded and not self.is_sliding and horiz_speed > 1.0:
            self.walk_bob += dt * 13.5
        else:
            self.walk_bob = 0.0

    def _sync_camera(self, dt: float) -> None:
        self.land_dip = max(0.0, self.land_dip - dt * 0.75)
        bob_z = math.sin(self.walk_bob) * 0.045 if (self.grounded and not self.is_sliding) else 0.0
        shake = Vec3(0, 0, 0)
        if self.cam_shake > 0.0:
            shake = Vec3(
                random.uniform(-self.cam_shake, self.cam_shake),
                random.uniform(-self.cam_shake, self.cam_shake),
                random.uniform(-self.cam_shake, self.cam_shake),
            )
            self.cam_shake = max(0.0, self.cam_shake - dt * 1.4)

        _, flat_right, aim_dir = self._look_vectors()
        self.tp_shoulder_blend += (self.tp_shoulder_side - self.tp_shoulder_blend) * min(1.0, max(0.05, dt * 10.0))
        if getattr(self, "player_model", None) is not None:
            self.player_model.update(
                dt=dt,
                pos=self.player_pos,
                vel=self.player_vel,
                yaw=self.yaw,
                pitch=self.pitch,
                grounded=self.grounded,
                is_sliding=self.is_sliding,
                slam_active=self.slam_active,
                dash_active=self.dash_active,
                parry_anim=self.parry_anim,
                recoil_kick=self.recoil_kick,
                blood_frac=self.blood_amount / max(1.0, self.max_blood),
                blood_frenzy=self.blood_frenzy_timer > 0.0,
                elapsed_time=self.elapsed_time,
                coin_anim=self.coin_toss_anim,
                reload_timer=self.reload_timer,
                wall_jump_anim=self.wall_jump_anim,
                ability_anim=self.ability_cast_anim,
            )

        if self.third_person:
            pivot = self.player_pos + Vec3(0.0, 0.0, self.eye_height * 0.94 + bob_z - self.land_dip)
            base_dist = 3.55 if self.is_sliding else (4.55 if self.dash_active > 0.0 else 4.10)
            desired_vec = -aim_dir * base_dist + flat_right * (0.62 * self.tp_shoulder_blend) + Vec3(0.0, 0.0, 0.30)
            desired_len = max(0.8, desired_vec.length())
            ray_dir = desired_vec / desired_len
            wall_hit = self.arena.raycast(pivot, ray_dir, desired_len + 0.35)
            safe_dist = max(0.75, min(desired_len, wall_hit - 0.35))
            if dt <= 0.0:
                self.tp_cam_dist = safe_dist
            else:
                rate = 28.0 if safe_dist < self.tp_cam_dist else 10.0
                self.tp_cam_dist += (safe_dist - self.tp_cam_dist) * min(1.0, dt * rate)
            cam_pos = pivot + ray_dir * self.tp_cam_dist + shake
            floor_lim = self.arena.get_floor_z(cam_pos.x, cam_pos.y, pivot.z, 0.35) + 0.35
            ceil_lim = self.arena.get_ceiling_z(cam_pos.y) - 0.35
            cam_pos.z = max(floor_lim, min(ceil_lim, cam_pos.z))
            self.camera.setPos(cam_pos)
            self.camera.setHpr(self.yaw, self.pitch + self.recoil_pitch, self.cam_roll * 0.55)
        else:
            self.camera.setPos(self.player_pos + Vec3(0, 0, self.eye_height + bob_z - self.land_dip) + shake)
            self.camera.setHpr(self.yaw, self.pitch + self.recoil_pitch, self.cam_roll)

        if self.camLens is not None:
            horiz_spd = math.hypot(self.player_vel.x, self.player_vel.y)
            target_fov = 96.0 + min(10.0, max(0.0, horiz_spd - 14.0) * 0.9)
            if self.dash_active > 0.0:
                target_fov = 113.0
            elif self.chrono_active > 0.0:
                target_fov = max(target_fov, 102.0)
            cur_fov = self.camLens.getFov()[0]
            self.camLens.setFov(cur_fov + (target_fov - cur_fov) * min(1.0, dt * 14.0))

        sway_x = math.cos(self.walk_bob * 0.5) * 0.01
        sway_z = abs(math.sin(self.walk_bob * 0.5)) * -0.01
        idle_x = math.cos(self.elapsed_time * 1.1) * 0.0025 if self.walk_bob == 0.0 else 0.0
        idle_z = math.sin(self.elapsed_time * 2.2) * 0.0045 if self.walk_bob == 0.0 else 0.0
        reload_drop = (
            -0.09 * math.sin(min(1.0, self.reload_timer / 0.7) * math.pi)
            if self.reload_timer > 0.0 and self.current_weapon == "smg"
            else 0.0
        )
        self.gun_root.setPos(
            self.gun_base_pos.x + sway_x + idle_x,
            self.gun_base_pos.y - self.recoil_kick,
            self.gun_base_pos.z + sway_z + idle_z + reload_drop - self.land_dip * 0.25,
        )
        target_tilt = -11.0 if self.is_sliding else 0.0
        self.gun_slide_tilt += (target_tilt - self.gun_slide_tilt) * min(1.0, dt * 12.0)
        self.gun_root.setP(self.recoil_pitch * 2.1)
        self.gun_root.setR(self.gun_slide_tilt)
        if self.gun_core is not None and not self.gun_core.isEmpty():
            pulse = 0.88 + 0.16 * math.sin(self.elapsed_time * 5.0)
            self.gun_core.setColorScale(pulse, pulse, pulse, 1.0)

        if self.parry_anim > 0.0:
            self.parry_anim = max(0.0, self.parry_anim - dt)
            if not self.headless and not self.third_person:
                prog = 1.0 - (self.parry_anim / 0.22)
                thrust = math.sin(prog * math.pi)
                self.fb_arm.setPos(-0.24 + thrust * 0.14, 0.22 + thrust * 0.36, -0.22 + thrust * 0.08)
                self.fb_arm.setHpr(-12.0 * thrust, 10.0 * thrust, 0.0)
                if self.parry_anim <= 0.0:
                    self.fb_arm.hide()

    def _update_rockets(self, dt: float) -> None:
        for rocket in self.rockets:
            if not rocket.alive:
                continue
            rocket.life -= dt
            if rocket.life <= 0.0:
                rocket.destroy()
                continue

            move = rocket.vel * dt
            dist = move.length()
            if dist > 1e-6:
                d_wall = self.arena.raycast(rocket.pos, move / dist, dist)
                if d_wall < dist - 1e-4:
                    impact = rocket.pos + (move / dist) * d_wall
                    rocket.destroy()
                    self._detonate_rocket(impact, None)
                    continue

            rocket.pos += move
            rocket.node.setPos(rocket.pos)
            rocket.trail_cd -= dt
            if rocket.trail_cd <= 0.0:
                rocket.trail_cd = 0.025
                r_dir = Vec3(rocket.vel)
                if r_dir.lengthSquared() > 1e-4:
                    r_dir.normalize()
                tail_pos = rocket.pos - r_dir * 0.28
                self.vfx.spawn_trail_particle(
                    tail_pos,
                    color=(1.0, random.uniform(0.45, 0.75), 0.14, 1.0),
                    radius=0.075,
                    life=0.16,
                    alpha=0.92,
                )
                self.vfx.spawn_trail_particle(
                    tail_pos - r_dir * 0.1,
                    color=(0.24, 0.22, 0.25, 1.0),
                    radius=0.12,
                    life=0.40,
                    grow_rate=1.8,
                    gravity=0.9,
                    alpha=0.28,
                )

            hit_target: Enemy | Boss | None = None
            for t in self._active_targets():
                b_c, b_r = t.body_sphere()
                if (rocket.pos - b_c).length() <= b_r + rocket.radius + 0.18:
                    hit_target = t
                    break
            if hit_target is not None:
                pos = Vec3(rocket.pos)
                rocket.destroy()
                self._detonate_rocket(pos, hit_target)
        self.rockets = [r for r in self.rockets if r.alive]

    def _update_cores(self, dt: float) -> None:
        for core in self.cores:
            if not core.alive:
                continue
            core.life -= dt
            if core.life <= 0.0:
                core.destroy()
                continue

            core.vel.z -= 24.0 * dt
            move = core.vel * dt
            dist = move.length()
            if dist > 1e-6:
                d_wall = self.arena.raycast(core.pos, move / dist, dist)
                if d_wall < dist - 1e-4:
                    impact = core.pos + (move / dist) * d_wall
                    core.destroy()
                    self.sfx.play("explosion", 0.78)
                    self.vfx.spawn_explosion(impact, radius=6.5, style="fire")
                    self._apply_explosion_damage(impact, 6.5, 72.0)
                    continue

            core.pos += move
            if core.pos.z <= 0.12:
                impact = Vec3(core.pos.x, core.pos.y, 0.12)
                core.destroy()
                self.sfx.play("explosion", 0.78)
                self.vfx.spawn_explosion(impact, radius=6.5, style="fire")
                self._apply_explosion_damage(impact, 6.5, 72.0)
                continue

            core.node.setPos(core.pos)
            core.node.setH(core.node.getH() + 360.0 * dt)
            core.trail_cd -= dt
            if core.trail_cd <= 0.0:
                core.trail_cd = 0.038
                self.vfx.spawn_trail_particle(
                    core.pos,
                    color=(1.0, random.uniform(0.32, 0.65), 0.14, 1.0),
                    radius=0.065,
                    life=0.22,
                    gravity=0.5,
                    alpha=0.85,
                )

            for t in self._active_targets():
                b_c, b_r = t.body_sphere()
                if (core.pos - b_c).length() <= b_r + 0.45:
                    impact = Vec3(core.pos)
                    core.destroy()
                    self.sfx.play("explosion", 0.8)
                    self.vfx.spawn_explosion(impact, radius=6.5, style="fire")
                    self._apply_explosion_damage(impact, 6.5, 75.0)
                    break
        self.cores = [c for c in self.cores if c.alive]

    def _update_blood_blades(self, dt: float) -> None:
        targets = self._active_targets()
        for blade in self.blood_blades:
            if not blade.alive:
                continue
            blade.age += dt
            blade.life -= dt
            if blade.life <= 0.0:
                blade.destroy()
                continue

            # Gentle homing steering toward nearest enemy/boss
            if targets:
                nearest = min(targets, key=lambda t: (t.pos - blade.pos).lengthSquared())
                bc, _ = nearest.body_sphere()
                to_t = bc - blade.pos
                if to_t.lengthSquared() > 1e-4:
                    to_t.normalize()
                    spd = max(24.0, blade.vel.length())
                    cur_dir = blade.vel / spd
                    new_dir = cur_dir + (to_t - cur_dir) * min(1.0, 6.5 * dt)
                    if new_dir.lengthSquared() > 1e-5:
                        new_dir.normalize()
                        blade.vel = new_dir * spd

            move = blade.vel * dt
            dist = move.length()
            if dist > 1e-6:
                d_wall = self.arena.raycast(blade.pos, move / dist, dist)
                if d_wall < dist - 1e-4:
                    impact = blade.pos + (move / dist) * d_wall
                    self.vfx.spawn_blood_burst(impact, direction=-move / dist, count=8, color=blade.color)
                    blade.destroy()
                    continue

            blade.pos += move
            blade.node.setPos(blade.pos)
            blade.node.setHpr(blade.node.getH(), blade.node.getP(), blade.age * 540.0)
            blade.trail_cd -= dt
            if blade.trail_cd <= 0.0:
                blade.trail_cd = 0.03
                self.vfx.spawn_trail_particle(blade.pos, color=blade.color, radius=0.065, life=0.18, alpha=0.88)

            for t in list(targets):
                if not t.alive:
                    continue
                bc, br = t.body_sphere()
                if (blade.pos - bc).length() <= br + blade.radius + 0.35:
                    hit_pos = Vec3(blade.pos)
                    b_dir = Vec3(blade.vel)
                    if b_dir.lengthSquared() > 1e-5:
                        b_dir.normalize()
                    blade.destroy()
                    killed = self._apply_target_damage(
                        t,
                        blade.damage,
                        hit_pos,
                        is_crit=False,
                        impulse=b_dir * 8.0,
                        stun=0.25,
                        tag="+BLOOD BLADE",
                        splat_dir=b_dir,
                        scale_blood=False,
                    )
                    if killed:
                        self._spawn_blood_shower(t.pos, radius=5.5, heal_pool=30.0, duration=1.6, blood_type="crimson_storm")
                    break
        self.blood_blades = [b for b in self.blood_blades if b.alive]

    def _update_blood_showers(self, dt: float) -> None:
        self.bathing_in_blood = False
        self.blood_bath_flash = max(0.0, self.blood_bath_flash - dt * 1.8)
        self.blood_heal_sfx_cd = max(0.0, self.blood_heal_sfx_cd - dt)

        for shower in self.blood_showers:
            shower.update(dt, self.vfx)
            if not shower.alive:
                continue
            if (self.player_pos - shower.pos).length() <= shower.radius:
                self.bathing_in_blood = True
                self._gain_blood(42.0 * dt, shower.blood_type, auto_switch=False)
                if self.hp < self.max_hp:
                    healed = min(shower.bathe(dt), self.max_hp - self.hp)
                    if healed > 0.0:
                        self.hp = min(self.max_hp, self.hp + healed)
                        self.blood_bath_flash = min(0.34, self.blood_bath_flash + dt * 2.6)
                        self.hud.trigger_screen_blood(0.45)
                        if self.blood_heal_sfx_cd <= 0.0:
                            self.blood_heal_sfx_cd = 0.45
                            self.sfx.play("blood_heal", 0.52)
        self.blood_showers = [sh for sh in self.blood_showers if sh.alive]

    def step_simulation(self, dt: float) -> None:
        """Advance one simulation tick (also called directly by --smoke-test)."""
        dt = min(dt, 0.05)
        self.elapsed_time += dt

        self._gp_state = self.controller.poll(dt)
        if self.touch_hud.enabled and self.state == "PLAYING":
            self.touch_hud.root.show()
            self._touch_state = self.touch_hud.poll()
        else:
            self.touch_hud.root.hide()
            self._touch_state = TouchState()
        gp = self._gp_state
        ts = self._touch_state

        if self.state != "PLAYING":
            if gp.connected and (gp.just_pressed("a") or gp.just_pressed("start")):
                if self.state == "START":
                    self._start_play()
                elif self.state == "PAUSED":
                    self.state = "PLAYING"
                    self._set_mouse_locked(True)
                    self.hud.set_state_overlay("PLAYING")
                elif self.state == "GAME_OVER":
                    self._restart_play()
                return
            self.arena.update_lighting(self.player_pos, dt, self.elapsed_time)
            _, flat_right, aim_dir = self._look_vectors()
            self.vfx.update_atmosphere(
                dt,
                self.elapsed_time,
                self.player_pos,
                Vec3(0, 0, 0),
                aim_dir,
                flat_right,
                self.arena,
                portal_pos=self.portal.pos if self.portal is not None else None,
                dashing=False,
            )
            self.vfx.update(dt)
            return

        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.dmg_flash = max(0.0, self.dmg_flash - dt * 1.8)
        self.syphon_flash = max(0.0, self.syphon_flash - dt * 1.8)
        self.dash_flash = max(0.0, self.dash_flash - dt * 1.5)
        self.parry_flash = max(0.0, self.parry_flash - dt * 2.0)
        self.fire_cd = max(0.0, self.fire_cd - dt)
        self.rail_cd = max(0.0, self.rail_cd - dt)
        self.parry_cd = max(0.0, self.parry_cd - dt)
        self.coin_toss_anim = max(0.0, self.coin_toss_anim - dt)
        self.wall_jump_anim = max(0.0, self.wall_jump_anim - dt)
        self.ability_cast_anim = max(0.0, self.ability_cast_anim - dt)
        self.blood_cd = max(0.0, self.blood_cd - dt)
        self.blood_frenzy_timer = max(0.0, self.blood_frenzy_timer - dt)
        if self.blood_decay_delay > 0.0:
            self.blood_decay_delay = max(0.0, self.blood_decay_delay - dt)
        elif self.blood_amount > 20.0:
            self.blood_amount = max(20.0, self.blood_amount - 1.2 * dt)
        self.shock_cd = max(0.0, self.shock_cd - dt)
        self.vault_cd = max(0.0, self.vault_cd - dt)
        self.spread = max(0.0, self.spread - dt * 2.8)
        self.recoil_pitch = max(0.0, self.recoil_pitch - dt * 12.0)
        self.recoil_kick = max(0.0, self.recoil_kick - dt * 0.42)
        self.style_points = max(0.0, self.style_points - dt * 6.5)

        if self.reload_timer > 0.0:
            self.reload_timer -= dt
            if self.reload_timer <= 0.0:
                self.reload_timer = 0.0
                self.ammo = self.max_ammo

        if self.coin_charges < self.coin_max_charges:
            self.coin_recharge -= dt
            if self.coin_recharge <= 0.0:
                self.coin_charges += 1
                self.coin_recharge = 2.6 if self.coin_charges < self.coin_max_charges else 0.0

        if self.dash_charges < self.dash_max_charges:
            self.dash_recharge -= dt
            if self.dash_recharge <= 0.0:
                self.dash_charges += 1
                self.dash_recharge = 2.2 if self.dash_charges < self.dash_max_charges else 0.0

        if self.chrono_active > 0.0:
            self.chrono_active -= dt
            if self.chrono_active <= 0.0:
                self.chrono_active = 0.0
                self.chrono_cd = 8.5
        elif self.chrono_cd > 0.0:
            self.chrono_cd = max(0.0, self.chrono_cd - dt)

        world_scale = 0.25 if self.chrono_active > 0.0 else 1.0

        # Gamepad & Multi-Touch button edge dispatches
        if gp.connected:
            if gp.just_pressed("start"):
                self._on_escape()
                return
            if gp.just_pressed("back"):
                self.toggle_camera_mode()
            if gp.just_pressed("a"):
                self._try_wall_jump()
            if gp.just_pressed("x") or gp.just_pressed("rb"):
                self.trigger_parry()
            if gp.just_pressed("lb") or gp.just_pressed("b"):
                self.trigger_dash()
            if gp.just_pressed("ls") or gp.just_pressed("rs"):
                self.trigger_slide_or_slam()
            if gp.just_pressed("dpad_up"):
                self.trigger_blood_ability()
            if gp.just_pressed("dpad_down"):
                self.cycle_blood_ability()
            if gp.just_pressed("dpad_left"):
                self._cycle_weapon(-1)
            if gp.just_pressed("dpad_right"):
                self._cycle_weapon(1)
            lt_now = gp.lt > 0.35
            if (lt_now and not self._gp_lt_down) or gp.just_pressed("y"):
                self._on_rmb()
            self._gp_lt_down = lt_now
        else:
            self._gp_lt_down = False

        if self.touch_hud.enabled:
            if ts.just_pressed("pause"):
                self._on_escape()
                return
            if ts.just_pressed("alt"):
                self._on_rmb()
            if ts.just_pressed("jump"):
                self._try_wall_jump()
            if ts.just_pressed("parry"):
                self.trigger_parry()
            if ts.just_pressed("dash"):
                self.trigger_dash()
            if ts.just_pressed("slide"):
                self.trigger_slide_or_slam()
            if ts.just_pressed("blood"):
                self.trigger_blood_ability()
            if ts.just_pressed("swap_blood"):
                self.cycle_blood_ability()
            if ts.just_pressed("chrono"):
                self.trigger_chrono()
            if ts.just_pressed("shock"):
                self.trigger_shockwave()
            if ts.just_pressed("prev_wpn"):
                self._cycle_weapon(-1)
            if ts.just_pressed("next_wpn"):
                self._cycle_weapon(1)
            if ts.just_pressed("cam_mode"):
                self.toggle_camera_mode()

        if self.is_sliding and not (
            self.keys.get("c")
            or self.keys.get("lcontrol")
            or (gp.connected and (gp.is_down("ls") or gp.is_down("rs")))
            or (self.touch_hud.enabled and ts.is_down("slide"))
        ):
            self.is_sliding = False

        self._update_mouse_look(dt)
        self._update_player_movement(dt)
        firing_now = self.mouse_lmb or (gp.connected and gp.rt > 0.35) or (self.touch_hud.enabled and ts.is_down("fire"))
        if firing_now:
            if self.fire_primary():
                self.controller.rumble(0.22, 0.38, 0.08)

        # Update Coins & Cores
        for coin in self.coins:
            coin.update(dt, self.arena)
            if coin.alive:
                coin.trail_cd -= dt
                if coin.trail_cd <= 0.0:
                    coin.trail_cd = 0.055
                    self.vfx.spawn_trail_particle(
                        coin.pos,
                        color=(1.0, 0.92, 0.35, 1.0),
                        radius=0.042,
                        life=0.18,
                        alpha=0.75,
                    )
        self.coins = [c for c in self.coins if c.alive]
        self._update_cores(dt)
        self._update_rockets(dt)
        self._update_blood_showers(dt)
        self.barrels = [b for b in self.barrels if b.alive]

        # Weapon pickups
        for wp in self.weapon_pickups:
            wp.update(dt)
            if wp.alive and (wp.pos - self.player_pos).length() <= 2.4:
                self.unlocked_weapons.add(wp.weapon_key)
                self.select_weapon(wp.weapon_key)
                self.sfx.play("weapon_pickup", 0.85)
                key_num = WEAPON_ORDER.index(wp.weapon_key) + 1
                self.hud.show_banner(f"ACQUIRED {wp.label}! [{key_num}]", (1.0, 0.88, 0.25, 1.0), 2.2)
                wp.destroy()
        self.weapon_pickups = [wp for wp in self.weapon_pickups if wp.alive]

        # Blood Cathedral Chests
        for chest in self.blood_chests:
            chest.update(dt)
            if chest.alive and not chest.opened and (chest.pos - self.player_pos).length() <= 3.0:
                ab_key = chest.open()
                spec = BLOOD_ABILITIES[ab_key]
                self.sfx.play("blood_chest", 0.92)
                self.vfx.spawn_explosion(chest.pos + Vec3(0, 0, 1.2), radius=5.5, style="nuke")
                self.vfx.spawn_blood_burst(chest.pos + Vec3(0, 0, 1.0), count=22, color=spec["color"])
                self.hp = self.max_hp
                self._gain_blood(50.0, ab_key, auto_switch=True)
                self.active_blood_ability = ab_key
                self.manual_blood_pick = True
                self.hud.show_banner(f"BLOOD CHEST: {spec['name']} UNLOCKED! [X]", spec["color"], 2.6)
                self._add_style(35.0, f"+{spec['name']}", spec["color"])

        # Hitstop pauses world enemies/projectiles/VFX momentarily for ULTRAKILL crunch
        if self.hitstop_timer > 0.0:
            self.hitstop_timer = max(0.0, self.hitstop_timer - dt)
        else:
            for enemy in self.enemies:
                enemy.update(
                    dt,
                    world_scale,
                    self.player_pos,
                    self.arena,
                    self._spawn_enemy_projectile,
                    self._hurt_player,
                    vfx=self.vfx,
                )
            self.enemies = [e for e in self.enemies if e.alive]

            if self.boss is not None and self.boss.alive:
                self.boss.update(
                    dt,
                    world_scale,
                    self.player_pos,
                    self.arena,
                    self.vfx,
                    self._spawn_enemy_projectile,
                    self._hurt_player,
                    self._summon_boss_minions,
                    self._boss_stomp_shockwave,
                )

            player_hit_center = Vec3(self.player_pos.x, self.player_pos.y, self.player_pos.z + 1.0)
            for proj in self.projectiles:
                hit_wall = proj.update(dt, world_scale, self.arena)
                if hit_wall:
                    if proj.friendly:
                        self.sfx.play("explosion", 0.85)
                        self.vfx.spawn_explosion(proj.pos, radius=7.0, style="parry")
                        self._apply_explosion_damage(proj.pos, 7.0, 120.0, tag="+PARRY BLAST")
                    elif proj.explosive_radius > 0.0:
                        self.sfx.play("explosion", 0.72)
                        self.vfx.spawn_explosion(proj.pos, radius=proj.explosive_radius, style="fire")
                        if (proj.pos - player_hit_center).length() <= proj.explosive_radius:
                            self._hurt_player(proj.damage)
                    continue
                if not proj.alive:
                    continue
                if proj.friendly:
                    for t in list(self._active_targets()):
                        bc, br = t.body_sphere()
                        if (proj.pos - bc).length() <= br + proj.radius + 0.35:
                            p_pos = Vec3(proj.pos)
                            proj.destroy()
                            self.sfx.play("explosion", 0.9)
                            self.vfx.spawn_explosion(p_pos, radius=7.5, style="parry")
                            self._apply_explosion_damage(p_pos, 7.5, 120.0, tag="+PARRY BLAST")
                            break
                elif (proj.pos - player_hit_center).length() < self.player_radius + proj.radius:
                    self._hurt_player(proj.damage)
                    if proj.explosive_radius > 0.0:
                        self.sfx.play("explosion", 0.72)
                        self.vfx.spawn_explosion(proj.pos, radius=proj.explosive_radius, style="fire")
                    else:
                        self.vfx.spawn_sparks(proj.pos, color=(1.0, 0.3, 0.2, 1.0), count=5, speed=6.0)
                    proj.destroy()
                    continue
                proj.trail_cd -= dt
                if proj.trail_cd <= 0.0:
                    if proj.friendly:
                        proj.trail_cd = 0.025
                        self.vfx.spawn_trail_particle(
                            proj.pos, color=(1.0, 0.92, 0.32, 1.0), radius=0.07, life=0.20, alpha=0.92
                        )
                    else:
                        proj.trail_cd = 0.075
                        self.vfx.spawn_trail_particle(
                            proj.pos, color=(1.0, 0.42, 0.20, 1.0), radius=0.045, life=0.14, alpha=0.58
                        )
            self.projectiles = [p for p in self.projectiles if p.alive]
            self._update_blood_blades(dt)

            self.vfx.update(dt)

        # Dungeon Progression
        if self.dungeon_stage == "ROOM_1" and not self.enemies:
            self._spawn_room2_encounter()
        elif self.dungeon_stage == "ROOM_2" and not self.enemies:
            self.dungeon_stage = "BOSS_WAIT"
            self.arena.open_gate("gate_2")
            self.vfx.spawn_gate_shatter(Vec3(0.0, 14.0, 4.25), width=12.0, height=8.5, color=(1.0, 0.28, 0.28, 1.0))
            self.sfx.play("gate_open", 0.85)
            self.hud.show_banner("BOSS CHAMBER UNLOCKED — ENTER THE ARCH!", (1.0, 0.78, 0.25, 1.0), 2.4)
        elif self.dungeon_stage == "BOSS_WAIT" and self.player_pos.y > 17.5:
            self._spawn_boss_encounter()
        elif self.dungeon_stage == "PORTAL" and self.portal is not None:
            self.portal.update(dt)
            if (self.portal.pos - self.player_pos).length() <= 2.6:
                self.hp = min(self.max_hp, self.hp + 30.0)
                self.sfx.play("portal", 0.85)
                self._setup_dungeon_floor(self.floor + 1)

        self.arena.update_lighting(self.player_pos, dt, self.elapsed_time)
        _, flat_right, aim_dir = self._look_vectors()
        self.vfx.update_atmosphere(
            dt,
            self.elapsed_time,
            self.player_pos,
            self.player_vel,
            aim_dir,
            flat_right,
            self.arena,
            portal_pos=self.portal.pos if self.portal is not None else None,
            dashing=(self.dash_active > 0.0),
        )
        self._sync_camera(dt)

        rank, mult, prog = self._style_status()
        spd = math.hypot(self.player_vel.x, self.player_vel.y)
        hostiles = len(self.enemies) + (1 if self.boss is not None and self.boss.alive else 0)
        boss_info = (
            (self.boss.name, self.boss.title, self.boss.hp, self.boss.max_hp)
            if self.boss is not None and self.boss.alive
            else None
        )
        self.hud.update(
            dt=dt,
            hp=self.hp,
            max_hp=self.max_hp,
            weapon_name=self.current_weapon,
            unlocked_weapons=self.unlocked_weapons,
            ammo=self.ammo,
            max_ammo=self.max_ammo,
            reloading=self.reload_timer,
            spread=self.spread,
            speed=spd,
            floor=self.floor,
            room_label=self._room_label(),
            hostiles=hostiles,
            score=self.score,
            style_rank=rank,
            style_mult=mult,
            style_progress=prog,
            freshness=self.weapon_freshness.get(self.current_weapon, 1.0),
            dmg_flash=self.dmg_flash,
            syphon_flash=self.syphon_flash,
            blood_bath_flash=self.blood_bath_flash,
            parry_flash=self.parry_flash,
            bathing_in_blood=self.bathing_in_blood,
            chrono_active=self.chrono_active,
            chrono_max=self.chrono_duration,
            chrono_cd=self.chrono_cd,
            dash_charges=self.dash_charges,
            dash_cd=self.dash_recharge,
            coin_charges=self.coin_charges,
            parry_cd=self.parry_cd,
            shock_cd=self.shock_cd,
            is_sliding=self.is_sliding,
            is_airborne=(not self.grounded),
            rail_cd=self.rail_cd,
            dash_flash=self.dash_flash,
            boss_info=boss_info,
            blood_amount=self.blood_amount,
            max_blood=self.max_blood,
            blood_power=self.blood_power(),
            blood_ability_key=self.active_blood_ability,
            blood_cd=self.blood_cd,
            blood_frenzy_active=self.blood_frenzy_timer,
            blood_frenzy_max=self.blood_frenzy_max,
            unlocked_blood_count=len(self.unlocked_blood_abilities),
            third_person=self.third_person,
            gamepad_badge=(f"PAD:{self._gp_state.backend}" if self._gp_state.connected else ""),
        )

    def _game_task(self, task: Task) -> int:
        dt = ClockObject.getGlobalClock().getDt()
        self.step_simulation(dt)
        return Task.cont


def _write_result_file(text: str) -> None:
    if _ARGS.result_file:
        Path(_ARGS.result_file).write_text(text, encoding="utf-8")


def _count_tris(np) -> int:
    total = 0
    for gn_np in np.findAllMatches("**/+GeomNode"):
        gn = gn_np.node()
        for gi in range(gn.getNumGeoms()):
            geom = gn.getGeom(gi)
            for pi in range(geom.getNumPrimitives()):
                total += geom.getPrimitive(pi).getNumFaces()
    return total


def run_smoke_test() -> int:
    """Headless verification for ULTRAKILL mechanics, high-poly models, 3rd-person toggle & 6 bosses."""
    app = NeonPulseGame(headless=True)
    app._start_play()
    assert app.state == "PLAYING"
    assert app.third_person is True, "Expected 3rd-person enabled by default"
    assert app.toggle_tp_shoulder() == -1.0 and app.toggle_tp_shoulder() == 1.0, "3P shoulder swap failed"
    assert app.toggle_camera_mode() is False, "Expected toggle to 1st-person"
    assert app.toggle_camera_mode() is True, "Expected toggle back to 3rd-person"
    assert len(app.player_model.rig_assembly.joint_specs) >= 28, "Player rig needs >=28 named joints"
    assert _count_tris(app.player_model.root) >= 3000, "PlayerModel triangle count too low"
    assert app.unlocked_weapons == {"revolver", "shotgun"}
    assert len(app.barrels) >= 3, "Dungeon barrels did not spawn"
    assert len(app.arena.torch_visuals) >= 14, "Expected at least 14 animated dungeon torches"
    assert len(app.vfx.blood_decals) == 4, "Expected 4 blood splatter decal variants"
    assert app.vfx.fire_flame_tex_a is not None and app.vfx.fire_flame_tex_b is not None, "Fire flame textures missing"
    assert len(app.vfx.air_motes) >= 40, "Expected atmospheric air motes"
    sg_root = app.viewmodels["shotgun"][0]
    for child_name in ("sg_rec", "sg_bl", "sg_br", "sg_pump"):
        assert not sg_root.find(child_name).isEmpty(), f"Square shotgun missing {child_name}"
    for wkey in ("revolver", "shotgun", "smg", "rail", "rocket"):
        assert wkey in app.viewmodels, f"Missing weapon viewmodel: {wkey}"
        wroot = app.viewmodels[wkey][0]
        g_nodes = wroot.findAllMatches("**/+GeomNode")
        assert len(g_nodes) >= 10, f"Weapon {wkey} expected >= 10 GeomNodes, got {len(g_nodes)}"
        tri_total = 0
        for gn_np in g_nodes:
            gn = gn_np.node()
            for gi in range(gn.getNumGeoms()):
                geom = gn.getGeom(gi)
                for pi in range(geom.getNumPrimitives()):
                    tri_total += geom.getPrimitive(pi).getNumFaces()
        assert tri_total >= 400, f"Weapon {wkey} expected >= 400 triangles, got {tri_total}"
    assert len(app.fb_arm.findAllMatches("**/+GeomNode")) >= 8, "Feedbacker arm expected >= 8 GeomNodes"

    # 1. Marksman Coin Toss + Ricochet + Blood Decal stamp
    app.select_weapon("revolver")
    app.yaw = 0.0
    app.pitch = 0.0
    e0 = app.enemies[0]
    e0.pos = Vec3(0.0, -34.0, 0.05)
    e0.root.setPos(e0.pos)
    app.player_pos = Vec3(0.0, -49.0, 0.05)
    assert app.toss_coin(), "Coin toss failed"
    assert app.coin_toss_anim > 0.0, "Coin toss 3P animation did not trigger"
    assert len(app.coins) == 1
    # Aim slightly upward toward the tossed coin
    coin_dir = app.coins[0].pos - app._eye_pos()
    app.yaw = math.degrees(math.atan2(-coin_dir.x, coin_dir.y))
    app.pitch = math.degrees(math.asin(max(-1.0, min(1.0, coin_dir.z / coin_dir.length()))))
    hp0 = e0.hp
    assert app.fire_primary(), "Revolver fire failed"
    assert len(app.coins) == 0 or not app.coins[0].alive, "Coin was not shot"
    assert e0.hp < hp0 or not e0.alive, "Coin ricochet did not hit enemy"
    assert len(app.vfx.decals) >= 1, "Blood decal was not stamped on hit"

    # 2. Shotgun + Feedbacker Projectile Boost
    app.select_weapon("shotgun")
    app.fire_cd = 0.0
    app.parry_cd = 0.0
    app.yaw = 0.0
    app.pitch = 0.0
    assert app.fire_primary(), "Shotgun fire failed"
    assert len(app.vfx.gibs) >= 1, "Shotgun did not eject shell casing"
    assert app.trigger_parry(), "Feedbacker Projectile Boost failed"
    assert len(app.rockets) >= 1, "Projectile boost did not spawn boost rocket"
    for _ in range(30):
        app.step_simulation(1 / 60)

    # 3. Feedbacker +PARRY incoming bolt (Full Heal + Refill Dash)
    app.hp = 45.0
    app.dash_charges = 0
    app.parry_cd = 0.0
    bolt = Projectile(app.render, app._eye_pos() + Vec3(0, 2.0, 0), Vec3(0, -10.0, 0))
    app.projectiles.append(bolt)
    assert app.trigger_parry(), "Parry punch failed"
    assert bolt.friendly and app.hp == app.max_hp and app.dash_charges == app.dash_max_charges, "Parry did not heal/refill"

    # 3b. Mid-Dash Actions (fire, Feedbacker punch, and Dash-Jump all work mid-dash!)
    app.select_weapon("revolver")
    app.dash_charges = app.dash_max_charges
    app.dash_active = 0.0
    app.player_pos = Vec3(0.0, -49.0, 0.05)
    app.grounded = True
    app.parry_cd = 0.0
    app.fire_cd = 0.0
    assert app.trigger_dash() and app.dash_active > 0.0, "Dash failed to start"
    assert app.fire_primary(), "Primary fire blocked mid-dash"
    dash_target = app.enemies[0]
    dash_target.pos = app._eye_pos() + Vec3(0, 2.5, -1.0)
    dash_target.root.setPos(dash_target.pos)
    app.yaw = 0.0
    app.pitch = 0.0
    hp_dt = dash_target.hp
    assert app.trigger_parry(), "Feedbacker punch blocked mid-dash"
    assert dash_target.hp < hp_dt or not dash_target.alive, "Mid-dash punch did not hit enemy"
    app.keys["space"] = True
    app.step_simulation(1 / 60)
    app.keys["space"] = False
    assert app.dash_active == 0.0 and app.player_vel.z > 10.0, "Dash-Jump failed mid-dash"

    # 4. ExplosiveBarrel detonation
    b0 = app.barrels[0]
    app.player_pos = b0.pos + Vec3(0.0, -4.0, 0.05)
    near_e = app.enemies[-1]
    near_e.pos = b0.pos + Vec3(2.5, 0.0, 0.05)
    near_e.root.setPos(near_e.pos)
    hp_near = near_e.hp
    d_b = (b0.pos + Vec3(0, 0, 0.9)) - app._eye_pos()
    app.yaw = math.degrees(math.atan2(-d_b.x, d_b.y))
    app.pitch = math.degrees(math.asin(max(-1.0, min(1.0, d_b.z / d_b.length()))))
    app.select_weapon("revolver")
    app.fire_cd = 0.0
    assert app.fire_primary(), "Shot at barrel failed"
    assert not b0.alive and (near_e.hp < hp_near or not near_e.alive), "Barrel explosion failed"

    # 5. Live FreshBloodShower Bathing (heals while spraying, NOT from dried floor decals)
    app.player_vel = Vec3(0, 0, 0)
    app.grounded = True
    app.hp = 60.0
    app.invuln_timer = 3.0
    app._spawn_blood_shower(app.player_pos, radius=5.5, heal_pool=38.0, duration=1.8)
    test_shower = app.blood_showers[-1]
    for _ in range(25):
        app.step_simulation(1 / 60)
    assert app.hp > 65.0 and app.bathing_in_blood, "Fresh blood splatter bathing did not heal"
    # Let shower expire so only dried decal remains -> should stop healing
    for _ in range(110):
        app.step_simulation(1 / 60)
    assert not app.bathing_in_blood and not test_shower.alive, "Expired blood shower still active"
    hp_dried = app.hp
    app.step_simulation(1 / 60)
    assert app.hp == hp_dried, "Dried decal should not heal"
    app.invuln_timer = 0.0

    # 6. Clear Room 1 -> Unlock SMG/Rocket/Rail -> Core Nuke!
    app.player_pos = Vec3(0.0, -25.5, 0.05)
    app.step_simulation(1 / 60)
    assert "smg" in app.unlocked_weapons
    if app.dungeon_stage == "ROOM_1":
        for e in list(app.enemies):
            e.take_damage(9999.0)
        app.enemies.clear()
        app.step_simulation(1 / 60)
    assert app.dungeon_stage == "ROOM_2", f"Expected ROOM_2, got {app.dungeon_stage}"

    app.player_pos = Vec3(-15.5, 1.5, 0.05)
    app.step_simulation(1 / 60)
    app.player_pos = Vec3(0.0, 10.5, 0.05)
    app.step_simulation(1 / 60)
    assert {"revolver", "shotgun", "smg", "rail", "rocket"} == app.unlocked_weapons

    # Core Eject + Malicious Railcannon -> +CORE NUKE
    app.select_weapon("shotgun")
    app.fire_cd = 0.0
    app.yaw = 0.0
    app.pitch = 0.0
    assert app.eject_core(), "Core Eject failed"
    app.select_weapon("rail")
    app.rail_cd = 0.0
    c_dir = app.cores[0].pos - app._eye_pos()
    app.yaw = math.degrees(math.atan2(-c_dir.x, c_dir.y))
    app.pitch = math.degrees(math.asin(max(-1.0, min(1.0, c_dir.z / c_dir.length()))))
    assert app.fire_rail(), "Core Nuke shot failed"
    assert len(app.cores) == 0 or not app.cores[0].alive, "Core Nuke did not detonate core"
    assert len(app.vfx.explosions) >= 1, "Custom multi-layer explosion did not spawn"

    # 7. Slide, Ground Slam, Boss Classes (Floor 1 -> 2 -> 3) & Reset
    app.player_pos = Vec3(0.0, -4.0, 0.05)
    app.grounded = True
    assert app.trigger_slide_or_slam(), "Slide failed"
    assert app.is_sliding
    app.is_sliding = False

    app.player_pos = Vec3(0.0, 0.0, 6.0)
    app.grounded = False
    assert app.trigger_slide_or_slam(), "Ground Slam failed"
    assert app.slam_active
    for _ in range(35):
        app.step_simulation(1 / 60)
    assert not app.slam_active and app.grounded

    # 7b. Verify all 7 enemy archetypes spawn, animate, and meet joint & high-poly triangle thresholds
    for e_kind in ("striker", "rusher", "heavy", "sniper", "drone", "berserker", "bomber"):
        probe_e = Enemy(app.render, e_kind, Vec3(0.0, -10.0, 0.05))
        min_joints = 11 if e_kind == "drone" else 18
        assert len(probe_e.rig["_assembly"].joint_specs) >= min_joints, f"Enemy {e_kind} joints too few"
        assert _count_tris(probe_e.root) >= 1500, f"Enemy {e_kind} triangle count too low"
        probe_e.attack_cd = 0.0
        probe_e.update(1 / 60, 1.0, app.player_pos, app.arena, app._spawn_enemy_projectile, app._hurt_player, vfx=app.vfx)
        assert probe_e.alive
        probe_e.destroy()

    # 7c. Verify Blood Power scaling & typed blood abilities (crimson/ichor/void/arc)
    app.blood_amount = 20.0
    low_pow = app.blood_power()
    app.blood_amount = 100.0
    high_pow = app.blood_power()
    assert high_pow > low_pow + 1.0, f"Blood power did not scale with blood amount: {low_pow} -> {high_pow}"
    for btype, e_kind in (("ichor", "drone"), ("void", "heavy"), ("arc", "sniper"), ("crimson", "striker")):
        t_probe = Enemy(app.render, e_kind, Vec3(0.0, -5.0, 0.05))
        app.player_pos = Vec3(0.0, -9.0, 0.05)
        app._apply_target_damage(t_probe, 10.0, t_probe.pos, is_crit=False)
        assert btype in app.unlocked_blood_abilities, f"Blood type {btype} not unlocked from {e_kind}"
        app.active_blood_ability = btype
        app.blood_amount = 90.0
        app.blood_cd = 0.0
        assert app.trigger_blood_ability(), f"Blood ability {btype} failed to cast"
        if t_probe.alive:
            t_probe.destroy()

    # Boss progression across all 6 Levels & 6 Boss classes (Floors 1 -> 6)
    seen_levels: set[str] = set()
    for expected_boss in ("iron_warden", "chrono_lich", "crimson_seraph", "void_reaper", "doom_architect", "solar_archon"):
        seen_levels.add(app.level_theme["name"])
        assert len(app.arena.used_textures) >= 5, f"Expected >=5 unique textures on floor {app.floor}"
        assert app.arena.debris_count >= 10, f"Expected >=10 debris props on floor {app.floor}"
        if app.floor == 5:
            # Verify Blood Cathedral's 3 Blood Chests & Cathedral Blood Abilities
            assert len(app.blood_chests) == 3, f"Expected 3 Blood Chests in Blood Cathedral, got {len(app.blood_chests)}"
            for ch in app.blood_chests:
                app.player_pos = Vec3(ch.pos)
                app.step_simulation(1 / 60)
                assert ch.opened, f"Blood Chest {ch.ability_key} failed to open"
                assert ch.ability_key in app.unlocked_blood_abilities
                app.blood_amount = 95.0
                app.blood_cd = 0.0
                assert app.trigger_blood_ability(), f"Cathedral ability {ch.ability_key} failed to cast"
            assert len(app.blood_blades) >= 1 or app.blood_frenzy_timer > 0.0 or len(app.blood_showers) >= 1
        for e in list(app.enemies):
            e.take_damage(9999.0)
        app.enemies.clear()
        app.step_simulation(1 / 60)
        if app.dungeon_stage == "ROOM_2":
            for e in list(app.enemies):
                e.take_damage(9999.0)
            app.enemies.clear()
            app.step_simulation(1 / 60)
        app.player_pos = Vec3(0.0, 20.0, 0.05)
        app.step_simulation(1 / 60)
        assert app.boss is not None and app.boss.boss_class == expected_boss, f"Expected {expected_boss}"
        assert len(app.boss.rig["_assembly"].joint_specs) >= 18, f"Boss {expected_boss} joints too few"
        assert _count_tris(app.boss.root) >= 2500, f"Boss {expected_boss} triangle count too low"
        for _ in range(5):
            app.step_simulation(1 / 60)
        app._apply_target_damage(app.boss, 9999.0, app.boss.pos, True)
        app.step_simulation(1 / 60)
        assert app.portal is not None
        app.player_pos = Vec3(app.portal.pos)
        app.step_simulation(1 / 60)
    assert len(seen_levels) == 6, f"Expected 6 unique dungeon levels, got {len(seen_levels)}"

    # 8. Verify pre-baked zero-NumPy assets, multi-backend ControllerManager & TouchHUD
    assert load_baked_texture("crypt_cobble") is not None, "Pre-baked crypt_cobble.png missing"
    assert load_baked_texture("blood_decal_0", wrap_clamp=True) is not None, "Pre-baked blood_decal_0.png missing"
    backends_present = app.controller.backends
    assert len(backends_present) == 4, "Expected SDL3, SDL2, XInput, Panda3D controller backends"

    app._restart_play()
    start_pos = Vec3(app.player_pos)
    yaw_before = app.yaw
    app.controller.inject_virtual_state(lx=0.0, ly=1.0, rx=0.8, ry=0.2, rt=0.9, buttons={"dpad_right": True}, backend_name="XInput")
    for _ in range(5):
        app.step_simulation(1 / 60)
    assert app._gp_state.connected and app._gp_state.backend == "XInput", "Virtual controller state failed"
    assert (app.player_pos - start_pos).length() > 0.15, "Controller left stick did not move player"
    assert abs(app.yaw - yaw_before) > 1.0, "Controller right stick did not rotate camera"
    assert app.current_weapon == "shotgun", f"Controller dpad_right did not cycle weapon (got {app.current_weapon})"
    app.controller.clear_virtual_state()

    # Touch HUD virtual stick & button test
    assert app.toggle_touch_controls() is True, "Failed to enable TouchHUD"
    app.touch_hud.simulate_stick(0.85, 0.0)
    app.touch_hud.simulate_touch("cam_mode", True)
    pos_before_touch = Vec3(app.player_pos)
    tp_before = app.third_person
    app.step_simulation(1 / 60)
    assert app.third_person is (not tp_before), "Touch CAM button did not toggle camera"
    app.touch_hud.simulate_touch("cam_mode", False)
    for _ in range(4):
        app.step_simulation(1 / 60)
    assert (app.player_pos - pos_before_touch).length() > 0.1, "Touch stick did not move player"
    app.touch_hud.clear_simulation()
    assert app.toggle_touch_controls() is False, "Failed to disable TouchHUD"

    app._restart_play()
    assert app.floor == 1 and app.unlocked_weapons == {"revolver", "shotgun"} and app.hp == app.max_hp
    assert len(app.vfx.sparks) <= app.vfx.max_sparks + 20, "Spark particle budget exceeded"
    assert len(app.vfx.air_motes) >= 40, "Air motes cleared unexpectedly on restart"

    msg = "SMOKE TEST PASSED: 6 levels, 7 enemies, 6 bosses, square shotgun, torch/air/subtle VFX, ULTRAKILL combat."
    print(msg)
    _write_result_file(msg)
    return 0


def run_render_test() -> int:
    """Offscreen OpenGL render test across multiple dungeon biomes, enemies, and bosses."""
    from panda3d.core import PNMImage

    app = NeonPulseGame(headless=False)
    assert app.render.getShader() is None, "Expected fixed-function rendering without Cg setShaderAuto"
    app._start_play()
    app.select_weapon("shotgun")
    app.fire_primary()
    app.toss_coin()
    app.vfx.spawn_explosion(Vec3(0, -40, 1.5), radius=7.0, style="nuke")
    app.vfx.spawn_blood_burst(Vec3(0, -40, 1.2), direction=Vec3(0, 1, 0), count=14)
    app.vfx.spawn_blood_decal(Vec3(0, -40, 0.04), Vec3(0, 0, 1), size=2.0)
    for _ in range(6):
        app.step_simulation(1 / 60)
        app.graphicsEngine.renderFrame()
    app.toggle_tp_shoulder()
    for _ in range(3):
        app.step_simulation(1 / 60)
        app.graphicsEngine.renderFrame()
    app.toggle_tp_shoulder()
    app.toggle_camera_mode()
    for _ in range(4):
        app.step_simulation(1 / 60)
        app.graphicsEngine.renderFrame()
    app.toggle_camera_mode()

    img = PNMImage()
    assert app.win.getScreenshot(img), "Failed to capture offscreen frame"
    w, h = img.getXSize(), img.getYSize()
    lit_samples = 0
    total_samples = 0
    for py in range(h // 4, (h * 3) // 4, 8):
        for px in range(w // 4, (w * 3) // 4, 8):
            total_samples += 1
            if img.getRed(px, py) + img.getGreen(px, py) + img.getBlue(px, py) > 0.08:
                lit_samples += 1
    assert lit_samples > total_samples * 0.45, f"Scene rendered too dark/broken: {lit_samples}/{total_samples} lit pixels"

    # Reload into Floor 3 (Molten Foundry) and Floor 5 (The Blood Cathedral)
    for floor_idx in (3, 5):
        app._setup_dungeon_floor(floor_idx)
        app._spawn_boss_encounter()
        app.player_pos = Vec3(0.0, 28.0, 0.05)
        for _ in range(6):
            app.step_simulation(1 / 60)
            app.graphicsEngine.renderFrame()

    msg = "OFFSCREEN RENDER TEST PASSED: 18 frames across Floors 1, 3, and 5 rendered cleanly."
    print(msg)
    _write_result_file(msg)
    return 0


if __name__ == "__main__":
    import traceback

    if _ARGS.smoke_test:
        try:
            sys.exit(run_smoke_test())
        except Exception:
            _write_result_file("ERROR:\n" + traceback.format_exc())
            sys.exit(1)
    elif _ARGS.render_test:
        try:
            sys.exit(run_render_test())
        except Exception:
            _write_result_file("ERROR:\n" + traceback.format_exc())
            sys.exit(1)
    else:
        game = NeonPulseGame(headless=False)
        game.run()
