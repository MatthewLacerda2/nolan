"""One contact sheet of several species, to see whether each is told by its outline.

    blender -b --factory-startup -P families/trees/tools/species.py -- --out species.png

Every species in turn, `--each` trees of it from `--seed` on, eight to a row at one scale, in grey;
`--colour` paints them, `--site park` and `--season autumn|winter` give those trees, `--species` picks some of them: the branching
ones by default, as a palm has no other season or site.
"""
import argparse
import os
import sys

# families/trees/tools/<this file> -> repository root
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core.sheet import render_sheet  # noqa: E402
from core.vegetation.seasons import SEASONS  # noqa: E402
from core.views import DIRECTIONS  # noqa: E402
from families.trees.build import build_tree  # noqa: E402
from families.trees.kinds import KINDS, RECIPES, SITES  # noqa: E402
from families.trees.recipes import spec_of  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="A sheet of several species of tree")
    p.add_argument("--species", nargs="+", default=list(KINDS), choices=list(RECIPES))
    p.add_argument("--each", type=int, default=4)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--site", default="street", choices=SITES)
    p.add_argument("--season", default="summer", choices=SEASONS)
    p.add_argument("--colour", action="store_true")
    p.add_argument("--view", default="side", choices=list(DIRECTIONS))
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--out", default="species.png")
    args = p.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    trees, labels = [], []
    for kind in args.species:
        for seed in range(args.seed, args.seed + args.each):
            trees.append(build_tree(spec_of(kind, seed, site=args.site, season=args.season)))
            labels.append(f"{kind} {seed}")
    render_sheet(args.out, trees, labels, view=args.view, samples=args.samples, plain=not args.colour)
    print(f"[nolan] wrote {args.out}")


main()
