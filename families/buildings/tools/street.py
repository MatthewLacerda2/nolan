"""Street and skyline lineups, to judge variety where it matters: along a street.

    blender -b --factory-startup -P families/buildings/tools/street.py -- --out street.png
    blender -b --factory-startup -P families/buildings/tools/street.py -- --mode roofs --out roofs.png
    blender -b --factory-startup -P families/buildings/tools/street.py -- --mode skyline --out skyline.png

Street mode puts mixed row styles wall to wall on lots (a corner building at each
end, and a run of one seed with different colour seeds) and renders it twice:
`<out>_pavement.png` from pavement height and `<out>_roof.png` from rooftop height.
Roofs mode puts a dozen neighbours of several heights in a row, seen from a roof across the street
(`<out>_level.png`) and from the air (`<out>_air.png`): their roofs, and the side walls over the lower ones.
Skyline mode stands deco and glass towers side by side, seen from a distance.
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
from families.buildings.build import build_building  # noqa: E402
from families.buildings.spec import BuildingSpec  # noqa: E402

# (archetype, width, floors, seed, extra spec options); lots are placed left to right
STREET = [
    ("tenement", 10.0, 5, 2, {"left": "full"}),                       # corner at the west end
    ("brownstone", 6.0, 4, 3, {"color_seed": 0}),                     # a run: same seed,
    ("brownstone", 6.0, 4, 3, {"color_seed": 1}),                     # different paint
    ("brownstone", 6.0, 4, 3, {"color_seed": 2}),
    ("tenement", 9.0, 6, 4, {}),
    ("storefront", 12.0, 4, 3, {}),
    ("tenement", 8.0, 5, 8, {}),
    ("storefront", 11.0, 5, 6, {"right": "full"}),                    # corner at the east end
]

ROOFS = [
    ("tenement", 8.0, 5, 11, {}), ("brownstone", 6.0, 4, 12, {}), ("brownstone", 6.5, 3, 13, {}),
    ("tenement", 9.0, 6, 14, {}), ("storefront", 9.0, 4, 15, {}), ("tenement", 7.6, 5, 16, {}),
    ("storefront", 11.0, 8, 17, {}), ("tenement", 8.0, 5, 18, {}), ("brownstone", 6.0, 4, 19, {}),
    ("storefront", 10.0, 5, 20, {}), ("tenement", 10.0, 7, 21, {}), ("brownstone", 6.5, 4, 22, {}),
]

# (archetype, width, depth, floors, seed, x, y)
SKYLINE = [
    ("deco_setback", 18, 22, 22, 1, 0, 0),
    ("glass_tower", 30, 26, 42, 3, 34, 6),
    ("glass_tower", 26, 26, 30, 5, 68, -4),
    ("deco_setback", 20, 24, 28, 4, 100, 8),
    ("glass_tower", 34, 28, 52, 8, 136, 0),
    ("glass_tower", 24, 24, 24, 11, 170, -6),
]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="City Gen street and skyline lineups")
    p.add_argument("--mode", default="street", choices=["street", "roofs", "skyline"])
    p.add_argument("--depth", type=float, default=16.0, help="street building depth")
    p.add_argument("--out", default="street.png")
    args = p.parse_args(argv)
    base, ext = os.path.splitext(args.out)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs = []
    if args.mode in ("street", "roofs"):
        x = 0.0
        for name, width, floors, seed, extra in STREET if args.mode == "street" else ROOFS:
            spec = BuildingSpec(name, width, args.depth, floors, seed, **extra)
            for o in build_building(spec):
                o.location.x = x + width / 2
                objs.append(o)
            x += width
        bpy.context.view_layer.update()
        if args.mode == "roofs":
            render_preview(f"{base}_level{ext}", objs, width=1280, height=560, samples=16, view=(0.3, -1.0, 0.0), eye_z=30.0)
            render_preview(f"{base}_air{ext}", objs, width=1280, height=720, samples=16, view=(0.35, -0.8, 1.0))
            print(f"[nolan] wrote {base}_level{ext} and {base}_air{ext}")
            return
        render_preview(f"{base}_pavement{ext}", objs, width=1600, height=700, samples=24,
                       view=(0.45, -1.0, 0.0), eye_z=1.7)
        render_preview(f"{base}_roof{ext}", objs, width=1600, height=700, samples=24,
                       view=(0.45, -1.0, 0.0), eye_z=28.0)
        print(f"[nolan] wrote {base}_pavement{ext} and {base}_roof{ext}")
    else:
        for name, width, depth, floors, seed, x, y in SKYLINE:
            for o in build_building(BuildingSpec(name, width, depth, floors, seed)):
                o.location = (x, y, 0.0)
                objs.append(o)
        bpy.context.view_layer.update()
        render_preview(args.out, objs, width=1600, height=800, samples=24, view=(0.2, -1.0, 0.15))
        print(f"[nolan] wrote {args.out}")


main()
