"""Panda3D build_apps / Android packaging definition for NEON PULSE: ULTRA CRYPT."""

from setuptools import setup

setup(
    name="NeonPulse",
    version="1.0.0",
    options={
        "build_apps": {
            "application_id": "com.suboycode.neonpulse",
            "android_version_code": 1,
            "requirements_path": "requirements-android.txt",
            "use_optimized_wheels": False,
            "platforms": ["android"],
            "gui_apps": {
                "neonpulse": "main.py",
            },
            "plugins": [
                "pandagles2",
                "p3openal_audio",
            ],
            "include_patterns": [
                "sfx/*.wav",
                "assets/textures/*.png",
            ],
            "include_modules": {
                "*": [
                    "arena",
                    "audio",
                    "entities",
                    "geometry",
                    "hud",
                    "input_controller",
                    "models",
                    "rig_core",
                    "textures",
                    "touch_controls",
                ]
            },
        }
    },
)
