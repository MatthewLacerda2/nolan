"""A clipped plant: an outline filled with sprays that end near it, denser at the skin, a dark core, and the stems that show at
its thinner foot. Pure Python, no mesh.
"""
import math
from dataclasses import dataclass

from core.mesh import Vec3, add, cross, norm, scale, sub
from core.streams import Streams
from core.vegetation.branches import LIMB, STEM, Branch, Root, crossing
from core.vegetation.leaf import Leaf, lowest
from core.vegetation.paint import noise

from ..growth import Foliage, Growth, seeded_by
from ..kinds import Clipped, Form
from ..outline import Dent, Outline, Profile, Spot, ball, bent
from ..shapes import SHAPES
from ..spec import PlantSpec

CLUMP = 0.06            # stems may touch under this height, m
LONGER = 1.3            # times a spray's size, where the skin is far from the dark inside
SLACK = 0.006           # a spray's twig may start this far off the dark inside, m
OVER = 0.006            # the least a spray is over the ground, m
FAN = 0.5               # how far a spray points away from the plant's middle, to 1 out of its skin
LAYERS = ((1.0, 0.0), (1.45, 0.028))    # of sprays: how much further apart than the outer ones, and how far under them, m


@dataclass(frozen=True)
class Variants:
    """What tells two clipped plants apart before their sizes."""
    form: str
    shape: str          # of the form's `shapes`
    trim: str           # crisp | grown | tufted: how much has grown since the last clipping, all over or here and there
    foot: str           # skirted | bare: whether it is clothed to the ground, or its stems show
    flaw: str           # none | hollow | leaning


def pick_variants(spec: PlantSpec) -> Variants:
    seeded, species = seeded_by(spec), spec.species
    form = spec.form or seeded("form").pick(species.forms)
    return Variants(form, seeded("shape").pick(species.sizes[form].shapes),
                    seeded("trim").pick({"crisp": 2, "grown": 2, "tufted": 2}), seeded("foot").pick({"skirted": 2, "bare": 3}),
                    seeded("flaw").pick({"none": 2, "hollow": 2, "leaning": 2}))


@dataclass(frozen=True)
class Size:
    length: float       # along X
    width: float
    height: float


def pick_size(spec: PlantSpec, v: Variants) -> Size:
    """The width leads and the height follows it, but for what the spec gives."""
    form: Form = spec.species.sizes[v.form]
    dice = seeded_by(spec)("size")
    wide, high, long = dice.share(), dice.share(), dice.share()
    lo, hi = form.width
    if spec.width is None and spec.height is not None:
        lo, hi = max(lo, spec.height / form.slender[1]), min(hi, spec.height / form.slender[0])
    width = lo + (hi - lo) * wide if spec.width is None else spec.width
    lo, hi = max(form.height[0], width * form.slender[0]), min(form.height[1], width * form.slender[1])
    # a shape has its own part of what is left: a flattened ball is not a high one
    low, top = {"flattened": (0.0, 0.3), "round": (0.35, 0.65), "tall": (0.75, 1.0), "slender": (0.7, 1.0)}.get(v.shape, (0.0, 1.0))
    height = lo + (hi - lo) * (low + (top - low) * high) if spec.height is None else spec.height
    if v.form != "hedge":
        return Size(width, width, height)
    # a drawn one is a piece of one or two plants or of several
    long = form.length[0] + (0.6 * form.length[1] - form.length[0]) * long
    return Size(spec.length or max(long, 1.3 * width), width, height)


def cut(spec: PlantSpec, v: Variants, size: Size) -> Outline:
    """The outline of the plant."""
    seeded = seeded_by(spec)
    dice, a, b, h = seeded("outline"), size.length / 2, size.width / 2, size.height
    low = dice.draw((0.012, 0.03)) if v.foot == "skirted" else dice.draw((0.05, 0.11)) * min(1.0, h / 0.5)
    tuck = dice.draw((0.05, 0.16)) if v.foot == "skirted" else dice.draw((0.25, 0.42))       # how much thinner its foot is
    soft, lean = dice.share(), dice.share()
    if v.form == "ball":
        fullness = {"full": 2.7, "round": 2.05, "flattened": 2.3, "tall": 2.15}[v.shape] + 0.2 * (soft - 0.5)
        profile, corner = ball(b, low, h, 1.0 - tuck, fullness), b
    else:
        profile, corner = PROFILES[v.form](v.shape, b, h, low, tuck, soft)
        corner = max(corner, min(1.2 * spec.species.core, 0.6 * b))       # or no spray has room to stand on the corner
    joins = {"joined": (True, True), "left": (True, False), "right": (False, True)}.get(spec.ends, (False, False))
    # a piece that goes on has at that end the section of every other of its size, whatever its seed
    plain = PROFILES["hedge"]("flat", b, h, 0.04, 0.2, 0.5)[0] if v.form == "hedge" else profile
    wave = {"crisp": 0.004, "grown": 0.008, "tufted": 0.007}[v.trim] + 0.006 * dice.share()
    sway = (0.055 if v.flaw == "leaning" else 0.02) * min(size.width, h)
    outline = Outline((a, b), corner, profile, plain, joins, int(dice.draw((0, 1e6))), wave, sway)
    if v.flaw != "hollow":
        return outline
    dents = []
    for k in range(2 if size.length > 1.4 or lean < 0.4 else 1):
        where = seeded("hollow", k)
        spot = outline.spot(outline.rise * where.draw((0.2, 0.48) if v.form == "cone" else (0.3, 0.75)), where.share(), where.share() < 0.4)
        wide = where.draw((0.28, 0.42)) * min(size.width, h) * (0.7 if v.form == "cone" else 1.0)
        dents.append(Dent(spot.point, wide, where.draw((0.25, 0.4)) * wide))
    return Outline(outline.half, corner, profile, plain, joins, outline.salt, wave, sway, tuple(dents))


def _cone(shape: str, b: float, h: float, low: float, tuck: float, soft: float) -> tuple[Profile, float]:
    foot, belly = b * tuck, 0.1 * h + low
    tip = (0.05 + 0.05 * soft) * b
    if shape == "domed":
        corners = ((foot, low), (0.0, belly), (0.3 * b, 0.62 * h), (0.72 * b, 0.95 * h), (b, h))
        return bent(corners, (0.1 * h, 0.2 * h, 0.2 * h)), b
    if shape == "slender":
        return bent(((foot, low), (0.0, belly), (0.52 * b, 0.6 * h), (b - tip, 0.985 * h), (b, h)), (0.08 * h, 0.2 * h, 0.03 * h)), b
    return bent(((foot, low), (0.0, belly), (b - tip, 0.98 * h), (b, h)), (0.05 * h, 0.05 * h)), b


def _cube(shape: str, b: float, h: float, low: float, tuck: float, soft: float) -> tuple[Profile, float]:
    edge = {"sharp": 0.03, "soft": 0.09, "tapered": 0.05}[shape] + 0.02 * soft
    taper = 0.16 * b if shape == "tapered" else 0.02 * b
    corners = ((0.7 * b * tuck, low), (0.0, low + 0.14 * h), (taper, h), (b, h + 0.01 * b))
    return bent(corners, (0.06 * h, edge)), min(edge + 0.02, 0.5 * b)


def _hedge(shape: str, b: float, h: float, low: float, tuck: float, soft: float) -> tuple[Profile, float]:
    edge = 0.03 + 0.03 * soft
    if shape == "domed":
        corners, rounds = ((b * tuck, low), (0.0, low + 0.16 * h), (0.05 * b, h - 0.55 * b), (0.45 * b, h - 0.06 * b), (b, h)), \
            (0.08 * h, 0.4 * b, 0.4 * b)
    else:
        taper = (0.22 + 0.12 * soft) * b if shape == "battered" else 0.05 * b
        corners = ((b * tuck, low), (0.0, low + 0.16 * h), (taper / 2, 0.6 * h), (taper, h), (b, h + 0.02 * b))
        rounds = (0.08 * h, 0.05 * h, edge)
    return bent(corners, rounds), min(edge + 0.03, 0.5 * b)


PROFILES = {"cone": _cone, "cube": _cube, "hedge": _hedge}


# ---------- foliage -----------------------------------------------------------

def _spray(outline: Outline, core: float, spot: Spot, tip: float, width: float, spread: float, reach: float, points,
           numbers: tuple[float, ...]) -> Leaf | None:
    """A spray whose tip is so far under a spot of the outline, longer and further where its twig would start out of the dark inside, `core`
    metres under the skin, and lifted where it would touch the ground; `numbers`, four from 0 to 1, turn it. None where the plant is too thin for one."""
    side = norm(cross(spot.out, (0.31, 0.47, 0.83)))
    turn, lean, roll, own = numbers
    other, turn, roll = cross(spot.out, side), 2 * math.pi * turn, 2 * math.pi * roll
    way = add(scale(side, math.cos(turn)), scale(other, math.sin(turn)))
    inner = min(p[1] for p in points)
    end = add(spot.point, scale(spot.out, -tip))
    middle = outline.middle(end)
    # out of the skin and away from the middle both, so that sprays fan out round an edge and no seam opens there
    fan = add(spot.out, scale(norm(sub(end, middle)), FAN))
    along = norm(add(add(norm(fan), scale(way, spread * math.sqrt(lean))), (0.0, 0.0, 0.12)))
    for tries in range(8):
        flat = norm(cross(along, way))
        face = add(scale(flat, math.cos(roll)), scale(cross(along, flat), math.sin(roll)))
        base = add(end, scale(along, -reach * width))
        leaf = Leaf(-1, add(base, scale(along, inner * width)), base, along, face, width, own)
        out = -outline.inside(leaf.foot, core)
        if out <= 0.0:
            break
        inward = norm(sub(end, middle))
        if tries < 2:           # by an edge it stands away from the plant's middle
            along = norm(add(along, inward)) if tries == 0 else inward
        elif tries == 2:        # and on a corner it is a longer one, or the corner would be bare
            width *= LONGER
        else:
            end = add(end, scale(inward, -out))
    if out > SLACK:
        return None
    under = OVER - lowest(leaf, points)
    if under > 0.0:
        leaf = leaf._replace(foot=add(leaf.foot, (0.0, 0.0, under)), base=add(leaf.base, (0.0, 0.0, under)))
    return leaf


def _tone(outline: Outline, p: Vec3, up: float, under: float, own: float, high: float) -> float:
    """How light a spray is: its own, darker deeper in, low down, on the underside and in a hollow."""
    hollow = sum(max(0.0, 1.0 - math.dist(p, dent.middle) / dent.radius) for dent in outline.dents)
    return min(1.0, max(0.0, 0.34 + 0.45 * (own - 0.5) + 0.2 * up + 0.22 * p[2] / high - under / 0.05 * 0.4 - 0.3 * hollow
                        + 0.3 * (noise(p, 0.12, outline.salt + 5) - 0.5)))


def sprays(species: Clipped, v: Variants, outline: Outline, seeded: Streams) -> tuple[Leaf, ...]:
    """The sprays that make the skin, one to each cell of it, in two layers."""
    shape, out = SHAPES[species.spray], []
    for layer, (wider, under) in enumerate(LAYERS):
        apart = wider * species.apart
        for row, along, girth in outline.rows(apart):
            for back in (False, True):
                dice = seeded("sprays", layer, row, int(back))
                count = max(1, int(girth / apart + dice.share()))
                for k in range(count):
                    way, share = along + apart * dice.draw((-0.35, 0.35)), (k + dice.draw((0.15, 0.85))) / count
                    spot = outline.spot(min(max(way, 0.0), 0.999 * outline.rise), share, back)
                    tip, width = under + dice.draw((-0.006, 0.014)), dice.draw(species.spray_width)
                    numbers = tuple(dice.share() for _ in range(4))
                    if outline.cut_away(spot.point):
                        continue
                    leaf = _spray(outline, species.core, spot, tip, width, 0.6, shape.reach, shape.points, numbers)
                    if leaf:
                        out.append(leaf._replace(tone=_tone(outline, spot.point, spot.out[2], under, leaf.tone, outline.top)))
    return tuple(out)


def shoots(species: Clipped, v: Variants, outline: Outline, seeded: Streams) -> tuple[Leaf, ...]:
    """What has grown out of the outline since it was last clipped: more of it towards the light."""
    shape, out = SHAPES[species.spray + " shoot"], []
    cell = 0.075
    for row, along, girth in outline.rows(cell):
        for back in (False, True):
            dice = seeded("shoots", row, int(back))
            for k in range(max(1, round(girth / cell))):
                share, chance, long = (k + dice.share()) / max(1, round(girth / cell)), dice.share(), dice.share()
                turn = seeded("shoot", row, int(back), k)
                spot = outline.spot(along, min(share, 1.0), back)
                odds = {"crisp": 0.05, "grown": 0.5, "tufted": 0.9 * (noise(spot.point, 0.2, outline.salt + 9) > 0.62)}[v.trim]
                if chance >= odds * (0.35 + 0.65 * max(0.0, spot.out[2] + 0.35)) or spot.out[2] < -0.3:
                    continue
                lo, hi = species.shoot_width
                width = lo + (hi - lo) * (long if v.trim != "grown" else 0.6 * long)
                # its twig starts just in the core, so what it is longer it stands out
                tip = species.core + 0.012 - (shape.reach - min(p[1] for p in shape.points)) * width
                leaf = _spray(outline, species.core, spot, tip, width, 0.35, shape.reach, shape.points,
                              tuple(turn.share() for _ in range(4)))
                if leaf:
                    out.append(leaf._replace(tone=min(1.0, 0.4 + 0.5 * leaf.tone)))
    return tuple(out)


# ---------- stems -------------------------------------------------------------

def showing(outline: Outline, core: float, line: tuple[Vec3, ...], thick: float) -> bool:
    """Whether a branch comes out of the dark inside higher than the foot, where it would show."""
    return any(p[2] > outline.foot + 1.5 * core and outline.depth(p) < 0.95 * core + thick for p in line)


def stems(species: Clipped, outline: Outline, size: Size, seeded: Streams) -> tuple[Branch, ...]:
    """A few stems to a plant, from the ground into the core, with limbs that leave them low."""
    stems, limbs = [], []
    plants = max(1, round(size.length / species.plants)) if size.length > 1.05 * size.width else 1
    girth = min(size.width, size.length / plants)
    for plant in range(plants):
        x0 = size.length * ((plant + 0.5) / plants - 0.5)
        dice = seeded("plant", plant)
        turn, count = dice.draw((0.0, 2 * math.pi)), 3 + int(dice.share() * 4 * min(1.0, girth / 0.4))
        for k in range(count):
            own, way = seeded("stem", plant, k), turn + 2 * math.pi * k / count
            way += own.draw((-0.2, 0.2))
            out = (math.cos(way), math.sin(way), 0.0)
            thick = own.draw(species.stem) * (0.5 + girth) * (0.6 + 0.6 * size.height)
            near, far, high = own.draw((0.05, 0.1)) * girth + thick, own.draw((0.17, 0.26)) * girth, own.draw((0.4, 0.6)) * size.height
            foot = (x0 + near * out[0], near * out[1], 0.0)
            end = (x0 + far * out[0], far * out[1], max(high, 0.2))
            for _ in range(14):                 # drawn in where the plant is thin: a cone, or behind a hollow
                line = tuple((foot[0] + (end[0] - foot[0]) * t ** 1.4, foot[1] + (end[1] - foot[1]) * t ** 1.4, end[2] * t)
                             for t in (j / 7 for j in range(8)))
                if outline.depth(end) > species.core + 0.012 and not showing(outline, species.core, line, thick):
                    break
                end = (x0 + 0.85 * (end[0] - x0), 0.85 * end[1], max(0.93 * end[2], 0.27 * size.height))
                foot = (x0 + 0.95 * (foot[0] - x0), 0.95 * foot[1], 0.0)
            else:
                continue
            index, stem = len(stems), Branch(STEM, -1, 0, line, tuple(thick * (1.0 - 0.09 * j) for j in range(8)), (plant, k))
            if any(crossing(stem, other, CLUMP) > 0.0 for other in stems):
                continue
            stems.append(stem)
            for j in (1, 2):
                low = seeded("limb", plant, k, j)
                bend = low.draw((-0.5, 0.5))
                to = (math.cos(way + bend), math.sin(way + bend), 0.0)
                reach = min(low.draw((0.1, 0.17)) * girth, 0.36 * girth - math.hypot(line[j][0] - x0, line[j][1]))
                start, up = line[j], low.draw((0.9, 1.6)) * reach + max(0.0, outline.foot + 0.09 - line[j][2])
                points = tuple((start[0] + reach * t * to[0], start[1] + reach * t * to[1], start[2] + up * t ** 1.3)
                               for t in (0.0, 0.3, 0.65, 1.0))
                if outline.depth(points[-1]) < species.core + 0.004 or showing(outline, species.core, points, 0.5 * stems[index].radii[j]):
                    continue                    # it would end in the skin
                r = 0.5 * stems[index].radii[j]
                limbs.append(Branch(LIMB, index, j, points, (r, 0.9 * r, 0.8 * r, 0.6 * r), (plant, k, j)))
    return (*stems, *limbs)


def grow(spec: PlantSpec) -> Growth:
    seeded, species, v = seeded_by(spec), spec.species, pick_variants(spec)
    size = pick_size(spec, v)
    outline = cut(spec, v, size)
    foliage = (Foliage(species.spray, sprays(species, v, outline, seeded), "leaf"),
               Foliage(species.spray + " shoot", shoots(species, v, outline, seeded), "fresh"))
    return Growth(v, Root(0.35, 0.012, 0.035, 5, 0.2, 0.0), CLUMP, stems(species, outline, size, seeded), foliage, outline=outline)
