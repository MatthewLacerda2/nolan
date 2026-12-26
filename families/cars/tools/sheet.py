"""Contact sheet: kinds x seeds on a grid in one scene, one image, to judge variety.

    blender -b --factory-startup -P families/cars/tools/sheet.py -- \
        --kinds sedan,suv --seeds 12 --view front --out out/cars/sheet.png

One row per kind (or several, with --columns), one column per seed. The views are
the directions of core/views.py: front, side, rear, above.
The picture is scaled down to fit 1280 x 720 at most.
"""
import argparse
import os
import sys

# families/cars/tools/<this file> -> repository root
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core.preview import render_preview  # noqa: E402
from core.sheet import lay_out_grid  # noqa: E402
from core.views import DEFAULT_VIEW, DIRECTIONS, ENGINES  # noqa: E402
from families.cars.build import build_car  # noqa: E402
from families.cars.kinds import KINDS  # noqa: E402
from families.cars.spec import CarSpec  # noqa: E402

MAX_SIZE = (1280, 720)      # largest picture, pixels


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Car contact sheet")
    p.add_argument("--kinds", default=",".join(KINDS),
                   help="comma-separated kinds, one row each, or one of a kind's designs as kind:design (default: all)")
    p.add_argument("--plain", action="store_true", help="everything in one grey")
    p.add_argument("--seeds", type=int, default=6, help="seeds per kind (columns)")
    p.add_argument("--first-seed", type=int, default=0)
    p.add_argument("--columns", type=int, default=0,
                   help="wrap each kind's seeds into rows this long (default: one row)")
    p.add_argument("--view", default=DEFAULT_VIEW, choices=list(DIRECTIONS))
    p.add_argument("--out", default="out/cars/sheet.png")
    p.add_argument("--px", type=int, default=260, help="picture width per column, pixels")
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--engine", default=None, choices=ENGINES,
                   help="what draws the picture (default: eevee, or cycles where it cannot run)")
    p.add_argument("--device", default=None, choices=["CPU", "GPU"],
                   help="where cycles runs (default: whichever is less busy); eevee runs on the GPU, "
                        "so CPU draws with cycles")
    args = p.parse_args(argv)
    if args.engine == "eevee" and args.device == "CPU":
        p.error("--engine eevee runs on the GPU only: drop --device CPU")
    kinds = [k.strip() for k in args.kinds.split(",") if k.strip()]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    cols = min(args.columns or args.seeds, args.seeds)
    cells = []
    for kind in kinds:
        name, _, design = kind.partition(":")
        cars = [build_car(CarSpec(name, args.first_seed + s, design=design or None)) for s in range(args.seeds)]
        cells += [cars[i:i + cols] for i in range(0, len(cars), cols)]
    view = DIRECTIONS[args.view]
    objs = lay_out_grid(cells, view)
    rows = len(cells)
    aspect = {"front": 0.62, "rear": 0.62, "side": 0.42, "above": 0.75}[args.view]
    width, height = args.px * cols, max(200, int(args.px * aspect * rows))
    fit = min(1.0, MAX_SIZE[0] / width, MAX_SIZE[1] / height)    # previews stay cheap
    width, height = int(width * fit), int(height * fit)
    used = render_preview(args.out, objs, width=width, height=height, samples=args.samples,
                          engine=args.engine, device=args.device, view=view, ortho=True, plain=args.plain)
    print(f"[nolan] wrote {args.out} (drawn with {used})")


main()
