"""ULTRAKILL-inspired FPS HUD: Style Rank + Feed, Stamina/Coin Pips, Screen Blood & Boss Bar."""

from __future__ import annotations

from direct.gui.OnscreenText import OnscreenText
from panda3d.core import (
    CardMaker,
    NodePath,
    TextNode,
    TransparencyAttrib,
)

from entities import BLOOD_ABILITIES
from geometry import make_blood_splatter_texture


def _make_quad(
    parent: NodePath,
    name: str,
    left: float,
    right: float,
    bottom: float,
    top: float,
    color: tuple[float, float, float, float],
    tex=None,
) -> NodePath:
    cm = CardMaker(name)
    cm.setFrame(left, right, bottom, top)
    np = parent.attachNewNode(cm.generate())
    np.setTransparency(TransparencyAttrib.MAlpha)
    if tex is not None:
        np.setTexture(tex)
    np.setColor(*color)
    return np


def _make_scalable_bar(
    parent: NodePath,
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    color: tuple[float, float, float, float],
) -> tuple[NodePath, float]:
    cm = CardMaker(name)
    cm.setFrame(0.0, w, 0.0, h)
    np = parent.attachNewNode(cm.generate())
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setColor(*color)
    np.setPos(x, 0.0, y)
    return np, w


class AbilitySlotUI:
    """Visual box for one ability/weapon cooldown slot on the bottom bar."""

    def __init__(
        self,
        parent: NodePath,
        x: float,
        y: float,
        w: float,
        h: float,
        key_label: str,
        name_label: str,
        accent: tuple[float, float, float],
        max_charges: int = 1,
    ) -> None:
        self.accent = accent
        self.max_charges = max_charges
        self.root = parent.attachNewNode(f"slot_{key_label}")

        self.border = _make_quad(
            self.root, "border", x - 0.006, x + w + 0.006, y - 0.006, y + h + 0.006, (*accent, 0.75)
        )
        self.bg = _make_quad(self.root, "bg", x, x + w, y, y + h, (0.05, 0.06, 0.10, 0.88))

        cm = CardMaker("fill")
        cm.setFrame(0.0, w, 0.0, h)
        self.fill = self.root.attachNewNode(cm.generate())
        self.fill.setTransparency(TransparencyAttrib.MAlpha)
        self.fill.setPos(x, 0.0, y)
        self.fill.setColor(*accent, 0.25)
        self.fill.setScale(1.0, 1.0, 0.001)

        self.key_text = OnscreenText(
            text=key_label,
            pos=(x + w * 0.5, y + h - 0.038),
            scale=0.036,
            fg=(1.0, 1.0, 1.0, 0.95),
            align=TextNode.ACenter,
            mayChange=True,
            parent=self.root,
        )
        self.name_text = OnscreenText(
            text=name_label,
            pos=(x + w * 0.5, y + 0.015),
            scale=0.023,
            fg=(0.75, 0.85, 0.95, 0.9),
            align=TextNode.ACenter,
            mayChange=True,
            parent=self.root,
        )
        self.timer_text = OnscreenText(
            text="",
            pos=(x + w * 0.5, y + h * 0.42),
            scale=0.04,
            fg=(1.0, 0.95, 0.5, 1.0),
            align=TextNode.ACenter,
            mayChange=True,
            parent=self.root,
        )

        self.pips: list[NodePath] = []
        if max_charges > 1:
            pip_w = (w - 0.02 - (max_charges - 1) * 0.008) / max_charges
            for i in range(max_charges):
                px = x + 0.01 + i * (pip_w + 0.008)
                pip = _make_quad(self.root, f"pip_{i}", px, px + pip_w, y + h + 0.012, y + h + 0.026, (*accent, 1.0))
                self.pips.append(pip)

    def update(
        self,
        cooldown: float,
        max_cooldown: float,
        active_frac: float = 0.0,
        charges: int | None = None,
        override_label: str | None = None,
        locked: bool = False,
    ) -> None:
        if override_label is not None:
            self.name_text.setText(override_label)

        if locked:
            self.border.setColor(0.25, 0.25, 0.30, 0.55)
            self.fill.setColor(0.1, 0.1, 0.14, 0.7)
            self.fill.setScale(1.0, 1.0, 1.0)
            self.timer_text.setText("LOCK")
            self.timer_text.setFg((0.55, 0.55, 0.62, 0.9))
            return

        if self.pips and charges is not None:
            for idx, pip in enumerate(self.pips):
                if idx < charges:
                    pip.setColor(*self.accent, 1.0)
                else:
                    pip.setColor(0.25, 0.3, 0.38, 0.65)

        if active_frac > 0.0:
            self.border.setColor(1.0, 0.95, 0.4, 1.0)
            self.fill.setColor(*self.accent, 0.55)
            self.fill.setScale(1.0, 1.0, max(0.01, active_frac))
            self.timer_text.setText("ON")
            self.timer_text.setFg((0.4, 1.0, 0.85, 1.0))
        elif cooldown > 0.02:
            frac = min(1.0, cooldown / max(0.01, max_cooldown))
            self.border.setColor(0.35, 0.42, 0.52, 0.7)
            self.fill.setColor(0.15, 0.18, 0.25, 0.65)
            self.fill.setScale(1.0, 1.0, max(0.01, frac))
            self.timer_text.setText(f"{cooldown:.1f}")
            self.timer_text.setFg((1.0, 0.82, 0.35, 1.0))
        else:
            self.border.setColor(*self.accent, 0.9)
            self.fill.setColor(*self.accent, 0.16)
            self.fill.setScale(1.0, 1.0, 1.0)
            self.timer_text.setText("")


RANK_NAMES = {
    "D": "DESTRUCTIVE",
    "C": "CHAOTIC",
    "B": "BRUTAL",
    "A": "ANARCHIC",
    "S": "SUPREME",
    "SS": "SADISTIC",
    "SSS": "SHITSTORM",
    "ULTRA": "ULTRAKILL",
}

RANK_COLORS = {
    "D": (0.65, 0.72, 0.82, 1.0),
    "C": (0.25, 0.92, 0.55, 1.0),
    "B": (0.2, 0.85, 1.0, 1.0),
    "A": (1.0, 0.78, 0.15, 1.0),
    "S": (1.0, 0.35, 0.22, 1.0),
    "SS": (1.0, 0.2, 0.78, 1.0),
    "SSS": (1.0, 0.25, 0.28, 1.0),
    "ULTRA": (1.0, 0.95, 0.35, 1.0),
}


class HUD:
    """Manages ULTRAKILL-style HUD, action feed, screen blood splatters, and Boss bar."""

    def __init__(self, base) -> None:
        self.aspect2d = base.aspect2d
        self.render2d = base.render2d

        # Full-screen tint quads
        self.damage_flash = _make_quad(self.render2d, "dmg_flash", -1, 1, -1, 1, (0.95, 0.1, 0.15, 0.0))
        self.chrono_tint = _make_quad(self.render2d, "chrono_tint", -1, 1, -1, 1, (0.12, 0.42, 0.88, 0.0))
        self.dash_tint = _make_quad(self.render2d, "dash_tint", -1, 1, -1, 1, (0.2, 0.9, 1.0, 0.0))
        self.syphon_tint = _make_quad(self.render2d, "syphon_tint", -1, 1, -1, 1, (0.15, 1.0, 0.48, 0.0))
        self.blood_bath_tint = _make_quad(self.render2d, "blood_tint", -1, 1, -1, 1, (0.72, 0.04, 0.08, 0.0))
        self.parry_flash = _make_quad(self.render2d, "parry_flash", -1, 1, -1, 1, (1.0, 0.96, 0.65, 0.0))

        # 4 Screen-edge pixel blood splatter overlays
        splat_tex = make_blood_splatter_texture(64, seed=33)
        self.screen_splats = [
            _make_quad(self.render2d, "sc_splat_0", -1.0, -0.35, -1.0, -0.25, (0.85, 0.04, 0.08, 0.0), tex=splat_tex),
            _make_quad(self.render2d, "sc_splat_1", 0.35, 1.0, -1.0, -0.25, (0.85, 0.04, 0.08, 0.0), tex=splat_tex),
            _make_quad(self.render2d, "sc_splat_2", -1.0, -0.45, 0.3, 1.0, (0.85, 0.04, 0.08, 0.0), tex=splat_tex),
            _make_quad(self.render2d, "sc_splat_3", 0.45, 1.0, 0.3, 1.0, (0.85, 0.04, 0.08, 0.0), tex=splat_tex),
        ]
        self.screen_blood_timer = 0.0

        self.play_root = self.aspect2d.attachNewNode("hud_play")

        # Crosshair + dot + center stamina/coin pips
        self.ch_top = _make_quad(self.play_root, "ch_t", -0.003, 0.003, 0.0, 0.022, (0.9, 0.98, 1.0, 0.95))
        self.ch_bot = _make_quad(self.play_root, "ch_b", -0.003, 0.003, -0.022, 0.0, (0.9, 0.98, 1.0, 0.95))
        self.ch_left = _make_quad(self.play_root, "ch_l", -0.022, 0.0, -0.003, 0.003, (0.9, 0.98, 1.0, 0.95))
        self.ch_right = _make_quad(self.play_root, "ch_r", 0.0, 0.022, -0.003, 0.003, (0.9, 0.98, 1.0, 0.95))
        _make_quad(self.play_root, "ch_dot", -0.0028, 0.0028, -0.0028, 0.0028, (0.25, 0.96, 1.0, 1.0))

        self.center_stamina_pips = [
            _make_quad(self.play_root, f"csp_{i}", -0.048 + i * 0.034, -0.018 + i * 0.034, -0.052, -0.044, (0.2, 0.95, 1.0, 0.9))
            for i in range(3)
        ]
        self.center_coin_pips = [
            _make_quad(self.play_root, f"ccp_{i}", -0.056 + i * 0.029, -0.033 + i * 0.029, -0.068, -0.059, (1.0, 0.88, 0.2, 0.95))
            for i in range(4)
        ]

        # Hitmarker
        self.hm_root = self.play_root.attachNewNode("hitmarker")
        for idx, (dx, dy, ang) in enumerate(
            [(0.018, 0.018, 45), (-0.018, 0.018, -45), (-0.018, -0.018, 45), (0.018, -0.018, -45)]
        ):
            bar = _make_quad(self.hm_root, f"hm_{idx}", -0.003, 0.003, -0.014, 0.014, (1, 1, 1, 1))
            bar.setPos(dx, 0, dy)
            bar.setR(ang)
        self.hm_timer = 0.0
        self.hm_root.hide()

        # Bottom-Left: Blood Gauge + HP + 5-Weapon Arsenal + Speedometer + Blood Bath Indicator
        _make_quad(self.play_root, "bl_panel", -1.28, -0.54, -0.95, -0.42, (0.04, 0.05, 0.09, 0.86))
        _make_quad(self.play_root, "blood_bg", -1.24, -0.58, -0.545, -0.495, (0.14, 0.04, 0.06, 0.95))
        self.blood_bar, _ = _make_scalable_bar(
            self.play_root, "blood_fg", -1.24, -0.545, 0.66, 0.05, (0.96, 0.12, 0.22, 0.96)
        )
        self.blood_text = OnscreenText(
            text="BLOOD 25/100 (x1.4)",
            pos=(-1.24, -0.478),
            scale=0.032,
            fg=(1.0, 0.35, 0.42, 1.0),
            align=TextNode.ALeft,
            mayChange=True,
            parent=self.play_root,
        )
        self.blood_ability_text = OnscreenText(
            text="[X] BLOOD LANCE  [Z] SWAP",
            pos=(-0.58, -0.478),
            scale=0.025,
            fg=(1.0, 0.82, 0.35, 1.0),
            align=TextNode.ARight,
            mayChange=True,
            parent=self.play_root,
        )

        _make_quad(self.play_root, "hp_bg", -1.24, -0.58, -0.71, -0.64, (0.12, 0.14, 0.20, 0.95))
        self.hp_bar, _ = _make_scalable_bar(
            self.play_root, "hp_fg", -1.24, -0.71, 0.66, 0.07, (0.2, 0.95, 0.55, 0.95)
        )
        self.hp_text = OnscreenText(
            text="HP 120 / 120",
            pos=(-1.24, -0.625),
            scale=0.042,
            fg=(0.92, 0.98, 1.0, 1.0),
            align=TextNode.ALeft,
            mayChange=True,
            parent=self.play_root,
        )
        self.blood_bath_text = OnscreenText(
            text="",
            pos=(-0.58, -0.625),
            scale=0.030,
            fg=(1.0, 0.28, 0.35, 1.0),
            align=TextNode.ARight,
            mayChange=True,
            parent=self.play_root,
        )
        self.weapon_text = OnscreenText(
            text="[1] MARKSMAN REVOLVER",
            pos=(-1.24, -0.79),
            scale=0.034,
            fg=(1.0, 0.86, 0.25, 1.0),
            align=TextNode.ALeft,
            mayChange=True,
            parent=self.play_root,
        )
        self.weapon_bar_text = OnscreenText(
            text="[1]REV  [2]SG  [3]--  [4]--  [5]--",
            pos=(-1.24, -0.855),
            scale=0.024,
            fg=(0.75, 0.85, 0.95, 0.9),
            align=TextNode.ALeft,
            mayChange=True,
            parent=self.play_root,
        )
        self.speed_text = OnscreenText(
            text="SPD 0.0 u/s",
            pos=(-1.24, -0.92),
            scale=0.030,
            fg=(0.35, 0.92, 1.0, 1.0),
            align=TextNode.ALeft,
            mayChange=True,
            parent=self.play_root,
        )

        # Bottom-Center: Feedbacker Parry + Dash + Chrono + Shock + Slide/Slam + Blood Ability [X]
        slot_y = -0.93
        slot_w = 0.175
        slot_h = 0.165
        gap = 0.018
        start_x = -0.45
        self.slot_parry = AbilitySlotUI(
            self.play_root, start_x, slot_y, slot_w, slot_h, "F", "PARRY", (0.25, 0.65, 1.0)
        )
        self.slot_dash = AbilitySlotUI(
            self.play_root,
            start_x + (slot_w + gap) * 1,
            slot_y,
            slot_w,
            slot_h,
            "SHIFT",
            "DASH",
            (0.2, 0.95, 1.0),
            max_charges=3,
        )
        self.slot_chrono = AbilitySlotUI(
            self.play_root,
            start_x + (slot_w + gap) * 2,
            slot_y,
            slot_w,
            slot_h,
            "Q",
            "CHRONO",
            (0.45, 0.65, 1.0),
        )
        self.slot_shock = AbilitySlotUI(
            self.play_root,
            start_x + (slot_w + gap) * 3,
            slot_y,
            slot_w,
            slot_h,
            "E",
            "SHOCK",
            (0.15, 1.0, 0.72),
        )
        self.slot_slide = AbilitySlotUI(
            self.play_root,
            start_x + (slot_w + gap) * 4,
            slot_y,
            slot_w,
            slot_h,
            "C/CTRL",
            "SLIDE",
            (1.0, 0.78, 0.2),
        )
        self.slot_blood = AbilitySlotUI(
            self.play_root,
            start_x + (slot_w + gap) * 5,
            slot_y,
            slot_w,
            slot_h,
            "X",
            "LANCE",
            (0.96, 0.14, 0.24),
        )

        # Top-Center Dungeon Status Bar + Boss Bar + Banner
        _make_quad(self.play_root, "top_bar", -0.64, 0.64, 0.84, 0.95, (0.04, 0.05, 0.09, 0.84))
        self.wave_text = OnscreenText(
            text="FLOOR 1: CRYPT  |  HOSTILES: 0  |  SCORE: 0",
            pos=(0.0, 0.88),
            scale=0.042,
            fg=(0.9, 0.96, 1.0, 1.0),
            align=TextNode.ACenter,
            mayChange=True,
            parent=self.play_root,
        )

        self.boss_root = self.play_root.attachNewNode("boss_bar_root")
        _make_quad(self.boss_root, "boss_bg", -0.56, 0.56, 0.71, 0.81, (0.08, 0.03, 0.05, 0.88))
        self.boss_bar, _ = _make_scalable_bar(
            self.boss_root, "boss_fg", -0.54, 0.725, 1.08, 0.042, (0.95, 0.18, 0.25, 0.96)
        )
        self.boss_name_text = OnscreenText(
            text="IRON WARDEN // JUGGERNAUT",
            pos=(-0.54, 0.778),
            scale=0.031,
            fg=(1.0, 0.86, 0.35, 1.0),
            align=TextNode.ALeft,
            mayChange=True,
            parent=self.boss_root,
        )
        self.boss_hp_text = OnscreenText(
            text="520 / 520",
            pos=(0.54, 0.778),
            scale=0.031,
            fg=(1.0, 0.92, 0.92, 1.0),
            align=TextNode.ARight,
            mayChange=True,
            parent=self.boss_root,
        )
        self.boss_root.hide()

        self.banner_text = OnscreenText(
            text="",
            pos=(0.0, 0.60),
            scale=0.054,
            fg=(0.3, 0.96, 1.0, 1.0),
            align=TextNode.ACenter,
            mayChange=True,
            parent=self.play_root,
        )
        self.banner_timer = 0.0

        # Top-Right: ULTRAKILL Style Rank + Scrolling Action Feed + Freshness
        _make_quad(self.play_root, "style_bg", 0.68, 1.28, 0.44, 0.95, (0.04, 0.05, 0.09, 0.84))
        self.style_rank_text = OnscreenText(
            text="D",
            pos=(0.71, 0.825),
            scale=0.098,
            fg=RANK_COLORS["D"],
            align=TextNode.ALeft,
            mayChange=True,
            parent=self.play_root,
        )
        self.style_word_text = OnscreenText(
            text="DESTRUCTIVE",
            pos=(1.25, 0.89),
            scale=0.032,
            fg=RANK_COLORS["D"],
            align=TextNode.ARight,
            mayChange=True,
            parent=self.play_root,
        )
        self.style_mult_text = OnscreenText(
            text="x1.0  |  FRESH 1.5x",
            pos=(1.25, 0.835),
            scale=0.026,
            fg=(0.88, 0.94, 1.0, 0.92),
            align=TextNode.ARight,
            mayChange=True,
            parent=self.play_root,
        )
        _make_quad(self.play_root, "style_bar_bg", 0.71, 1.24, 0.77, 0.80, (0.14, 0.18, 0.26, 0.95))
        self.style_bar, _ = _make_scalable_bar(
            self.play_root, "style_bar_fg", 0.71, 0.77, 0.53, 0.03, (1.0, 0.78, 0.2, 0.95)
        )
        self.style_feed_items: list[tuple[str, tuple[float, float, float, float], float]] = []
        self.style_feed_texts = [
            OnscreenText(
                text="",
                pos=(0.71, 0.715 - i * 0.058),
                scale=0.027,
                fg=(1.0, 0.85, 0.25, 1.0),
                align=TextNode.ALeft,
                mayChange=True,
                parent=self.play_root,
            )
            for i in range(4)
        ]

        # Help hint panel below Style Feed
        self.help_panel = self.play_root.attachNewNode("help_panel")
        _make_quad(self.help_panel, "help_bg", 0.68, 1.28, -0.09, 0.41, (0.04, 0.05, 0.09, 0.78))
        OnscreenText(
            text=(
                "ULTRAKILL CONTROLS [H]\n"
                "1-5/Wheel: Weapons\n"
                "RMB: Coin / Core / Rocket\n"
                "F: PARRY / Proj Boost\n"
                "X: Blood Ability  |  Z: Swap Blood\n"
                "C/Ctrl: Slide / Ground Slam\n"
                "SPACE: Bhop / Wall Jump\n"
                "SHIFT: Dash | Q: Chrono | E: Shock\n"
                "V / F5: 3P/1P | F6: Touch | PAD: XInp/SDL3/2"
            ),
            pos=(0.70, 0.365),
            scale=0.0255,
            fg=(0.8, 0.88, 0.96, 0.92),
            align=TextNode.ALeft,
            mayChange=False,
            parent=self.help_panel,
        )

        # Overlays (START / PAUSED / GAME_OVER)
        self.overlay_root = self.aspect2d.attachNewNode("overlay_root")
        _make_quad(self.overlay_root, "ov_dim", -1.8, 1.8, -1.1, 1.1, (0.02, 0.02, 0.04, 0.82))
        _make_quad(self.overlay_root, "ov_card", -0.92, 0.92, -0.60, 0.62, (0.06, 0.06, 0.10, 0.96))
        self.ov_title = OnscreenText(
            text="NEON PULSE: ULTRA CRYPT",
            pos=(0.0, 0.44),
            scale=0.088,
            fg=(1.0, 0.28, 0.32, 1.0),
            align=TextNode.ACenter,
            mayChange=True,
            parent=self.overlay_root,
        )
        self.ov_body = OnscreenText(
            text="",
            pos=(0.0, 0.23),
            scale=0.036,
            fg=(0.9, 0.92, 0.96, 1.0),
            align=TextNode.ACenter,
            mayChange=True,
            parent=self.overlay_root,
        )
        self.ov_prompt = OnscreenText(
            text="CLICK OR PRESS ENTER TO DESCEND",
            pos=(0.0, -0.48),
            scale=0.052,
            fg=(1.0, 0.84, 0.25, 1.0),
            align=TextNode.ACenter,
            mayChange=True,
            parent=self.overlay_root,
        )

    def show_banner(self, text: str, color: tuple[float, float, float, float] = (0.3, 0.96, 1.0, 1.0), duration: float = 1.8) -> None:
        self.banner_text.setText(text)
        self.banner_text.setFg(color)
        self.banner_timer = duration

    def push_style_event(self, text: str, color: tuple[float, float, float, float] = (1.0, 0.85, 0.2, 1.0)) -> None:
        self.style_feed_items.insert(0, (text, color, 2.8))
        self.style_feed_items = self.style_feed_items[:4]

    def set_style_tag(self, text: str, color: tuple[float, float, float, float] = (1.0, 0.85, 0.2, 1.0)) -> None:
        self.push_style_event(text, color)

    def trigger_screen_blood(self, strength: float = 0.65) -> None:
        self.screen_blood_timer = max(self.screen_blood_timer, strength)

    def trigger_hitmarker(self, kind: str = "hit") -> None:
        if kind == "kill":
            color = (1.0, 0.25, 0.32, 1.0)
        elif kind == "crit":
            color = (1.0, 0.85, 0.2, 1.0)
        else:
            color = (1.0, 1.0, 1.0, 0.95)
        self.hm_root.setColor(*color)
        self.hm_root.show()
        self.hm_timer = 0.14

    def toggle_help(self) -> None:
        if self.help_panel.isHidden():
            self.help_panel.show()
        else:
            self.help_panel.hide()

    def set_state_overlay(self, state: str, floor: int = 1, kills: int = 0, score: int = 0) -> None:
        if state == "PLAYING":
            self.overlay_root.hide()
            self.play_root.show()
            return

        self.overlay_root.show()
        if state == "START":
            self.play_root.hide()
            self.ov_title.setText("NEON PULSE: ULTRA CRYPT")
            self.ov_title.setFg((1.0, 0.28, 0.32, 1.0))
            self.ov_body.setText(
                "MANKIND IS DEAD. BLOOD IS FUEL. THE CRYPT IS FULL.\n\n"
                "[1] Marksman Revolver (RMB: Toss Coin -> Shoot for +RICOSHOT)\n"
                "[2] Core Eject Shotgun (RMB: Eject Core -> Shoot for +CORE NUKE)\n"
                "[F] Feedbacker Punch: +PARRY enemy bolts (Full Heal!), +PROJECTILE BOOST\n"
                "[X] Blood Ability (scales w/ Blood!)  |  [Z] Swap Blood Type\n"
                "[C / CTRL] Slide & Ground Slam  |  [SPACE] Bhop & Wall Jump\n"
                "[V / F5] Toggle 3rd / 1st Person Camera  |  [T] Sky Vault  |  [F6] Touch HUD\n"
                "Supports Gamepads (XInput, SDL3, SDL2, Android HID) & Multi-Touch\n\n"
                "Gather typed blood from foes & open Blood Cathedral Chests for Cathedral powers!"
            )
            self.ov_prompt.setText("CLICK OR PRESS ENTER TO DESCEND")
        elif state == "PAUSED":
            self.play_root.show()
            self.ov_title.setText("PAUSED")
            self.ov_title.setFg((0.9, 0.95, 1.0, 1.0))
            self.ov_body.setText(
                f"Dungeon Floor {floor}   |   Kills: {kills}   |   Score: {score}\n\n"
                "Press ESC or Click to Resume\n"
                "Press R to Restart Descent"
            )
            self.ov_prompt.setText("CLICK OR PRESS ESC TO RESUME")
        elif state == "GAME_OVER":
            self.play_root.show()
            self.ov_title.setText("FALLEN IN THE CRYPT")
            self.ov_title.setFg((1.0, 0.24, 0.28, 1.0))
            self.ov_body.setText(
                f"Reached Dungeon Floor {floor}\n"
                f"Hostiles Slain: {kills}\n"
                f"Final Score: {score}"
            )
            self.ov_prompt.setText("PRESS R OR CLICK TO DESCEND AGAIN")

    def update(
        self,
        dt: float,
        hp: float,
        max_hp: float,
        weapon_name: str,
        unlocked_weapons: set[str],
        ammo: int,
        max_ammo: int,
        reloading: float,
        spread: float,
        speed: float,
        floor: int,
        room_label: str,
        hostiles: int,
        score: int,
        style_rank: str,
        style_mult: float,
        style_progress: float,
        freshness: float,
        dmg_flash: float,
        syphon_flash: float,
        blood_bath_flash: float,
        parry_flash: float,
        bathing_in_blood: bool,
        chrono_active: float,
        chrono_max: float,
        chrono_cd: float,
        dash_charges: int,
        dash_cd: float,
        coin_charges: int,
        parry_cd: float,
        shock_cd: float,
        is_sliding: bool,
        is_airborne: bool,
        rail_cd: float,
        dash_flash: float,
        boss_info: tuple[str, str, float, float] | None = None,
        blood_amount: float = 25.0,
        max_blood: float = 100.0,
        blood_power: float = 1.44,
        blood_ability_key: str = "crimson",
        blood_cd: float = 0.0,
        blood_frenzy_active: float = 0.0,
        blood_frenzy_max: float = 6.0,
        unlocked_blood_count: int = 1,
        third_person: bool = True,
        gamepad_badge: str = "",
    ) -> None:
        gap = 0.012 + spread * 0.018
        self.ch_top.setPos(0, 0, gap)
        self.ch_bot.setPos(0, 0, -gap)
        self.ch_left.setPos(-gap, 0, 0)
        self.ch_right.setPos(gap, 0, 0)

        for idx, pip in enumerate(self.center_stamina_pips):
            pip.setColor(0.2, 0.96, 1.0, 0.92 if idx < dash_charges else 0.18)

        show_coins = weapon_name == "revolver"
        for idx, cpip in enumerate(self.center_coin_pips):
            if show_coins:
                cpip.show()
                cpip.setColor(1.0, 0.88, 0.2, 0.95 if idx < coin_charges else 0.18)
            else:
                cpip.hide()

        if self.hm_timer > 0.0:
            self.hm_timer -= dt
            if self.hm_timer <= 0.0:
                self.hm_root.hide()

        if self.banner_timer > 0.0:
            self.banner_timer -= dt
            if self.banner_timer <= 0.0:
                self.banner_text.setText("")

        # Style feed fade
        new_feed = []
        for txt, col, t_left in self.style_feed_items:
            t_left -= dt
            if t_left > 0.0:
                new_feed.append((txt, col, t_left))
        self.style_feed_items = new_feed
        for idx, label in enumerate(self.style_feed_texts):
            if idx < len(self.style_feed_items):
                txt, col, _ = self.style_feed_items[idx]
                label.setText(txt)
                label.setFg(col)
            else:
                label.setText("")

        # Screen tints + blood splatters
        self.damage_flash.setColor(0.95, 0.1, 0.15, min(0.45, dmg_flash * 0.9))
        self.chrono_tint.setColor(0.12, 0.42, 0.88, 0.16 if chrono_active > 0.0 else 0.0)
        self.dash_tint.setColor(0.2, 0.92, 1.0, min(0.24, dash_flash * 0.8))
        self.syphon_tint.setColor(0.15, 1.0, 0.48, min(0.22, syphon_flash * 0.85))
        self.blood_bath_tint.setColor(0.75, 0.04, 0.08, min(0.26, blood_bath_flash * 0.9))
        self.parry_flash.setColor(1.0, 0.96, 0.65, min(0.45, parry_flash))

        if self.screen_blood_timer > 0.0:
            self.screen_blood_timer = max(0.0, self.screen_blood_timer - dt * 1.1)
        splat_a = min(0.65, self.screen_blood_timer * 0.85)
        for sp in self.screen_splats:
            sp.setColor(0.85, 0.04, 0.08, splat_a)

        # HP Bar
        hp_frac = max(0.0, min(1.0, hp / max_hp))
        self.hp_bar.setScale(max(0.001, hp_frac), 1.0, 1.0)
        if hp_frac > 0.55:
            self.hp_bar.setColor(0.2, 0.95, 0.55, 0.95)
        elif hp_frac > 0.25:
            self.hp_bar.setColor(1.0, 0.78, 0.2, 0.95)
        else:
            self.hp_bar.setColor(1.0, 0.22, 0.28, 0.95)
        self.hp_text.setText(f"HP {int(round(hp))} / {int(max_hp)}")
        self.blood_bath_text.setText("BATHING IN BLOOD +HP" if bathing_in_blood else "")

        # Blood Gauge & Active Blood Ability
        b_spec = BLOOD_ABILITIES.get(blood_ability_key, BLOOD_ABILITIES["crimson"])
        b_col = b_spec["color"]
        b_frac = max(0.0, min(1.0, blood_amount / max(1.0, max_blood)))
        self.blood_bar.setScale(max(0.001, b_frac), 1.0, 1.0)
        self.blood_bar.setColor(b_col[0], b_col[1], b_col[2], 0.96)
        self.blood_text.setText(f"BLOOD {int(round(blood_amount))}/{int(max_blood)} (x{blood_power:.2f})")
        self.blood_text.setFg((min(1.0, b_col[0] + 0.15), min(1.0, b_col[1] + 0.25), min(1.0, b_col[2] + 0.25), 1.0))
        swap_hint = "  [Z]" if unlocked_blood_count > 1 else ""
        self.blood_ability_text.setText(f"[X] {b_spec['name']}{swap_hint}")
        self.blood_ability_text.setFg(b_col)

        # Active Weapon text
        if weapon_name == "revolver":
            self.weapon_text.setText(f"[1] MARKSMAN  |  COINS {coin_charges}/4 (RMB)")
            self.weapon_text.setFg((1.0, 0.86, 0.25, 1.0))
        elif weapon_name == "shotgun":
            self.weapon_text.setText("[2] CORE SHOTGUN  |  RMB: EJECT CORE")
            self.weapon_text.setFg((0.35, 0.95, 0.55, 1.0))
        elif weapon_name == "smg":
            if reloading > 0.0:
                self.weapon_text.setText(f"[3] PLASMA SMG  |  RELOAD {reloading:.1f}s")
                self.weapon_text.setFg((1.0, 0.82, 0.25, 1.0))
            else:
                self.weapon_text.setText(f"[3] PLASMA SMG  |  {ammo:02d} / {max_ammo:02d}")
                self.weapon_text.setFg((0.35, 0.95, 1.0, 1.0) if ammo > 6 else (1.0, 0.35, 0.35, 1.0))
        elif weapon_name == "rail":
            if rail_cd > 0.02:
                self.weapon_text.setText(f"[4] RAILCANNON  |  CHARGE {rail_cd:.1f}s")
                self.weapon_text.setFg((0.9, 0.5, 0.85, 1.0))
            else:
                self.weapon_text.setText("[4] MALICIOUS RAILCANNON  |  CHARGED")
                self.weapon_text.setFg((1.0, 0.32, 0.78, 1.0))
        else:
            self.weapon_text.setText("[5] HELLFIRE LAUNCHER  |  READY")
            self.weapon_text.setFg((1.0, 0.5, 0.16, 1.0))

        s1 = "[1]REV"
        s2 = "[2]SG"
        s3 = "[3]SMG" if "smg" in unlocked_weapons else "[3]--"
        s4 = "[4]RAIL" if "rail" in unlocked_weapons else "[4]--"
        s5 = "[5]RL" if "rocket" in unlocked_weapons else "[5]--"
        self.weapon_bar_text.setText(f"{s1} {s2} {s3} {s4} {s5}")

        cam_tag = "3RD [V]" if third_person else "1ST [V]"
        pad_tag = f"  |  {gamepad_badge}" if gamepad_badge else ""
        self.speed_text.setText(f"SPD {speed:04.1f} u/s  |  {cam_tag}{pad_tag}")
        if speed >= 21.0:
            self.speed_text.setFg((1.0, 0.88, 0.25, 1.0))
        elif speed >= 15.0:
            self.speed_text.setFg((0.3, 0.96, 1.0, 1.0))
        else:
            self.speed_text.setFg((0.7, 0.82, 0.92, 0.9))

        # Abilities
        self.slot_parry.update(parry_cd, 0.42)
        self.slot_dash.update(dash_cd if dash_charges == 0 else 0.0, 2.2, charges=dash_charges)
        self.slot_chrono.update(
            chrono_cd,
            8.5,
            active_frac=(chrono_active / chrono_max) if chrono_active > 0.0 else 0.0,
        )
        self.slot_shock.update(shock_cd, 4.5)
        self.slot_slide.update(
            0.0,
            1.0,
            active_frac=1.0 if is_sliding else 0.0,
            override_label="SLAM" if is_airborne else "SLIDE",
        )
        self.slot_blood.accent = (b_col[0], b_col[1], b_col[2])
        if blood_frenzy_active > 0.0:
            self.slot_blood.update(
                0.0,
                1.6,
                active_frac=min(1.0, blood_frenzy_active / max(0.1, blood_frenzy_max)),
                override_label=b_spec["short"],
            )
        elif blood_amount < 20.0 and blood_cd <= 0.02:
            self.slot_blood.update(0.0, 1.6, override_label=b_spec["short"], locked=True)
            self.slot_blood.timer_text.setText("LOW")
        else:
            self.slot_blood.update(blood_cd, 1.6, override_label=b_spec["short"])

        # Style Rank Meter
        self.style_rank_text.setText(style_rank)
        rank_col = RANK_COLORS.get(style_rank, (1.0, 1.0, 1.0, 1.0))
        self.style_rank_text.setFg(rank_col)
        self.style_word_text.setText(RANK_NAMES.get(style_rank, "DESTRUCTIVE"))
        self.style_word_text.setFg(rank_col)
        fresh_tag = "FRESH" if freshness >= 1.25 else ("USED" if freshness >= 0.85 else "DULL")
        self.style_mult_text.setText(f"x{style_mult:.1f} | {fresh_tag} {freshness:.1f}x")
        self.style_bar.setScale(max(0.001, min(1.0, style_progress)), 1.0, 1.0)
        self.style_bar.setColor(*rank_col[:3], 0.95)

        self.wave_text.setText(f"FLOOR {floor}: {room_label}  |  HOSTILES: {hostiles}  |  SCORE: {score}")
        if boss_info is not None:
            b_name, b_title, b_hp, b_max = boss_info
            self.boss_root.show()
            self.boss_name_text.setText(f"{b_name} // {b_title}")
            self.boss_hp_text.setText(f"{int(round(b_hp))} / {int(round(b_max))}")
            self.boss_bar.setScale(max(0.001, min(1.0, b_hp / max(1.0, b_max))), 1.0, 1.0)
        else:
            self.boss_root.hide()
