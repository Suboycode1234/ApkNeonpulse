"""Multi-Touch Mobile Controls HUD for Android & Tablet Screens (Dual-Thumb Virtual Stick, Look Pad & Action Buttons)."""

from __future__ import annotations

from dataclasses import dataclass, field
import math

from direct.gui.OnscreenText import OnscreenText
from panda3d.core import (
    CardMaker,
    LineSegs,
    NodePath,
    TextNode,
    TransparencyAttrib,
)


def _make_oct_ring(
    parent: NodePath,
    name: str,
    cx: float,
    cz: float,
    radius: float,
    color: tuple[float, float, float, float],
    fill_alpha: float = 0.22,
    segments: int = 16,
) -> tuple[NodePath, NodePath]:
    """Create a filled polygon pad + crisp glowing border ring in aspect2d XZ."""
    root = parent.attachNewNode(name)
    root.setPos(cx, 0.0, cz)

    cm = CardMaker(f"{name}_fill")
    r_fill = radius * 0.88
    cm.setFrame(-r_fill, r_fill, -r_fill * 0.85, r_fill * 0.85)
    bg = root.attachNewNode(cm.generate())
    bg.setColor(color[0] * 0.22, color[1] * 0.22, color[2] * 0.26, fill_alpha)
    bg.setTransparency(TransparencyAttrib.MAlpha)

    ls = LineSegs(f"{name}_ring")
    ls.setThickness(2.2)
    ls.setColor(color[0], color[1], color[2], min(0.95, color[3]))
    for i in range(segments + 1):
        ang = 2.0 * math.pi * (i % segments) / segments
        px = radius * math.cos(ang)
        pz = radius * math.sin(ang)
        if i == 0:
            ls.moveTo(px, 0.0, pz)
        else:
            ls.drawTo(px, 0.0, pz)
    border = root.attachNewNode(ls.create())
    border.setTransparency(TransparencyAttrib.MAlpha)
    return root, bg


@dataclass
class TouchState:
    move_x: float = 0.0
    move_y: float = 0.0
    look_dx: float = 0.0
    look_dy: float = 0.0
    held: dict[str, bool] = field(default_factory=dict)
    prev_held: dict[str, bool] = field(default_factory=dict)

    def is_down(self, name: str) -> bool:
        return self.held.get(name, False)

    def just_pressed(self, name: str) -> bool:
        return self.held.get(name, False) and not self.prev_held.get(name, False)


class TouchHUD:
    """Multi-touch virtual twin-stick & action HUD overlay rendered in Panda3D aspect2d."""

    BUTTON_SPECS = (
        ("fire", 1.12, -0.22, 0.145, "FIRE", (1.0, 0.38, 0.22, 0.92), 0.036),
        ("alt", 0.82, -0.18, 0.095, "ALT", (1.0, 0.82, 0.25, 0.90), 0.030),
        ("parry", 0.84, -0.44, 0.095, "PARRY", (0.28, 0.92, 1.0, 0.90), 0.026),
        ("dash", 1.14, -0.52, 0.095, "DASH", (0.22, 0.96, 1.0, 0.90), 0.028),
        ("jump", 1.14, -0.78, 0.095, "JUMP", (0.45, 0.98, 0.55, 0.90), 0.028),
        ("slide", 0.86, -0.70, 0.090, "SLIDE", (1.0, 0.65, 0.22, 0.88), 0.026),
        ("blood", 0.58, -0.44, 0.090, "BLOOD", (0.98, 0.14, 0.24, 0.94), 0.025),
        ("swap_blood", 0.58, -0.68, 0.080, "SWAP", (0.95, 0.42, 0.50, 0.88), 0.023),
        ("chrono", 0.58, -0.20, 0.080, "Q-SLO", (0.48, 0.65, 1.0, 0.88), 0.022),
        ("shock", 0.86, -0.90, 0.072, "SHOCK", (0.25, 0.92, 0.55, 0.88), 0.020),
        ("prev_wpn", -1.24, 0.86, 0.068, "<WPN", (0.85, 0.90, 1.0, 0.85), 0.022),
        ("next_wpn", -1.07, 0.86, 0.068, "WPN>", (0.85, 0.90, 1.0, 0.85), 0.022),
        ("cam_mode", -0.89, 0.86, 0.068, "CAM", (0.28, 0.95, 1.0, 0.88), 0.023),
        ("pause", -0.71, 0.86, 0.068, "II", (1.0, 0.85, 0.35, 0.88), 0.028),
    )

    STICK_CX = -1.02
    STICK_CZ = -0.10
    STICK_RADIUS = 0.22

    def __init__(self, base, enabled: bool = False) -> None:
        self.base = base
        self.enabled = bool(enabled)
        self.root = base.aspect2d.attachNewNode("touch_hud")

        self.stick_base, _ = _make_oct_ring(
            self.root,
            "touch_stick_base",
            self.STICK_CX,
            self.STICK_CZ,
            self.STICK_RADIUS,
            (0.28, 0.94, 1.0, 0.85),
            fill_alpha=0.16,
            segments=20,
        )
        self.stick_knob, _ = _make_oct_ring(
            self.stick_base,
            "touch_stick_knob",
            0.0,
            0.0,
            0.085,
            (0.45, 0.98, 1.0, 0.95),
            fill_alpha=0.45,
            segments=16,
        )
        OnscreenText(
            text="MOVE",
            pos=(self.STICK_CX, self.STICK_CZ - self.STICK_RADIUS - 0.05),
            scale=0.024,
            fg=(0.55, 0.92, 1.0, 0.78),
            align=TextNode.ACenter,
            parent=self.root,
        )

        self.buttons: dict[str, dict] = {}
        self.state = TouchState()
        for name, cx, cz, rad, label, col, txt_scale in self.BUTTON_SPECS:
            node, bg = _make_oct_ring(self.root, f"tbtn_{name}", cx, cz, rad, col, fill_alpha=0.25, segments=14)
            OnscreenText(
                text=label,
                pos=(cx, cz - txt_scale * 0.32),
                scale=txt_scale,
                fg=(0.96, 0.98, 1.0, 0.94),
                align=TextNode.ACenter,
                parent=self.root,
            )
            self.buttons[name] = {
                "cx": cx,
                "cz": cz,
                "r": rad,
                "node": node,
                "bg": bg,
                "color": col,
            }
            self.state.held[name] = False
            self.state.prev_held[name] = False

        # Active multi-touch assignments keyed by pointer index: ("stick" | "look" | button_name, last_x, last_z)
        self._pointer_roles: dict[int, tuple[str, float, float]] = {}
        self._sim_stick: tuple[float, float] | None = None
        self._sim_buttons: dict[str, bool] = {}

        self.set_enabled(self.enabled)

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = bool(enabled)
        if self.enabled:
            self.root.show()
        else:
            self.root.hide()
            self._pointer_roles.clear()
            for k in self.state.held:
                self.state.held[k] = False
            self.state.move_x = 0.0
            self.state.move_y = 0.0
            self.state.look_dx = 0.0
            self.state.look_dy = 0.0

    def simulate_stick(self, move_x: float, move_y: float) -> None:
        """Inject virtual thumbstick axes for automated verification."""
        self._sim_stick = (max(-1.0, min(1.0, move_x)), max(-1.0, min(1.0, move_y)))

    def simulate_touch(self, action_name: str, pressed: bool) -> None:
        """Inject a virtual touch button state for automated verification."""
        self._sim_buttons[action_name] = bool(pressed)

    def clear_simulation(self) -> None:
        self._sim_stick = None
        self._sim_buttons.clear()

    def _hit_button(self, ax: float, az: float) -> str | None:
        for name, spec in self.buttons.items():
            if math.hypot(ax - spec["cx"], az - spec["cz"]) <= spec["r"] * 1.15:
                return name
        return None

    def _pixel_to_aspect(self, px: float, py: float, win_w: float, win_h: float) -> tuple[float, float]:
        aspect = self.base.getAspectRatio()
        nx = (2.0 * (px / max(1.0, win_w)) - 1.0) * aspect
        nz = 1.0 - 2.0 * (py / max(1.0, win_h))
        return nx, nz

    def poll(self) -> TouchState:
        self.state.prev_held = dict(self.state.held)
        for k in self.state.held:
            self.state.held[k] = False
        self.state.move_x = 0.0
        self.state.move_y = 0.0
        self.state.look_dx = 0.0
        self.state.look_dy = 0.0

        if not self.enabled:
            return self.state

        win = getattr(self.base, "win", None)
        mw = getattr(self.base, "mouseWatcherNode", None)

        active_pointers: dict[int, tuple[float, float]] = {}
        if win is not None and hasattr(win, "getNumInputDevices"):
            win_w = float(max(1, win.getXSize()))
            win_h = float(max(1, win.getYSize()))
            try:
                num_dev = win.getNumInputDevices()
            except Exception:
                num_dev = 0
            for idx in range(num_dev):
                try:
                    ptr = win.getPointer(idx)
                except Exception:
                    continue
                if ptr is None or not ptr.getInWindow():
                    continue
                # On Panda3D / Android touch screens, pointer index > 0 or button 0 down indicates active touch.
                pressed = False
                if mw is not None and idx == 0:
                    try:
                        pressed = mw.isButtonDown("mouse1")
                    except Exception:
                        pressed = False
                elif idx > 0:
                    pressed = True
                if pressed:
                    ax, az = self._pixel_to_aspect(float(ptr.getX()), float(ptr.getY()), win_w, win_h)
                    active_pointers[idx] = (ax, az)

        # Fallback: single mouse pointer in MouseWatcher when touch overlay is toggled on desktop
        if not active_pointers and mw is not None and mw.hasMouse() and mw.isButtonDown("mouse1"):
            mpos = mw.getMouse()
            ax = float(mpos.getX()) * self.base.getAspectRatio()
            az = float(mpos.getY())
            active_pointers[0] = (ax, az)

        # Release stale pointers
        for pid in list(self._pointer_roles.keys()):
            if pid not in active_pointers:
                del self._pointer_roles[pid]

        # Assign or update active pointers
        for pid, (ax, az) in active_pointers.items():
            if pid not in self._pointer_roles:
                hit = self._hit_button(ax, az)
                if hit is not None:
                    self._pointer_roles[pid] = (hit, ax, az)
                elif math.hypot(ax - self.STICK_CX, az - self.STICK_CZ) <= self.STICK_RADIUS * 1.45:
                    self._pointer_roles[pid] = ("stick", ax, az)
                elif ax >= -0.25:
                    self._pointer_roles[pid] = ("look", ax, az)
                else:
                    self._pointer_roles[pid] = ("idle", ax, az)

            role, last_x, last_z = self._pointer_roles[pid]
            if role == "stick":
                dx = ax - self.STICK_CX
                dz = az - self.STICK_CZ
                dist = math.hypot(dx, dz)
                if dist > self.STICK_RADIUS and dist > 1e-5:
                    dx *= self.STICK_RADIUS / dist
                    dz *= self.STICK_RADIUS / dist
                self.state.move_x = max(-1.0, min(1.0, dx / self.STICK_RADIUS))
                self.state.move_y = max(-1.0, min(1.0, dz / self.STICK_RADIUS))
                self._pointer_roles[pid] = (role, ax, az)
            elif role == "look":
                self.state.look_dx += ax - last_x
                self.state.look_dy += az - last_z
                self._pointer_roles[pid] = (role, ax, az)
            elif role in self.state.held:
                self.state.held[role] = True
                self._pointer_roles[pid] = (role, ax, az)

        # Merge simulated test touches if present
        if self._sim_stick is not None:
            self.state.move_x, self.state.move_y = self._sim_stick
        for name, pressed in self._sim_buttons.items():
            if name in self.state.held and pressed:
                self.state.held[name] = True

        # Visual feedback on stick knob and button highlight
        self.stick_knob.setPos(self.state.move_x * (self.STICK_RADIUS * 0.72), 0.0, self.state.move_y * (self.STICK_RADIUS * 0.72))
        for name, spec in self.buttons.items():
            down = self.state.held.get(name, False)
            col = spec["color"]
            spec["bg"].setColor(col[0] * (0.65 if down else 0.22), col[1] * (0.65 if down else 0.22), col[2] * (0.65 if down else 0.26), 0.55 if down else 0.25)
            spec["node"].setScale(1.08 if down else 1.0)

        return self.state
