"""Build standalone Windows executable dist/NeonPulse.exe via PyInstaller."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

import panda3d

from audio import generate_all_sfx


def main() -> int:
    project_dir = Path(__file__).resolve().parent
    sfx_dir = project_dir / "sfx"
    tex_dir = project_dir / "assets" / "textures"
    generate_all_sfx(sfx_dir)

    panda_dir = Path(panda3d.__file__).resolve().parent
    etc_dir = panda_dir / "etc"

    # Essential Panda3D runtime & plugin DLLs for OpenGL/WinDisplay/OpenAL/TinyDisplay
    candidate_dlls = [
        "libpandagl.dll",
        "libp3windisplay.dll",
        "libp3openal_audio.dll",
        "libp3fmod_audio.dll",
        "libp3tinydisplay.dll",
        "libpanda.dll",
        "libpandaexpress.dll",
        "libp3dtool.dll",
        "libp3dtoolconfig.dll",
        "libp3direct.dll",
        "cg.dll",
        "cgGL.dll",
        "MSVCP140.dll",
        "api-ms-win-crt-multibyte-l1-1-0.dll",
        "api-ms-win-crt-utility-l1-1-0.dll",
    ]

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "NeonPulse",
        "--add-data",
        f"{sfx_dir};sfx",
        "--hidden-import",
        "panda3d.core",
        "--hidden-import",
        "direct.showbase.ShowBase",
        "--hidden-import",
        "direct.gui.OnscreenText",
        "--hidden-import",
        "direct.task",
    ]

    if tex_dir.exists():
        cmd.extend(["--add-data", f"{tex_dir};assets/textures"])

    if etc_dir.exists():
        cmd.extend(["--add-data", f"{etc_dir};panda3d/etc"])

    for dll_name in candidate_dlls:
        dll_path = panda_dir / dll_name
        if dll_path.exists():
            cmd.extend(["--add-binary", f"{dll_path};panda3d"])

    cmd.append(str(project_dir / "main.py"))

    print("Running PyInstaller:")
    print(" ".join(cmd))
    res = subprocess.run(cmd, cwd=str(project_dir))
    if res.returncode != 0:
        print(f"PyInstaller failed with code {res.returncode}")
        return res.returncode

    exe_path = project_dir / "dist" / "NeonPulse.exe"
    if not exe_path.exists() or exe_path.stat().st_size == 0:
        print("Error: dist/NeonPulse.exe was not created.")
        return 1

    size_mb = exe_path.stat().st_size / (1024 * 1024)
    print(f"SUCCESS: Built {exe_path} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
