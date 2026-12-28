"""Turns a plant Plan into Blender objects. The only module of the family that needs bpy.

An object per material role, each with its origin at the plant's foot: `Stems` (`Plant_stem`), and, where it has them,
`Leaves` (`Plant_leaves`) and `Flowers` (`Plant_flowers`), whose pieces are single sheets, so double-sided.
"""
import bpy

from core.materials import role_material
from core.objects import stamp
from core.vegetation.objects import painted

from .plan import Plan, plan_plant
from .spec import PlantSpec

PREFIX: str = "Plant_"
TAG: str = "plant_gen"          # custom property set on every generated object


def build_plant(spec: PlantSpec, plan: Plan | None = None,
                collection: bpy.types.Collection | None = None) -> list[bpy.types.Object]:
    """Build the plant into `collection` (the scene's by default). Returns its objects."""
    plan = plan or plan_plant(spec)
    collection = collection or bpy.context.scene.collection
    mesh, colors, blended = plan.wood()
    objects = [painted("Stems", mesh, colors, role_material(f"{PREFIX}stem", 0.85, 0.0), collection, blended)]
    if plan.growth.foliage:
        leaves = role_material(f"{PREFIX}leaves", 0.5, 0.0, double_sided=True)
        objects.append(painted("Leaves", *plan.leaves(), leaves, collection))
    if plan.growth.heads or plan.growth.climb and plan.growth.climb.bracts:
        petals = role_material(f"{PREFIX}flowers", 0.7, 0.0, double_sided=True)
        objects.append(painted("Flowers", *plan.flowers(), petals, collection))
    for obj in objects:
        stamp(obj, TAG, kind=spec.kind, seed=spec.seed)
    return objects
