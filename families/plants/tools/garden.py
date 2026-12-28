"""Bushes where they grow, before the family's buildings, to judge size and look.

    blender -b --factory-startup -P families/plants/tools/garden.py -- --scene restaurant --out garden.png

`restaurant`: a boxwood hedge of three joined pieces and two balls before a shop front. `garden`: hydrangeas, a juniper and a
yew before a brownstone. `terrace`: potted plants in planters before the same shop front. Seen by a person on the pavement; `--season` and `--seed` as for the plants.
"""
import argparse
import os
import sys
from dataclasses import replace

# families/plants/tools/<this file> -> repository root
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from core.preview import Frame, render_preview  # noqa: E402
from core.vegetation.seasons import SEASONS  # noqa: E402
from families.buildings.build import build_building  # noqa: E402
from families.buildings.spec import BuildingSpec  # noqa: E402
from families.plants.build import build_plant  # noqa: E402
from families.plants.spec import PlantSpec  # noqa: E402
from families.plants.tools.potted import stood  # noqa: E402

# one colour seed, as the pieces of one hedge are of one green
PIECE = {"color_seed": 1, "form": "hedge", "width": 0.45, "height": 0.75, "length": 1.4}
# scene: its building, and the plants: (spec, place along the front, metres before it)
SCENES = {
    "restaurant": (BuildingSpec("storefront", 7.0, 12.0, 2, 3), [
        (PlantSpec("boxwood", 1, ends="right", **PIECE), -2.6, 1.6), (PlantSpec("boxwood", 2, ends="joined", **PIECE), -1.2, 1.6),
        (PlantSpec("boxwood", 3, ends="left", **PIECE), 0.2, 1.6),
        (PlantSpec("boxwood", 4, form="ball", width=0.7), 1.5, 1.6), (PlantSpec("boxwood", 5, form="ball", width=0.7), 2.9, 1.6)]),
    "garden": (BuildingSpec("brownstone", 6.5, 12.0, 3, 5), [
        (PlantSpec("hydrangea", 3, flower="blue"), 0.0, 0.95), (PlantSpec("hydrangea", 6, flower="white"), 1.3, 1.0),
        (PlantSpec("hydrangea", 4, flower="pink"), 2.6, 1.0), (PlantSpec("juniper", 7), 1.1, 2.3),
        (PlantSpec("yew", 5, form="cone", width=0.6), 2.7, 2.2)]),
    "terrace": (BuildingSpec("storefront", 7.0, 12.0, 2, 3), []),
}
# of the terrace: (species, its seed, the first seed of its pot, the pot's form, place along the front)
POTS = [("olive", 4, 3, "classic", -3.0), ("boston_fern", 15, 20, "urn", -2.15), ("snake_plant", 14, 6, "trough", -1.1), ("rubber_plant", 5, 2, "cylinder", 0.0),
        ("monstera", 5, 8, "tub", 0.95), ("fiddle_leaf_fig", 5, 4, "cylinder", 1.95), ("olive", 11, 3, "classic", 3.0)]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Bushes before a building")
    p.add_argument("--scene", default="restaurant", choices=list(SCENES))
    p.add_argument("--season", default="summer", choices=SEASONS)
    p.add_argument("--seed", type=int, default=0, help="added to every plant's")
    p.add_argument("--out", default="garden.png")
    args = p.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    building, plants = SCENES[args.scene]
    house = build_building(building)
    bpy.context.view_layer.update()
    front = -building.depth / 2
    objects = list(house)
    for spec, x, before in plants:
        for obj in build_plant(replace(spec, seed=spec.seed + args.seed, season=args.season)):
            obj.location = (x, front - before, 0.0)
            objects.append(obj)
    for kind, seed, pot, form, x in POTS if args.scene == "terrace" else ():
        made = stood(kind, seed + args.seed, pot, form)
        for obj in made:
            obj.location = (x, front - 1.4, obj.location.z)
        objects += made
    bpy.context.view_layer.update()
    # the plants and the ground floor behind them: the whole house would make them small in the picture
    seen = Frame([Vector((x, y, z)) for x in (-3.5, 3.5) for y in (front - 2.5, front) for z in (0.0, 2.4)], 0.0)
    render_preview(args.out, objects, width=1280, height=640, samples=24, lens=35.0, view=(0.3, -1.0, 0.0), eye_z=1.7, frame=seen)
    print(f"[nolan] wrote {args.out}")


main()
