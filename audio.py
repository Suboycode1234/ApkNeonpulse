"""Procedural retro bit-crushed ULTRAKILL & dungeon SFX generator and SoundBank."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import wave

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]

from panda3d.core import Filename, VirtualFileSystem

SAMPLE_RATE = 22050


def _bitcrush(samples: np.ndarray, bits: int = 8, mix: float = 0.65) -> np.ndarray:
    """Quantize amplitude lightly for crisp retro arcade crunch."""
    levels = float(2 ** (bits - 1))
    crushed = np.round(np.clip(samples, -1.0, 1.0) * levels) / levels
    return samples * (1.0 - mix) + crushed * mix


def _write_wav(path: Path, samples: np.ndarray) -> None:
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())


def generate_all_sfx(sfx_dir: Path) -> dict[str, Path]:
    """Generate all retro .wav sound effects into sfx_dir if missing."""
    if np is None:
        if sfx_dir.exists():
            return {p.stem: p for p in sfx_dir.glob("*.wav")}
        return {}
    sfx_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)
    files: dict[str, Path] = {}

    def build(name: str, duration: float, fn) -> None:
        p = sfx_dir / f"{name}.wav"
        files[name] = p
        if p.exists():
            return
        n = int(SAMPLE_RATE * duration)
        t = np.linspace(0.0, duration, n, endpoint=False)
        samples = fn(t, duration)
        _write_wav(p, samples)

    # Weapons
    def s_revolver(t, d):
        freq = 920.0 * np.exp(-t * 32.0) + 160.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        snap = np.sin(phase) * np.exp(-t * 28.0)
        crack = rng.normal(0, 0.75, len(t)) * np.exp(-t * 42.0)
        return _bitcrush((snap * 0.55 + crack * 0.6) * 0.85, bits=7, mix=0.6)

    def s_shoot(t, d):
        freq = 1280.0 * np.exp(-t * 38.0) + 210.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        tone = np.sin(phase) * np.exp(-t * 42.0)
        click = rng.normal(0, 0.3, len(t)) * np.exp(-t * 95.0)
        return _bitcrush((tone * 0.45 + click) * 0.65, bits=7, mix=0.55)

    def s_shotgun(t, d):
        freq = 280.0 * np.exp(-t * 16.0) + 52.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        boom = np.sin(phase) * np.exp(-t * 11.0)
        blast = rng.normal(0, 0.75, len(t)) * np.exp(-t * 14.0)
        clack = rng.normal(0, 0.45, len(t)) * np.exp(-((t - 0.21) ** 2) / 0.00018)
        raw = (boom * 0.65 + blast * 0.55 + clack) * 0.85
        return _bitcrush(raw, bits=7, mix=0.6)

    def s_core_eject(t, d):
        freq = 320.0 * np.exp(-t * 14.0) + 120.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        thump = np.sin(phase) * np.exp(-t * 14.0)
        puff = rng.normal(0, 0.35, len(t)) * np.exp(-t * 22.0)
        return _bitcrush((thump * 0.65 + puff * 0.45) * 0.75, bits=7, mix=0.5)

    def s_rail(t, d):
        freq = 640.0 * np.exp(-t * 11.0) + 70.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        punch = np.sin(phase) * np.exp(-t * 8.0)
        hiss = rng.normal(0, 0.4, len(t)) * np.exp(-t * 13.0)
        harmonic = np.sin(2.0 * np.pi * 1500.0 * t * np.exp(-t * 4.0)) * np.exp(-t * 16.0)
        return _bitcrush((punch * 0.65 + hiss * 0.35 + harmonic * 0.3) * 0.8, bits=8, mix=0.5)

    def s_rocket(t, d):
        freq = 190.0 + 180.0 * np.exp(-t * 12.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        thump = np.sin(phase) * np.exp(-t * 9.0)
        whoosh = rng.normal(0, 0.45, len(t)) * np.exp(-t * 6.5)
        return _bitcrush((thump * 0.55 + whoosh * 0.55) * 0.78, bits=7, mix=0.5)

    def s_explosion(t, d):
        freq = 140.0 * np.exp(-t * 10.0) + 34.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        sub = np.sin(phase) * np.exp(-t * 5.0)
        rumble = rng.normal(0, 0.85, len(t)) * np.exp(-t * 7.5)
        return _bitcrush((sub * 0.65 + rumble * 0.65) * 0.88, bits=6, mix=0.65)

    def s_core_nuke(t, d):
        freq = 190.0 * np.exp(-t * 7.0) + 28.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        sub = np.sin(phase) * np.exp(-t * 3.2)
        blast = rng.normal(0, 0.95, len(t)) * np.exp(-t * 4.5)
        ring = np.sin(2.0 * np.pi * 420.0 * t * np.exp(-t * 3.0)) * np.exp(-t * 6.0) * 0.35
        return _bitcrush((sub * 0.7 + blast * 0.7 + ring) * 0.92, bits=6, mix=0.6)

    # ULTRAKILL signature mechanics
    def s_coin_toss(t, d):
        ring = np.sin(2.0 * np.pi * 2150.0 * t) * 0.45 + np.sin(2.0 * np.pi * 3240.0 * t) * 0.35
        return ring * np.exp(-t * 22.0) * 0.65

    def s_coin_ping(t, d):
        a = np.sin(2.0 * np.pi * 2480.0 * t)
        b = np.sin(2.0 * np.pi * 3720.0 * t)
        return (a * 0.55 + b * 0.45) * np.exp(-t * 14.0) * 0.75

    def s_parry(t, d):
        clang = (
            np.sin(2.0 * np.pi * 920.0 * t)
            + np.sin(2.0 * np.pi * 1380.0 * t)
            + np.sin(2.0 * np.pi * 2120.0 * t)
        ) / 3.0
        punch = np.sin(2.0 * np.pi * (240.0 * np.exp(-t * 14.0) + 55.0) * t)
        env = np.exp(-t * 9.0)
        return _bitcrush((clang * 0.6 + punch * 0.55) * env * 0.9, bits=8, mix=0.45)

    def s_slide(t, d):
        grit = rng.normal(0, 0.45, len(t)) * np.sin(np.pi * t / d) ** 0.6
        return _bitcrush(grit * 0.55, bits=6, mix=0.65)

    def s_walljump(t, d):
        freq = 240.0 + 460.0 * (t / d)
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        return np.sin(phase) * np.exp(-t * 18.0) * 0.62

    def s_splatter(t, d):
        wet = rng.normal(0, 0.6, len(t)) * np.exp(-t * 22.0)
        squish = np.sin(2.0 * np.pi * (260.0 * np.exp(-t * 15.0)) * t) * np.exp(-t * 18.0)
        return _bitcrush((wet * 0.6 + squish * 0.4) * 0.7, bits=6, mix=0.7)

    # Abilities & Movement
    def s_dash(t, d):
        noise = rng.normal(0, 0.4, len(t))
        env = np.sin(np.pi * t / d) ** 0.7
        freq = 300.0 + 820.0 * (t / d)
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        whoosh = np.sin(phase) * 0.35 + noise * 0.38
        return _bitcrush(whoosh * env * 0.68, bits=8, mix=0.4)

    def s_chrono_on(t, d):
        freq = 480.0 * np.exp(-t * 4.5) + 52.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        sub = np.sin(phase) * np.exp(-t * 3.0)
        shimmer = np.sin(2.0 * np.pi * 960.0 * t) * np.exp(-t * 6.0) * 0.22
        return (sub * 0.65 + shimmer) * 0.7

    def s_shockwave(t, d):
        freq = 240.0 * np.exp(-t * 9.0) + 46.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        boom = np.sin(phase) * np.exp(-t * 6.5)
        ring = np.sin(2.0 * np.pi * 540.0 * t) * np.exp(-t * 10.0) * 0.28
        noise = rng.normal(0, 0.35, len(t)) * np.exp(-t * 16.0)
        return _bitcrush((boom * 0.65 + ring + noise) * 0.78, bits=8, mix=0.5)

    def s_vault(t, d):
        freq = 160.0 + 720.0 * (t / d) ** 1.3
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        env = np.exp(-t * 5.0) * (1.0 - np.exp(-t * 60.0))
        noise = rng.normal(0, 0.25, len(t)) * env
        return (np.sin(phase) * 0.55 + noise) * env * 0.7

    def s_slam(t, d):
        freq = 175.0 * np.exp(-t * 14.0) + 36.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        thud = np.sin(phase) * np.exp(-t * 6.5)
        crack = rng.normal(0, 0.65, len(t)) * np.exp(-t * 22.0)
        return _bitcrush((thud * 0.75 + crack * 0.5) * 0.85, bits=7, mix=0.55)

    def s_jumppad(t, d):
        freq = 220.0 + 980.0 * (t / d) ** 0.85
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        sq = np.sign(np.sin(phase)) * 0.25 + np.sin(phase) * 0.45
        env = np.exp(-t * 4.5) * (1.0 - np.exp(-t * 80.0))
        return sq * env * 0.65

    # Feedback & Dungeon Events
    def s_hit(t, d):
        return np.sin(2.0 * np.pi * 1380.0 * t) * np.exp(-t * 55.0) * 0.45

    def s_crit(t, d):
        a = np.sin(2.0 * np.pi * 1820.0 * t)
        b = np.sin(2.0 * np.pi * 2420.0 * t)
        return (a * 0.5 + b * 0.5) * np.exp(-t * 35.0) * 0.52

    def s_kill(t, d):
        noise = rng.normal(0, 0.42, len(t)) * np.exp(-t * 15.0)
        chime = np.sin(2.0 * np.pi * 1020.0 * t) * np.exp(-t * 14.0)
        sub = np.sin(2.0 * np.pi * 105.0 * t) * np.exp(-t * 12.0)
        return _bitcrush((noise * 0.48 + chime * 0.35 + sub * 0.48) * 0.75, bits=7, mix=0.6)

    def s_gib(t, d):
        noise = rng.normal(0, 0.55, len(t)) * np.exp(-t * 18.0)
        pop = np.sin(2.0 * np.pi * (320.0 * np.exp(-t * 12.0)) * t) * np.exp(-t * 15.0)
        return _bitcrush((noise * 0.65 + pop * 0.45) * 0.72, bits=6, mix=0.75)

    def s_hurt(t, d):
        buzz = np.sign(np.sin(2.0 * np.pi * 92.0 * t)) * 0.38
        thud = np.sin(2.0 * np.pi * 62.0 * t) * 0.5
        return (buzz + thud) * np.exp(-t * 16.0) * 0.65

    def s_pickup(t, d):
        f1 = np.where(t < d * 0.5, 660.0, 990.0)
        phase = 2.0 * np.pi * np.cumsum(f1) / SAMPLE_RATE
        return np.sin(phase) * np.exp(-t * 9.0) * 0.5

    def s_syphon(t, d):
        freq = 580.0 + 740.0 * (t / d)
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        return np.sin(phase) * np.exp(-t * 14.0) * 0.55

    def s_blood_heal(t, d):
        freq = 280.0 + 220.0 * (t / d)
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        return np.sin(phase) * np.sin(np.pi * t / d) * 0.35

    def s_weapon_pickup(t, d):
        notes = np.select(
            [t < 0.1, t < 0.2, t < 0.3],
            [523.25, 659.25, 783.99],
            default=1046.5,
        )
        phase = 2.0 * np.pi * np.cumsum(notes) / SAMPLE_RATE
        return np.sin(phase) * np.exp(-t * 4.5) * 0.62

    def s_gate_open(t, d):
        rumble = rng.normal(0, 0.55, len(t)) * np.exp(-t * 3.5)
        low = np.sin(2.0 * np.pi * 72.0 * t) * np.exp(-t * 4.0)
        chime = np.sin(2.0 * np.pi * 520.0 * t) * np.exp(-t * 10.0) * 0.3
        return _bitcrush((rumble * 0.5 + low * 0.55 + chime) * 0.72, bits=7, mix=0.55)

    def s_boss_roar(t, d):
        f1 = 92.0 * np.exp(-t * 1.4) + 46.0
        p1 = 2.0 * np.pi * np.cumsum(f1) / SAMPLE_RATE
        saw = np.sign(np.sin(p1)) * 0.4 + np.sin(p1 * 1.5) * 0.4
        growl = rng.normal(0, 0.3, len(t)) * np.exp(-t * 2.5)
        env = (1.0 - np.exp(-t * 20.0)) * np.exp(-t * 2.2)
        return _bitcrush((saw + growl) * env * 0.75, bits=7, mix=0.5)

    def s_portal(t, d):
        chord = (
            np.sin(2.0 * np.pi * 523.25 * t)
            + np.sin(2.0 * np.pi * 659.25 * t)
            + np.sin(2.0 * np.pi * 987.77 * t)
        ) / 3.0
        env = (1.0 - np.exp(-t * 25.0)) * np.exp(-t * 4.2)
        return chord * env * 0.6

    def s_wave(t, d):
        chord = (
            np.sin(2.0 * np.pi * 440.0 * t)
            + np.sin(2.0 * np.pi * 554.37 * t)
            + np.sin(2.0 * np.pi * 659.25 * t)
        ) / 3.0
        env = (1.0 - np.exp(-t * 30.0)) * np.exp(-t * 4.5)
        return chord * env * 0.6

    def s_reload(t, d):
        c1 = rng.normal(0, 0.3, len(t)) * np.exp(-((t - 0.03) ** 2) / 0.0002)
        c2 = rng.normal(0, 0.3, len(t)) * np.exp(-((t - 0.19) ** 2) / 0.0002)
        hum = np.sin(2.0 * np.pi * (300.0 + 500.0 * (t / d)) * t) * 0.2 * np.sin(np.pi * t / d)
        return (c1 + c2 + hum) * 0.6

    def s_swap(t, d):
        click = rng.normal(0, 0.4, len(t)) * np.exp(-t * 75.0)
        tone = np.sin(2.0 * np.pi * 840.0 * t) * np.exp(-t * 50.0) * 0.35
        return (click + tone) * 0.55

    def s_blood_cast(t, d):
        freq = 360.0 * np.exp(-t * 8.5) + 52.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
        surge = np.sin(phase) * np.exp(-t * 4.5)
        splat = rng.normal(0, 0.55, len(t)) * np.exp(-t * 11.0)
        shimmer = np.sin(2.0 * np.pi * (540.0 + 480.0 * (t / d)) * t) * np.exp(-t * 6.5) * 0.32
        return _bitcrush((surge * 0.65 + splat * 0.45 + shimmer) * 0.85, bits=7, mix=0.5)

    def s_blood_chest(t, d):
        chord = (
            np.sin(2.0 * np.pi * 293.66 * t)
            + np.sin(2.0 * np.pi * 440.0 * t)
            + np.sin(2.0 * np.pi * 587.33 * t)
            + np.sin(2.0 * np.pi * 880.0 * t) * 0.5
        ) / 3.2
        swell = rng.normal(0, 0.35, len(t)) * np.exp(-t * 5.0)
        env = (1.0 - np.exp(-t * 22.0)) * np.exp(-t * 3.0)
        return _bitcrush((chord * 0.78 + swell * 0.32) * env * 0.85, bits=8, mix=0.35)

    build("revolver", 0.11, s_revolver)
    build("shoot", 0.065, s_shoot)
    build("shotgun", 0.32, s_shotgun)
    build("core_eject", 0.18, s_core_eject)
    build("rail", 0.30, s_rail)
    build("rocket", 0.26, s_rocket)
    build("explosion", 0.42, s_explosion)
    build("core_nuke", 0.65, s_core_nuke)
    build("coin_toss", 0.14, s_coin_toss)
    build("coin_ping", 0.22, s_coin_ping)
    build("parry", 0.34, s_parry)
    build("slide", 0.20, s_slide)
    build("walljump", 0.14, s_walljump)
    build("splatter", 0.14, s_splatter)
    build("dash", 0.20, s_dash)
    build("chrono_on", 0.45, s_chrono_on)
    build("shockwave", 0.38, s_shockwave)
    build("vault", 0.25, s_vault)
    build("slam", 0.35, s_slam)
    build("jumppad", 0.30, s_jumppad)
    build("hit", 0.045, s_hit)
    build("crit", 0.07, s_crit)
    build("kill", 0.26, s_kill)
    build("gib", 0.22, s_gib)
    build("hurt", 0.16, s_hurt)
    build("pickup", 0.22, s_pickup)
    build("syphon", 0.14, s_syphon)
    build("blood_heal", 0.18, s_blood_heal)
    build("weapon_pickup", 0.40, s_weapon_pickup)
    build("gate_open", 0.45, s_gate_open)
    build("boss_roar", 0.65, s_boss_roar)
    build("portal", 0.45, s_portal)
    build("wave", 0.45, s_wave)
    build("reload", 0.30, s_reload)
    build("swap", 0.08, s_swap)
    build("blood_cast", 0.38, s_blood_cast)
    build("blood_chest", 0.55, s_blood_chest)

    return files


class SoundBank:
    """Loads pre-baked or procedural retro wav SFX safely across PC, frozen .exe, and Android .apk."""

    def __init__(self, base, resource_dir: str | os.PathLike) -> None:
        self.sounds: dict[str, object] = {}
        bundled_sfx = Path(resource_dir) / "sfx"

        existing_wavs = {p.stem: p for p in bundled_sfx.glob("*.wav")} if bundled_sfx.exists() else {}
        if existing_wavs:
            files = existing_wavs
        elif np is not None and not getattr(sys, "frozen", False):
            files = generate_all_sfx(bundled_sfx)
        elif np is not None:
            fallback_dir = Path(os.environ.get("LOCALAPPDATA", ".")) / "NeonPulse" / "sfx"
            files = generate_all_sfx(fallback_dir)
        else:
            files = {}

        for name, path in files.items():
            try:
                panda_path = Filename.fromOsSpecific(str(path))
                sfx = base.loader.loadSfx(panda_path)
                if sfx is not None:
                    self.sounds[name] = sfx
            except Exception:
                pass

        # Panda3D VirtualFileSystem fallback (for bdist_apps / Android .apk asset bundles)
        if not self.sounds:
            vfs = VirtualFileSystem.getGlobalPtr()
            for vdir in ("sfx", "/sfx"):
                fl = vfs.scanDirectory(Filename(vdir))
                if fl is None:
                    continue
                for i in range(fl.getNumFiles()):
                    vfile = fl.getFile(i)
                    fn = vfile.getFilename()
                    if fn.getExtension().lower() == "wav":
                        try:
                            sfx = base.loader.loadSfx(fn)
                            if sfx is not None:
                                self.sounds[fn.getBasenameWoExtension()] = sfx
                        except Exception:
                            pass

    def play(self, name: str, volume: float = 0.75) -> None:
        sfx = self.sounds.get(name)
        if sfx is None:
            return
        try:
            sfx.setVolume(volume)
            sfx.play()
        except Exception:
            pass
