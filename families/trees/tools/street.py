"""Street trees before a row of the family's buildings, to judge size and look where they stand.

    blender -b --factory-startup -P families/trees/tools/street.py -- --out street.png

Renders the row twice: `<out>_pavement.png` as a person across the street sees it, and
`<out>_above.png` from a high window. `--season autumn|winter` turns the leaves or takes them off, `--site park` puts park trees there, `--seed` picks the first tree,
`--species` the kinds, which take turns along the row, `--trees` how many. A palm stands in summer and in the street alone.
"""
import argparse
import os
import sys

# families/trees/tools/<this file> -> repository root
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core.preview import render_preview  # noqa: E402
from core.vegetation.seasons import SEASONS  # noqa: E402
from families.buildings.build import build_building  # noqa: E402
from families.buildings.spec import BuildingSpec  # noqa: E402
from families.trees.build import build_tree  # noqa: E402
from families.trees.kinds import RECIPES, SITES  # noqa: E402
from families.trees.recipes import spec_of  # noqa: E402

# (archetype, width, floors, seed), placed left to right, their fronts on y = 0
ROW = [("tenement", 9.0, 5, 2), ("brownstone", 6.0, 4, 3), ("brownstone", 6.5, 4, 5), ("tenement", 8.0, 6, 4),
       ("storefront", 12.0, 4, 3)]
DEPTH = 14.0
CURB = 4.0              # how far before the fronts the trees stand, m


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Street trees before a row of buildings")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--species", nargs="+", default=["london_plane"], choices=list(RECIPES))
    p.add_argument("--site", default="street", choices=SITES)
    p.add_argument("--season", default="summer", choices=SEASONS)
    p.add_argument("--trees", type=int, default=4, help="how many stand in the row")
    p.add_argument("--out", default="street.png")
    args = p.parse_args(argv)
    base, ext = os.path.splitext(args.out)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects, x = [], 0.0
    for name, width, floors, seed in ROW:
        for obj in build_building(BuildingSpec(name, width, DEPTH, floors, seed)):
            obj.location.x = x + width / 2
            objects.append(obj)
        x += width
    bpy.context.view_layer.update()
    front = min((o.matrix_world @ v.co).y for o in objects for v in o.data.vertices)
    for k in range(args.trees):
        for obj in build_tree(spec_of(args.species[k % len(args.species)], args.seed + k,
                                      site=args.site, season=args.season)):
            obj.location = (x * (k + 0.5) / args.trees, front - CURB, 0.0)
            objects.append(obj)
    bpy.context.view_layer.update()
    render_preview(f"{base}_pavement{ext}", objects, width=1280, height=640, samples=24, lens=35.0,
                   view=(0.35, -1.0, 0.0), eye_z=1.7)
    render_preview(f"{base}_above{ext}", objects, width=1280, height=640, samples=24, view=(0.5, -1.0, 0.5))
    print(f"[nolan] wrote {base}_pavement{ext} and {base}_above{ext}")


main()
