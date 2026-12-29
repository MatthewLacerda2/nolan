"""Turns a plant Plan into Blender objects. The only module of the family that needs bpy.

An object per material role, each with its origin at the plant's foot, those it has: `Stems` (`Plant_stem`), `Leaves`
(`Plant_leaves`) and `Flowers` (`Plant_flowers`), whose pieces are single sheets, so double-sided, and `Soil` (`Plant_soil`).
"""
import bpy

from core.materials import role_material
from core.objects import stamp
from core.vegetation.objects import painted

from .plan import Plan, plan_plant
from .spec import PlantSpec

PREFIX: str = "Plant_"
SURFACES: dict[str, tuple[float, bool]] = {"leaves": (0.5, True), "flowers": (0.7, True), "soil": (0.95, False)}      # roughness, double-sided
TAG: str = "plant_gen"          # custom property set on every generated object


def build_plant(spec: PlantSpec, plan: Plan | None = None,
                collection: bpy.types.Collection | None = None, level: int = 0) -> list[bpy.types.Object]:
    """Build the plant at a level of detail into `collection` (the scene's by default). Returns its objects."""
    plan = plan or plan_plant(spec)
    collection = collection or bpy.context.scene.collection
    objects = []
    if plan.growth.branches:
        mesh, colors, blended = plan.wood(level)
        objects.append(painted("Stems", mesh, colors, role_material(f"{PREFIX}stem", 0.85, 0.0), collection, blended))
    for role, (mesh, colors) in plan.parts_at(level).items():
        rough, both = SURFACES[role]
        objects.append(painted(role.capitalize(), mesh, colors, role_material(f"{PREFIX}{role}", rough, 0.0, double_sided=both), collection))
    for obj in objects:
        stamp(obj, TAG, kind=spec.kind, seed=spec.seed)
    return objects
