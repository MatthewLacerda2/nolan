"""Contact sheet: kinds x seeds on a grid in one scene, one image, to judge variety.

    blender -b --factory-startup -P families/cars/tools/sheet.py -- \
        --kinds sedan,suv --seeds 12 --view front --out out/cars/sheet.png

One row per kind (or several, with --columns), one column per seed. Views: front
(front three-quarter), side (the car's left side), rear (rear three-quarter), top.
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
from families.cars.build import build_car  # noqa: E402
from families.cars.kinds import KINDS  # noqa: E402
from families.cars.spec import CarSpec  # noqa: E402

VIEWS: dict[str, tuple[float, float, float]] = {
    "front": (0.8, -1.0, 0.45),
    "side": (1.0, 0.0, 0.12),
    "rear": (0.8, 1.0, 0.45),
    "top": (0.25, -0.35, 1.0),
}
MAX_SIZE = (1280, 720)      # largest picture, pixels


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Car contact sheet")
    p.add_argument("--kinds", default=",".join(KINDS),
                   help="comma-separated kinds, one row each (default: all)")
    p.add_argument("--seeds", type=int, default=6, help="seeds per kind (columns)")
    p.add_argument("--first-seed", type=int, default=0)
    p.add_argument("--columns", type=int, default=0,
                   help="wrap each kind's seeds into rows this long (default: one row)")
    p.add_argument("--view", default="front", choices=sorted(VIEWS))
    p.add_argument("--out", default="out/cars/sheet.png")
    p.add_argument("--px", type=int, default=260, help="picture width per column, pixels")
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--device", default=None, choices=["CPU", "GPU"])
    args = p.parse_args(argv)
    kinds = [k.strip() for k in args.kinds.split(",") if k.strip()]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    cols = min(args.columns or args.seeds, args.seeds)
    cells = []
    for kind in kinds:
        cars = [build_car(CarSpec(kind, args.first_seed + s)) for s in range(args.seeds)]
        cells += [cars[i:i + cols] for i in range(0, len(cars), cols)]
    view = VIEWS[args.view]
    objs = lay_out_grid(cells, view)
    rows = len(cells)
    aspect = {"front": 0.62, "rear": 0.62, "side": 0.42, "top": 0.75}[args.view]
    width, height = args.px * cols, max(200, int(args.px * aspect * rows))
    fit = min(1.0, MAX_SIZE[0] / width, MAX_SIZE[1] / height)    # previews stay cheap
    width, height = int(width * fit), int(height * fit)
    render_preview(args.out, objs, width=width, height=height, samples=args.samples,
                   device=args.device, view=view, ortho=True, ground_size=400.0)
    print(f"[nolan] wrote {args.out}")


main()
