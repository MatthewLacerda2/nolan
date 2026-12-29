"""How a climber's leaves lie on its wall. Pure Python, no mesh.

They hang as shingles: each faces out and a little up, its tip down and off the wall, in layers that are the deeper the older the
growth is. The foliage of trees and shrubs (core/vegetation/foliage.py) stands to both sides of a shoot, half of it in the wall.
"""
import math
from dataclasses import dataclass
from typing import NamedTuple

from core.mesh import Vec3, add, cross, dot, norm, scale, sub
from core.streams import Stream, Streams
from core.vegetation.branches import TWIG, Branch, Stems
from core.vegetation.leaf import Leaf, Shape
from core.vegetation.paint import noise

from ..shapes import SHAPES
from .kinds import Climbing
from .stems import COIL, Vines
from .wall import OVERHANG, Wall

GROUND = 0.004          # the least a leaf is over the ground, m
WALL = 0.003            # and off the wall, m
TRIES = 4               # a leaf that would hang over an opening is turned so often, then left out
PATCH = 0.7             # the size of the parts of a growth that are thick or thin, m
YOUNG = 0.22            # growth younger than this, of the whole, bears the smaller leaves
GAP = 0.9               # the size of a gap in the leaves, m
SMALL = 60              # a growth of fewer places has no gaps
FOOT_MOST = 0.33        # of the places of a growth, on a bare foot
BLOOMS = 3              # pieces of bracts at each place of a shoot that flowers
BRACT = 0.065           # and how far off the shoot they are at the most, m
SMALLER = 8             # times that a coarser level's leaf is made smaller where it has no room
NUDGE = 1e-4            # and moved past what it is to keep clear of, m
OPEN_HANG = 0.02        # of what arches off the wall, how near an opening its line may come, m


@dataclass(frozen=True)
class Bareness:
    """Where a growth has stems and no leaves: on a foot so high, m, its edge uneven, and in gaps."""
    foot: float
    gaps: float         # where the noise is under this
    salt: int

    def at(self, p: Vec3) -> bool:
        return p[2] < self.foot * (0.7 + 0.6 * noise(p, 0.4, self.salt)) or noise(p, GAP, self.salt + 1) < self.gaps


def bareness(vines: Vines, foot: float, gaps: float, seeded: Streams) -> Bareness:
    """A bare foot of `foot` metres, or as high as FOOT_MOST of the places are, and gaps that take the share `gaps` of the places."""
    salt = int(seeded("bare").draw((0, 1e6)))
    heights = sorted(z for _, z in vines.taken)
    rough = sorted(noise((x, 0.0, z), GAP, salt + 1) for x, z in vines.taken)
    return Bareness(min(foot, heights[int(FOOT_MOST * len(heights))]) if heights else 0.0, rough[int(gaps * len(rough))] if gaps and len(rough) >= SMALL else 0.0, salt)


class Extent(NamedTuple):
    """The box round a leaf."""
    x0: float
    x1: float
    y0: float
    y1: float
    z0: float
    z1: float


def extent(leaf: Leaf, shape: Shape) -> Extent:
    (ax, ay, az), (bx, by, bz), (cx, cy, cz), w = cross(leaf.along, leaf.face), leaf.along, leaf.face, leaf.width
    xs = [x * ax + y * bx + z * cx for x, y, z in shape.points]
    ys = [x * ay + y * by + z * cy for x, y, z in shape.points]
    zs = [x * az + y * bz + z * cz for x, y, z in shape.points]
    p, q, r = leaf.base
    return Extent(p + w * min(xs), p + w * max(xs), q + w * min(ys), q + w * max(ys), r + w * min(zs), r + w * max(zs))


def _laid(index: int, foot: Vec3, out: float, species: Climbing, shape: Shape, width: float, wall: Wall, seeded: Streams,
          *place: int | str) -> Leaf | None:
    """A leaf from a place on a stem, its foot `out` metres off it; None where it would hang over an opening."""
    least, most = species.petiole
    for k in range(TRIES):
        dice = seeded("hang", *place, k)
        tone = min(1.0, max(0.0, 0.18 + 0.42 * min(1.0, out / species.layer) + dice.draw((-0.14, 0.3))))
        turn, far = dice.draw((-0.95, 0.95)), dice.draw((least, 0.75 * most))
        lean, up, side = dice.draw((0.08, 0.42)), dice.draw((0.1, 0.5)), dice.draw((-0.3, 0.3))
        along = norm((math.sin(turn), -lean, -math.cos(turn)))
        face = (side, -1.0, up)
        face = norm(sub(face, scale(along, dot(face, along))))
        # the stalk goes to a side and a little up, and the blade hangs from its end
        way = dice.draw((-1.0, 1.0))
        flat = math.sqrt(max(0.0, far * far - min(out, far) ** 2)) if out < far else 0.0
        base = add(foot, (flat * way, -min(out, 0.8 * most), flat * dice.draw((-0.2, 0.9)) * math.sqrt(1.0 - way * way)))
        leaf = Leaf(index, foot, base, along, face, width, tone)
        box = extent(leaf, shape)
        off = WALL + wall.under((box.x0, box.z0, box.x1, box.z1))
        if box.y1 > -off:
            leaf = leaf._replace(base=(base[0], base[1] - box.y1 - off, base[2]))
        if (math.dist(foot, leaf.base) <= most and box.z0 >= GROUND and box.y0 - max(0.0, box.y1 + off) > -species.depth - wall.most
                and wall.over((box.x0, box.z0, box.x1, box.z1)) <= OVERHANG):
            return leaf
    return None


def shingled(vines: Vines, species: Climbing, wall: Wall, bare: Bareness, seeded: Streams) -> dict[str, list[Leaf]]:
    """The leaves by their shape: along every stem, the closer the older it is, none where it is `bare`."""
    full, young = species.leaves[0], species.leaves[-1]
    out: dict[str, list[Leaf]] = {name: [] for name in species.leaves}
    salt = int(seeded("thick and thin").draw((0, 1e6)))
    middle = sum(species.leaf_width) / 2
    # the metres of stem to a square metre of wall are about 1.15 of one over the distance between them
    apart = SHAPES[full].area * middle ** 2 * 1.15 / species.apart / species.area
    for index, (branch, ages) in enumerate(zip(vines.branches, vines.ages)):
        spacing, count = seeded("leaf spacing", *branch.place), 0
        want = spacing.share() * apart
        for a, b, one, two in zip(branch.points, branch.points[1:], ages, ages[1:]):
            step = math.dist(a, b)
            while want < step:
                t = want / step
                foot, age = add(a, scale(sub(b, a), t)), max(0.0, one + (two - one) * t)
                thick = noise(foot, PATCH, salt)
                want += apart * spacing.draw((0.6, 1.4)) / (0.5 + 0.75 * math.sqrt(age)) / (0.85 + 0.3 * thick)
                count += 1
                if bare.at(foot):
                    continue
                dice = seeded("leaf", *branch.place, count)
                small = age < YOUNG
                name = young if small else full
                width = dice.draw(species.leaf_width) * (0.72 + 0.28 * min(1.0, age / 0.3))
                layer = species.layer * (0.25 + 0.75 * min(1.0, 1.6 * age)) * (0.6 + 0.8 * thick) * math.sqrt(dice.share())
                leaf = _laid(index, foot, layer, species, SHAPES[name], width, wall, seeded, *branch.place, count)
                if leaf:
                    out[name].append(leaf)
            want -= step
        # and one on its end, or a bare tip would stand out
        end = branch.points[-1]
        if not bare.at(end):
            width = 0.7 * seeded("last leaf", *branch.place).draw(species.leaf_width)
            leaf = _laid(index, end, 0.2 * species.layer, species, SHAPES[young], width, wall, seeded, *branch.place, "last")
            if leaf:
                out[young].append(leaf)
    return out


def arching(vines: Vines, species: Climbing, wall: Wall, bare: Bareness, seeded: Streams) -> tuple[list[Branch], list[Leaf], list[Leaf]]:
    """Shoots that leave the wall, rise and hang over with their leaves, and the bracts at their ends."""
    shoots, leaves, bracts = [], [], []
    first, solid = len(vines.branches), Stems(vines.branches)
    share = species.shoots * species.apart ** 2 * 0.8       # of the places the stems reach
    for index, (branch, ages) in enumerate(zip(vines.branches, vines.ages)):
        for node in range(1, len(branch.points)):
            place, start = (*branch.place, node), branch.points[node]
            if not seeded("shoot", *place).chance(share) or bare.at(start):
                continue
            r = min(0.0035, branch.radii[node])
            for k in range(TRIES):
                line = _arch(start, species.shoot, 0.6 + 0.4 * ages[node], seeded("arch", *place, k))
                box = (min(p[0] for p in line), min(p[2] for p in line), max(p[0] for p in line), max(p[2] for p in line))
                shoot = Branch(TWIG, index, node, line, tuple(r * (1.0 - 0.09 * k) for k in range(len(line))), place)
                if (box[1] > 0.12 and wall.over(box) <= OPEN_HANG and min(p[1] for p in line) > 0.12 - species.depth - wall.most
                        and all(wall.sunk(a, b, r, r) <= 0.0 for a, b in zip(line, line[1:]))
                        and sum(map(math.dist, line, line[1:])) < COIL * math.dist(line[0], line[-1]) and not solid.hit(shoot)):
                    break
            else:
                continue
            shoots.append(shoot)
            _dressed(first + len(shoots) - 1, shoot, species, wall, seeded, leaves, bracts)
    return shoots, leaves, bracts


def _arch(start: Vec3, lengths: tuple[float, float], share: float, dice: Stream) -> tuple[Vec3, ...]:
    long = share * dice.draw(lengths)
    side, out, up, sag = dice.draw((-0.9, 0.9)), dice.draw((0.35, 0.9)), dice.draw((0.5, 1.1)), dice.draw((0.9, 1.9))
    way = norm((side, -out, up))
    return tuple((start[0] + long * t * way[0], start[1] + long * t * way[1], start[2] + long * (t * way[2] - 0.5 * sag * t * t))
                 for t in (k / 6 for k in range(7)))


def _dressed(own: int, shoot: Branch, species: Climbing, wall: Wall, seeded: Streams, leaves: list[Leaf], bracts: list[Leaf]) -> None:
    """Sprays along a shoot by turns, and bracts over its last part."""
    flowers, side = seeded("bloom", *shoot.place).draw((0.35, 0.75)), 1.0
    for k in range(1, 2 * len(shoot.points) - 1):
        a, b = shoot.points[(k - 1) // 2], shoot.points[(k + 1) // 2]
        axis, foot = norm(sub(b, a)), add(a, scale(sub(b, a), 0.5 * ((k - 1) % 2)))
        t, side = k / (2 * len(shoot.points) - 2), -side
        beside = norm(cross(axis, (0.0, -0.4, 1.0)))
        dice = seeded("spray", *shoot.place, k)
        way = side * dice.draw((0.3, 1.0))
        along = norm(add(scale(axis, 0.8), add(scale(beside, way), (0.0, dice.draw((-0.4, 0.1)), dice.draw((-0.5, 0.1))))))
        up = (dice.draw((-0.3, 0.3)), -0.6, 0.9)
        spray = Leaf(own, foot, foot, along, norm(sub(up, scale(along, dot(up, along)))), dice.draw(species.leaf_width) * (1.0 - 0.35 * t),
                     min(1.0, 0.45 + 0.3 * t + dice.draw((-0.2, 0.25))))
        if _fits(spray, SHAPES[species.leaves[0]], species, wall):
            leaves.append(spray)
        for j in range(BLOOMS if t > flowers else 0):
            dice = seeded("bracts", *shoot.place, k, j)
            face = norm((dice.draw((-0.8, 0.8)), -1.0, dice.draw((-0.2, 0.9))))
            bloom = Leaf(own, foot, add(foot, scale(face, dice.draw((0.015, BRACT)))), norm(cross(face, (dice.draw((-1.0, 1.0)), 0.2, 1.0))), face,
                         dice.draw(species.bract), min(1.0, 0.45 + 0.3 * t + dice.draw((-0.2, 0.25))))
            if _fits(bloom, SHAPES["bracts"], species, wall):
                bracts.append(bloom)


def kept_clear(leaf: Leaf, shape: Shape, species: Climbing, wall: Wall) -> Leaf | None:
    """A leaf that a coarser level made larger, moved off what it would reach into or over, and made smaller where it has no room; None
    where there is none at all."""
    half = wall.width / 2 + OVERHANG
    for _ in range(SMALLER):
        for _ in range(TRIES):
            if _fits(leaf, shape, species, wall):
                return leaf
            box, (x, y, z) = extent(leaf, shape), leaf.base
            x += min(0.0, half - box.x1 - NUDGE) + max(0.0, NUDGE - half - box.x0)
            z += min(0.0, wall.height + OVERHANG - box.z1 - NUDGE) + max(0.0, GROUND + NUDGE - box.z0)
            for a, b, c, d in wall.openings:
                off = min((box.x1 - a, -1.0, 0.0), (c - box.x0, 1.0, 0.0), (box.z1 - b, 0.0, -1.0), (d - box.z0, 0.0, 1.0))
                if off[0] > OVERHANG:       # out by the nearest side
                    x, z = x + (off[0] - OVERHANG + NUDGE) * off[1], z + (off[0] - OVERHANG + NUDGE) * off[2]
                    break
            y += min(0.0, -WALL - wall.under((box.x0, box.z0, box.x1, box.z1)) - box.y1 - NUDGE)
            leaf = leaf._replace(base=(x, y, z))
        leaf = leaf._replace(width=0.85 * leaf.width)
    return None


def _fits(leaf: Leaf, shape: Shape, species: Climbing, wall: Wall) -> bool:
    box = extent(leaf, shape)
    across = box.x0, box.z0, box.x1, box.z1
    return (box.y1 < -WALL - wall.under(across) and box.z0 > GROUND and box.y0 > -species.depth - wall.most
            and wall.over(across) <= OVERHANG)
