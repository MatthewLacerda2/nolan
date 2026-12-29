"""The meshes of the parts (`parts.py`). Pure Python, and with `soft_solids.py`, which makes those of the
soft ones, the only module here that takes a `Detail`.

Each is closed. UVs are in metres, V along the grain, the tube or the cloth. A face's role is the zone that
paints it: `<part's role>`, or `<part's role> 2` in a second colour.

What a part becomes at a coarser level stands where it is made, and what they share in `coarser.py`: a broken edge goes, a round has
fewer sides, a weave closes to a sheet, and a part smaller than what is still made is gone.
"""
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace

from core.levels import detail_at
from core.mesh import FULL, Detail, Mesh, MeshBuilder, Vec2, Vec3, add, bounds, ellipse, outward, scale, sub, sweep, triangles

from .coarser import HARD, Line, fewer_rings, fluted, gone, kept_along, kept_grid, kept_round, lost, section_of, shaded_edges, softened, steps_of
from .lines import banded, rounded
from .parts import FIRST, Bar, Basket, Part, Rush, Shape, Slab, Tub, Weave, inset
from .soft import Soft, Wrap
from .soft_solids import soft_mesh, wrap_mesh

LONGEST = 0.05          # between two points of the side of a sheet, m
STRAND = 0.0024         # how thick a woven strand is, m
OPEN = 0.8              # a weave whose strands are a smaller share of their pitch is seen through
TURNED = 6              # the least sides of one that gets thicker and thinner: of fewer, its slopes are too flat for their light
BENT = 0.25             # how much of a bar's thickness the slack takes at most where it bends
THIN = 0.035             # how much of a bar's thickness, or of its length where it is flat as a canopy, the slack takes at most along it, for a stud not to end as a cone
CORDED = 0.45           # a wound seat's cords go where the slack is this much of one, which is how far they stand out
MORE = (1.0, 1.5, 2.0)  # how many times the slack is left out at a level: the first that makes the piece any lighter than it is at full detail
APART = 0.3             # how much of a tub's wall the slack takes at most
NARROW = 0.13           # a basket is plain where the slack is this much of a strand's breadth
WAVE = 0.16             # how far a basket's strand swings to either side of its ribs, over its breadth


def part_mesh(part: Shape, detail: Detail = FULL, angle: float = HARD) -> list[Mesh]:
    """The closed meshes of one part: none where it is too small to be made. An edge that turns more than `angle` will be shaded hard."""
    if lost(part, detail):
        return []
    if isinstance(part, Bar):
        return [_bar(part, detail, angle)]
    if isinstance(part, Soft):
        return soft_mesh(part, detail)
    if isinstance(part, Wrap):
        return wrap_mesh(part, detail)
    if isinstance(part, Weave):
        return _weave(part, detail)
    if isinstance(part, Basket):
        return [_basket(part, detail)]
    if isinstance(part, Rush):
        return _rush(part, detail, angle)
    if isinstance(part, Tub):
        return [_tub(part, detail)]
    return [_slab(part, detail, angle)]


def joined(meshes: list[Mesh]) -> Mesh:
    """Several meshes as one, UVs, sharp and soft edges with them."""
    verts, faces, roles, uvs, sharp, soft = [], [], [], [], [], []
    for m in meshes:
        base = len(verts)
        verts += m.verts
        faces += [tuple(i + base for i in f) for f in m.faces]
        roles += m.roles
        uvs += m.uvs
        sharp += [(a + base, b + base) for a, b in m.sharp]
        soft += [(a + base, b + base) for a, b in m.soft]
    return Mesh(tuple(verts), tuple(faces), tuple(roles), tuple(uvs), tuple(sharp), tuple(soft))


def relit(parts: Iterable[Part]) -> dict[str, str]:
    """The objects a coarser level of which may catch the light another way, with why: `Validation.light`."""
    return {p.role.capitalize(): "its weave is a sheet, or strands laid straight or rounded, where at level 0 each is flat and tilts over one and under the next"
            for p in parts if isinstance(p, Basket) or isinstance(p, Weave) and len(p.ways) == 2}


def role_meshes(parts: Sequence[Part], solids: Mapping[str, Sequence[Mesh]], roles: Iterable[str], level: int,
                hard: Callable[[str], float], mesh_of: Callable[[Part, Detail, float], list[Mesh]] = part_mesh) -> dict[str, Mesh]:
    """One mesh for each role, an object each, at a level of detail: what a part leaves out goes by the size of the object it is in.
    `solids` are the parts' meshes at full detail, by name, and `mesh_of` makes them at another; `hard` is
    the angle past which an edge of a role shades so. A role with nothing left is
    not among them, and one that a level makes no lighter is as at the level before. A piece so small and plain that all of it would be as heavy
    as at full detail leaves out things a little larger (`MORE`)."""
    own = {role: [p for p in parts if p.role == role] for role in roles}
    now = full = {role: [m for p in some for m in solids[p.name]] for role, some in own.items()}
    sizes = {role: max(b - a for a, b in zip(*bounds(some))) for role, some in full.items()}
    for n in range(1, level + 1):
        before = now
        for more in MORE:
            now = {}
            for role, some in own.items():
                detail = detail_at(n, more * sizes[role])
                meshes = [m for p in some for m in mesh_of(p, detail, hard(role))]
                now[role] = min(meshes, before[role], key=_count)       # which lines stay is a choice: it may come out worse
            if sum(map(_count, now.values())) < sum(map(_count, full.values())):
                break
    return {role: joined(meshes) for role, meshes in now.items() if meshes}


def _count(meshes: Sequence[Mesh]) -> int:
    return sum(map(triangles, meshes))


# ---------- bars --------------------------------------------------------------

def square(width: float, height: float, edge: float, detail: Detail) -> list[Vec2]:
    """A rectangle with rounded corners, counter-clockwise."""
    if gone(edge, detail):
        return [(sx * width / 2, sy * height / 2) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    e, out = min(edge, 0.45 * min(width, height)), []
    n = steps_of(e, 2, detail)
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        cx, cy = sx * (width / 2 - e), sy * (height / 2 - e)
        for i in range(n + 1):
            a = math.pi / 2 * (k + i / n)
            out.append((cx + e * math.cos(a), cy + e * math.sin(a)))
    return out


def _section(bar: Bar, detail: Detail, angle: float) -> tuple[list[Vec2], bool, float]:
    """`section_of` a bar."""
    if not bar.round:
        return square(bar.width, bar.height, bar.edge, detail), False, 1.0
    a, b = bar.width / 2, bar.height / 2
    section, soft, reach = section_of(a, b, bar.sides, detail, angle, max(bar.scales), TURNED if bar.sizes else 4)
    if detail.slack and not bar.level and abs(bar.box[0][2]) < 1e-6:     # a runner or a wheel, which has a corner on the floor
        return ellipse(a, b, 4 * max(1, round(len(section) / 4))), True, 1.0
    return section, soft, reach


def _bar(bar: Bar, detail: Detail, angle: float) -> Mesh:
    section, *shades = _section(bar, detail, angle)
    path, ups, sizes = list(bar.path), [f[1] for f in bar.frames], list(bar.scales)
    ease = min(0.35 * min(bar.width, bar.height), 0.006)
    turns = [math.pi / 2 * i / detail.steps(3) for i in range(detail.steps(3) + 1)]
    for which in () if gone(ease, detail) else bar.eased:         # the end rounded over: its edge drawn in, less and less from the tip on
        k, inner = (0, 1) if which == FIRST else (-1, -2)
        way = scale(sub(path[inner], path[k]), 1.0 / math.dist(path[inner], path[k]))
        if 1.2 * ease > math.dist(path[inner], path[k]):
            raise ValueError(f"{bar.name}: no room to round its {which} end over")
        tip = [(add(path[k], scale(way, ease * (1 - math.cos(a)))),
                sizes[k] * (1 - 4 * ease * (1 - math.sin(a)) / (bar.width + bar.height))) for a in turns]
        tip = tip if which == FIRST else tip[::-1]
        end = slice(0, 1) if which == FIRST else slice(len(path) - 1, None)
        up = ups[k]
        path[end], sizes[end], ups[end] = [p for p, _ in tip], [z for _, z in tip], [up] * len(tip)
    mesh = sweep(path, section, ups, bar.role, closed=bar.closed, grow=sizes)
    if detail.slack:
        mesh = _fewer(mesh, section, path, bar, detail, angle, *shades)
    if not bar.level:
        return mesh
    verts, n = list(mesh.verts), len(section)
    for which in bar.level:          # each corner of the end slides along its own side to one height
        ring, inner = (range(n), n) if which == FIRST else (range(len(verts) - n, len(verts)), -n)
        z = bar.path[0 if which == FIRST else -1][2]
        for i in ring:
            p, q = verts[i], verts[i + inner]
            verts[i] = (*add(p, scale(sub(q, p), (z - p[2]) / (q[2] - p[2])))[:2], z)
    return replace(mesh, verts=tuple(verts))


def _fewer(mesh: Mesh, section: list[Vec2], path: list[Vec3], bar: Bar, detail: Detail, angle: float, smooth: bool, reach: float) -> Mesh:
    """The sweep of a section along a path, without the sections that make no difference, to its light too."""
    n, thick = len(section), max(bar.width, bar.height) * max(bar.scales)
    detail = detail.at_most(min(detail.slack / 2, THIN * min(thick, sum(map(math.dist, path, path[1:])))) if bar.sizes else BENT * thick)
    rings = [mesh.verts[i:i + n] for i in range(0, len(mesh.verts), n)]
    keep = kept_round(rings, detail) if bar.closed else kept_along(rings, detail)
    left = fewer_rings(mesh, section, path, keep, bar.closed)
    if not bar.round:
        return left
    sharp, soft = shaded_edges(rings, keep, bar.closed, angle, smooth, reach)
    return replace(left, sharp=sharp, soft=soft)


# ---------- slabs -------------------------------------------------------------

def rim_inset(slab: Slab) -> list[Vec2]:
    """The outline of a slab's faces, within its rounded rim."""
    return inset(slab.outline, min(slab.edge, 0.48 * slab.thick))


def _outline(slab: Slab, detail: Detail, angle: float) -> tuple[list[Vec2], list[Vec2], int, list[int]]:
    """The outline that a slab is made with, that of its hole, how many steps go across it where it is laid in strips, and which corners of the
    outline shade soft."""
    if not detail.slack:
        return list(slab.outline), list(slab.hole), slab.strips, []

    def lines(outline) -> list[Line]:
        return [[slab.place(u, v, w) for w in slab.faces_at(u, v)] for u, v in outline]
    hole = [slab.hole[k] for k in kept_round(lines(slab.hole), detail)]
    flat = [(*p, 0.0) for p in slab.outline]
    if slab.strips:
        keep, strips = kept_grid(lines(slab.outline), slab.strips, detail)
    else:
        keep, strips = kept_round(lines(slab.outline), detail.at_most(detail.slack / 2) if fluted(flat) else detail), 0
    return [slab.outline[k] for k in keep], hole, strips, softened(flat, keep, angle)


def _slab(slab: Slab, detail: Detail, angle: float) -> Mesh:
    outline, hole, strips, round_at = _outline(slab, detail, angle)
    e, count = min(slab.edge, 0.48 * slab.thick), len(outline)
    n = steps_of(e, slab.rim, detail)
    turns = [math.pi / 2 * i / n for i in range(n + 1)]
    if gone(e, detail):
        e, turns = 0.0, [math.pi / 2]
    # (inset, height from its face, whether that is the top) of each ring round the rim, from the underside up
    rim = [(e * (1 - math.sin(a)), e * (1 - math.cos(a)), False) for a in turns]
    rim += [(within, height, True) for within, height, _ in rim[::-1]]
    soft = max(*map(abs, slab.curve), abs(slab.dish)) > detail.slack     # then its faces have rings too, to bend at
    shares = [k / detail.steps(5) for k in range(1, detail.steps(5))] if soft else []
    face = inset(outline, e)
    mb = MeshBuilder()

    def ring(places: list[Vec2], height: float, top: bool) -> list[int]:
        return mb.ring([slab.place(u, v, slab.faces_at(u, v)[top] + (-height if top else height)) for u, v in places])

    def flat(u: float, v: float) -> Vec2:
        return (u, v) if slab.grain == "y" else (v, u)

    uvs = []
    rings = [ring(inset(outline, i) if i else outline, h, top) for i, h, top in rim]
    around, up = [0.0], [0.0]
    for p, q in zip(outline, (*outline[1:], outline[0])):
        around.append(around[-1] + math.dist(p, q))
    for a, b in zip(rings, rings[1:]):      # the rim unrolls by itself, its grain running round, or up it
        up.append(up[-1] + math.dist(mb.verts[a[0]], mb.verts[b[0]]))
        for k in range(count):
            j = (k + 1) % count
            mb.face((a[k], a[j], b[j], b[k]), slab.role)
            round_ = ((up[-2], around[k]), (up[-2], around[k + 1]), (up[-1], around[k + 1]), (up[-1], around[k]))
            uvs.append(tuple((v, u) for u, v in round_) if slab.grain == "z" else round_)
    cut = _hole(slab, hole, mb, uvs, rim) if hole else None
    for border, top in ((rings[0], False), (rings[-1], True)):
        turn = 1 if top else -1
        if cut:                             # two faces, from one side of the hole to the other
            inner, around_hole = cut[top], inset(hole, -rim[0][0])
            for one, two in _halves(face, around_hole):
                mb.face([*(border[k] for k in one), *(inner[k] for k in two)][::turn], slab.role)
                uvs.append(tuple(flat(*p) for p in [*(face[k] for k in one), *(around_hole[k] for k in two)][::turn]))
            continue
        if strips:
            for ids, places in _rows(slab, strips, mb, border, face, top):
                mb.face(ids[::turn], slab.role)
                uvs.append(tuple(flat(*p) for p in places[::turn]))
            continue
        places = [face, *([(u * s, v * s) for u, v in face] for s in shares[::-1])]
        loops = [border, *(ring(some, 0.0, top) for some in places[1:])]
        for a, b, pa, pb in zip(loops, loops[1:], places, places[1:]):
            for k in range(count):
                j = (k + 1) % count
                mb.face((a[k], a[j], b[j], b[k])[::turn], slab.role)
                uvs.append(tuple(flat(*p) for p in (pa[k], pa[j], pb[j], pb[k])[::turn]))
        if soft:
            middle = mb.vert(slab.place(0.0, 0.0, slab.faces_at(0.0, 0.0)[top]))
            for k in range(count):
                j = (k + 1) % count
                mb.face((loops[-1][k], loops[-1][j], middle)[::turn], slab.role)
                uvs.append(tuple(flat(*p) for p in (places[-1][k], places[-1][j], (0.0, 0.0))[::turn]))
        else:
            mb.face(border[::turn], slab.role)
            uvs.append(tuple(flat(*p) for p in face[::turn]))
    return outward(replace(mb.mesh(), uvs=tuple(uvs), soft=tuple((a[k], b[k]) for a, b in zip(rings, rings[1:]) for k in round_at)))


def _hole(slab: Slab, hole: list[Vec2], mb: MeshBuilder, uvs: list, rim: list[tuple[float, float, bool]]) -> tuple[list[int], list[int]]:
    """The wall of the hole in a slab, its edges rounded as the rim is. Gives its edge in the underside and in the top."""
    rings = [mb.ring([slab.place(u, v, slab.thick - h if top else h) for u, v in inset(hole, -i)]) for i, h, top in rim]
    _bands(mb, uvs, rings[::-1], slab.role)
    return rings[0], rings[-1]


def _bands(mb: MeshBuilder, uvs: list, rings: list[list[int]], role: str) -> None:
    """The faces between rings of as many points each; U goes from ring to ring, V round them."""
    count, up, around = len(rings[0]), 0.0, [0.0]
    for i, j in zip(rings[0], (*rings[0][1:], rings[0][0])):
        around.append(around[-1] + math.dist(mb.verts[i], mb.verts[j]))
    for a, b in zip(rings, rings[1:]):
        more = up + math.dist(mb.verts[a[0]], mb.verts[b[0]])
        for k in range(count):
            j = (k + 1) % count
            mb.face((a[k], a[j], b[j], b[k]), role)
            uvs.append(((up, around[k]), (up, around[k + 1]), (more, around[k + 1]), (more, around[k])))
        up = more


def _halves(outline: list[Vec2], hole: list[Vec2]) -> list[tuple[list[int], list[int]]]:
    """What is between an outline and a hole in it, cut in two at the ends of the hole along x: of each part the points of the
    outline, and then those of the hole, by their numbers."""
    (left, right), (start, end) = ([pick(range(len(line)), key=lambda k: line[k][0]) for pick in (min, max)] for line in (outline, hole))

    def run(a: int, b: int, count: int, step: int) -> list[int]:
        return [(a + step * k) % count for k in range((step * (b - a)) % count + 1)]
    return [(run(left, right, len(outline), 1), run(end, start, len(hole), -1)), (run(right, left, len(outline), 1), run(start, end, len(hole), -1))]


def _tub(tub: Tub, detail: Detail) -> Mesh:
    """One skin: up its outside, over its rim, down its inside and over its floor."""
    n, t, h = 3, tub.wall, tub.thick
    e = min(tub.edge, 0.45 * t)
    turns = [math.pi / 2 * i / n for i in range(n + 1)]
    line = [(e, 0.0), (0.0, e)]                 # (drawn in by, height)
    if tub.lip:
        line += [(0.0, h - tub.lip_thick), (-tub.lip, h - tub.lip_thick), (-tub.lip, h - 0.4 * tub.lip_thick), (0.001 - tub.lip, h)]
    else:
        line += [(e * (1 - math.cos(a)), h - e * (1 - math.sin(a))) for a in turns]
    line += [(t - e * (1 - math.sin(a)), h - e * (1 - math.cos(a))) for a in turns]
    line += [(t + tub.fillet * (1 - math.cos(a)), t + tub.fillet * (1 - math.sin(a))) for a in turns]
    mb, uvs = MeshBuilder(), []
    places = [inset(tub.outline, by) for by, _ in line]
    if detail.slack:
        thin = detail.at_most(APART * t)            # so that neither face of its wall passes the other
        rows = [[tub.place(u, v, w) for u, v in some] for some, (_, w) in zip(places, line)]
        rim = range(2, len(line) - len(turns) + 1)
        keep, columns = kept_along(rows, thin, (min(rim), max(rim))), kept_round(list(zip(*rows)), thin)
        line, places = [line[k] for k in keep], [[places[k][c] for c in columns] for k in keep]
    rings = [mb.ring([tub.place(u, v, w) for u, v in some]) for some, (_, w) in zip(places, line)]
    _bands(mb, uvs, rings, tub.role)
    for some, ring, turn in ((places[0], rings[0], -1), (places[-1], rings[-1], 1)):
        mb.face(ring[::turn], tub.role)
        uvs.append(tuple(some[::turn]))
    return outward(replace(mb.mesh(), uvs=tuple(uvs)))


def _rows(slab: Slab, across: int, mb: MeshBuilder, border: list[int], face: list[Vec2], top: bool):
    """(corners, places) of the faces across a board with a waist, from side to side; its foot, head and sides
    are the `border`'s own."""
    count = len(border)
    up = count // 2 - across
    rows = [[(border[k], face[k]) for k in range(across + 1)]]
    for r in range(1, up):
        left, right = count - r, across + r
        row = [(border[left], face[left])]
        for k in range(1, across):
            u, v = (a + (b - a) * k / across for a, b in zip(face[left], face[right]))
            row.append((mb.vert(slab.place(u, v, slab.faces_at(u, v)[top])), (u, v)))
        rows.append([*row, (border[right], face[right])])
    rows.append([(border[k], face[k]) for k in range(2 * across + up, across + up - 1, -1)])
    for low, high in zip(rows, rows[1:]):
        for k in range(across):
            yield tuple(zip(low[k], low[k + 1], high[k + 1], high[k]))


# ---------- woven -------------------------------------------------------------

def _spans(outline: tuple[Vec2, ...], axis: int, at: float) -> tuple[float, float] | None:
    """From where to where a line across an outline runs inside it, at a place on one axis."""
    cuts = [p[1 - axis] + (q[1 - axis] - p[1 - axis]) * (at - p[axis]) / (q[axis] - p[axis])
            for p, q in zip(outline, (*outline[1:], outline[0])) if (p[axis] > at) != (q[axis] > at)]
    return (min(cuts), max(cuts)) if cuts else None


def _weave(sheet: Weave, detail: Detail) -> list[Mesh]:
    """Two sets of flat strands, each over and under those of the other, in the middle of the slab, their ends cut
    along its outline. With strands one way only, straight cords. A close weave, or one whose holes are too small to be made, is a sheet, in
    squares of its two colours where it has them; an open one's strands run straight, those of one way behind the other's."""
    counts = [max(3, round(2 * h / sheet.pitch)) for h in sheet.half]
    pitch = [2 * h / n for h, n in zip(sheet.half, counts)]
    width, rise = sheet.strand * min(pitch), 0.52 * STRAND
    section = [(-width / 2, 0.0), (-width / 4, -STRAND / 2), (width / 4, -STRAND / 2),
               (width / 2, 0.0), (width / 4, STRAND / 2), (-width / 4, STRAND / 2)]
    cords = len(sheet.ways) == 1
    if detail.slack and not cords and (sheet.strand >= OPEN or min(pitch) - width <= 2 * detail.slack):
        middle = add(sheet.origin, scale(sheet.normal, (sheet.thick - STRAND) / 2))
        outline = rounded(sheet.outline, (0.0,) * len(sheet.outline), LONGEST)      # its sides follow its curve, as the strands did
        flat = replace(sheet, origin=middle, thick=STRAND, edge=0.0, outline=outline)
        return [_checks(flat, pitch) if sheet.checks else _slab(flat, detail, HARD)]
    behind = rise if detail.slack and not cords else 0.0
    if cords:
        section = [(u, v * 0.87 * width / STRAND) for u, v in section]
    out = []
    for axis in sheet.ways:
        side = 1 if axis == 0 else -1

        def spot(across: float, on: float, w: float) -> Vec3:
            u, v = (across, on) if axis == 0 else (on, across)
            low, high = sheet.faces_at(u, v)
            return sheet.place(u, v, (low + high) / 2 + w - side * behind)
        for i in range(counts[axis]):
            middle = (i + 0.5) * pitch[axis] - sheet.half[axis]
            span = _spans(sheet.outline, axis, middle)
            if not span or span[1] - span[0] < 1.5 * pitch[1 - axis]:
                continue
            # where each corner of the section meets the outline; a section's right is to the left of a strand along y
            cuts = [_spans(sheet.outline, axis, middle - side * u) or span for u, _ in section]
            crossings = ((k, (k + 0.5) * pitch[1 - axis] - sheet.half[1 - axis]) for k in range(counts[1 - axis]))
            room = 0.3 * pitch[1 - axis]
            inside = [] if cords else [(k, on) for k, on in crossings if max(c[0] for c in cuts) + room < on < min(c[1] for c in cuts) - room]
            path = [spot(middle, span[0], 0.0), *(spot(middle, on, side * (1 if (i + k) % 2 else -1) * rise) for k, on in inside),
                    spot(middle, span[1], 0.0)]
            if detail.slack:                # straight but for the sheet's own curve
                path = [spot(middle, on, 0.0) for on in (span[0], *(on for _, on in inside), span[1])]
                path = [path[k] for k in kept_along([[p] for p in path], detail)]
            second = sheet.checks and axis == 1
            strand = sweep(path, section, [sheet.normal] * len(path), sheet.role + (" 2" if second else ""))
            first, last = ([spot(middle - side * u, cut[end], w) for (u, w), cut in zip(section, cuts)] for end in (0, 1))
            out.append(replace(strand, verts=(*first, *strand.verts[len(section):-len(section)], *last)))
    return out


def _checks(sheet: Weave, pitch: list[float]) -> Mesh:
    """A sheet in squares of two colours by turns, as a weave of two looks."""
    mb, uvs, ids, sides = MeshBuilder(), [], {}, {}

    def spot(p: Vec2, top: bool) -> int:
        key = round(p[0], 7), round(p[1], 7), top
        if key not in ids:
            ids[key] = mb.vert(sheet.place(*p, sheet.faces_at(*p)[top]))
        return ids[key]
    counts = [round(2 * h / c) for h, c in zip(sheet.half, pitch)]
    for i in range(counts[0]):
        column = banded([(v, u) for u, v in sheet.outline], *((k * pitch[0] - sheet.half[0]) for k in (i, i + 1)))
        for j in range(counts[1]):
            cell = banded([(u, v) for v, u in column], *((k * pitch[1] - sheet.half[1]) for k in (j, j + 1)))
            cell = [p for k, p in enumerate(cell) if math.dist(p, cell[k - 1]) > 1e-6]
            if len(cell) < 3 or abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(cell, (*cell[1:], cell[0])))) < 1e-9:
                continue
            role = sheet.role + (" 2" if (i + j) % 2 else "")
            for top, turn in ((False, -1), (True, 1)):
                mb.face([spot(p, top) for p in cell][::turn], role)
                uvs.append(tuple(cell[::turn]))
            for p, q in zip(cell, (*cell[1:], cell[0])):
                sides[spot(p, True), spot(q, True)] = (p, q, role)
    for (a, b), (p, q, role) in sides.items():          # its rim: what is a side of one square alone
        if (b, a) not in sides:
            mb.face((spot(p, False), spot(q, False), b, a), role)
            uvs.append(((0.0, p[1]), (0.0, q[1]), (sheet.thick, q[1]), (sheet.thick, p[1])))
    return outward(replace(mb.mesh(), uvs=tuple(uvs)))


def _basket(box: Basket, detail: Detail) -> Mesh:
    """Its strands go round it one over another, each out over one rib and in behind the next, the one above it the other way: rings
    of points that swing out and in by turns, two to a strand. They run on over its top, inward, and end in a flat strip. At a coarser level a strand is one ring of
    points and no longer flat, and where it is too narrow for that it is a plain box."""
    (hu, hv), (row, rib) = box.half, box.weave
    rows, swing = max(2, round(box.thick / row)), min(0.0042, WAVE * row + 5e-5)
    plain, whole = detail.slack >= NARROW * row, not detail.slack
    along = [1 if plain else max(1, round(2 * (h - box.corner) / rib)) for h in (hv, hu)]
    mb, uvs = MeshBuilder(), []

    def plan(drawn: float) -> list[tuple[Vec2, Vec2]]:
        """(place, way out) round the outline drawn in: as many points however far."""
        r = max(box.corner - drawn, 0.003)
        cu, cv, arcs = hu - drawn - r, hv - drawn - r, []
        for k, (su, sv) in enumerate(((1, -1), (1, 1), (-1, 1), (-1, -1))):
            ways = [(math.cos(a), math.sin(a)) for a in (math.pi / 2 * (k - 1 + i / 2) for i in range(3))]
            arcs.append([((su * cu + r * a, sv * cv + r * b), (a, b)) for a, b in ways])
        out = []
        for k, arc in enumerate(arcs):
            (p, way), (q, _), n = arc[-1], arcs[(k + 1) % 4][0], along[k % 2]
            out += arc + [((p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n), way) for i in range(1, n)]
        return out

    def ring(drawn: float, height: float, wave: float, turn: int, top: bool = False) -> list[int]:
        ids = []
        for k, ((u, v), (a, b)) in enumerate(plan(drawn)):
            off = wave if (k + turn) % 2 else -wave
            w = height * (box.thick + box.rise * v) + (off if top else 0.0)
            u, v = (u, v) if top else (u + off * a, v + off * b)
            ids.append(mb.vert(box.place(box.spread(u, w), v, w)))
        return ids
    rings = [ring(0.004, 0.0, 0.0, 0)]        # drawn in, so that one that stands in another has no side in the plane of the other's
    rings += [] if plain else [ring(0.0, (j + t) / rows, swing * (0.15 if box.rim and j == rows - 1 else 1.0), j) for j in range(rows) for t in ((0.07, 0.93) if whole else (0.5,))]
    if box.blind or plain:
        rings.append(ring(0.0, 1.0, 0.0, 0))
    else:
        rings += [] if whole else [ring(0.0, 1.0, 0.0, 0)]
        count = max(1, int((min(hu, hv) - 0.012) / row))
        rings += [ring((j + t) * row, 1.0, swing * (0.15 if box.rim and j == 0 else 1.0), rows + j, True) for j in range(count) for t in ((0.12, 0.93) if whole else (0.5,))]
        rings.append(ring(count * row, 1.0, 0.0, 0, True))
    around, up, n = [0.0], 0.0, len(rings[0])
    for i, j in zip(rings[1], (*rings[1][1:], rings[1][0])):
        around.append(around[-1] + math.dist(mb.verts[i], mb.verts[j]))
    for one, two in zip(rings, rings[1:]):
        more = up + math.dist(mb.verts[one[0]], mb.verts[two[0]])
        for k in range(n):
            j = (k + 1) % n
            mb.face((one[k], one[j], two[j], two[k]), box.role)
            uvs.append(((up, around[k]), (up, around[k + 1]), (more, around[k + 1]), (more, around[k])))
        up = more
    for border, turn in ((rings[0], -1), (rings[-1], 1)):
        mb.face(border[::turn], box.role)
        uvs.append(tuple(_plan_of(box, mb.verts[i]) for i in border[::turn]))
    return outward(replace(mb.mesh(), uvs=tuple(uvs)))


def _plan_of(slab: Slab, p: Vec3) -> Vec2:
    d = sub(p, slab.origin)
    return sum(a * b for a, b in zip(d, slab.x)), sum(a * b for a, b in zip(d, slab.y))


def _rush(seat: Rush, detail: Detail, angle: float) -> list[Mesh]:
    """A core, and the cords that show on it: over each rail and in to the diagonal where they turn."""
    if detail.slack >= CORDED * seat.cord:
        return [_slab(replace(seat, edge=0.45 * seat.thick), detail, angle)]
    sink = 0.45 * seat.cord
    core = replace(seat, outline=tuple(inset(seat.outline, sink)), thick=seat.thick - 2 * sink,
                   origin=add(seat.origin, scale(seat.normal, sink)), edge=0.45 * seat.thick)
    out, c = [_slab(core, detail, angle)], seat.corners

    def spot(a: float, b: float) -> Vec2:
        """A place in the seat, from its corners: a from left to right and b from front to back, -1 to 1."""
        wa, wb = (1 + a) / 2, (1 + b) / 2
        return tuple((c[0][k] * (1 - wa) + c[1][k] * wa) * (1 - wb) + (c[3][k] * (1 - wa) + c[2][k] * wa) * wb
                     for k in (0, 1))
    section, soft, reach = section_of(seat.cord / 2, seat.cord / 2, 6, detail, angle)
    for side in range(4):
        length = math.dist(c[side], c[(side + 1) % 4])
        count = round(2 * (1 - seat.notch) * length / 2 / (0.97 * seat.cord))
        for i in range(count):
            a = (1 - seat.notch) * (2 * (i + 0.5) / count - 1)
            edge, turn = ((spot(a, b) for b in (-1.0, -abs(a)))) if side == 0 else (
                (spot(b, a) for b in (1.0, abs(a)))) if side == 1 else (
                (spot(-a, b) for b in (1.0, abs(a)))) if side == 2 else ((spot(b, -a) for b in (-1.0, -abs(a))))
            long = math.dist(edge, turn)
            if long < 0.02:
                continue
            way = ((turn[0] - edge[0]) / long, (turn[1] - edge[1]) / long)
            t, r = seat.thick, seat.cord / 2
            line = [(0.012, r), (0.004, 0.18 * t), (r, 0.5 * t), (0.004, 0.84 * t), (0.013, t - r)]
            if long > 0.05:
                line.append((0.6 * long, None))
            line.append((long, None))
            path = []
            for d, w in line:
                u, v = edge[0] + way[0] * d, edge[1] + way[1] * d
                path.append(seat.place(u, v, seat.faces_at(u, v)[1] - (r if d < long else 1.6 * r)
                                       if w is None else w))
            up = scale(add(scale(seat.x, -way[1]), scale(seat.y, way[0])), 1.0)
            cord = sweep(path, section, [up] * len(path), seat.role)
            if detail.slack:
                n = len(section)
                rings = [cord.verts[i:i + n] for i in range(0, len(cord.verts), n)]
                keep = kept_along(rings, detail.at_most(detail.slack / 2))
                sharp, smooth = shaded_edges(rings, keep, False, angle, soft, reach)
                cord = replace(fewer_rings(cord, section, path, keep), sharp=sharp, soft=smooth)
            out.append(cord)
    return out
