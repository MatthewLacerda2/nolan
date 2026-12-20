"""GLB export, the JSON sidecar written next to it, and triangle counts."""
import json
import os

from collections.abc import Sequence

import bpy


def export_glb(path: str, objects: Sequence[bpy.types.Object]) -> None:
    """Write the given objects to a binary glTF file."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_vertex_color="ACTIVE")


def write_sidecar(path: str, doc: dict) -> None:
    """Write the family's plain-data summary of an asset as JSON, for the engine's
    texture program."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as f:
        json.dump(doc, f, indent=1)


def triangle_counts(objects: Sequence[bpy.types.Object]) -> dict[str, int]:
    """Triangles per object, as a game engine would see them."""
    counts = {}
    for o in objects:
        o.data.calc_loop_triangles()
        counts[o.name] = len(o.data.loop_triangles)
    return counts
