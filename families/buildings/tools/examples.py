"""Render the example set (three per archetype) into out/buildings/examples/.

    blender -b --factory-startup -P families/buildings/tools/examples.py
"""
import os
import sys

# families/buildings/tools/<this file> -> repository root
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core.preview import render_preview  # noqa: E402
from families.buildings import PREVIEW_SEE_THROUGH  # noqa: E402
from families.buildings.build import build_building  # noqa: E402
from families.buildings.spec import BuildingSpec  # noqa: E402

# (archetype, width, depth, floors, seed, extra spec options)
EXAMPLES = [
    ("brownstone", 6.5, 14, 4, 1, {}), ("brownstone", 6.0, 12, 3, 4, {}),
    ("brownstone", 7.5, 14, 5, 7, {"color_seed": 2}),
    ("tenement", 10, 18, 5, 2, {}), ("tenement", 8.5, 16, 6, 5, {"right": "full"}),
    ("tenement", 14, 18, 4, 9, {}),
    ("storefront", 12, 16, 4, 3, {}), ("storefront", 9, 14, 3, 6, {}),
    ("storefront", 18, 16, 5, 8, {"right": "full"}),
    ("deco_setback", 16, 20, 12, 1, {}), ("deco_setback", 20, 24, 16, 4, {}),
    ("deco_setback", 13, 16, 9, 10, {}),
    ("glass_tower", 30, 28, 36, 3, {}), ("glass_tower", 26, 24, 28, 1, {}),
    ("glass_tower", 34, 30, 44, 6, {}),
]

out = os.path.join(ROOT, "out", "buildings", "examples")
for archetype, width, depth, floors, seed, extra in EXAMPLES:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = build_building(BuildingSpec(archetype, width, depth, floors, seed, **extra))
    path = os.path.join(out, f"{archetype}_{floors:02d}fl_seed{seed}.png")
    render_preview(path, objs, width=900, height=900, samples=32,
                   see_through=PREVIEW_SEE_THROUGH)
    print(f"[nolan] wrote {path}")
