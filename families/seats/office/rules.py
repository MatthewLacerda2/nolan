"""The rules an office chair's plan keeps: `office_problem` gives the first one it breaks. Pure Python; what any piece of
furniture keeps is in core/furniture/rules.py."""
import math
from collections.abc import Iterator

from core.furniture.rules import LEVEL, crossing_problem, fold_problem, ground_problem, hull, joint_problem, tip_problem, twist_problem
from core.furniture.soft_solids import soft_mesh
from core.furniture.solids import part_mesh
from core.mesh import FULL, Mesh, Vec2, Vec3, bounds, lerp
from core.rules import Problem, Range, depth_inside

from ..kinds import GRAVITY
from .base import ARMS, HOLD
from .bent import BentQuilt, BentSoft
from .kinds import DOWN, EDGE, MARGIN, OUT, SPANS
from .plan import STANDS, OfficePlan

KIND = "office"
PERSON = 80.0               # kg
APART = 0.002               # the least from what moves to what stands under it, m
RING = 0.002                # how wide the rings round the axis are in which the two are compared, m
FLOOR = 0.015               # the least from the column's foot to the floor, m
STABLE = 0.195              # the least from the axis to the line between two feet, however its castors point, m


def office_problem(plan: OfficePlan) -> Problem | None:
    parts = plan.parts
    unbent = [p.flat if isinstance(p, (BentSoft, BentQuilt)) else p for p in parts]
    return (twist_problem(parts) or fold_problem(unbent, lambda p: soft_mesh(p, FULL)[0] if isinstance(p, (BentSoft, BentQuilt)) else part_mesh(p)[0])
            or joint_problem(parts, KIND) or crossing_problem(parts) or ground_problem(parts, plan.solids) or _feet_problem(plan) or _travel_problem(plan)
            or _tip_problem(plan) or _span_problem(plan))


def _feet_problem(plan: OfficePlan) -> Problem | None:
    """A castor or a glide that is off the floor."""
    for name, meshes in plan.solids.items():
        if "wheel" in name or name.startswith("foot ") and name != "foot ring":
            low = bounds(meshes)[0][2]
            if abs(low) > 10 * LEVEL:
                return Problem(name, "off the ground", f"its lowest point is at z = {low:.5f}")
    return None


def standing_on(plan: OfficePlan) -> list[Vec2]:
    """The outline of its feet at the worst its castors can point: each inward."""
    arms = [p.path[-1] for p in plan.parts if p.name.startswith("base arm")]
    if len(arms) != ARMS:
        return []
    reach = plan.sizes.reach - plan.sizes.trail
    return hull([(x * reach / math.hypot(x, y), y * reach / math.hypot(x, y)) for x, y, _ in arms])


def _travel_problem(plan: OfficePlan) -> Problem | None:
    """What goes wrong between the lowest and the highest the seat goes, whichever way it is turned: the rod leaves its column, or something that moves
    meets something that stands."""
    by_name, half = {p.name: p for p in plan.parts}, plan.sizes.travel / 2
    rod, column = by_name.get("rod"), by_name.get("column")
    if rod is None or column is None:
        return Problem(KIND, "nothing carries the seat", "it has no rod in a column")
    head = column.path[-1][2]
    held = head - (rod.path[0][2] + half)
    if column.path[0][2] < FLOOR:
        return Problem("column", "too near the floor", f"its foot is {column.path[0][2] * 1000:.0f} mm over it, not {FLOOR * 1000:.0f}")
    if held < HOLD:
        return Problem("rod", "too short", f"{held * 1000:.0f} mm of it in the column with the seat at its highest, not {HOLD * 1000:.0f}")
    lowered = ((x, y, z - half) for x, y, z in rod.samples)
    out = max((-column.depth(p) for p in lowered if p[2] < head), default=0.0)
    if out > 0.0:
        return Problem("rod", "too long", f"{out * 1000:.1f} mm out of the column with the seat at its lowest")
    # Of all else, what moves has to be over what stands at every distance from the axis, at its lowest: then neither a turn nor a rise makes them meet.
    # The rod is held above: all of it that is under the column's head is in the column.
    moving = [(p.name, tri) for p in plan.parts if p.role not in STANDS and p.name != "rod" for tri in _triangles(plan.solids[p.name], -half)]
    standing = [(p.name, tri) for p in plan.parts if p.role in STANDS for tri in _triangles(plan.solids[p.name])]
    peak = max(v[2] for _, tri in standing for v in tri) + APART
    low = _by_ring([(name, tri) for name, tri in moving if min(v[2] for v in tri) < peak], -1)
    if low:
        floor = min(z for z, _ in low.values()) - APART
        high = _by_ring([(name, tri) for name, tri in standing if max(v[2] for v in tri) > floor], 1)
        for ring, (z, name) in sorted(low.items()):
            if ring in high and z - high[ring][0] < APART:
                return Problem(name, "meets what stands", f"it is {(z - high[ring][0]) * 1000:.0f} mm over the {high[ring][1]}, {ring * RING * 1000:.0f} mm from the axis, with the seat at its lowest and turned")
    return None


Triangle = tuple[Vec3, Vec3, Vec3]


def _triangles(meshes: list[Mesh], up: float = 0.0) -> Iterator[Triangle]:
    """Those of some meshes, moved up."""
    for m in meshes:
        verts = [(x, y, z + up) for x, y, z in m.verts]
        for f in m.faces:
            for i, j in zip(f[1:-1], f[2:]):
                yield verts[f[0]], verts[i], verts[j]


def _by_ring(faces: list[tuple[str, Triangle]], way: int) -> dict[int, tuple[float, str]]:
    """For each ring round the axis, how high (`way` 1) or how low (-1) some triangles reach in it, and the part whose that is."""
    out: dict[int, tuple[float, str]] = {}
    while faces:
        name, tri = faces.pop()
        far, k = max((math.dist(tri[k][:2], tri[k - 1][:2]), k) for k in range(3))
        if far > 2 * RING:          # halved until it is small
            a, b, c = tri[k], tri[k - 1], tri[k - 2]
            faces += [(name, (a, lerp(a, b, 0.5), c)), (name, (lerp(a, b, 0.5), b, c))]
            continue
        z, reach = max(way * v[2] for v in tri), [math.hypot(v[0], v[1]) for v in tri]
        for ring in range(int(min(reach) / RING), int(max(reach) / RING) + 1):
            if ring not in out or z > way * out[ring][0]:
                out[ring] = (way * z, name)
    return out


def loads(plan: OfficePlan) -> list[tuple[float, float, float, str]]:
    """(x, y, kg, how) of where someone bears on the floor, the seat at its highest: on each edge of it, with a push outward, and leaning back."""
    d, push = plan.dims, OUT / (DOWN * GRAVITY) * plan.seat_range[1]
    x, front = d.seat_width / 2 - EDGE + push, plan.sizes.depth / 2 - EDGE + push
    return [(0.0, 0.0, PERSON, "upright"), (0.0, -front, DOWN, "on its front edge"), (x, 0.0, DOWN, "on its right edge"), (-x, 0.0, DOWN, "on its left edge"),
            (0.0, plan.sizes.depth / 2 - EDGE + push, DOWN, "leaning back")]


def _tip_problem(plan: OfficePlan) -> Problem | None:
    on, (weight, x, y) = standing_on(plan), plan.weight
    if len(on) < 3:
        return Problem(KIND, "tips over", "its base has not five arms")
    stable = depth_inside((0.0, 0.0), on)
    if stable < STABLE:
        return Problem(KIND, "tips over", f"its feet are {stable * 1000:.0f} mm from its axis, not {STABLE * 1000:.0f}")
    problem = tip_problem(KIND, on, (x, y), MARGIN, "its weight falls")
    for sx, sy, kg, how in loads(plan):
        both = ((x * weight + sx * kg) / (weight + kg), (y * weight + sy * kg) / (weight + kg))
        problem = problem or tip_problem(KIND, on, both, MARGIN, f"with a person {how},")
    return problem


def found(plan: OfficePlan) -> dict[str, float]:
    """Its measures, by the names of its type's spans."""
    d = plan.dims
    out = {"seat height": d.seat_height, "seat depth": d.seat_depth, "seat width": d.seat_width, "height": d.height, "width over all": d.width, "depth over all": d.depth}
    if d.arm_height is not None:
        out["arm height"] = d.arm_height
    if plan.variants.footring:
        out["footrest under the seat"] = d.seat_height - (d.footrest_height or 0.0)
    return out


def spans(plan: OfficePlan) -> dict[str, Range]:
    """The measured sizes a plan is held to."""
    held = SPANS[plan.variants.type]
    return held if plan.variants.arms != "none" else {k: v for k, v in held.items() if k != "arm height"}


def _span_problem(plan: OfficePlan) -> Problem | None:
    have = found(plan)
    for name, (lo, hi) in spans(plan).items():
        if not lo <= have[name] <= hi:
            return Problem(KIND, "unlike a measured one", f"its {name} is {have[name]:.3f}, not {lo} to {hi}")
    return None


def size_ranges(plan: OfficePlan) -> tuple[Range, Range, Range]:
    held = SPANS[plan.variants.type]
    return held["width over all"], held["depth over all"], held["height"]
