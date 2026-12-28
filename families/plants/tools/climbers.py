"""Climbers on their walls, to judge how they look: the wall is drawn for the picture only.

    blender -b --factory-startup -P families/plants/tools/climbers.py -- --kind ivy --count 16 --plain --out ivy.png
    blender -b --factory-startup -P families/plants/tools/climbers.py -- --kind ivy --seed 3 --metre along --out metre.png
    blender -b --factory-startup -P families/plants/tools/climbers.py -- --kind boston_ivy --season autumn --building brownstone --out front.png

The first is a sheet, of seeds from `--seed` on, each on the wall it drew; `--metre` one square metre of a growth, `front` or `along`
the wall; `--building` a growth on one face of a row building, `--house` its seed, made for that building's own wall.
"""
import argparse
import math
import os
import sys

# families/plants/tools/<this file> -> repository root
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from core.materials import role_material  # noqa: E402
from core.mesh import box  # noqa: E402
from core.objects import mesh_object  # noqa: E402
from core.preview import Frame, render_preview  # noqa: E402
from core.sheet import render_sheet  # noqa: E402
from core.vegetation.seasons import SEASONS  # noqa: E402
from families.buildings.build import build_building  # noqa: E402
from families.buildings.plan import plan_building, plan_to_dict  # noqa: E402
from families.buildings.spec import BuildingSpec  # noqa: E402
from families.plants.build import build_plant  # noqa: E402
from families.plants.climbing.kinds import CLIMBERS  # noqa: E402
from families.plants.climbing.wall import Wall, wall_of  # noqa: E402
from families.plants.plan import plan_plant  # noqa: E402
from families.plants.spec import PlantSpec  # noqa: E402

HOUSES = {"brownstone": (6.5, 3), "tenement": (9.0, 5), "storefront": (9.0, 4)}       # width, m, and floors
DEPTH = 12.0
TURNS = {"front": 0.0, "right": 0.5 * math.pi, "back": math.pi, "left": -0.5 * math.pi}      # of the plant, with the face


def drawn(wall: Wall) -> list:
    """The wall as a slab behind y = 0, its openings as dark panes that stand 2 mm proud of it, and its ledges."""
    half, out = wall.width / 2, []
    for name, color, boxes in (("Wall", (0.42, 0.3, 0.24), [((-half, 0.0, 0.0), (half, 0.2, wall.height))]),
                               ("Panes", (0.05, 0.06, 0.07), [((x0, -0.002, z0), (x1, 0.1, z1)) for x0, z0, x1, z1 in wall.openings]),
                               ("Ledges", (0.5, 0.45, 0.4), [((x0, -out, z0), (x1, 0.1, z1)) for x0, z0, x1, z1, out in wall.ledges])):
        for lo, hi in boxes:
            obj = mesh_object(name, box(lo, hi, "wall"), bpy.context.scene.collection)
            material = role_material(f"Picture_{name}", 0.9, 0.0)
            material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1.0)
            for link in list(material.node_tree.links):
                if link.to_socket.name == "Base Color":
                    material.node_tree.links.remove(link)
            obj.data.materials.append(material)
            out.append(obj)
    return out


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Climbers on their walls")
    p.add_argument("--kind", default="ivy", choices=sorted(CLIMBERS))
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--count", type=int, default=1)
    p.add_argument("--season", default="summer", choices=SEASONS)
    p.add_argument("--form", default=None)
    p.add_argument("--cover", type=float, default=None)
    p.add_argument("--plain", action="store_true", help="in one grey")
    p.add_argument("--metre", default=None, choices=("front", "along"))
    p.add_argument("--building", default=None, choices=sorted(HOUSES))
    p.add_argument("--house", type=int, default=5, help="the building's seed")
    p.add_argument("--face", default="front", choices=sorted(TURNS))
    p.add_argument("--out", default="climbers.png")
    args = p.parse_args(argv)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    options = {"season": args.season, "form": args.form, "cover": args.cover}
    if args.building:
        width, floors = HOUSES[args.building]
        house = plan_building(BuildingSpec(args.building, width, DEPTH, floors, args.house))
        wall = wall_of(plan_to_dict(house), args.face)
        objects = build_building(house.spec, plan=house)
        plan = plan_plant(PlantSpec(args.kind, args.seed, wall=(wall.width, wall.height), openings=wall.openings, ledges=wall.ledges, **options))
        turn = Matrix.Rotation(TURNS[args.face], 4, "Z")
        off = DEPTH / 2 if args.face in ("front", "back") else width / 2
        for obj in build_plant(plan.spec, plan):
            obj.matrix_world = turn @ Matrix.Translation((0.0, -off, 0.0))
            objects.append(obj)
        bpy.context.view_layer.update()
        half, top = wall.width / 2, house.tiers[-1].hi[2] + 1.0
        seen = Frame([turn @ Vector((x, y, z)) for x in (-half, half) for y in (-off - 0.5, -off) for z in (0.0, top)], 0.0)
        render_preview(args.out, objects, width=720, height=1000, samples=24, lens=50.0, view=tuple(turn @ Vector((0.35, -1.0, 0.0))), eye_z=1.9,
                       frame=seen, plain=args.plain)
    elif args.metre:
        plan = plan_plant(PlantSpec(args.kind, args.seed, **options))
        objects = [*build_plant(plan.spec, plan), *drawn(plan.growth.climb.wall)]
        places = plan.growth.climb.taken
        x, z = places[len(places) // 3]         # in the older part of the growth
        z = max(z, 0.55)
        seen = Frame([Vector((x + a, b, z + c)) for a in (-0.5, 0.5) for b in (-0.2, 0.0) for c in (-0.5, 0.5)], 0.0)
        render_preview(args.out, objects, width=900, height=800, samples=24, view=(0.05, -1.0, 0.1) if args.metre == "front" else (1.0, -0.42, 0.25),
                       frame=seen, plain=args.plain)
    else:
        assets = []
        for seed in range(args.seed, args.seed + args.count):
            plan = plan_plant(PlantSpec(args.kind, seed, **options))
            assets.append([*build_plant(plan.spec, plan), *drawn(plan.growth.climb.wall)])
            print(f"[nolan] {args.kind} {seed}: {len(plan.growth.climb.taken)} places, "
                  f"{plan.growth.variants}", flush=True)
        render_sheet(args.out, assets, [str(args.seed + k) for k in range(args.count)], samples=16, plain=args.plain)
    print(f"[nolan] wrote {args.out}")


main()
