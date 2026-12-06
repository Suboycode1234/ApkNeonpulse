"""Pre-bake all procedural textures (PNG) and sound effects (WAV) for zero-NumPy Android/mobile builds."""

from __future__ import annotations

from pathlib import Path
from panda3d.core import Filename, PNMImage

import audio
import geometry
import textures


def _save_tex(tex, out_path: Path) -> None:
    pnm = PNMImage()
    ok = tex.store(pnm)
    if not ok:
        raise RuntimeError(f"Failed to store texture into PNMImage for {out_path}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if not pnm.write(Filename.fromOsSpecific(str(out_path))):
        raise RuntimeError(f"Failed to write baked texture {out_path}")


def bake_all(project_dir: Path | None = None) -> int:
    root = project_dir or Path(__file__).resolve().parent
    tex_dir = root / "assets" / "textures"
    sfx_dir = root / "sfx"

    textures._BAKING_TEXTURES = True
    count = 0
    try:
        for key, gen in textures._WORLD_GENERATORS.items():
            _save_tex(gen(128), tex_dir / f"{key}.png")
            count += 1

        for idx, tex in enumerate(textures.make_blood_splatter_variants(128)):
            _save_tex(tex, tex_dir / f"blood_decal_{idx}.png")
            count += 1

        _save_tex(textures.make_blood_mist_texture(128), tex_dir / "blood_mist.png")
        count += 1

        fa, fb = textures.make_fire_flame_textures(128)
        _save_tex(fa, tex_dir / "fire_flame_a.png")
        _save_tex(fb, tex_dir / "fire_flame_b.png")
        count += 2

        _save_tex(textures.make_ember_sprite_texture(64), tex_dir / "ember_sprite.png")
        _save_tex(textures.make_smoke_wisp_texture(128), tex_dir / "smoke_wisp.png")
        _save_tex(textures.make_rune_circle_texture(128), tex_dir / "rune_circle.png")
        _save_tex(geometry.make_barrel_texture(64), tex_dir / "barrel_tex.png")
        _save_tex(geometry.make_jumppad_texture(64), tex_dir / "jumppad_tex.png")
        count += 5
    finally:
        textures._BAKING_TEXTURES = False

    wavs = audio.generate_all_sfx(sfx_dir)
    print(f"BAKED {count} textures into {tex_dir} and verified {len(wavs)} wav SFX in {sfx_dir}")
    return count


if __name__ == "__main__":
    bake_all()
