"""Reads what the tests check in an exported GLB. Plain Python, no Blender."""
import json
import struct

# glTF componentType: (struct code, the value a normalised integer divides by)
_COMPONENT = {5126: ("f", 1.0), 5123: ("H", 65535.0), 5121: ("B", 255.0)}


def read_glb(path: str) -> tuple[dict, bytes]:
    """The glTF document and the binary chunk."""
    with open(path, "rb") as f:
        f.read(12)
        json_len, _ = struct.unpack("<II", f.read(8))
        doc = json.loads(f.read(json_len))
        bin_len, _ = struct.unpack("<II", f.read(8))
        return doc, f.read(bin_len)


def colors_by_material(path: str) -> dict[tuple[str, str], set[tuple[float, float, float]]]:
    """(mesh name, material name) -> the distinct linear RGB values in the primitive's
    COLOR_0, rounded to 3 decimals."""
    doc, blob = read_glb(path)
    out = {}
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            acc = doc["accessors"][prim["attributes"]["COLOR_0"]]
            view = doc["bufferViews"][acc["bufferView"]]
            code, top = _COMPONENT[acc["componentType"]]
            item = struct.Struct("<" + code * (4 if acc["type"] == "VEC4" else 3))
            start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
            stride = view.get("byteStride", item.size)
            out[mesh["name"], doc["materials"][prim["material"]]["name"]] = {
                tuple(round(c / top, 3) for c in item.unpack_from(blob, start + i * stride)[:3])
                for i in range(acc["count"])}
    return out
