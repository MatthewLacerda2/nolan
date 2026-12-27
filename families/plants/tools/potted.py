"""Potted plants in planters, and cut flowers in vases, each sized to the other's sidecar, in a row; to judge size, fit and look.

    blender -b --factory-startup -P families/plants/tools/potted.py -- --kind monstera snake_plant --seed 3 --out potted.png

`--pot` is the first seed of the pots: each plant takes the next one it grows in. `--eye standing` looks from 1.65 m, `sitting` from
1.15 m, `close` from beside it.
"""
import argparse
import os
import sys

# families/plants/tools/<this file> -> repository root
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core.preview import render_preview  # noqa: E402
from families.plants.build import build_plant  # noqa: E402
from families.plants.potted.kinds import POTTED, Bunch  # noqa: E402
from families.plants.spec import spec_for  # noqa: E402
from families.vessels.build import build_vessel  # noqa: E402
from families.vessels.pot import plan_pot  # noqa: E402
from families.vessels.pot import pot_to_dict as told  # noqa: E402
from families.vessels.spec import VesselSpec  # noqa: E402

EYES = {"standing": 1.65, "sitting": 1.15}


def fitted(kind: str, seed: int, pot: int, form: str | None):
    """The spec of the first pot from the seed `pot` on that the species grows in, near the size it is drawn for, and the plant's."""
    species = POTTED[kind]
    for s in range(pot, pot + 500):
        vessel = VesselSpec("vase" if isinstance(species, Bunch) else "planter", s, form=form)
        opening = told(plan_pot(vessel))["opening"]
        if species.opening[0] <= opening["depth"] <= species.opening[1]:
            return vessel, spec_for(kind, seed, opening), opening["height"]
    raise SystemExit(f"no pot of seeds {pot} to {pot + 499} suits a {kind}")


def stood(kind: str, seed: int, pot: int, form: str | None = None) -> list:
    """The objects of a plant in its pot, the pot on z = 0 at the origin."""
    vessel, spec, height = fitted(kind, seed, pot, form)
    plant = build_plant(spec)
    for obj in plant:
        obj.location.z = height
    return [*build_vessel(vessel), *plant]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Plants in their pots")
    p.add_argument("--kind", nargs="+", default=list(POTTED), choices=list(POTTED))
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--pot", type=int, default=0, help="the first seed of the pots")
    p.add_argument("--pot-form", default=None)
    p.add_argument("--count", type=int, default=1, help="of each kind")
    p.add_argument("--eye", default="standing", choices=(*EYES, "close"))
    p.add_argument("--plain", action="store_true")
    p.add_argument("--out", default="potted.png")
    args = p.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects, at, last = [], 0.0, 0.0
    for kind in args.kind:
        for k in range(args.count):
            made = stood(kind, args.seed + k, args.pot + 37 * k, args.pot_form)
            bpy.context.view_layer.update()
            half = max(abs((o.matrix_world @ v.co)[0]) for o in made for v in o.data.vertices)
            at += last + half + 0.05 if objects else 0.0
            for obj in made:
                obj.location.x += at
            objects += made
            last = half
    bpy.context.view_layer.update()
    render_preview(args.out, objects, width=1280, height=640, samples=16, view=(0.35, -1.0, 0.42) if args.eye == "close" else (0.1, -1.0, 0.0),
                   eye_z=EYES.get(args.eye), plain=args.plain)
    print(f"[nolan] wrote {args.out}")


if __name__ == "__main__":
    main()
