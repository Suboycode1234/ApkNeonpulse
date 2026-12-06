"""Unified Multi-Backend Controller Support: SDL3, SDL2, XInput, and Panda3D Native/Android Gamepad."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass, field
import math
import sys

from panda3d.core import InputDevice

BUTTON_NAMES = (
    "a",
    "b",
    "x",
    "y",
    "lb",
    "rb",
    "back",
    "start",
    "ls",
    "rs",
    "dpad_up",
    "dpad_down",
    "dpad_left",
    "dpad_right",
)

# SDL2 / SDL3 GameController button indices (0..14) mapped to canonical names
_SDL_BUTTON_MAP = (
    (0, "a"),
    (1, "b"),
    (2, "x"),
    (3, "y"),
    (4, "back"),
    (6, "start"),
    (7, "ls"),
    (8, "rs"),
    (9, "lb"),
    (10, "rb"),
    (11, "dpad_up"),
    (12, "dpad_down"),
    (13, "dpad_left"),
    (14, "dpad_right"),
)


def _apply_radial_deadzone(x: float, y: float, deadzone: float = 0.16, curve: float = 1.0) -> tuple[float, float]:
    mag = math.hypot(x, y)
    if mag <= deadzone or mag < 1e-6:
        return 0.0, 0.0
    norm = min(1.0, (mag - deadzone) / max(1e-4, 1.0 - deadzone))
    if curve != 1.0:
        norm = norm ** curve
    scale = norm / mag
    return x * scale, y * scale


@dataclass
class GamepadState:
    """Canonical frame state across XInput, SDL3, SDL2, and Panda3D/Android gamepads.

    Coordinate convention:
      - lx, rx: -1.0 left .. +1.0 right
      - ly, ry: +1.0 up/forward .. -1.0 down/backward
      - lt, rt:  0.0 released .. 1.0 full pull
    """

    connected: bool = False
    backend: str = "None"
    device_name: str = ""
    lx: float = 0.0
    ly: float = 0.0
    rx: float = 0.0
    ry: float = 0.0
    lt: float = 0.0
    rt: float = 0.0
    buttons: dict[str, bool] = field(default_factory=lambda: {b: False for b in BUTTON_NAMES})
    prev_buttons: dict[str, bool] = field(default_factory=lambda: {b: False for b in BUTTON_NAMES})

    def is_down(self, btn: str) -> bool:
        return self.buttons.get(btn, False)

    def just_pressed(self, btn: str) -> bool:
        return self.buttons.get(btn, False) and not self.prev_buttons.get(btn, False)

    def just_released(self, btn: str) -> bool:
        return (not self.buttons.get(btn, False)) and self.prev_buttons.get(btn, False)


# ------------------------------------------------------------------------------
# ctypes XInput Structs (Windows / Wine)
# ------------------------------------------------------------------------------
class _XINPUT_GAMEPAD(ctypes.Structure):
    _fields_ = [
        ("wButtons", ctypes.c_uint16),
        ("bLeftTrigger", ctypes.c_uint8),
        ("bRightTrigger", ctypes.c_uint8),
        ("sThumbLX", ctypes.c_int16),
        ("sThumbLY", ctypes.c_int16),
        ("sThumbRX", ctypes.c_int16),
        ("sThumbRY", ctypes.c_int16),
    ]


class _XINPUT_STATE(ctypes.Structure):
    _fields_ = [
        ("dwPacketNumber", ctypes.c_uint32),
        ("Gamepad", _XINPUT_GAMEPAD),
    ]


class _XINPUT_VIBRATION(ctypes.Structure):
    _fields_ = [
        ("wLeftMotorSpeed", ctypes.c_uint16),
        ("wRightMotorSpeed", ctypes.c_uint16),
    ]


_XINPUT_BUTTON_MASKS = (
    (0x1000, "a"),
    (0x2000, "b"),
    (0x4000, "x"),
    (0x8000, "y"),
    (0x0100, "lb"),
    (0x0200, "rb"),
    (0x0020, "back"),
    (0x0010, "start"),
    (0x0040, "ls"),
    (0x0080, "rs"),
    (0x0001, "dpad_up"),
    (0x0002, "dpad_down"),
    (0x0004, "dpad_left"),
    (0x0008, "dpad_right"),
)


def _load_first_cdll(names: tuple[str, ...]):
    for lib_name in names:
        try:
            return ctypes.CDLL(lib_name)
        except OSError:
            continue
    return None


class _SDL3Backend:
    """Native SDL3 Gamepad backend loaded dynamically via ctypes."""

    name = "SDL3"

    def __init__(self) -> None:
        self.lib = None
        self.available = False
        self._pad = None
        self._pad_name = "SDL3 Gamepad"
        self._init_lib()

    def _init_lib(self) -> None:
        if sys.platform.startswith("win"):
            cands = ("SDL3.dll",)
        elif sys.platform == "darwin":
            cands = ("libSDL3.dylib", "libSDL3.0.dylib")
        else:
            cands = ("libSDL3.so.0", "libSDL3.so")

        lib = _load_first_cdll(cands)
        if lib is None:
            return

        try:
            lib.SDL_InitSubSystem.argtypes = [ctypes.c_uint32]
            lib.SDL_InitSubSystem.restype = ctypes.c_bool
            lib.SDL_UpdateGamepads.argtypes = []
            lib.SDL_UpdateGamepads.restype = None
            lib.SDL_GetGamepads.argtypes = [ctypes.POINTER(ctypes.c_int)]
            lib.SDL_GetGamepads.restype = ctypes.POINTER(ctypes.c_uint32)
            lib.SDL_OpenGamepad.argtypes = [ctypes.c_uint32]
            lib.SDL_OpenGamepad.restype = ctypes.c_void_p
            lib.SDL_GamepadConnected.argtypes = [ctypes.c_void_p]
            lib.SDL_GamepadConnected.restype = ctypes.c_bool
            lib.SDL_GetGamepadName.argtypes = [ctypes.c_void_p]
            lib.SDL_GetGamepadName.restype = ctypes.c_char_p
            lib.SDL_GetGamepadAxis.argtypes = [ctypes.c_void_p, ctypes.c_int]
            lib.SDL_GetGamepadAxis.restype = ctypes.c_int16
            lib.SDL_GetGamepadButton.argtypes = [ctypes.c_void_p, ctypes.c_int]
            lib.SDL_GetGamepadButton.restype = ctypes.c_bool
            lib.SDL_CloseGamepad.argtypes = [ctypes.c_void_p]
            lib.SDL_CloseGamepad.restype = None
            lib.SDL_free.argtypes = [ctypes.c_void_p]
            lib.SDL_free.restype = None
            if hasattr(lib, "SDL_RumbleGamepad"):
                lib.SDL_RumbleGamepad.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint32]
                lib.SDL_RumbleGamepad.restype = ctypes.c_bool
            if not lib.SDL_InitSubSystem(0x00002000):  # SDL_INIT_GAMEPAD
                return
            self.lib = lib
            self.available = True
        except Exception:
            self.lib = None
            self.available = False

    def poll(self) -> dict | None:
        if not self.available or self.lib is None:
            return None
        try:
            self.lib.SDL_UpdateGamepads()
            if self._pad is not None and not self.lib.SDL_GamepadConnected(self._pad):
                self.lib.SDL_CloseGamepad(self._pad)
                self._pad = None
            if self._pad is None:
                count = ctypes.c_int(0)
                ids = self.lib.SDL_GetGamepads(ctypes.byref(count))
                if ids and count.value > 0:
                    self._pad = self.lib.SDL_OpenGamepad(ids[0])
                    if self._pad:
                        raw_name = self.lib.SDL_GetGamepadName(self._pad)
                        self._pad_name = raw_name.decode("utf-8", errors="ignore") if raw_name else "SDL3 Gamepad"
                if ids:
                    self.lib.SDL_free(ids)
            if not self._pad:
                return None

            lx = float(self.lib.SDL_GetGamepadAxis(self._pad, 0)) / 32768.0
            ly = -float(self.lib.SDL_GetGamepadAxis(self._pad, 1)) / 32768.0
            rx = float(self.lib.SDL_GetGamepadAxis(self._pad, 2)) / 32768.0
            ry = -float(self.lib.SDL_GetGamepadAxis(self._pad, 3)) / 32768.0
            lt = max(0.0, float(self.lib.SDL_GetGamepadAxis(self._pad, 4)) / 32767.0)
            rt = max(0.0, float(self.lib.SDL_GetGamepadAxis(self._pad, 5)) / 32767.0)
            btns = {bname: bool(self.lib.SDL_GetGamepadButton(self._pad, idx)) for idx, bname in _SDL_BUTTON_MAP}
            return {
                "device_name": self._pad_name,
                "lx": lx,
                "ly": ly,
                "rx": rx,
                "ry": ry,
                "lt": lt,
                "rt": rt,
                "buttons": btns,
            }
        except Exception:
            return None

    def set_rumble(self, low: float, high: float, duration_ms: int) -> bool:
        if not self.available or self.lib is None or not self._pad:
            return False
        if not hasattr(self.lib, "SDL_RumbleGamepad"):
            return False
        try:
            lo_u16 = int(max(0.0, min(1.0, low)) * 65535)
            hi_u16 = int(max(0.0, min(1.0, high)) * 65535)
            self.lib.SDL_RumbleGamepad(self._pad, lo_u16, hi_u16, max(10, int(duration_ms)))
            return True
        except Exception:
            return False


class _SDL2Backend:
    """Native SDL2 GameController backend loaded dynamically via ctypes."""

    name = "SDL2"

    def __init__(self) -> None:
        self.lib = None
        self.available = False
        self._ctrl = None
        self._ctrl_name = "SDL2 Controller"
        self._init_lib()

    def _init_lib(self) -> None:
        if sys.platform.startswith("win"):
            cands = ("SDL2.dll",)
        elif sys.platform == "darwin":
            cands = ("libSDL2.dylib", "libSDL2-2.0.0.dylib")
        else:
            cands = ("libSDL2-2.0.so.0", "libSDL2.so")

        lib = _load_first_cdll(cands)
        if lib is None:
            return

        try:
            lib.SDL_InitSubSystem.argtypes = [ctypes.c_uint32]
            lib.SDL_InitSubSystem.restype = ctypes.c_int
            lib.SDL_GameControllerUpdate.argtypes = []
            lib.SDL_GameControllerUpdate.restype = None
            lib.SDL_NumJoysticks.argtypes = []
            lib.SDL_NumJoysticks.restype = ctypes.c_int
            lib.SDL_IsGameController.argtypes = [ctypes.c_int]
            lib.SDL_IsGameController.restype = ctypes.c_int
            lib.SDL_GameControllerOpen.argtypes = [ctypes.c_int]
            lib.SDL_GameControllerOpen.restype = ctypes.c_void_p
            lib.SDL_GameControllerGetAttached.argtypes = [ctypes.c_void_p]
            lib.SDL_GameControllerGetAttached.restype = ctypes.c_int
            lib.SDL_GameControllerName.argtypes = [ctypes.c_void_p]
            lib.SDL_GameControllerName.restype = ctypes.c_char_p
            lib.SDL_GameControllerGetAxis.argtypes = [ctypes.c_void_p, ctypes.c_int]
            lib.SDL_GameControllerGetAxis.restype = ctypes.c_int16
            lib.SDL_GameControllerGetButton.argtypes = [ctypes.c_void_p, ctypes.c_int]
            lib.SDL_GameControllerGetButton.restype = ctypes.c_uint8
            lib.SDL_GameControllerClose.argtypes = [ctypes.c_void_p]
            lib.SDL_GameControllerClose.restype = None
            if hasattr(lib, "SDL_GameControllerRumble"):
                lib.SDL_GameControllerRumble.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint32]
                lib.SDL_GameControllerRumble.restype = ctypes.c_int
            if lib.SDL_InitSubSystem(0x00002000) < 0:  # SDL_INIT_GAMECONTROLLER
                return
            self.lib = lib
            self.available = True
        except Exception:
            self.lib = None
            self.available = False

    def poll(self) -> dict | None:
        if not self.available or self.lib is None:
            return None
        try:
            self.lib.SDL_GameControllerUpdate()
            if self._ctrl is not None and not self.lib.SDL_GameControllerGetAttached(self._ctrl):
                self.lib.SDL_GameControllerClose(self._ctrl)
                self._ctrl = None
            if self._ctrl is None:
                n = self.lib.SDL_NumJoysticks()
                for idx in range(max(0, n)):
                    if self.lib.SDL_IsGameController(idx):
                        self._ctrl = self.lib.SDL_GameControllerOpen(idx)
                        if self._ctrl:
                            raw_name = self.lib.SDL_GameControllerName(self._ctrl)
                            self._ctrl_name = raw_name.decode("utf-8", errors="ignore") if raw_name else "SDL2 Controller"
                            break
            if not self._ctrl:
                return None

            lx = float(self.lib.SDL_GameControllerGetAxis(self._ctrl, 0)) / 32768.0
            ly = -float(self.lib.SDL_GameControllerGetAxis(self._ctrl, 1)) / 32768.0
            rx = float(self.lib.SDL_GameControllerGetAxis(self._ctrl, 2)) / 32768.0
            ry = -float(self.lib.SDL_GameControllerGetAxis(self._ctrl, 3)) / 32768.0
            lt = max(0.0, float(self.lib.SDL_GameControllerGetAxis(self._ctrl, 4)) / 32767.0)
            rt = max(0.0, float(self.lib.SDL_GameControllerGetAxis(self._ctrl, 5)) / 32767.0)
            btns = {bname: bool(self.lib.SDL_GameControllerGetButton(self._ctrl, idx)) for idx, bname in _SDL_BUTTON_MAP}
            return {
                "device_name": self._ctrl_name,
                "lx": lx,
                "ly": ly,
                "rx": rx,
                "ry": ry,
                "lt": lt,
                "rt": rt,
                "buttons": btns,
            }
        except Exception:
            return None

    def set_rumble(self, low: float, high: float, duration_ms: int) -> bool:
        if not self.available or self.lib is None or not self._ctrl:
            return False
        if not hasattr(self.lib, "SDL_GameControllerRumble"):
            return False
        try:
            lo_u16 = int(max(0.0, min(1.0, low)) * 65535)
            hi_u16 = int(max(0.0, min(1.0, high)) * 65535)
            self.lib.SDL_GameControllerRumble(self._ctrl, lo_u16, hi_u16, max(10, int(duration_ms)))
            return True
        except Exception:
            return False


class _XInputBackend:
    """Windows / Wine XInput 1.4 / 1.3 / 9.1.0 Gamepad backend."""

    name = "XInput"

    def __init__(self) -> None:
        self.lib = None
        self.available = False
        self._active_user = 0
        if not sys.platform.startswith("win"):
            return
        lib = _load_first_cdll(("xinput1_4.dll", "xinput1_3.dll", "xinput9_1_0.dll"))
        if lib is None:
            return
        try:
            lib.XInputGetState.argtypes = [ctypes.c_uint32, ctypes.POINTER(_XINPUT_STATE)]
            lib.XInputGetState.restype = ctypes.c_uint32
            if hasattr(lib, "XInputSetState"):
                lib.XInputSetState.argtypes = [ctypes.c_uint32, ctypes.POINTER(_XINPUT_VIBRATION)]
                lib.XInputSetState.restype = ctypes.c_uint32
            self.lib = lib
            self.available = True
        except Exception:
            self.lib = None
            self.available = False

    def poll(self) -> dict | None:
        if not self.available or self.lib is None:
            return None
        state = _XINPUT_STATE()
        # Check currently active slot first, then scan slots 0..3
        slots = [self._active_user] + [i for i in range(4) if i != self._active_user]
        for slot in slots:
            try:
                res = self.lib.XInputGetState(slot, ctypes.byref(state))
            except Exception:
                return None
            if res == 0:  # ERROR_SUCCESS
                self._active_user = slot
                gp = state.Gamepad
                btns = {bname: bool(gp.wButtons & mask) for mask, bname in _XINPUT_BUTTON_MASKS}
                return {
                    "device_name": f"XInput Pad #{slot + 1}",
                    "lx": float(gp.sThumbLX) / 32768.0,
                    "ly": float(gp.sThumbLY) / 32768.0,
                    "rx": float(gp.sThumbRX) / 32768.0,
                    "ry": float(gp.sThumbRY) / 32768.0,
                    "lt": float(gp.bLeftTrigger) / 255.0,
                    "rt": float(gp.bRightTrigger) / 255.0,
                    "buttons": btns,
                }
        return None

    def set_rumble(self, low: float, high: float, duration_ms: int) -> bool:
        if not self.available or self.lib is None or not hasattr(self.lib, "XInputSetState"):
            return False
        try:
            vib = _XINPUT_VIBRATION(
                int(max(0.0, min(1.0, low)) * 65535),
                int(max(0.0, min(1.0, high)) * 65535),
            )
            self.lib.XInputSetState(self._active_user, ctypes.byref(vib))
            return True
        except Exception:
            return False


class _Panda3DGamepadBackend:
    """Cross-platform Panda3D InputDevice gamepad backend (Android Bluetooth/USB, Linux, Windows)."""

    name = "Panda3D"

    _BUTTON_ALIASES = {
        "a": ("face_a", "a", "south"),
        "b": ("face_b", "b", "east"),
        "x": ("face_x", "x", "west"),
        "y": ("face_y", "y", "north"),
        "lb": ("lshoulder", "left_shoulder", "lbumper"),
        "rb": ("rshoulder", "right_shoulder", "rbumper"),
        "back": ("back", "select"),
        "start": ("start", "menu"),
        "ls": ("lstick", "left_stick"),
        "rs": ("rstick", "right_stick"),
        "dpad_up": ("dpad_up", "up"),
        "dpad_down": ("dpad_down", "down"),
        "dpad_left": ("dpad_left", "left"),
        "dpad_right": ("dpad_right", "right"),
    }

    def __init__(self, base) -> None:
        self.base = base
        self.available = getattr(base, "devices", None) is not None
        self._active_dev = None

    def poll(self) -> dict | None:
        devices = getattr(self.base, "devices", None)
        if devices is None:
            return None
        try:
            pads = list(devices.getDevices(InputDevice.DeviceClass.gamepad))
        except Exception:
            return None
        if not pads:
            self._active_dev = None
            return None
        dev = pads[0]
        self._active_dev = dev

        def read_axis(axis_enum, default: float = 0.0) -> float:
            try:
                ax = dev.findAxis(axis_enum)
                if ax is not None:
                    return float(ax.value)
            except Exception:
                pass
            return default

        lx = read_axis(InputDevice.Axis.left_x)
        ly = read_axis(InputDevice.Axis.left_y)
        rx = read_axis(InputDevice.Axis.right_x)
        ry = read_axis(InputDevice.Axis.right_y)
        lt = max(0.0, min(1.0, read_axis(InputDevice.Axis.left_trigger)))
        rt = max(0.0, min(1.0, read_axis(InputDevice.Axis.right_trigger)))

        btns: dict[str, bool] = {}
        for canon, aliases in self._BUTTON_ALIASES.items():
            pressed = False
            for alias in aliases:
                try:
                    btn = dev.findButton(alias)
                    if btn is not None and btn.state == InputDevice.S_down:
                        pressed = True
                        break
                except Exception:
                    pass
            btns[canon] = pressed

        return {
            "device_name": getattr(dev, "name", "") or "Gamepad",
            "lx": lx,
            "ly": ly,
            "rx": rx,
            "ry": ry,
            "lt": lt,
            "rt": rt,
            "buttons": btns,
        }

    def set_rumble(self, low: float, high: float, duration_ms: int) -> bool:
        if self._active_dev is None or not hasattr(self._active_dev, "setVibration"):
            return False
        try:
            self._active_dev.setVibration(max(0.0, min(1.0, low)), max(0.0, min(1.0, high)))
            return True
        except Exception:
            return False


class ControllerManager:
    """Manages SDL3, SDL2, XInput, and Panda3D/Android gamepads with deadzones, curves & rumble."""

    def __init__(self, base) -> None:
        self.base = base
        self.sdl3 = _SDL3Backend()
        self.sdl2 = _SDL2Backend()
        self.xinput = _XInputBackend()
        self.panda = _Panda3DGamepadBackend(base)
        self.backends = (self.sdl3, self.sdl2, self.xinput, self.panda)

        self.state = GamepadState()
        self._active_backend = None
        self._rumble_timer = 0.0
        self._virtual_override: dict | None = None

    def available_backends(self) -> list[str]:
        return [b.name for b in self.backends if b.available]

    def inject_virtual_state(
        self,
        *,
        lx: float = 0.0,
        ly: float = 0.0,
        rx: float = 0.0,
        ry: float = 0.0,
        lt: float = 0.0,
        rt: float = 0.0,
        buttons: dict[str, bool] | None = None,
        backend_name: str = "Virtual",
    ) -> None:
        """Deterministically inject a controller frame (for automated tests without hardware)."""
        full_btns = {b: False for b in BUTTON_NAMES}
        if buttons:
            for k, v in buttons.items():
                if k in full_btns:
                    full_btns[k] = bool(v)
        self._virtual_override = {
            "device_name": f"{backend_name} Controller",
            "backend": backend_name,
            "lx": lx,
            "ly": ly,
            "rx": rx,
            "ry": ry,
            "lt": lt,
            "rt": rt,
            "buttons": full_btns,
        }

    def clear_virtual_state(self) -> None:
        self._virtual_override = None

    def rumble(self, low: float = 0.35, high: float = 0.5, duration: float = 0.12) -> None:
        if self._active_backend is None:
            return
        self._rumble_timer = max(self._rumble_timer, duration)
        self._active_backend.set_rumble(low, high, int(duration * 1000))

    def poll(self, dt: float) -> GamepadState:
        self.state.prev_buttons = dict(self.state.buttons)

        if self._rumble_timer > 0.0:
            self._rumble_timer = max(0.0, self._rumble_timer - dt)
            if self._rumble_timer <= 0.0 and self._active_backend is not None:
                self._active_backend.set_rumble(0.0, 0.0, 0)

        raw = None
        used_backend = "None"
        if self._virtual_override is not None:
            raw = self._virtual_override
            used_backend = raw.get("backend", "Virtual")
        else:
            for backend in self.backends:
                data = backend.poll()
                if data is not None:
                    raw = data
                    used_backend = backend.name
                    self._active_backend = backend
                    break

        if raw is None:
            self._active_backend = None
            self.state.connected = False
            self.state.backend = "None"
            self.state.device_name = ""
            self.state.lx = 0.0
            self.state.ly = 0.0
            self.state.rx = 0.0
            self.state.ry = 0.0
            self.state.lt = 0.0
            self.state.rt = 0.0
            for b in BUTTON_NAMES:
                self.state.buttons[b] = False
            return self.state

        lx, ly = _apply_radial_deadzone(raw["lx"], raw["ly"], deadzone=0.16, curve=1.0)
        rx, ry = _apply_radial_deadzone(raw["rx"], raw["ry"], deadzone=0.14, curve=1.65)
        self.state.connected = True
        self.state.backend = used_backend
        self.state.device_name = raw.get("device_name", "")
        self.state.lx = max(-1.0, min(1.0, lx))
        self.state.ly = max(-1.0, min(1.0, ly))
        self.state.rx = max(-1.0, min(1.0, rx))
        self.state.ry = max(-1.0, min(1.0, ry))
        self.state.lt = max(0.0, min(1.0, raw["lt"]))
        self.state.rt = max(0.0, min(1.0, raw["rt"]))
        src_btns = raw["buttons"]
        for b in BUTTON_NAMES:
            self.state.buttons[b] = bool(src_btns.get(b, False))
        return self.state
