"""Whether the sidecar of a desk or a coffee table says what stands there: `told_problem` holds what it tells against the meshes, by
the surfaces that lines through them meet. Pure Python; tests/pure_tables.py runs it over the sweep.
"""
from bisect import bisect_left, bisect_right
from collections.abc import Iterable
from typing import NamedTuple

from core.mesh import Vec2, dot, face_normal

NEAR = 0.0025           # what is told is rounded, and edges have bevels, m
EDGE = 0.030            # a surface is looked at so far inside its rectangle
BEHIND = 0.012          # what a hand meets in a hole lies so far behind the face of the front, m


class Hit(NamedTuple):
    at: float           # along the line
    out: float          # which way the surface looks along it, 1 to -1
    part: str
    role: str


def hits_of(plan, points: Iterable[Vec2], axis: int) -> dict[Vec2, list[Hit]]:
    """What a line along `axis` through each point meets, in order. A point is given in the two other axes."""
    one, two = (k for k in range(3) if k != axis)
    points = sorted(set(points))
    firsts, found = [p[0] for p in points], {p: [] for p in points}
    for part in plan.parts:
        for mesh in plan.solids[part.name]:
            for face in mesh.faces:
                corners = [mesh.verts[i] for i in face]
                us, vs = [c[one] for c in corners], [c[two] for c in corners]
                low, high = min(vs), max(vs)
                near = [p for p in points[bisect_left(firsts, min(us)):bisect_right(firsts, max(us))] if low <= p[1] <= high]
                if not near:
                    continue
                n = face_normal(mesh, face)
                long = dot(n, n) ** 0.5
                if abs(n[axis]) < 1e-6 * long:
                    continue
                for p in near:
                    inside = False
                    for u0, v0, u1, v1 in zip(us, vs, (*us[1:], us[0]), (*vs[1:], vs[0])):
                        if (v0 > p[1]) != (v1 > p[1]) and p[0] < u0 + (u1 - u0) * (p[1] - v0) / (v1 - v0):
                            inside = not inside
                    if inside:
                        at = corners[0][axis] - (n[one] * (p[0] - us[0]) + n[two] * (p[1] - vs[0])) / n[axis]
                        found[p].append(Hit(at, n[axis] / long, part.name, part.role))
    return {p: sorted(hits) for p, hits in found.items()}


def told_problem(plan, told: dict) -> str | None:
    """What the sidecar `told` says that the meshes of its plan do not."""
    return _surface_problem(plan, told) or _front_problem(plan, told)


def _spots(span_x: list[float], span_y: list[float]) -> list[Vec2]:
    """Nine places over a rectangle, a hair off its middle lines, where boards meet."""
    across, back = ([low + EDGE + (high - low - 2 * EDGE) * k / 2 for k in range(3)] for low, high in (span_x, span_y))
    return [(x + 0.0007, y + 0.0009) for x in across for y in back]


def _surface_problem(plan, told: dict) -> str | None:
    """Each surface told is the highest there, up to what is told to be over it."""
    surfaces = [*((f"top {n}", h) for n, h in enumerate(told["free"])), *((h["cell"], h) for h in told["shelves"])]
    if told.get("low_table"):
        low = told["low_table"]
        (x, y), side = low["position"], 0.1 * low["width"]
        surfaces.append(("low table", {"x": [x - side, x + side], "y": [y - side, y + side], "z": low["height"], "clear_height": 0.0}))
    places = {name: _spots(h["x"], h["y"]) for name, h in surfaces}
    if len(places) < len(surfaces):
        return "two surfaces of one name"
    # nothing stands on a handle or on the rim of a hole for cables
    hits = {p: [h for h in some if h.role != "handle" and not h.part.startswith(("rim", "hole"))]
            for p, some in hits_of(plan, (p for some in places.values() for p in some), 2).items()}
    for name, h in surfaces:
        for p in places[name]:
            # a line may run between two boards of a top, and then meets none of them
            if not any(abs(hit.at - h["z"]) <= NEAR and hit.out > 0.5 for hit in hits[p]) and plan.variants.top == "slab":
                return f"{name}: no surface at {p}, told at {h['z']}"
            over, clear = [hit for hit in hits[p] if hit.at > h["z"] + NEAR], h.get("clear_height")
            if over and (clear is None or over[0].at < h["z"] + clear - NEAR):
                return f"{name}: the {over[0].part} is over it at {p}, z = {over[0].at:.3f}"
    return None


def _front_problem(plan, told: dict) -> str | None:
    """`y` is the foremost of a front at the middle of its width, and a hand finds a handle, a hole or a plain face where it is told to."""
    fronts, points = told["fronts"], []
    if [f["name"] for f in fronts] != [p.name for p in plan.made.fronts]:
        return "its drawers are not those told"
    for f in fronts:
        (x0, x1), (z0, z1) = f["x"], f["z"]
        points += [((x0 + x1) / 2 + 0.0003, z) for z in (z0 + 0.006, z1 - 0.006)]
        points += [(x, z) for x, _, z in f["pulls"]] + [(x, z - 0.025) for x, _, z in f["pulls"]]
    hits, handle = hits_of(plan, points, 1), plan.variants.handle
    for f, front in zip(fronts, plan.made.fronts):
        own, (x0, x1), (z0, z1) = {p.name for p in front.parts}, f["x"], f["z"]
        there = [h.at for z in (z0 + 0.006, z1 - 0.006) for h in hits[(x0 + x1) / 2 + 0.0003, z] if h.part in own]
        if not there or abs(min(there) - f["y"]) > NEAR:
            return f"{f['name']}: its face is at {min(there, default=None)}, told at {f['y']}"
        for x, y, z in f["pulls"]:
            first = hits[x, z][0]
            if handle == "cutout":
                right = first.at > y + BEHIND and any(h.part in own for h in hits[x, z - 0.025])
            elif handle == "none":
                right = first.part in own and abs(first.at - y) <= NEAR
            else:
                grip = [h.at for h in hits[x, z] if h.role == "handle"]
                right = first.role == "handle" and grip[0] - NEAR <= y <= grip[-1] + NEAR
            if not right:
                return f"{f['name']}: its pull {(x, y, z)} is not on its {handle}: the {first.part} is there, at y = {first.at:.3f}"
    return None
