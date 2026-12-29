"""How a climber's stems spread over a wall. Pure Python, no mesh.

Places are scattered over the free wall, none nearer to another than the species keeps its stems apart: the map of what can be
taken. From the roots the growth reaches each place by the way that costs it least, where up is cheap, sideways dearer and down
the dearest, and rough parts of the wall slow it. So every place has one stem to it, stems part and never meet again, none
crosses an opening, and stopping early leaves an uneven edge. The share of the places taken is the cover.
"""
import heapq
import math
from collections.abc import Iterable
from dataclasses import dataclass, replace
from itertools import pairwise

from core.mesh import Vec3, dot, lerp, norm, sub
from core.streams import Streams
from core.vegetation.branches import BRANCH, STEM, TWIG, Branch, Root, Stems, crossing
from core.vegetation.paint import noise

from .kinds import Climbing
from .wall import CLEAR, LOW, Wall

RISE = (0.0, 0.07, 0.15)            # the first points of a stem: straight up out of the ground, m
ROOT = Root(0.25, 0.012, 0.03, 5, 0.2, 0.0)
REACH = 1.9             # a stem steps this far at the most, of the distance between places
GAPS = (1.0, 1.6, 2.5)  # and where the growth can get no further, by so much more
SPILL = 0.04            # the stems that run ahead take so much of the wall more than is meant for them, at the most
FEW = 12                # a growth of so few places has no stems that run ahead
ROUGH = 0.75            # the size of the parts of a wall that are easy or hard to climb, m
OFF = 0.0015            # from a stem's skin to the wall, m
THIN = 0.0195           # a side stem is no thicker, m: over 2 cm core's wood would be blended into its parent, and through the wall
THICKEN = 0.37          # how fast a stem thickens with the places it feeds
SHARP = math.cos(math.radians(70))      # a stem that would turn more at one place ends there, and another goes on
NOTCH = math.cos(math.radians(72))       # and one that turns more where ledges meet goes straight over the notch
BARRED = 12             # steps through a thick stem, at the most, that a growth is made again without
COIL = 1.7              # and one that would come back on itself, by its length for its span
STEP = 0.001            # a stem that comes nearer to the wall or goes off it by more goes over an edge, m
PRESSED = 0.02          # and is laid on a face that it is in by less, m
# form -> what a metre to the left, to the right and down costs, one up being 1
WAYS = {"column": (2.7, 2.7, 6.0), "fan": (1.15, 1.15, 3.5), "leaning": (2.6, 0.8, 4.0), "curtain": (1.7, 1.7, 5.0)}


@dataclass(frozen=True)
class Vines:
    branches: tuple[Branch, ...]
    ages: tuple[tuple[float, ...], ...]         # of each branch at each point: 1 by the root, 0 at the growth's edge
    taken: tuple[tuple[float, float], ...]      # the places it reached, x and z
    within: int                                 # how many it could reach


def _scattered(wall: Wall, top: float, apart: float, seeded: Streams) -> tuple[list[tuple[float, float]], dict]:
    """Places on the free wall, `apart` or more, and the cells they are in."""
    dice, places, cells = seeded("places"), [], {}
    half, side = wall.width / 2 - CLEAR, apart / math.sqrt(2.0)
    for _ in range(round(7.0 * 2.0 * half * (top - LOW) / apart ** 2)):
        x, z = dice.draw((-half, half)), dice.draw((LOW, top))
        i, j = math.floor(x / side), math.floor(z / side)
        if (i, j) in cells or not wall.free(x, z):
            continue
        if any(math.dist((x, z), places[k]) < apart for a in range(i - 2, i + 3) for b in range(j - 2, j + 3)
               for k in (cells.get((a, b)),) if k is not None):
            continue
        cells[i, j] = len(places)
        places.append((x, z))
    return places, cells


def _roots(wall: Wall, form: str, mirrored: bool, seeded: Streams) -> list[float]:
    """Where its roots stand along the wall's foot, 0.35 m apart or more, or one. A growth that leans has them near
    the side it leans away from."""
    dice, feet = seeded("roots"), wall.feet()
    room = sum(b - a for a, b in feet)

    def at(share: float) -> float:
        left = share * room
        for a, b in feet:
            if left <= b - a:
                return a + left
            left -= b - a
        return feet[-1][1]
    if form == "curtain":
        count = max(2, round(wall.width / dice.draw((0.9, 1.7))))
        wanted = [at((k + dice.draw((0.15, 0.85))) / count) for k in range(count)]
    elif form == "leaning":
        shares = [dice.draw((0.02, 0.28)) + 0.12 * k for k in range(seeded("how many roots").pick((1, 1, 2)))]
        wanted = [at(1.0 - share if mirrored else share) for share in shares]
    else:
        middle = dice.draw((0.08, 0.92))
        wanted = [at(min(1.0, max(0.0, middle + side))) for side in seeded("how many roots").pick(((0.0,), (0.0,), (-0.12, 0.12)))]
    out: list[float] = []
    for x in wanted:
        if all(abs(x - other) >= 0.35 for other in out):
            out.append(x)
    return out


def _reached(wall: Wall, species: Climbing, form: str, mirrored: bool, top: float, roots: list[float], barred: set[tuple[int, int]],
             seeded: Streams):
    """The places, the place each is reached from, and the cost to it."""
    salt = int(seeded("rough").draw((0, 1e6)))
    places, cells = _scattered(wall, top, species.apart, seeded)
    left, right, down = WAYS[form]
    if mirrored:
        left, right = right, left
    side, reach = species.apart / math.sqrt(2.0), REACH * species.apart
    hard = [0.45 + 2.0 * noise((x, 0.0, z), ROUGH, salt) ** 2 + 0.55 * noise((x, 0.0, z), 0.12, salt + 1) for x, z in places]
    cost, before = [math.inf] * len(places), [-1] * len(places)
    done, queue = [False] * len(places), []

    def spread(a: tuple[float, float], start: float, index: int, reach: float, near: int) -> None:
        i, j = math.floor(a[0] / side), math.floor(a[1] / side)
        for m in range(i - near, i + near + 1):
            for n in range(j - near, j + near + 1):
                k = cells.get((m, n))
                if k is None or done[k] or (index, k) in barred:
                    continue
                dx, dz = places[k][0] - a[0], places[k][1] - a[1]
                far = math.hypot(dx, dz)
                if far > reach or far == 0.0:
                    continue
                whole = start + hard[k] * math.sqrt((dx * (right if dx > 0.0 else left)) ** 2 + (dz * (1.0 if dz > 0.0 else down)) ** 2)
                if whole < cost[k] and wall.passes(a, places[k]):
                    cost[k], before[k] = whole, index
                    heapq.heappush(queue, (whole, k))
    # a root climbs onto the places over it alone; -2 - r stands for root r. Where the places leave a gap, as in a strip between two
    # windows, a stem reaches further to go on
    for far in GAPS:
        for r, x in enumerate(roots):
            spread((x, RISE[-1]), 0.0, -2 - r, 3.0 * far * species.apart, math.ceil(3.0 * far * math.sqrt(2.0)))
        for k in [k for k in range(len(places)) if done[k]]:
            spread(places[k], cost[k], k, far * reach, math.ceil(far * REACH * math.sqrt(2.0)))
        while queue:
            whole, k = heapq.heappop(queue)
            if not done[k]:
                done[k] = True
                spread(places[k], whole, k, far * reach, math.ceil(far * REACH * math.sqrt(2.0)))
        if all(done):
            break
    return places, before, cost


def _taken(before, cost, share: float, runners: str, seeded: Streams) -> tuple[list[int], int]:
    """The places that are reached first, a share of all that can be, and the ones on the way of a few stems that run ahead."""
    order = sorted((k for k, c in enumerate(cost) if c < math.inf), key=lambda k: (cost[k], k))
    count = max(3, round(share * len(order)))
    first, ahead = order[:count], order[count:]
    if runners == "none" or not ahead or count <= FEW:
        return first, len(order)
    limit = 1.45 * cost[first[-1]]
    ahead = [k for k in ahead if cost[k] < limit]
    room = max(2, round((0.05 if runners == "many" else 0.02) * count))
    first = first[:count - room]
    inside, more = set(first), []
    for n in range(40):
        if len(more) >= room or not ahead:
            break
        k, way = seeded("runner", n).pick(ahead), []
        while k >= 0 and k not in inside:
            way.append(k)
            k = before[k]
        way = way[max(0, len(more) + len(way) - room - max(2, round(SPILL * len(order)))):]
        inside.update(way)
        more += way[::-1]
    # in the order in which they are reached, so that each comes after the one before it
    return sorted(first + more, key=lambda k: (cost[k], k)), len(order)


def grow_vines(wall: Wall, species: Climbing, form: str, mirrored: bool, runners: str, share: float, stout: float,
               seeded: Streams) -> Vines:
    """The stems over `share` of what the species can reach of a wall. Where the thick stems of two roots would touch, one of the
    roots is left out and the other has the wall; where a side stem would run through a thick one, it goes another way."""
    roots, barred = _roots(wall, form, mirrored, seeded), set()
    while True:
        vines, through = _from_roots(roots, barred, wall, species, form, mirrored, runners, share, stout, seeded)
        stems = [branch for branch in vines.branches if branch.order == STEM]
        touching = next((two for k, two in enumerate(stems) if any(crossing(one, two, 0.0) > 0.0 for one in stems[:k])), None)
        if touching is None:
            if through is None or len(barred) == BARRED:
                return vines
            barred.add(through)
            continue
        roots = [x for x in roots if x != touching.points[0][0]]


def _from_roots(roots: list[float], barred: set[tuple[int, int]], wall: Wall, species: Climbing, form: str, mirrored: bool, runners: str,
                share: float, stout: float, seeded: Streams) -> tuple[Vines, tuple[int, int] | None]:
    """The growth from these roots without the `barred` steps from place to place, and the first of its own that runs through a
    thick stem."""
    top = min(wall.height - CLEAR, species.climbs)
    places, before, cost = _reached(wall, species, form, mirrored, top, roots, barred, seeded)
    kept, within = _taken(before, cost, share, runners, seeded)
    ends = max((cost[k] for k in kept), default=1.0)
    feeds, after = {k: 1 for k in kept}, {k: [] for k in kept}
    for r in range(len(roots)):
        feeds[-2 - r], after[-2 - r] = 1, []
    for k in reversed(kept):
        feeds[before[k]] += feeds[k]
    for k in kept:
        after[before[k]].append(k)
    for k in after:
        after[k].sort(key=lambda n: (-feeds[n], n))
    spots = _smoothed(wall, places, roots, kept, before, after)

    def radius(k: int) -> float:
        return min(species.stem, stout * species.tip * feeds[k] ** THICKEN)
    branches, ages, reached = [], [], []
    waiting = [(-2 - r, -1, 0) for r in range(len(roots)) if after[-2 - r]][::-1]      # (place it goes to, branch and node it leaves)
    while waiting:
        k, parent, node = waiting.pop()
        grounded, index = parent < 0, len(branches)
        if grounded:
            thick, x = radius(k), roots[-2 - k]
            points = [(x, -(1.45 * thick + OFF), z) for z in RISE]
            radii, old, sides = [thick] * 3, [1.0] * 3, [None, None, k]
        else:
            carrier = branches[parent]
            thick = min(THIN, carrier.radii[node], radius(k))
            points, radii, old, sides = [carrier.points[node]], [thick], [ages[parent][node]], [None]
        way, own = after[k][:1] if grounded else [k], []
        while way:
            n = way[0]
            r = min(radii[-1], radius(n))
            p = (spots[n][0], -(r + OFF), spots[n][1])
            if len(points) > 1 and _turns_back(points, p):
                break           # it goes on as a side stem of this one's end
            points.append(p)
            radii.append(r)
            old.append(1.0 - cost[n] / ends)
            sides.append(n)
            own.append(n)
            way = after[n][:1]
        branches.append(Branch(STEM if grounded else BRANCH, parent, node, tuple(points), tuple(radii), (k,)))        # named by the place it grows to
        ages.append(tuple(old))
        reached.append(own)
        waiting += [(n, index, len(points) - 1) for n in way]
        for at, n in enumerate(sides):
            if n is not None:
                waiting += [(m, index, at) for m in after[n][1:][::-1]]
    branches, ages, nodes = _over_ledges(wall, branches, ages)
    # a side stem that would run through one of the thick stems is left out, with what it carries
    solid, place, out, through = Stems(tuple(branches)), {-1: -1}, [], None
    for index, branch in enumerate(branches):
        if branch.order != STEM and solid.hit(branch):
            pieces = (slice(a, b + 1) for a, b in pairwise(nodes[index]))
            through = through or next((before[n], n) for n, piece in zip(reached[index], pieces) if solid.hit(
                replace(branch, points=branch.points[piece], radii=branch.radii[piece])))
        elif branch.parent in place:
            place[index] = len(out)
            out.append(index)
    vines = Vines(tuple(replace(branches[k], parent=place[branches[k].parent]) for k in out), tuple(ages[k] for k in out),
                  tuple(spots[n] for k in out for n in reached[k]), within)
    return vines, through


def _over_ledges(wall: Wall, branches: list[Branch], ages: list[tuple[float, ...]]
                 ) -> tuple[list[Branch], list[tuple[float, ...]], list[list[int]]]:
    """The stems laid over what stands out of the wall, with points more where they bend for it; and where each of their points
    has gone. All go over a ledge as the thickest does, so that none is off the one that carries it."""
    if not wall.ledges:
        return branches, ages, [list(range(len(branch.points))) for branch in branches]
    out, older, nodes, thick = [], [], [], max((branch.radii[0] for branch in branches), default=0.0)
    for branch, old in zip(branches, ages):
        points, radii, aged, own = [], [], [], []

        def put(p: Vec3, r: float, age: float) -> None:
            points.append((p[0], p[1] - wall.surface(p[0], p[2], thick), p[2]))
            radii.append(r)
            aged.append(age)
        for k, (p, r, age) in enumerate(zip(branch.points, branch.radii, old)):
            if k:
                q, wide = branch.points[k - 1], branch.radii[k - 1]
                for t in wall.bends(q, p, thick):
                    put(lerp(q, p, t), wide + t * (r - wide), old[k - 1] + t * (age - old[k - 1]))
            own.append(len(points))
            put(p, r, age)
        node = branch.node
        if branch.parent >= 0:
            node = nodes[branch.parent][node]
            points[0] = out[branch.parent].points[node]
        _bridged(points)
        out.append(replace(branch, node=node, points=tuple(points), radii=tuple(radii)))
        older.append(tuple(aged))
        nodes.append(own)
    return out, older, nodes


def _bridged(points: list[Vec3]) -> None:
    """A stem that would dip into the notch between two ledges goes straight over it."""
    for _ in range(4):
        for k in range(1, len(points) - 1):
            a, b, c = points[k - 1:k + 2]
            if dot(norm(sub(b, a)), norm(sub(c, b))) < NOTCH:
                points[k] = b[0], min(b[1], lerp(a, c, math.dist(a, b) / (math.dist(a, b) + math.dist(b, c)))[1]), b[2]


def _turns_back(points: list[Vec3], p: Vec3) -> bool:
    a, b = points[-2], points[-1]
    one, two = (b[0] - a[0], b[2] - a[2]), (p[0] - b[0], p[2] - b[2])
    if one[0] * two[0] + one[1] * two[1] < SHARP * math.hypot(*one) * math.hypot(*two):
        return True
    line = (*points, p)
    return sum(map(math.dist, line, line[1:])) > COIL * math.dist(line[0], p)


def _smoothed(wall: Wall, places, roots, kept, before, after) -> dict[int, tuple[float, float]]:
    """The places drawn towards the line of the stem they are on, twice, where the wall is free there."""
    spots = {k: places[k] for k in kept} | {-2 - r: (x, RISE[-1]) for r, x in enumerate(roots)}
    for _ in range(2):
        moved = dict(spots)
        for k in kept:
            if after[k]:
                a, b, c = spots[before[k]], spots[k], spots[after[k][0]]
                p = tuple(0.25 * m + 0.5 * n + 0.25 * o for m, n, o in zip(a, b, c))
                if (p[1] >= LOW - 0.01 and wall.free(*p) and wall.passes(moved[before[k]], p)
                        and all(wall.passes(p, spots[n]) for n in after[k])):
                    moved[k] = p
        spots = moved
    return spots


# ---------- at a coarser level of detail ---------------------------------------

def corners(stem: Branch) -> list[int]:
    """The points where a stem on the wall goes up onto a ledge or down from it: cut short there, it would go through the edge."""
    if stem.order == TWIG:
        return []
    off = [-(p[1] + r) for p, r in zip(stem.points, stem.radii)]
    return [k for k in range(1, len(off) - 1) if max(abs(off[k] - off[k - 1]), abs(off[k] - off[k + 1])) > STEP]


def off_wall(verts: Iterable[Vec3], wall: Wall) -> tuple[Vec3, ...]:
    """The points of the stems' mesh, those that a tube of fewer and so wider sides has a little way in the wall or in a ledge's face laid on it."""
    out = []
    for x, y, z in verts:
        face = -wall.under((x, z, x, z))
        out.append((x, face, z) if face < y < face + PRESSED or y > 0.0 else (x, y, z))
    return tuple(out)
