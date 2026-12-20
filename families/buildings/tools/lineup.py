"""Render several seeds of one archetype side by side, at street level, to judge variety.

    blender -b --factory-startup -P families/buildings/tools/lineup.py -- \
        --archetype tenement --count 6 --width 9 --depth 16 --floors 5 --out lineup.png

Buildings stand wall to wall along X, like a city block.
"""
import argparse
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


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="City Gen seed lineup")
    p.add_argument("--archetype", default="tenement")
    p.add_argument("--count", type=int, default=6)
    p.add_argument("--first-seed", type=int, default=0)
    p.add_argument("--width", type=float, default=9.0)
    p.add_argument("--depth", type=float, default=16.0)
    p.add_argument("--floors", type=int, default=5)
    p.add_argument("--out", default="lineup.png")
    args = p.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = []
    for i in range(args.count):
        spec = BuildingSpec(args.archetype, args.width, args.depth, args.floors,
                            args.first_seed + i)
        for o in build_building(spec):
            o.location.x = i * args.width
            objs.append(o)
    bpy.context.view_layer.update()
    render_preview(args.out, objs, width=1600, height=700, samples=24, view=(0.25, -1.0, 0.12),
                   see_through=PREVIEW_SEE_THROUGH)
    print(f"[nolan] wrote {args.out}")


main()
