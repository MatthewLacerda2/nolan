"""The rules of a roof, for the styles that furnish one, and of the blank side walls under it."""
from core.rules import Problem, bound, box_of, boxes_meet, unheld

from ..roof.bulkhead import landing
from ..roof.place import GAP, TALL, WALK_UP, kinds_on, tall_back
from ..side_wall import CORNER, LOWEST, OLD_LENGTH, OLD_STOREYS, RELIEF
from .lot import EPS, projection

MOST_OFF = 30               # of 255, in a channel, between a wall and the trace on it
KINDS = ("tank", "lift_bulkhead", "stair_bulkhead", "chimney", "skylight", "hatch", "unit", "duct", "pipe")
WALL_PARTS = ("side_parapet", "side_coping")
CLEAR = 0.1                 # between a part and whatever else stands over the roof, m
TOUCH = 0.012
JOINED = {"unit", "duct"}   # one part of the plant leads into the other
FEWEST = 2                  # kinds of part on a row building's roof


def roof_problem(plan):
    """The first rule the roof of a row building or a deco tower breaks, or None."""
    pieces = {}
    for solid in plan.solids:
        if solid.tag != "old_neighbour":
            pieces.setdefault(solid.tag, []).append(box_of(solid.mesh.verts))
    if (said := set(kinds_on(plan.rooftop))) != (built := set(pieces)):
        return Problem("rooftop", "the sidecar does not list what was built", f"it has {sorted(said)}, not {sorted(built)}")
    if not plan.rooftop:
        return None
    base = max(plan.tiers, key=lambda t: t.hi[2])
    return (_listed_problem(plan, pieces) or _place_problem(plan, base) or _clear_problem(plan, base)
            or _landing_problem(plan, base)
            or _which_problem(plan))


def _listed_problem(plan, pieces):
    """A part whose pieces do not measure what the sidecar says or do not hold together, or None."""
    for kind, boxes in pieces.items():
        parts, count = [p.box for p in plan.rooftop if p.kind == kind], 0
        for box in parts:
            own = [b for b in boxes if boxes_meet(b, box, -2e-3) and _within(b, box)]
            count += len(own)
            if not own or any(abs(a - b) > 1e-3 for one, two in zip(bound(own), box) for a, b in zip(one, two)):
                return Problem(kind, "is not what the sidecar says it covers", f"{box}")
            floor = (*box[0][:2], box[0][2] - 1.0), (*box[1][:2], box[0][2])
            if loose := unheld([floor], own, -TOUCH):
                return Problem(kind, "is held by nothing", f"a piece at {loose[0]}")
        if count != len(boxes):
            return Problem(kind, "is not what the sidecar says it covers", f"{len(boxes)} pieces, {count} listed")
    return None


def _within(inner, outer):
    return all(a >= b - 1e-3 for a, b in zip(inner[0], outer[0])) and all(a <= b + 1e-3 for a, b in zip(inner[1], outer[1]))


def _place_problem(plan, base):
    """A part off the roof, too near another or, if it is tall, to the street; or None."""
    top, back = base.hi[2], base.lo[1] + tall_back(base.hi[1] - base.lo[1])
    for i, part in enumerate(plan.rooftop):
        lo, hi = part.box
        if abs(lo[2] - top) > 1e-3 or any(a < b - 1e-3 for a, b in zip(lo[:2], base.lo)) or any(
                a > b + 1e-3 for a, b in zip(hi[:2], base.hi)):
            return Problem(part.kind, "does not stand on the roof", f"{lo} {hi}, the roof is {base.lo} {base.hi}")
        if part.size[2] > TALL and lo[1] < back - 1e-3:
            return Problem(part.kind, "stands too near the street", f"{lo} {hi}, the front is at {base.lo[1]:.2f}")
        for other in plan.rooftop[:i]:
            if {part.kind, other.kind} != JOINED and _near(part.box, other.box, GAP - 2e-3):
                return Problem(part.kind, "too near another part", f"{part} and {other}")
    return None


def _near(a, b, by):
    """Whether two parts are nearer than `by` seen from above."""
    return all(a[0][i] < b[1][i] + by and b[0][i] < a[1][i] + by for i in (0, 1))


def _over(plan, top):
    """(tag, box) of the parapets, cornices and whatever else of the walls reaches over the roof."""
    return [*((b.tag, (b.lo, b.hi)) for b in plan.parts if b.hi[2] > top + EPS),
            *((q.tag, box_of(q.pts)) for q in plan.quads if max(p[2] for p in q.pts) > top + EPS)]


def _clear_problem(plan, base):
    """A part in a parapet or a cornice, or against its inside; or None. A chimney may stand in a side wall."""
    top = base.hi[2]
    over = _over(plan, top)
    for part in plan.rooftop:
        for tag, box in over:
            by = EPS if part.kind == "chimney" and tag in WALL_PARTS else -CLEAR
            if boxes_meet(part.box, box, by):
                return Problem(part.kind, "is not clear of the parapet", f"{part} by the {tag} {box}")
    return None


def _landing_problem(plan, base):
    """A bulkhead's door with something in the way of who comes out, or None."""
    top = base.hi[2]
    over = [*_over(plan, top), *((p.kind, p.box) for p in plan.rooftop)]
    for part in plan.rooftop:
        if not part.kind.endswith("_bulkhead"):
            continue
        own = [s.mesh for s in plan.solids if s.tag == part.kind and boxes_meet(box_of(s.mesh.verts), part.box, -2e-3)]
        ground = landing(own)
        if ground is None:
            return Problem(part.kind, "has no door", f"{part}")
        x0, x1, y0, y1 = ground
        box = (x0 + 2e-3, y0 + 2e-3, top), (x1 - 2e-3, y1 - 2e-3, top + 2.0)
        if x0 < base.lo[0] or y0 < base.lo[1] or x1 > base.hi[0] or y1 > base.hi[1]:
            return Problem(part.kind, "its door opens over the edge", f"{part}")
        if hit := next((tag for tag, other in over if boxes_meet(box, other, EPS)), None):
            return Problem(part.kind, "has no landing before its door", f"a {hit} is in the way of {part}")
    return None


def _which_problem(plan):
    """Parts that a building of its height does not have, or lacks; or None."""
    kinds, floors = {p.kind for p in plan.rooftop}, plan.spec.floors
    if "tank" in kinds and (floors <= WALK_UP or "lift_bulkhead" not in kinds):
        return Problem("tank", "on a building without a lift", f"{floors} floors, {sorted(kinds)}")
    if ("stair_bulkhead" in kinds) and floors > WALK_UP or "lift_bulkhead" in kinds and floors <= WALK_UP:
        return Problem("bulkhead", "not the one for its height", f"{floors} floors, {sorted(kinds)}")
    return None


def side_wall_problem(plan):
    """A blank side of a row building without its parapet or its chimney breast, or a row building with a
    bare roof; or None."""
    kinds = {p.kind for p in plan.rooftop}
    if len(kinds) < FEWEST or not kinds & {"stair_bulkhead", "lift_bulkhead"}:
        return Problem("rooftop", "is bare", f"it has only {sorted(kinds)}")
    base = plan.tiers[-1]
    top = base.hi[2]
    for face in (f for f in ("left", "right") if plan.levels[f] == "blank"):
        plane = base.lo[0] if face == "left" else base.hi[0]

        def spans(boxes):
            return [(lo[1], hi[1]) for lo, hi in boxes if abs((lo if face == "left" else hi)[0] - plane) < 1e-3]
        walls = [(b.lo, b.hi) for b in plan.parts if b.tag in WALL_PARTS]
        stacks = spans(p.box for p in plan.rooftop if p.kind == "chimney")
        y = base.lo[1] + 0.3
        for a, b in sorted([*spans(walls), *stacks]):
            if a > y + 0.01:
                return Problem("side_parapet", "has a gap", f"on the {face}, from {y:.2f} to {a:.2f}")
            y = max(y, b)
        if y < base.hi[1] - 0.3:
            return Problem("side_parapet", "has a gap", f"on the {face}, from {y:.2f}")
        if low := next((b for b in plan.parts if b.tag == "side_coping" and b.hi[2] < top + LOWEST - 1e-3), None):
            return Problem("side_parapet", "is too low", f"{low}")
        cuts = [c for c in base.cutters if projection(c.lo, c.hi, face, plan.spec) > EPS and (
            c.hi[0] < plane + RELIEF + 0.01 if face == "left" else c.lo[0] > plane - RELIEF - 0.01)]
        for c in cuts:
            if c.lo[1] < base.lo[1] + CORNER - 1e-3 or c.hi[1] > base.hi[1] - CORNER + 1e-3 or c.hi[2] > top - EPS:
                return Problem("side wall", "its relief runs into a corner", f"{c}")
            if any(c.lo[1] < b - EPS and a + EPS < c.hi[1] for a, b in stacks):
                return Problem("chimney", "stands on no breast", f"{c} under it")
        for c in cuts:
            for tier in plan.tiers:
                if any(d not in cuts and boxes_meet((c.lo, c.hi), (d.lo, d.hi), 0.0) for d in tier.cutters):
                    return Problem("side wall", "its relief runs into an opening", f"{c}")
        if len(cuts) > 1 and len(cuts) - 1 > max(1, len(stacks)):
            return Problem("side wall", "has a breast too many", f"{cuts}")
    for solid in plan.solids:
        if solid.tag == "old_neighbour":
            lo, hi = box_of(solid.mesh.verts)
            if not any(c.lo[1] - 1e-3 <= lo[1] and hi[1] <= c.hi[1] + 1e-3 and c.lo[2] - 1e-3 <= lo[2]
                       and hi[2] <= c.hi[2] + 1e-3 and boxes_meet((lo, hi), (c.lo, c.hi), 0.0) for c in base.cutters):
                return Problem("old_neighbour", "is out of the relief of its wall", f"{lo} {hi}")
            storey = plan.variants.storey_height
            if not OLD_LENGTH[0] - EPS <= hi[1] - lo[1] <= OLD_LENGTH[1] + EPS or hi[2] > OLD_STOREYS[1] * storey + EPS or (
                    hi[2] - lo[2] < OLD_STOREYS[0] * storey - EPS):
                return Problem("old_neighbour", "is not the size of a house", f"{lo} {hi}, a storey is {storey} m")
            wall, old = (plan.colors[role] for role in ("facade", "old_wall"))
            if base.role != "facade" or any(abs(int(wall[i:i + 2], 16) - int(old[i:i + 2], 16)) > MOST_OFF for i in (1, 3, 5)):
                return Problem("old_neighbour", "is not a shade of its wall", f"{old} on {wall}")
    return None
