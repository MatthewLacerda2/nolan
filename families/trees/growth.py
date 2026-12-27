"""The skeleton of a tree: every stem, limb, branch, branchlet and twig as a line with its radii, and
where each leaves the one that carries it. Pure Python, no mesh.

Recursive branching from a species' numbers (after Weber and Penn, 1995): each order leaves its
parent at the species' spacings and angles, alternately to either side, and wanders on its way. The
stems and limbs head for a place of their own on the crown's envelope, so that together they fill it,
each with a clump of branches at its end; and they kink where a branch leaves them. The radii come last, from what each point carries (da Vinci's
rule: at a fork, r to the power `share` adds up), so nothing is thicker than what holds it.
"""
import math
from dataclasses import dataclass

from core.mesh import Vec3, add, cross, dot, lerp, norm, scale, sub
from core.streams import Stream, Streams

from .crown import Crown
from .kinds import Species
from .spec import TreeSpec
from .structure import Frame, Variants, seeded_by

GOLDEN = math.radians(137.5)
RUBS = 0.01                             # a branch this near a stem it does not grow on is pruned, m
TIP = 0.003                             # the least radius, m
OVER = 0.6                              # a limb rises about this far over the crown's envelope at most, m
TURN = math.cos(math.radians(50))       # the most a line turns at one point
ELBOW = math.radians(48)                # and from ARM metres before a point to as far after it: heavy wood sweeps
ARM = 2.0
FIRMER = (1.0, 1.8, 3.0, 5.0)           # times its species' `pull`: what a line with an elbow is drawn again by
INNER, OUTER = 0.12, 0.4                # of the crown's radius: a limb that starts past the one stays on its side of the
#                                         axis, and past the other ends further out still,
OUT = 0.5                               # by this at least, m
NARROW = 0.74                           # of its envelope's width: a crown's limbs together span more than this, or they
WIDER = (1.0, 1.15, 1.3)                # reach further, by these
HEIR = 1.5                              # a limb this many times as long as what is left of its stem takes its place:
HEIR_ANGLE = math.radians(42)           # it leaves at no more than this
STEM, LIMB, BRANCH, BRANCHLET, TWIG = range(5)


@dataclass(frozen=True)
class Branch:
    order: int                          # STEM to TWIG
    parent: int                         # its index in the skeleton, -1 for the trunk
    node: int                           # the point of the parent it leaves from
    points: tuple[Vec3, ...]            # the first is that point
    radii: tuple[float, ...]
    place: tuple[int, ...]              # where it stands, for the names of its streams


class _Line:
    """A branch while the tree grows."""

    def __init__(self, order: int, parent: int, node: int, points: list[Vec3], place: tuple) -> None:
        self.order, self.parent, self.node, self.points, self.place = order, parent, node, points, place
        self.length = sum(math.dist(p, q) for p, q in zip(points, points[1:]))

    def direction(self, k: int) -> Vec3:
        return norm(sub(self.points[min(k + 1, len(self.points) - 1)], self.points[max(k - 1, 0)]))


def _off(axis: Vec3, up: Vec3, angle: float, roll: float) -> Vec3:
    """The direction `angle` off an axis, turned about it by `roll` from the side that is up."""
    side = sub(up, scale(axis, dot(up, axis)))
    side = norm(side) if dot(side, side) > 1e-6 else (1.0, 0.0, 0.0)
    other = cross(axis, side)
    out = add(scale(side, math.cos(roll)), scale(other, math.sin(roll)))
    return norm(add(scale(axis, math.cos(angle)), scale(out, math.sin(angle))))


def _stray(dice: Stream, by: float) -> Vec3:
    return (dice.draw((-by, by)), dice.draw((-by, by)), dice.draw((-by, by)))


def _turned(d: Vec3, wanted: Vec3) -> Vec3:
    """`wanted`, or as near to it as a line that runs along `d` may turn at one point."""
    wanted = norm(wanted)
    return wanted if dot(d, wanted) > TURN else norm(add(scale(d, 0.75), scale(wanted, 0.6)))


def _under(p: Vec3, d: Vec3, goal: Vec3, step: float, crown: Crown, arch: float) -> Vec3:
    """`d`, levelled out where a line would loop over the crown or its own end: the nearer, the flatter."""
    roof = max(crown.roof(p) + OVER, goal[2])       # a goal past the envelope is still within reach
    climb = max(0.0, min(roof, goal[2] + arch) - p[2]) / (3.0 * step)
    if d[2] <= climb:
        return d
    out = (d[0] + 0.3 * (goal[0] - p[0]), d[1] + 0.3 * (goal[1] - p[1]), 0.0)
    level = math.sqrt(1.0 - climb * climb)
    return add(scale(norm(out), level), (0.0, 0.0, climb))


def _toward(start: Vec3, d: Vec3, goal: Vec3, step: float, wander: float, crown: Crown,
            species: Species, dice: Stream) -> list[Vec3]:
    """A line from `start` that sets off along `d` and wanders to `goal`, under the crown's roof and at most
    about the species' `arch` over its end. At least one step long, however near the goal is. One that would
    bend at an elbow is drawn to its goal sooner."""
    strays: list[Vec3] = []             # the same each time
    best, least = [], math.inf
    for firmer in FIRMER:
        points = _drawn(start, d, goal, step, wander, crown, species, firmer * species.pull, strays, dice)
        turn = _elbow(points, step)
        if turn < least:
            best, least = points, turn
        if turn < ELBOW:
            break
    return best


def _drawn(start: Vec3, d: Vec3, goal: Vec3, step: float, wander: float, crown: Crown, species: Species,
           pull: float, strays: list[Vec3], dice: Stream) -> list[Vec3]:
    points, p = [start], start
    whole = math.dist(start, goal)
    for k in range(max(1, int(3 * whole / step))):
        left = math.dist(p, goal)
        if k and (left < 1.4 * step or (left < 3 * step and dot(d, sub(goal, p)) < 0.5 * left)):
            break               # there, or past it
        if k == len(strays):
            strays.append(_stray(dice, wander * (1.6 if k % 3 == 2 else 0.5)))
        # drawn the harder the longer it has run, not the nearer it is: so it cannot circle its goal
        toward = lerp(d, norm(sub(goal, p)), min(1.0, pull + 0.55 * (k * step / whole) ** 1.5))
        d = _turned(d, _under(p, norm(add(toward, strays[k])), goal, step, crown, species.arch))
        p = add(p, scale(d, step))
        points.append(p)
    return points


def _elbow(points: list[Vec3], step: float) -> float:
    """The most a line turns within ARM metres to either side of a point, radians."""
    arm = max(1, round(ARM / step))
    turns = (dot(norm(sub(q, p)), norm(sub(r, q))) for p, q, r in zip(points, points[arm:], points[2 * arm:]))
    return math.acos(max(-1.0, min(1.0, min(turns, default=1.0))))


def _wander(start: Vec3, d: Vec3, length: float, step: float, wander: float, rise: float,
            dice: Stream) -> list[Vec3]:
    """A line `length` long that sets off along `d`, wanders and turns up by `rise` on the way."""
    count = max(1, round(length / step))
    points, p = [start], start
    for _ in range(count):
        d = norm(add(add(d, (0.0, 0.0, rise / count)), _stray(dice, wander)))
        p = add(p, scale(d, length / count))
        points.append(p)
    return points


def _trunk(v: Variants, frame: Frame, species: Species, seeded: Streams) -> tuple[list[Vec3], int]:
    """The trunk's line to the top of the stem it becomes, and the point where the others leave."""
    dice = seeded("trunk line")
    lean, points = math.tan(math.radians(frame.lean)), [(0.0, 0.0, 0.0)]
    count = max(6, round(frame.fork / 0.4))
    side = (math.cos(frame.toward), math.sin(frame.toward))
    sway = dice.draw((-0.5, 0.5)) * frame.dbh * 0.6
    for k in range(1, count + 1):
        t = k / count
        off = lean * frame.fork * (t if v.trunk != "swept" else math.sin(t * math.pi / 2) ** 1.5 * 0.7)
        bow = sway * math.sin(math.pi * t)
        points.append((side[0] * off - side[1] * bow, side[1] * off + side[0] * bow, frame.fork * t))
    return points, count


def _stems(v: Variants, frame: Frame, species: Species, seeded: Streams) -> list[_Line]:
    foot, fork = _trunk(v, frame, species, seeded)
    head, crown = foot[-1], frame.crown
    turn = seeded("stems' turn").draw((0.0, 2 * math.pi))
    lines = []
    for k in range(v.stems):
        dice = seeded("stem", k)
        azimuth = turn + 2 * math.pi * k / v.stems + dice.draw((-0.35, 0.35))
        inside, up, steep = dice.draw((0.0, 1.0)), dice.draw((0.0, 1.0)), dice.draw((0.0, 1.0))
        if v.form == "leader":
            goal = crown.surface(0.96, azimuth, 0.5 * inside)
            away = 0.0
        elif v.form == "fork":
            goal = crown.surface(0.88 + 0.1 * up, azimuth, 0.4 + 0.35 * inside)
            away = math.radians(18 + 16 * steep)
        elif v.form == "vase":      # steep, then over and out; the first makes the top
            goal = (crown.surface(0.97, azimuth, 0.2 + 0.3 * inside) if k == 0 else
                    crown.surface(0.62 + 0.3 * up, azimuth, 0.72 + 0.24 * inside))
            away = math.radians(9 + 11 * steep)
        else:
            up = 1.0 - 0.3 * up if k == 0 else up       # one of them makes the top
            goal = crown.surface(0.68 + 0.28 * up, azimuth, 0.55 + 0.3 * inside)
            away = math.radians(26 + 20 * steep)
        axis = norm(sub(foot[-1], foot[-3]))
        out = (math.cos(azimuth), math.sin(azimuth), 0.0)
        d = norm(add(scale(axis, math.cos(away)), scale(out, math.sin(away))))
        node = fork if k == 0 else max(2, fork - (k - 1) // 2 - (1 if v.stems > 3 and k % 2 else 0))
        start = head if k == 0 else foot[node]
        line = _toward(start, d, goal, species.steps[0], species.limb_wander * 0.55, crown, species,
                       seeded("stem line", k))
        if k == 0:
            lines.append(_Line(STEM, -1, 0, foot[:-1] + line, (0,)))
        else:
            lines.append(_Line(STEM, 0, node, line, (k,)))
    return lines


def _crown(stems: list[_Line], v: Variants, frame: Frame, species: Species, seeded: Streams) -> list[_Line]:
    """The limbs of every stem. Where few of them happen to reach far, and the crown would be much narrower than its
    envelope, they all reach further."""
    for wider in WIDER:
        limbs = _reaching(stems, wider, v, frame, species, seeded)
        xs, ys, _ = zip(*(p for line in stems + limbs for p in line.points))
        if max(xs) - min(xs) + max(ys) - min(ys) > NARROW * 4 * frame.crown.radius:
            break
    return limbs


def _reaching(stems: list[_Line], wider: float, v: Variants, frame: Frame, species: Species,
              seeded: Streams) -> list[_Line]:
    return [limb for index, stem in enumerate(stems) for limb in _limbs(stem, index, stems, wider, v, frame, species, seeded)]


def _limbs(stem: _Line, index: int, stems: list[_Line], wider: float, v: Variants, frame: Frame, species: Species,
           seeded: Streams) -> list[_Line]:
    """The limbs up one stem, each to its own place on the envelope."""
    crown, dice = frame.crown, seeded("limbs", index)
    spread = 1.0 if v.stems == 1 else 1.0 + 0.35 * v.stems
    turn = dice.draw((0.0, 2 * math.pi))
    low = frame.fork + (0.0 if v.stems == 1 else species.bare_stems * (crown.top - crown.base))
    out, k, tried = [], 0, -1
    z = low
    last = stem.points[-1][2] - 0.1 * (crown.top - crown.base)
    while z < last:
        node = min(range(2, len(stem.points) - 1), key=lambda i: abs(stem.points[i][2] - z))
        if node > tried:
            tried = node
            limb = _limb(stem, index, node, turn + k * GOLDEN, wider, v, frame, species, seeded)
            low = min(p[2] for p in limb.points) < frame.crown.base
            if not low and not any(other is not stem and _meet(limb, other, 0.6 * frame.dbh, species.steps[0]) for other in stems):
                out.append(limb)            # one that hangs low or rubs on another stem is pruned
        k += 1
        z += dice.draw(species.limb_spacing) * spread * _coarse(frame, species)
    return out


def _meet(limb: _Line, stem: _Line, near: float, step: float) -> bool:
    """Whether a limb comes nearer than `near` to a stem it does not grow on, whose points are `step` apart."""
    near = max(near, 0.7 * step)            # between two of the stem's points too
    return any(abs(p[2] - q[2]) < near and math.dist(p, q) < near for p in limb.points[2:] for q in stem.points)


def _coarse(frame: Frame, species: Species) -> float:
    """How far apart limbs and branches stand, beside a middling tree's: they stay about as many."""
    return (frame.dbh / species.middling) ** 0.45


def _limb(stem: _Line, index: int, node: int, azimuth: float, wider: float, v: Variants, frame: Frame,
          species: Species, seeded: Streams) -> _Line:
    crown, dice, p = frame.crown, seeded("limb", index, node), stem.points[node]
    if v.stems > 1:         # outward, to the stem's own side
        own = math.atan2(p[1], p[0])
        azimuth = own + math.remainder(azimuth, 2 * math.pi) * 0.75
    azimuth += dice.draw((-0.3, 0.3))
    share = max(0.0, (p[2] - crown.base) / (crown.top - crown.base))
    over = tuple(low + (high - low) * share for low, high in zip(*species.limb_goal))
    high, reach = max(0.03, min(0.97, share + (1.0 - share) * dice.draw(over))), wider * dice.draw(species.limb_reach)
    goal = crown.surface(high, azimuth, reach)
    # one that starts off the axis does not cross it, and from far out it goes on outward, and low enough for the
    # crown to have room there
    far = math.hypot(p[0], p[1])
    if far > INNER * crown.radius:
        own, least = math.atan2(p[1], p[0]), far + OUT if far > OUTER * crown.radius else 0.5 * far
        while (goal[0] * p[0] + goal[1] * p[1]) / far < least and high > max(0.06, share - 0.1):
            high -= 0.03
            azimuth = own + 0.7 * math.remainder(azimuth - own, 2 * math.pi)
            goal = crown.surface(high, azimuth, reach)
    lowest, highest = species.limb_angle
    off = math.radians(lowest + (highest - lowest) * share + dice.draw((-8.0, 8.0)))
    # near its end a stem carries no limb that crosses the crown, and one that outgrows it goes on along it, inside the crown
    left = sum(math.dist(a, b) for a, b in zip(stem.points[node:], stem.points[node + 1:]))
    far, axis = math.dist(p, goal), stem.direction(node)
    if far > HEIR * left:
        off, way, far = min(off, HEIR_ANGLE), norm(sub(goal, p)), min(far, 2.0 * left + 3.0)
        while dot(way, axis) < math.cos(1.2 * HEIR_ANGLE):
            nearer = norm(add(way, scale(axis, 0.1)))
            if not crown.holds(add(p, scale(nearer, far)), 1.05):
                break               # no further than the crown goes: there it bends over instead
            way = nearer
        goal = add(p, scale(way, far))
    out = norm((goal[0] - p[0], goal[1] - p[1], 0.0))
    side = norm(sub(out, scale(axis, dot(out, axis))))
    d = norm(add(scale(axis, math.cos(off)), scale(side, math.sin(off))))
    line = _toward(p, d, goal, species.steps[1], species.limb_wander, crown, species,
                   seeded("limb line", index, node))
    return _Line(LIMB, index, node, line, (index, node))


def _offshoots(line: _Line, index: int, order: int, frame: Frame, species: Species,
               seeded: Streams) -> list[_Line]:
    """The next order's branches along one line, alternately to either side."""
    how = species.orders[order - BRANCH]
    dice = seeded("offshoots", order, *line.place)
    side = 1.0 if dice.share() < 0.5 else -1.0
    first = how.first * line.length
    if line.order == STEM:
        first = max(first, 0.62 * line.length)
    out, gone, want = [], 0.0, first
    for k in range(1, len(line.points)):
        gone += math.dist(line.points[k - 1], line.points[k])
        if gone < want or k == len(line.points) - 1:
            continue
        want = gone + dice.draw(how.spacing) * (_coarse(frame, species) if order == BRANCH else 1.0)
        side = -side
        angle = math.radians(dice.draw(how.angle))
        roll = side * math.radians(dice.draw((20.0, 130.0)))
        size, least = dice.draw((0.75, 1.15)), dice.draw(how.least)
        d = _off(line.direction(k), (0.0, 0.0, 1.0), angle, roll)
        p = line.points[k]
        length = how.length * size * (line.length - gone) + least
        length = max(0.6 * least, min(length, frame.crown.room(p, d, length) + 0.3))
        points = _wander(p, d, length, how.step, how.wander, how.rise,
                         seeded("offshoot line", order, *line.place, k))
        if min(q[2] for q in points) < frame.crown.base:
            continue            # pruned, to clear the street
        out.append(_Line(order, index, k, points, (*line.place, k)))
    return out


def grow(spec: TreeSpec, v: Variants, frame: Frame) -> tuple[Branch, ...]:
    """The whole skeleton, each branch after the one that carries it."""
    species, seeded = spec.species, seeded_by(spec)
    lines = _stems(v, frame, species, seeded)
    lines += _crown(lines, v, frame, species, seeded)
    start = 0
    for order in (BRANCH, BRANCHLET, TWIG):
        done = len(lines)
        for index in range(0 if order == BRANCH else start, done):
            lines += _offshoots(lines[index], index, order, frame, species, seeded)
        start = done
    branches = _with_radii(lines, frame, species)
    while True:
        stems = Stems(branches)
        hit = {k for k, branch in enumerate(branches) if branch.order != STEM and stems.hit(branch, RUBS)}
        if not hit:
            return branches
        lines = _without(lines, hit)        # what is left may be a little thicker for it: look again
        branches = _with_radii(lines, frame, species)


def _without(lines: list[_Line], pruned: set[int]) -> list[_Line]:
    """The lines but for the pruned ones and all that grows on them."""
    kept, now = [], {-1: -1}        # a line's index -> what it becomes
    for index, line in enumerate(lines):
        if index not in pruned and line.parent in now:
            now[index] = len(kept)
            kept.append(_Line(line.order, now[line.parent], line.node, line.points, line.place))
    return kept


class Stems:
    """A tree's stems, to ask what else runs into them."""

    def __init__(self, branches: tuple[Branch, ...]) -> None:
        self.thickest = max(branch.radii[0] for branch in branches)
        self.floors: dict[int, list] = {}           # a metre of height -> the pieces of stem in it
        for index, stem in enumerate(branches):
            if stem.order == STEM:
                for a, b, wide in zip(stem.points, stem.points[1:], stem.radii):
                    box = (min(a[0], b[0]) - wide, max(a[0], b[0]) + wide, min(a[1], b[1]) - wide, max(a[1], b[1]) + wide)
                    for floor in range(math.floor(min(a[2], b[2])), math.floor(max(a[2], b[2])) + 1):
                        self.floors.setdefault(floor, []).append((index, *box, a, b, wide))

    def hit(self, branch: Branch, near: float = 0.0) -> tuple[int, float] | None:
        """A stem that a branch does not grow on and that it runs into, or comes nearer to than `near`,
        and how far their surfaces overlap there, m."""
        (x0, x1), (y0, y1), (z0, z1) = ((min(line), max(line)) for line in zip(*branch.points))
        thick = branch.radii[0] + near
        reach = self.thickest + thick
        x0, x1, y0, y1 = x0 - thick, x1 + thick, y0 - thick, y1 + thick
        for floor in range(math.floor(z0 - reach), math.floor(z1 + reach) + 1):
            for index, left, right, front, back, a, b, wide in self.floors.get(floor, ()):
                if index == branch.parent or right < x0 or left > x1 or back < y0 or front > y1:
                    continue
                for c, d, r in zip(branch.points, branch.points[1:], branch.radii):
                    over = wide + r - _apart(a, b, c, d)
                    if over > -near:
                        return index, over
        return None


def _apart(a: Vec3, b: Vec3, c: Vec3, d: Vec3) -> float:
    """The least distance between two pieces of line, a to b and c to d."""
    one, two, gap = sub(b, a), sub(d, c), sub(a, c)
    aa, bb, ab = dot(one, one), dot(two, two), dot(one, two)
    ag, bg = dot(one, gap), dot(two, gap)
    square = aa * bb - ab * ab
    s = min(1.0, max(0.0, (ab * bg - bb * ag) / square)) if square > 1e-12 else 0.0
    t = min(1.0, max(0.0, (ab * s + bg) / bb))
    s = min(1.0, max(0.0, (ab * t - ag) / aa))
    return math.dist(add(a, scale(one, s)), add(c, scale(two, t)))


def _with_radii(lines: list[_Line], frame: Frame, species: Species) -> tuple[Branch, ...]:
    """Each point as thick as what it carries asks for: the wood's whole length beyond it."""
    carried = [[0.0] * len(line.points) for line in lines]
    for index in range(len(lines) - 1, -1, -1):         # a branch comes after its parent
        line, load = lines[index], carried[index]
        for k in range(len(load) - 2, -1, -1):
            load[k] += load[k + 1] + math.dist(line.points[k], line.points[k + 1])
        if line.order == LIMB:          # one that has had light all its life, low on the tree, is the heavier for it
            low = max(0.0, 1.0 - (line.points[0][2] - frame.fork) / (0.4 * (frame.crown.top - frame.fork)))
            load[:] = [(1.0 + (species.low_limbs - 1.0) * min(1.0, low)) * c for c in load]
        if line.parent >= 0:
            carried[line.parent][line.node] += load[0]
    whole, r = carried[0][0], frame.dbh / 2
    radii = [[max(TIP, r * (c / whole) ** (1.0 / species.share)) for c in load] for load in carried]
    for line, own in zip(lines, radii):
        if line.order in (STEM, LIMB):      # a fork narrows its stem over a metre, not at a point
            for _ in range(2):
                own[1:-1] = [(a + 2 * b + c) / 4 for a, b, c in zip(own, own[1:], own[2:])]
    for index in range(len(lines) - 1, -1, -1):
        own = radii[index]
        for k in range(len(own) - 2, -1, -1):
            own[k] = max(own[k], own[k + 1])
        if index:
            carrying, node = radii[lines[index].parent], lines[index].node
            carrying[node] = max(carrying[node], own[0])
    return tuple(Branch(line.order, line.parent, line.node, tuple(line.points), tuple(own), line.place)
                 for line, own in zip(lines, radii))
