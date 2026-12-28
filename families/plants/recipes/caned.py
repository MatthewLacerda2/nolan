"""Rubber plants and fiddle-leaf figs: upright stems with large leaves in a spiral round them; one, a few, or a little tree with a
bare trunk. Pure Python, no mesh.
"""
import math
from dataclasses import dataclass, replace

from core.mesh import Vec3, add, lerp, norm, scale, sub
from core.vegetation.branches import LIMB, STEM, Branch, Stems
from core.vegetation.frond import bent

from ..growth import Growth, Potted, seeded_by
from ..potted.broad import Broad, Stalk, broad
from ..potted.held import CLUMP, GOLDEN, hang_of, opening_of, over, placed, raised, round_spots, tilted, toward
from ..spec import PlantSpec
from ._bare import STEM_ROOT


@dataclass(frozen=True)
class Variants:
    form: str           # single | cluster | branched or tree: limbs on a bare trunk
    foot: str           # leafy to the soil | bare: the lowest leaves are gone
    lean: str           # upright | leaning


def pick_variants(spec: PlantSpec) -> Variants:
    seeded = seeded_by(spec)
    return Variants(spec.form or seeded("form").pick(spec.species.forms), seeded("foot").pick(("leafy", "bare")),
                    seeded("lean").pick(("upright", "upright", "leaning")))


def _line(start: Vec3, way: Vec3, length: float, bow: float, steps: int = 9) -> tuple[Vec3, ...]:
    return bent(start, way, over(way), length, steps, 0.0, turn=bow, arch=0.6 * bow)[0]


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v, opening = seeded_by(spec), spec.species, pick_variants(spec), opening_of(spec)
    branches: list[Branch] = []
    leaves: list[Broad] = []
    tree = v.form in ("branched", "tree")
    for c, (middle, half) in enumerate(opening.cells()):
        dice = seeded("plant", c)
        high = min(max(dice.draw(species.tall) * 2 * half, species.height[0]), species.height[1])
        turn, few = dice.draw((0.0, 6.2832)), dice.share()
        count = 1 if v.form != "cluster" else 2 + int(few * (1.0 + min(2.0, half / 0.1)))
        for k, (way, out) in enumerate(round_spots(count, turn)):
            own = seeded("stem", c, k)
            tall = high * own.draw((1.0, 1.0) if k == 0 else (0.45, 0.88))
            spot = 0.5 * half * out
            lean = own.draw((0.02, 0.09)) + (0.14 if v.lean == "leaning" else 0.0) + 0.1 * out
            bow, wide = own.draw((-0.3, 0.3)), own.draw(species.stem) * (0.45 + 0.75 * tall)
            radii = tuple(wide * (1.0 - (0.35 if tree else 0.62) * j / 9) for j in range(10))

            def made(spread: float) -> Branch:
                start = (middle + spread * spot * math.cos(way), spread * spot * math.sin(way), 0.0)
                return Branch(STEM, -1, 0, _line(start, toward(way, math.pi / 2 - spread * lean), tall * (0.6 if tree else 1.0), bow), radii, (c, k))
            stem = placed(made, opening, (other for other in branches if other.order == STEM))
            if stem:
                branches.append(stem)
                if tree:
                    branches += _limbs(stem, len(branches) - 1, 0.45 * high, seeded)
    if tree:            # a limb that would run through a neighbour's trunk is left out
        solid = Stems(tuple(branches))
        kept = [b for b in branches if b.order == STEM or not solid.hit(b)]
        branches = [b if b.parent < 0 else replace(b, parent=next(i for i, stem in enumerate(kept) if stem.order == STEM and stem.place == b.place[:2])) for b in kept]
    limbs = {b.parent for b in branches}
    for index, branch in enumerate(branches):
        if not (tree and index in limbs):
            bare = 0.0 if branch.order == LIMB else 0.42 if v.foot == "bare" else 0.12
            leaves += _leaves(spec, index, branch, bare, seeded, opening)
    return Growth(v, STEM_ROOT, CLUMP, tuple(branches), (), potted=Potted(opening, tuple(leaves)))


def _limbs(stem: Branch, index: int, high: float, seeded) -> list[Branch]:
    """Three to five limbs from the top of a trunk, the first of them going on up."""
    dice = seeded("limbs", *stem.place)
    count, turn, out = 3 + int(2.99 * dice.share()), dice.draw((0.0, 6.2832)), []
    for k in range(count):
        own = seeded("limb", *stem.place, k)
        way = toward(turn + GOLDEN * k, own.draw((1.2, 1.45) if k == 0 else (0.55, 0.95)))
        node = 9 if k < 2 else 8 if k < 4 else 7
        length = high * own.draw((0.85, 1.0) if k == 0 else (0.5, 0.8))
        points = bent(stem.points[node], way, over(way), length, 7, -0.5)[0]
        wide = 0.72 * stem.radii[node]
        out.append(Branch(LIMB, index, node, points, tuple(wide * (1.0 - 0.06 * j) for j in range(8)), (*stem.place, k)))
    return out


def _leaves(spec: PlantSpec, index: int, branch: Branch, bare: float, seeded, opening) -> list[Broad]:
    """Leaves in a spiral, the lowest hanging and the last a rolled one that stands on the end."""
    species, dice = spec.species, seeded("spiral", branch.order, *branch.place)
    steps = [math.dist(p, q) for p, q in zip(branch.points, branch.points[1:])]
    whole, turn, out = sum(steps), dice.draw((0.0, 6.2832)), []
    pace, size = dice.draw(species.internode), min(1.0, 0.72 + 0.28 * whole)
    count = max(4, round((1.0 - bare) * whole / pace))
    for k in range(count):
        dice = seeded("leaf", branch.order, *branch.place, k)
        young = 1.0 - k / count                         # counted from the end, where the young ones are
        gone = whole * (1.0 - (1.0 - bare) * k / count) - 0.004
        j = 0
        while j < len(steps) - 1 and gone > steps[j]:
            gone -= steps[j]
            j += 1
        foot = lerp(branch.points[j], branch.points[j + 1], min(1.0, gone / steps[j]))
        axis = norm(sub(branch.points[j + 1], branch.points[j]))
        way, wide, long = turn - GOLDEN * k + dice.draw((-0.25, 0.25)), dice.draw(species.broad), dice.draw(species.leaf)
        length = long * size * (0.55 + 0.45 * min(1.0, k / 4.0))
        rise = 1.25 - 1.0 * (1.0 - young ** 1.5) - 0.1 * min(k, 3) + dice.draw((-0.2, 0.2))
        petiole, sag, askew = dice.draw(species.petiole), dice.draw((0.15, 0.6)), dice.draw((-0.35, 0.35))
        fold, twist, phase = dice.draw((0.12, 0.34)), dice.draw((-0.25, 0.25)), dice.draw((0.0, 6.2832))
        tone, wave = dice.draw((0.15, 0.75)) + (0.25 if k < 3 else 0.0), species.wave * dice.draw((0.6, 1.2))

        def made(up: float) -> Broad:
            if k == 0:          # not yet unrolled
                on = norm(add(axis, scale(toward(way, 0.0), 0.12)))
                return broad(species.outline, foot, on, over(on), 0.75 * length, 0.4 * wide * length, carrier=index, fold=1.25, tone=0.95, skin="fresh")
            on = toward(way, min(1.35, rise + up * (1.35 - rise)))
            points, ups = bent(foot, norm(add(on, scale(axis, 0.35))), over(on), petiole, 3, 0.1)
            half = 0.0014 + 0.006 * length
            return broad(species.outline, points[-1], on, tilted(on, over(on), askew), length, wide * length, carrier=index,
                         stalk=Stalk(points, (half,) * 4), sag=sag * (1.0 - up), fold=fold, twist=twist, curl=0.06, wave=wave, phase=phase, tone=min(1.0, tone))
        leaf = raised(made, opening, hang_of(spec, opening))
        if leaf:
            out.append(leaf)
    return out
