# NEON PULSE: ULTRA CRYPT — ULTRAKILL-Style 3D Dungeon FPS

A hyper-fast ULTRAKILL-inspired retro 3D dungeon shooter built in Python with **Panda3D** and **NumPy**, compiled into a standalone Windows executable ([NeonPulse.exe](file:///C:/Users/Supboy1234/.gemini/antigravity/scratch/neon_pulse_fps/dist/NeonPulse.exe)).

## Quick Start

### Run Standalone Executable (Windows)
```powershell
.\dist\NeonPulse.exe
```

### Run from Python Source
```powershell
python main.py
```

### Rebuild `dist/NeonPulse.exe`
```powershell
python build_exe.py
```

## ULTRAKILL Mechanics & Synergies

- **Marksman Coin Ricochet (`[1]` + `RMB`)**: Toss up to 4 spinning coins into the air; shoot them with hitscan weapons for auto-aim **`+RICOSHOT`** or **`+RAILCOIN`** weak-point chains!
- **Core Eject & Core Nuke (`[2]` + `RMB`)**: Eject a glowing explosive core grenade. Shoot it mid-air with the Revolver/SMG for **`+CORE SNIPE`**, or hit it with the **Malicious Railcannon** (`[4]`) for a massive **`+CORE NUKE`** explosion!
- **Feedbacker Parry Arm (`F`)**:
  - **Parry Enemy Projectiles**: Deflects enemy bolts at ultra-high speed as explosive golden super-bolts, **heals to full HP**, and **refills all 3 Dash charges** (`+PARRY`)!
  - **Projectile Boost**: Punch right after firing your Shotgun (`[2]`) to turn the blast into an explosive fireball (`+PROJECTILE BOOST`)!
  - **Coin Punch & Melee**: Punch your coins (`+FISTFUL OF DOLLAR`) or enemies/barrels (`+DISRESPECT`).
- **Custom Multi-Layer Explosives & Barrels**: Rockets, Core Nukes, Parries, and destructible dungeon **Explosive Barrels** trigger multi-layered core/fireball/dual-shockwave/smoke/ember explosions.
- **Live Blood-Splatter Bathing (No Health Pickups)**: There are no health pickups in the dungeon. Damaging enemies up close splashes blood directly onto you (`+HP`), and slaying an enemy erupts a live **Fresh Blood Shower** (`1.8s` active spray) — stand right in the fresh splatter as they die to bathe in their blood (`+32 HP/s`)! Dried blood splatters on dungeon walls and floors remain as pure visual carnage.
- **Style Meter (`D` → `ULTRAKILL`) & Weapon Freshness**: Switching weapons keeps freshness at `1.5x` and builds your rank (`DESTRUCTIVE` → `ULTRAKILL`) with a live scrolling style feed.
- **3rd-Person & 1st-Person Modes (`[V]`/`[F5]`, `[G]` Shoulder Swap)**: Play with a 40-joint articulated 3rd-person ULTRAKILL War Machine (upper/lower body strafe-lag twist, two-segment folding wings, weapon-aware foregrip/one-hand poses, coin-toss flick, Feedbacker punch, wall-jump kick, toe-bend boots) or toggle to crisp 1st-person view. Press **`[G]`** to swap 3rd-person over-the-shoulder side!
- **Centimeter/Inch Vertex & Joint Blueprint**: Every vertex, corner, quad, triangle, and anatomical joint across all 14 models (1 Player, 7 Enemies, 6 Bosses) is documented with exact cm & inch coordinates in [RIG_BLUEPRINT.md](file:///C:/Users/Supboy1234/.gemini/antigravity/scratch/neon_pulse_fps/RIG_BLUEPRINT.md).
- **Movement Tech**: `C`/`Ctrl` to **Slide** (or **Ground Slam** in mid-air), `Space` to **Bunny-Hop**, **Slide-Jump**, **Slam-Jump**, or **Wall Jump** off dungeon walls & pillars!

## 6 Dungeon Levels & 6 Boss Classes
Each floor loads a unique dungeon biome with custom geometry, platforms/catwalks, torch flame colors, and boss encounter:
1. **Floor 1 — The Ultra Crypt** (`Entrance Crypt` → `Hall of Pillars` → `Crimson Sanctum`) — Boss: **`IRON WARDEN` (Juggernaut)**
2. **Floor 2 — Obsidian Catacombs** (`Bone Antechamber` → `Catwalk Chasm` → `Arcane Ossuary`) — Boss: **`CHRONO LICH` (Arcane Caster)**
3. **Floor 3 — Molten Foundry** (`Slag Entry` → `Crucible Floor` → `Infernal Kiln`) — Boss: **`CRIMSON SERAPH` (Aerial Striker)**
4. **Floor 4 — Abyssal Citadel** (`Void Threshold` → `Monolith Gallery` → `Throne of the Void`) — Boss: **`VOID REAPER` (Blink Assassin)**
5. **Floor 5 — The Blood Cathedral** (`Nave of Bones` → `Trial of the Choir` → `Altar of ULTRAKILL`) — Boss: **`DOOM ARCHITECT` (Siege Colossus)**
6. **Floor 6 — Solar Sanctum** (`Sunlit Vestibule` → `Hall of Radiance` → `Solar Zenith`) — Boss: **`SOLAR ARCHON` (Radiant Overlord)**

## 7 Enemy Archetypes
- **Crypt Acolyte** (`striker`): Strafing ranged plasma shooter.
- **Blood Ghoul** (`rusher`): Fast melee rusher.
- **Stone Golem** (`heavy`): Armored 3-way burst brute with spinning halo.
- **Rail Sentinel** (`sniper`): Long-range marksman with cyan laser telegraph and fast parryable lance bolt.
- **Hellfire Drone** (`drone`): Airborne twin-bolter orbiting above arenas.
- **Sawblade Brute** (`berserker`): Heavy melee charger with dual spinning sawblades and forward lunge.
- **Blight Mortar** (`bomber`): Lobs parabolic explosive plasma bombs that can be `+PARRY`ed mid-air.
