"""The rules a seat's plan keeps: `seat_problem` gives the first one it breaks. Pure Python; the ones on the
finished mesh are in core/built.py.
"""
from itertools import combinations

from core.mesh import Vec2, dot, extrude, face_normal, sub
from core.rules import Problem, Range, depth_inside

from .measured import ratios, spans
from .parts import REST, Bar, Joint, Shape, Slab, Weave, meet, named, surface_problem
from .plan import Plan, is_leg
from .solids import rim_inset

GAP = 5e-4              # parts that are to touch are at most this far apart, m
CROSS = 8e-4            # and those that are not to are at most this far into each other, m
LEVEL = 1e-6            # how near z = 0 a foot is, m
TWIST = 0.8              # the least two neighbouring sections' ups agree, 1 for wholly
ROOM = 0.23             # from the middle of one of several people to an arm's near side at least, m
MARGIN = 0.03           # how far inside its feet a seat's weight falls, m


def seat_problem(plan: Plan) -> Problem | None:
    return (_twist_problem(plan) or _fold_problem(plan) or _joint_problem(plan) or _crossing_problem(plan) or _standing_problem(plan)
            or _room_problem(plan) or _ratio_problem(plan))


def _twist_problem(plan: Plan) -> Problem | None:
    """A bar whose section turns about its own line from one point to the next: its mesh is pinched there."""
    for part in plan.parts:
        if isinstance(part, Bar):
            for k, (one, two) in enumerate(zip(part.frames, part.frames[1:])):
                if dot(one[1], two[1]) < TWIST:
                    return Problem(part.name, "twists", f"at {tuple(round(c, 3) for c in part.path[k])}")
    return None


def _fold_problem(plan: Plan) -> Problem | None:
    """A board or a pad whose rounded rim is drawn in by more than its corners are round, or whose faces are laid
    over each other: some of its top looks down, or of its underside up."""
    for part in plan.parts:
        if not isinstance(part, Slab) or isinstance(part, Weave):
            continue
        try:
            extrude([(*p, 0.0) for p in rim_inset(part)], (0.0, 0.0, 1.0), part.role)
        except ValueError as why:
            return Problem(part.name, "folds over itself", str(why))
        mesh = plan.solids[part.name][0]
        for face in mesh.faces:
            p = sub(tuple(sum(mesh.verts[i][k] for i in face) / len(face) for k in range(3)), part.origin)
            low, high = part.faces_at(dot(p, part.x), dot(p, part.y))
            up = dot(face_normal(mesh, face), part.normal) * (1 if dot(p, part.normal) > (low + high) / 2 else -1)
            if up < -1e-9:
                return Problem(part.name, "folds over itself", f"a face near {tuple(round(c, 3) for c in p)} is inside out")
    return None


def _joint_problem(plan: Plan) -> Problem | None:
    """A part off what holds it, or further into it than its joint; or one that nothing holds."""
    parts = named(plan.parts)
    if len(parts) < len(plan.parts):
        return Problem(plan.spec.kind, "two parts of one name", str(sorted(parts)))
    links = {name: set() for name in parts}
    for part in plan.parts:
        for joint in part.joins:
            if joint.to not in parts:
                return Problem(part.name, "floats", f"its holder {joint.to!r} is not there")
            problem = _loose(part, parts[joint.to], joint)
            if problem:
                return problem
            links[part.name].add(joint.to)
            links[joint.to].add(part.name)
    held, new = set(), [name for name, part in parts.items() if part.box[0][2] < LEVEL]
    while new:
        name = new.pop()
        if name not in held:
            held.add(name)
            new += sorted(links[name] - held)
    loose = [name for name in parts if name not in held]
    return Problem(loose[0], "floats", "nothing it is joined to stands on the ground") if loose else None


def _loose(part: Shape, holder: Shape, joint: Joint) -> Problem | None:
    if joint.how == REST:
        deep = max(surface_problem(part, holder)[0], surface_problem(holder, part)[0])
        if deep < -GAP:
            return Problem(part.name, "floats", f"{min(-deep, 9.0) * 1000:.1f} mm off the {joint.to} it rests on")
        if deep > joint.limit:
            return Problem(part.name, "goes too far into what holds it",
                           f"{deep * 1000:.1f} mm into the {joint.to}, not {joint.limit * 1000:.1f}")
        return None
    out = min(holder.depth(p) for p in part.end(joint.how))
    if out < -GAP:
        return Problem(part.name, "its end is not in what holds it", f"{-out * 1000:.1f} mm of it shows out of the {joint.to}")
    reach = surface_problem(part, holder)[1]
    if reach > joint.limit:
        return Problem(part.name, "goes too far into what holds it", f"over {reach * 1000:.0f} mm of the {joint.to}")
    return None


def _crossing_problem(plan: Plan) -> Problem | None:
    """Two parts that go through each other where no joint is."""
    for a, b in combinations(plan.parts, 2):
        if any(j.to == b.name for j in a.joins) or any(j.to == a.name for j in b.joins) or not meet(a.box, b.box):
            continue
        for one, two in ((a, b), (b, a)):
            deep = surface_problem(one, two)[0]
            if deep > CROSS:
                return Problem(one.name, "crosses another part", f"{deep * 1000:.1f} mm into the {two.name}")
    return None


def hull(points: list[Vec2]) -> list[Vec2]:
    """The convex outline round some points, counter-clockwise."""
    points = sorted(set(points))

    def half(row: list[Vec2]) -> list[Vec2]:
        out = []
        for p in row:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                    - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(points) + half(points[::-1])


def _standing_problem(plan: Plan) -> Problem | None:
    """A leg off the floor, or a seat that tips over, empty or sat on."""
    lowest = min((v[2], name) for name, meshes in plan.solids.items() for m in meshes for v in m.verts)
    if lowest[0] < -LEVEL:
        return Problem(lowest[1], "below the ground", f"at z = {lowest[0]:.4f}")
    touching = {name: [v[:2] for m in meshes for v in m.verts if v[2] < 1e-4] for name, meshes in plan.solids.items()}
    for part in plan.parts:
        if isinstance(part, Bar):
            cuts = [part.cut(which) for which in part.level]
            ends = [z for z, way in cuts if way > 0]    # the bar goes up from there: a foot
            if part.closed and is_leg(part):            # a sled lies on the floor
                ends = [part.box[0][2]]
            if max(ends, default=0.0) > LEVEL:
                return Problem(part.name, "off the ground", f"its foot is {max(ends) * 1000:.1f} mm over the floor")
    feet = hull([p for some in touching.values() for p in some])
    if len(feet) < 3:
        return Problem(plan.spec.kind, "tips over", "it stands on a line")
    weight, x, y = plan.weight
    if depth_inside((x, y), feet) < MARGIN:
        return Problem(plan.spec.kind, "tips over", f"its weight falls {depth_inside((x, y), feet) * 1000:.0f} mm inside its feet")
    for sx, sy, load in plan.loads:
        both = tuple((a * weight + b * load.kg) / (weight + load.kg) for a, b in ((x, sx), (y, sy)))
        inside = depth_inside(both, feet)
        if inside < load.margin:
            return Problem(plan.spec.kind, "tips over", f"with a person at ({sx:.2f}, {sy:.2f}), {inside * 1000:.0f} mm inside its feet")
    return None


def _room_problem(plan: Plan) -> Problem | None:
    """People side by side, one of whom sits against an arm, or has no place between them."""
    places, walls = plan.sitting, [x for pair in plan.stretches for x in pair]
    if len(places) != plan.variants.persons:
        return Problem(plan.spec.kind, "no room", f"{plan.variants.persons} do not sit evenly in {len(plan.stretches)} stretches")
    near = min(abs(x - wall) for x, _, _ in places for wall in walls)
    if plan.variants.arms and len(places) > 1 and near < ROOM:
        return Problem(plan.spec.kind, "no room", f"someone's middle is {near * 100:.1f} cm from an arm, not {ROOM * 100:.0f}")
    return None


def _ratio_problem(plan: Plan) -> Problem | None:
    found = ratios(plan)
    for name, (lo, hi) in spans(plan).items():
        if name in found and not lo <= found[name] <= hi:
            return Problem(plan.spec.kind, "unlike a measured one", f"its {name} is {found[name]:.3f}, not {lo} to {hi}")
    return None


def size_ranges(plan: Plan) -> tuple[Range, Range, Range]:
    """The least and the most a seat like this one measures over all."""
    held = spans(plan)
    return held["width over all"], held["depth over all"], held["height"]

