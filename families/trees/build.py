"""Turns a tree Plan into Blender objects. The only module of the family that needs bpy.

Two objects, one per material role: `Bark` (`Tree_bark`), and `Leaves` (`Tree_leaves`) on a tree
that has them, a palm's fronds and its fruit. Both have their origin at the trunk's foot. A leaf is a single sheet seen from both
sides, so its material is double-sided.
"""
import bpy

from core.materials import role_material
from core.objects import stamp
from core.vegetation.objects import painted

from .palms.plan import Plan as PalmPlan
from .palms.spec import PalmSpec
from .plan import Plan
from .recipes import recipe_of
from .spec import TreeSpec

PREFIX: str = "Tree_"
TAG: str = "tree_gen"           # custom property set on every generated object


def build_tree(spec: TreeSpec | PalmSpec, plan: Plan | PalmPlan | None = None,
               collection: bpy.types.Collection | None = None, level: int = 0) -> list[bpy.types.Object]:
    """Build the tree at a level of detail into `collection` (the scene's by default). Returns its objects."""
    plan = plan or recipe_of(spec.kind).plan(spec)
    collection = collection or bpy.context.scene.collection
    mesh, colors, blended = plan.wood(level)
    objects = [painted("Bark", mesh, colors, role_material(f"{PREFIX}bark", 0.85, 0.0), collection, blended)]
    if plan.leaves:
        leaves = role_material(f"{PREFIX}leaves", 0.55, 0.0, double_sided=True)
        objects.append(painted("Leaves", *plan.foliage(level), leaves, collection))
    for obj in objects:
        stamp(obj, TAG, kind=spec.kind, seed=spec.seed)
    return objects
