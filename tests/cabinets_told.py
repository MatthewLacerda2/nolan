"""Whether a cabinet's sidecar says what stands there: `told_problem` holds what it tells against the meshes, by the
surfaces that lines through them meet. Pure Python; tests/pure_cabinets.py runs it over the sweep.
"""
from bisect import bisect_left, bisect_right
from collections.abc import Iterable
from typing import NamedTuple

from core.mesh import Vec2, dot, face_normal
from families.cabinets.plan import Plan

NEAR = 0.0025           # what is told is rounded, and edges have bevels, m
EDGE = 0.016            # a surface is looked at so far inside its rectangle: the roundest edge of a top is 13 mm
PITCH = 0.05            # between two lines down through a piece, m
ROOM = 0.10             # with so much air over it, and so far to each side, a surface can carry something, m
SHUT = 0.03             # how far past a closed cell the boards round it go, m
BEHIND = 0.012          # what a hand meets in a gap or a hole lies so far behind the face of the front, m
IN_GAP = 0.010          # over a front that is opened by the gap over it, m


class Hit(NamedTuple):
    at: float           # along the line
    out: float          # which way the surface looks along it, 1 to -1
    part: str
    role: str


def _hits(plan: Plan, points: Iterable[Vec2], axis: int) -> dict[Vec2, list[Hit]]:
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


def told_problem(plan: Plan, told: dict) -> str | None:
    """What the sidecar `told` says that the meshes of its plan do not, or the other way round."""
    return _surface_problem(plan, told) or _front_problem(plan, told)


def _surface_problem(plan: Plan, told: dict) -> str | None:
    """Each surface told is the highest there, up to what is told to be over it; and each that can carry something is told once."""
    surfaces = [("top", told["top"] | {"clear_height": None}), *((h["cell"], h) for h in told["shelves"])]
    half, deep = plan.size[0] / 2 + PITCH, plan.size[1] / 2 + PITCH
    across, back = (range(-int(d / PITCH), int(d / PITCH) + 1) for d in (half, deep))
    odd = 0.0007            # no line runs along the edge of a board
    grid = {(i, j): (i * PITCH + odd, j * PITCH + odd) for i in across for j in back}
    ends = {name: [(x, y) for x in (h["x"][0] + EDGE, h["x"][1] - EDGE) for y in (h["y"][0] + EDGE, h["y"][1] - EDGE)] for name, h in surfaces}
    if len(ends) < len(surfaces):
        return "two surfaces of one name"
    hits = {p: [h for h in some if h.role != "handle"] for p, some in _hits(plan, [*grid.values(), *(p for some in ends.values() for p in some)], 2).items()}

    def on(h: dict, p: Vec2, by: float) -> bool:
        return h["x"][0] + by <= p[0] <= h["x"][1] - by and h["y"][0] + by <= p[1] <= h["y"][1] - by
    for name, h in surfaces:
        for p in (*ends[name], *(p for p in grid.values() if on(h, p, EDGE))):
            over = [hit for hit in hits[p] if hit.at > h["z"] + NEAR]
            if not any(abs(hit.at - h["z"]) <= NEAR and hit.out > 0.5 for hit in hits[p]):
                return f"{name}: no surface at {p}, told at {h['z']}"
            if over and (h["clear_height"] is None or over[0].at < h["z"] + h["clear_height"] - NEAR):
                return f"{name}: the {over[0].part} is over it at {p}, z = {over[0].at:.3f}"

    def free(p: Vec2) -> list[float]:
        """The heights at which something could stand there, but for what is behind a front."""
        out, boards = [], 0             # in how many boards the line is
        for a, b in zip(hits[p], (*hits[p][1:], None)):
            boards += 1 if a.out < 0 else -1
            if not boards and (b is None or b.at - a.at > ROOM) and not _shut(plan, p, a.at):
                out.append(a.at)
        return out
    levels = {key: free(p) for key, p in grid.items()}
    for (i, j), heights in levels.items():
        for z in heights:
            around = [(i + a, j + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
            if not all(any(abs(z - q) < NEAR for q in levels.get(key, ())) for key in around):
                continue                    # an edge, or too narrow to carry anything
            named = [name for name, h in surfaces if abs(h["z"] - z) <= NEAR and on(h, grid[i, j], 0.0)]
            # the strip over a post, between two bays of a shelf, is in neither
            if len(named) > 1 or not named and not any(abs(h["z"] - z) <= NEAR and on(h, grid[key], 0.0) for _, h in surfaces for key in around):
                return f"the surface at {grid[i, j]}, z = {z:.3f}, is told {len(named)} times: {named}"
    return None


def _shut(plan: Plan, p: Vec2, z: float) -> bool:
    return any(c.closed and c.x0 - SHUT < p[0] < c.x1 + SHUT and c.z0 - SHUT < z < c.z1 + SHUT and p[1] > plan.made.depths[c.name][0] - SHUT
               for c in plan.made.cells)


def _front_problem(plan: Plan, told: dict) -> str | None:
    """`y` is the foremost of a front at the middle of its width, and a hand finds a handle, a hole, a gap or a plain face where it is told to."""
    looks = []
    for f, front in zip(told["fronts"], plan.made.fronts, strict=True):
        (x0, x1), (z0, z1) = f["x"], f["z"]
        middle = (x0 + x1) / 2 + 0.0003
        face = [(middle + a, z) for a in ((0.0,) if front.bowed else (-0.012, -0.006, 0.0, 0.006, 0.012)) for z in (z0 + 0.012, (z0 + z1) / 2, z1 - 0.012)]
        looks.append((f, front, face, x0, x1, z1))
    points = [p for look in looks for p in look[2]]
    for f, _, _, x0, x1, z1 in looks:
        for x, _, z in f["pulls"]:
            aside = 0.025 if x < (x0 + x1) / 2 else -0.025
            points += [(x, z), (x, z1 + IN_GAP), (x, z1 - 0.004), (x + aside, z), (x, z - 0.025)]
    hits, handle = _hits(plan, points, 1), plan.variants.handle

    def own(front, p: Vec2) -> list[float]:
        return [h.at for h in hits[p] if h.part in {q.name for q in front.parts}]
    for f, front, face, x0, x1, z1 in looks:
        there = min((y for p in face for y in own(front, p)), default=9.0)
        if abs(there - f["y"]) > NEAR:
            return f"{f['name']}: its face is at y = {there:.3f}, told at {f['y']}"
        for x, y, z in f["pulls"]:
            first, aside = hits[x, z][0] if hits[x, z] else None, 0.025 if x < (x0 + x1) / 2 else -0.025
            if first is None:
                return f"{f['name']}: nothing is at its pull {(x, y, z)}"
            if handle == "channel" and front.look != "glass":
                right = z == z1 and hits[x, z1 + IN_GAP][0].at > y + BEHIND and bool(own(front, (x, z1 - 0.004)))
            elif handle == "cutout":
                right = first.at > y + BEHIND and bool(own(front, (x, z - 0.025) if front.drawer else (x + aside, z)))
            elif handle in ("channel", "none"):
                right = first.part in {q.name for q in front.parts} and abs(first.at - y) <= NEAR
            else:
                grip = [h.at for h in hits[x, z] if h.role == "handle"]
                right = first.role == "handle" and grip[0] - NEAR <= y <= grip[-1] + NEAR
            if not right:
                return f"{f['name']}: its pull {(x, y, z)} is not on its {handle}: the {first.part} is there, at y = {first.at:.3f}"
    return None
