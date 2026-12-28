"""City Gen add-on: the buildings family as a panel in Blender's 3D Viewport sidebar.

A single file: symlink it into Blender's add-ons folder. It finds the Nolan
repository through the symlink and imports the family and core from there.
"""

bl_info = {
    "name": "City Gen",
    "author": "city-gen contributors",
    "version": (0, 1, 0),
    "blender": (5, 2, 0),
    "location": "View3D > Sidebar > City Gen",
    "description": "Procedural NYC-style buildings for game assets",
    "category": "Add Mesh",
}

import os
import sys

# families/buildings/addon.py -> repository root, three levels up from the real file
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import bpy  # noqa: E402
from bpy.props import (EnumProperty, FloatProperty, IntProperty, PointerProperty,  # noqa: E402
                       StringProperty)
from bpy.types import Operator, Panel, PropertyGroup  # noqa: E402

from core.export import export_glb  # noqa: E402
from families.buildings import build  # noqa: E402
from families.buildings.spec import BuildingSpec  # noqa: E402
from families.buildings.styles import STYLES  # noqa: E402


LEVEL_ITEMS = [("default", "Default", "The archetype's default for this face"),
               ("full", "Full", "Openings, frames, trim, cornice, entrance"),
               ("plain", "Plain", "Openings with a sill only"),
               ("blank", "Blank", "A flat wall")]


def _level(value: str) -> str | None:
    return None if value == "default" else value


def _typical_lot(settings, _context) -> None:
    """Picking an archetype fills in the size it typically has."""
    settings.width, settings.depth, settings.floors = STYLES[settings.archetype].typical_lot


class CityGenSettings(PropertyGroup):
    archetype: EnumProperty(
        name="Archetype",
        items=[(k, s.label, s.description) for k, s in STYLES.items()],
        default="brownstone",
        update=_typical_lot,
    )
    width: FloatProperty(name="Width", default=STYLES["brownstone"].typical_lot[0], min=4.0, max=90.0, unit="LENGTH",
                         description="Frontage; the archetype sets the largest allowed")
    depth: FloatProperty(name="Depth", default=STYLES["brownstone"].typical_lot[1], min=6.0, max=80.0, unit="LENGTH")
    floors: IntProperty(name="Floors", default=STYLES["brownstone"].typical_lot[2], min=1, max=60,
                        description="Storeys; the archetype sets the largest allowed")
    seed: IntProperty(name="Seed", default=0, min=0)
    color_seed: IntProperty(name="Colour seed", default=-1, min=-1,
                            description="Palette only; -1 follows the seed")
    front: EnumProperty(name="Front", items=LEVEL_ITEMS, default="default")
    back: EnumProperty(name="Back", items=LEVEL_ITEMS, default="default")
    left: EnumProperty(name="Left", items=LEVEL_ITEMS, default="default")
    right: EnumProperty(name="Right", items=LEVEL_ITEMS, default="default")
    export_path: StringProperty(name="GLB path", subtype="FILE_PATH", default="//citygen.glb")


class CITYGEN_OT_generate(Operator):
    bl_idname = "citygen.generate"
    bl_label = "Generate Building"
    bl_description = "Build a new building from the current settings"

    def execute(self, context):
        s = context.scene.city_gen
        try:
            spec = BuildingSpec(
                archetype=s.archetype, width=s.width, depth=s.depth,
                floors=s.floors, seed=s.seed,
                front=_level(s.front), back=_level(s.back), left=_level(s.left),
                right=_level(s.right),
                color_seed=None if s.color_seed < 0 else s.color_seed,
            )
            build.build_building(spec)
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        return {"FINISHED"}


class CITYGEN_OT_export(Operator):
    bl_idname = "citygen.export_glb"
    bl_label = "Export GLB"
    bl_description = "Export all City Gen building objects in the scene to a GLB file"

    def execute(self, context):
        objs = [o for o in context.scene.objects if o.type == "MESH" and o.get(build.TAG)]
        if not objs:
            self.report({"WARNING"}, "No City Gen objects to export")
            return {"CANCELLED"}
        path = bpy.path.abspath(context.scene.city_gen.export_path)
        export_glb(path, objs)
        self.report({"INFO"}, f"Wrote {path}")
        return {"FINISHED"}


class CITYGEN_PT_panel(Panel):
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "City Gen"
    bl_label = "City Gen"

    def draw(self, context):
        s = context.scene.city_gen
        layout = self.layout
        layout.prop(s, "archetype")
        col = layout.column(align=True)
        col.prop(s, "width")
        col.prop(s, "depth")
        col.prop(s, "floors")
        col.prop(s, "seed")
        col.prop(s, "color_seed")
        col = layout.column(align=True)
        col.label(text="Face levels")
        for face in ("front", "back", "left", "right"):
            col.prop(s, face)
        layout.operator(CITYGEN_OT_generate.bl_idname, icon="HOME")
        layout.separator()
        layout.prop(s, "export_path")
        layout.operator(CITYGEN_OT_export.bl_idname, icon="EXPORT")


_classes = (CityGenSettings, CITYGEN_OT_generate, CITYGEN_OT_export, CITYGEN_PT_panel)


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.city_gen = PointerProperty(type=CityGenSettings)


def unregister():
    del bpy.types.Scene.city_gen
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
