"""An olive as a standard: a bare trunk and a round head of small grey leaves, clipped or loose; or two trunks of two heights. Pure
Python, no mesh.
"""
import math
from dataclasses import dataclass

from core.mesh import Vec3, add, cross, dot, norm, scale, sub
from core.vegetation.branches import BRANCH, LIMB, STEM, Branch, Stems
from core.vegetation.frond import bent
from core.vegetation.leaf import Leaf, lowest
from core.vegetation.paint import noise

from ..growth import Foliage, Growth, Potted, seeded_by
from ..potted.held import CLUMP, GOLDEN, opening_of, over, placed, toward
from ..shapes import SHAPES
from ..spec import PlantSpec
from ._bare import STEM_ROOT

TWIGS = 760.0           # to a square metre of the head's outside
APART = 0.021           # from spray to spray along a twig, m


@dataclass(frozen=True)
class Variants:
    form: str           # ball | loose | twin
    head: str           # round | flattened | tall
    trunk: str          # straight | crooked


def pick_variants(spec: PlantSpec) -> Variants:
    seeded = seeded_by(spec)
    return Variants(spec.form or seeded("form").pick(spec.species.forms), seeded("head").pick(("round", "round", "flattened", "tall")),
                    seeded("trunk").pick(("straight", "crooked")))


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v, opening = seeded_by(spec), spec.species, pick_variants(spec), opening_of(spec)
    branches: list[Branch] = []
    leaves: list[Leaf] = []
    trunks: list[tuple[Branch, int, float]] = []
    for c, (middle, half) in enumerate(opening.cells()):
        dice = seeded("plant", c)
        across = min(max(dice.draw(species.head) * 2 * half, species.across[0]), species.across[1])
        lo, hi = species.trunk
        high, way = min(hi, max(lo, across * dice.draw((1.0, 2.0)))), dice.draw((0.0, 6.2832))
        for k in range(2 if v.form == "twin" else 1):
            own = seeded("tree", c, k)
            size = own.draw((1.0, 1.0) if k == 0 else (0.55, 0.75))
            wide = across * (0.78 if v.form == "twin" else 1.0) * own.draw((1.0, 1.0) if k == 0 else (0.7, 0.9))
            off = 0.4 * half if v.form == "twin" else 0.0
            side = way + math.pi * k
            lean, bend = own.draw((0.16, 0.26) if v.form == "twin" else (0.0, 0.05)), 0.24 if v.trunk == "crooked" else 0.05
            bends = [(own.draw((-bend, bend)), own.draw((-bend, bend)), 0.0) for _ in range(10)]
            thick = 0.006 + 0.022 * across * size + own.draw((0.0, 0.003))
            radii = tuple(thick * (1.0 - 0.03 * j) for j in range(11))

            def made(spread: float) -> Branch:
                on, points = toward(side, math.pi / 2 - spread * lean), [(middle + spread * off * math.cos(side), spread * off * math.sin(side), 0.0)]
                for turn in bends:
                    points.append(add(points[-1], scale(norm(add(on, turn)), high * size / 10)))
                return Branch(STEM, -1, 0, tuple(points), radii, (c, k))
            trunk = placed(made, opening, (other for other in branches if other.order == STEM))
            if trunk:
                branches.append(trunk)
                trunks.append((trunk, len(branches) - 1, wide / 2))
    # the heads last, as limbs and twigs keep off the trunks of the trees beside them too
    solid = Stems(tuple(branches))
    for trunk, index, radius in trunks:
        _head(spec, v, trunk, index, radius, solid, branches, leaves, seeded)
    # a spray that would hang down to the pot is cut off
    leaves = [leaf for leaf in leaves if lowest(leaf, SHAPES[species.spray].points) > opening.top]
    return Growth(v, STEM_ROOT, CLUMP, tuple(branches), (Foliage(species.spray, tuple(leaves), "leaf"),), potted=Potted(opening))


def _head(spec: PlantSpec, v: Variants, trunk: Branch, index: int, radius: float, solid: Stems, branches: list[Branch], leaves: list[Leaf], seeded) -> None:
    """Limbs from the trunk's top, twigs from them to the head's outside, and sprays along the twigs."""
    dice, species = seeded("head size", *trunk.place), spec.species
    tall = {"round": 0.92, "flattened": 0.74, "tall": 1.16}[v.head] * radius
    top, turn = trunk.points[-1], dice.draw((0.0, 6.2832))
    middle = add(top, (0.0, 0.0, 0.5 * tall))
    limbs = []
    for k in range(6):
        own = seeded("limb", *trunk.place, k)
        way = toward(turn + GOLDEN * k, own.draw((1.35, 1.35) if k == 0 else (0.25, 0.85)))
        node = 10 if k < 3 else 9
        points = bent(trunk.points[node], way, over(way), (0.95 * tall if k == 0 else 0.72 * radius) * own.draw((0.85, 1.0)), 5, -0.4)[0]
        thick = 0.55 * trunk.radii[node]
        limb = Branch(LIMB, index, node, points, tuple(thick * (1.0 - 0.13 * j) for j in range(6)), (*trunk.place, k))
        if not solid.hit(limb):
            limbs.append(len(branches))
            branches.append(limb)
    salt = int(dice.draw((0.0, 1e6)))
    count = round(TWIGS * 4.0 * math.pi * radius * radius * (0.9 if v.form == "loose" else 1.0) * min(1.0, 0.2 / radius))
    for k in range(count):
        own = seeded("twig", *trunk.place, k)
        up = 1.0 - 1.9 * (k + 0.5) / count
        flat, way = math.sqrt(1.0 - up * up), turn + GOLDEN * k
        stray = own.share()
        if v.form == "loose":       # tufts and gaps, each a third of the head across
            tuft = noise((flat * math.cos(way), flat * math.sin(way), up), 0.62, salt)
            if tuft < 0.36:
                continue
            stray = 0.5 + 0.3 * stray + 0.85 * (tuft - 0.36)
        else:
            stray = 0.86 + 0.09 * stray
        end = add(middle, (stray * radius * flat * math.cos(way), stray * radius * flat * math.sin(way), stray * tall * up))
        limb, node = min(((i, j) for i in limbs for j in range(1, 6)), key=lambda at: math.dist(branches[at[0]].points[at[1]], end)
                         + 0.3 * math.dist(branches[at[0]].points[at[1]], middle))
        start = branches[limb].points[node]
        if math.dist(start, end) < 0.045:       # so short a twig would fold back on its own bow
            continue
        bow = scale((own.draw((-0.1, 0.1)), own.draw((-0.1, 0.1)), own.draw((0.0, 0.16))), math.dist(start, end))
        points = tuple(add(add(start, scale(sub(end, start), t)), scale(bow, math.sin(math.pi * t))) for t in (0.0, 0.25, 0.5, 0.75, 1.0))
        r = min(0.0022, 0.8 * branches[limb].radii[node])
        twig = Branch(BRANCH, limb, node, points, (r, r, 0.9 * r, 0.8 * r, 0.7 * r), (*trunk.place, k))
        if solid.hit(twig):
            continue
        branches.append(twig)
        _sprays(len(branches) - 1, points, middle, radius, species, v, seeded("sprays", *trunk.place, k), leaves)


def _sprays(index: int, points: tuple[Vec3, ...], middle: Vec3, radius: float, species, v: Variants, dice, leaves: list[Leaf]) -> None:
    whole = math.dist(points[0], points[-1])
    count = max(2, min(9, round(0.75 * whole / APART)))
    for j in range(count):
        t = 1.0 - 0.75 * j / count
        at = min(int(4 * t), 3)
        foot = add(points[at], scale(sub(points[at + 1], points[at]), 4 * t - at))
        out = norm(sub(foot, middle))
        near = min(1.0, math.dist(foot, middle) / radius)
        way = norm(add(add(scale(out, 1.0), scale(norm(sub(points[at + 1], points[at])), 0.5)),
                       (dice.draw((-0.75, 0.75)), dice.draw((-0.75, 0.75)), dice.draw((-0.55, 0.75)) - (0.35 if v.form == "loose" else 0.0))))
        up = (0.0, 0.0, 1.0) if abs(way[2]) < 0.95 else (1.0, 0.0, 0.0)
        up = norm(sub(up, scale(way, dot(up, way))))
        spin = dice.draw((0.0, 6.2832))
        face = add(scale(up, math.cos(spin)), scale(cross(way, up), math.sin(spin)))
        leaves.append(Leaf(index, foot, foot, way, face, dice.draw(species.spray_width), min(1.0, max(0.0, 0.75 * near ** 2 + dice.draw((-0.1, 0.25))))))
