"""The rules a piece of furniture keeps, whatever it is: each gives the first `Problem` it finds in the parts, or None.
A family calls them in this order, and adds what is its own: the loads it is tried with, the sizes it is held to.
`twist_problem` comes before the meshes are made, as a bar that twists may not have one.
Pure Python; the ones on the finished mesh are in core/built.py.

`solids` is each part's meshes by its name, and `piece` what a problem of no one part is said of: a chair, a table.
"""
from collections.abc import Callable, Collection, Mapping, Sequence
from itertools import combinations

from core.mesh import Mesh, Vec2, dot, extrude, face_normal, sub
from core.rules import FLOOR, Problem, Side, depth_inside

from .parts import BESIDE, REST, TOUCH, Bar, Basket, Joint, Shape, Slab, Tub, Weave, meet, named, surface_problem
from .soft import Soft
from .solids import rim_inset

GAP = 5e-4              # parts that are to touch are at most this far apart, m
CROSS = 8e-4            # and those that are not to are at most this far into each other, m
LEVEL = 1e-6            # how near z = 0 a foot is, m
FOLD = 0.6              # how far over a face of a soft part may lean, the sine of the angle
SAG = 0.012             # how far the seams of a soft part may lie off their level, m
TWIST = 0.8              # the least two neighbouring sections' ups agree, 1 for wholly

Solids = Mapping[str, Sequence[Mesh]]


def twist_problem(parts: Sequence[Shape]) -> Problem | None:
    """A bar whose section turns about its own line from one point to the next: its mesh is pinched there."""
    for part in parts:
        if isinstance(part, Bar):
            for k, (one, two) in enumerate(zip(part.frames, part.frames[1:])):
                if dot(one[1], two[1]) < TWIST:
                    return Problem(part.name, "twists", f"at {tuple(round(c, 3) for c in part.path[k])}")
    return None


def fold_problem(parts: Sequence[Shape], mesh_of: Callable[[Slab], Mesh]) -> Problem | None:
    """A board or a pad whose rounded rim is drawn in by more than its corners are round, or whose faces are laid
    over each other: some of its top looks down, or of its underside up. `mesh_of` gives a board's mesh."""
    for part in parts:
        if not isinstance(part, Slab) or isinstance(part, (Weave, Basket, Tub)):
            continue
        soft = isinstance(part, Soft)       # its wall swells and its cloth creases, so it is only to be nowhere turned over
        try:
            if not soft:
                extrude([(*p, 0.0) for p in rim_inset(part)], (0.0, 0.0, 1.0), part.role)
        except ValueError as why:
            return Problem(part.name, "folds over itself", str(why))
        mesh = mesh_of(part)
        for face in mesh.faces:
            p = sub(tuple(sum(mesh.verts[i][k] for i in face) / len(face) for k in range(3)), part.origin)
            normal = face_normal(mesh, face)
            if soft and -SAG <= dot(p, part.normal) <= part.thick + SAG:        # its wall, between the seams
                continue
            low, high = (0.0, part.thick) if soft else part.faces_at(dot(p, part.x), dot(p, part.y))
            up = dot(normal, part.normal) * (1 if dot(p, part.normal) > (low + high) / 2 else -1)
            if up < (-FOLD * dot(normal, normal) ** 0.5 if soft else -1e-9):
                return Problem(part.name, "folds over itself", f"a face near {tuple(round(c, 3) for c in p)} is inside out")
    return None


def joint_problem(parts: Sequence[Shape], piece: str, side: Side = FLOOR) -> Problem | None:
    """A part off what holds it, or further into it than its joint; or one that nothing holds. `side` is what the piece is placed
    against: the floor, or the ceiling or the wall that holds it."""
    return loose_problem(parts, piece) or held_problem(parts, side)


def loose_problem(parts: Sequence[Shape], piece: str) -> Problem | None:
    """A part off what holds it, or further into it than its joint."""
    by_name = named(parts)
    if len(by_name) < len(parts):
        return Problem(piece, "two parts of one name", str(sorted(by_name)))
    for part in parts:
        for joint in part.joins:
            if joint.to not in by_name:
                return Problem(part.name, "floats", f"its holder {joint.to!r} is not there")
            problem = _loose(part, by_name[joint.to], joint)
            if problem:
                return problem
    return None


def held_problem(parts: Sequence[Shape], side: Side = FLOOR) -> Problem | None:
    """A part that nothing holds: no chain of joints leads from it to one at `side`. Given some of a piece's parts, those are to
    hold together without the rest: a joint to another counts for nothing."""
    by_name = named(parts)
    links = {name: set() for name in by_name}
    for part in parts:
        for joint in part.joins:
            if joint.how != BESIDE and joint.to in by_name:
                links[part.name].add(joint.to)
                links[joint.to].add(part.name)
    held, new = set(), [name for name, part in by_name.items() if side.way * part.box[0 if side.way > 0 else 1][side.axis] < LEVEL]
    while new:
        name = new.pop()
        if name not in held:
            held.add(name)
            new += sorted(links[name] - held)
    loose = [name for name in by_name if name not in held]
    return Problem(loose[0], "floats", f"nothing it is joined to {'stands on the ground' if side.axis == 2 and side.way > 0 else 'is held up'}") if loose else None


def _loose(part: Shape, holder: Shape, joint: Joint) -> Problem | None:
    if joint.how in (REST, BESIDE):
        if joint.how == BESIDE and not meet(part.box, holder.box):
            return None
        deep = max(surface_problem(part, holder)[0], surface_problem(holder, part)[0])
        if joint.how == REST and deep < -GAP:
            # a part of which nothing is near the other tells no distance
            far = f"{-deep * 1000:.1f} mm" if -deep < 10 * TOUCH else f"more than {TOUCH * 1000:.0f} mm"
            return Problem(part.name, "floats", f"{far} off the {joint.to} it rests on")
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


def crossing_problem(parts: Sequence[Shape]) -> Problem | None:
    """Two parts that go through each other where no joint is."""
    for a, b in combinations(parts, 2):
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


def side_problem(solids: Solids, side: Side = FLOOR) -> Problem | None:
    """A part past the plane the piece is placed against."""
    near, name, at = min((-side.beyond(v), name, v[side.axis]) for name, meshes in solids.items() for m in meshes for v in m.verts)
    return Problem(name, side.rule, f"at {'xyz'[side.axis]} = {at:.4f}") if near < -LEVEL else None


def ground_problem(parts: Sequence[Shape], solids: Solids, runners: Collection[str] = ()) -> Problem | None:
    """A foot off the floor, or a part below it. `runners` names the closed bars that lie on the floor, as a sled's do."""
    problem = side_problem(solids)
    if problem:
        return problem
    for part in parts:
        if isinstance(part, Bar):
            cuts = [part.cut(which) for which in part.level]
            ends = [z for z, way in cuts if way > 0]    # the bar goes up from there: a foot
            if part.name in runners:
                ends = [part.box[0][2]]
            if max(ends, default=0.0) > LEVEL:
                return Problem(part.name, "off the ground", f"its foot is {max(ends) * 1000:.1f} mm over the floor")
    return None


def feet(solids: Solids) -> list[Vec2]:
    """The outline round all that touches the floor."""
    return hull([v[:2] for meshes in solids.values() for m in meshes for v in m.verts if v[2] < 1e-4])


def tip_problem(piece: str, on: list[Vec2], at: Vec2, margin: float, load: str) -> Problem | None:
    """A load whose weight, the piece's own with it, falls at a place less than `margin` inside the `feet` it stands `on`.
    `load` says which, as "its weight falls"."""
    if len(on) < 3:
        return Problem(piece, "tips over", "it stands on a line")
    inside = depth_inside(at, on)
    if inside < margin:
        return Problem(piece, "tips over", f"{load} {inside * 1000:.0f} mm inside its feet")
    return None
