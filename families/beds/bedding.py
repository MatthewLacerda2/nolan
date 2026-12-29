"""What lies on a bed: the mattress, the sleeping pillows, and what covers them. Pure Python.

It is made from the frame that it lies in: how far that stands out, how high it goes and where its headboard is are read
from its parts, so that a new frame needs nothing here.
"""
import math
from collections.abc import Sequence
from dataclasses import replace

from core.furniture.parts import Shape, Slab, beside, rests
from core.furniture.soft import Dent, Soft, bowed, squared
from core.furniture.soft import folds as cushion_folds
from core.furniture.solids import part_mesh
from core.mesh import Vec3, add, scale
from core.streams import Streams

from .cloth import QUARTER, Bed, Bump, Cloth, creases, folds
from .frames import TUCK, X, Y, tucked
from .structure import Sizes, Variants

SINK = 0.010            # how far a pillow's foot is pressed flat, m
PRESS = 0.045           # how far one soft thing goes into another
SEAM = 0.010            # between a pillow's two halves
ROUND = 0.060           # of a cloth over the mattress's edge
LEDGE = 0.075           # what a frame stands out by for a cover to end over it, and not hang past it
CLEAR = 0.05            # from a hem to the floor at least
CORNER = 0.075           # the rounding of a mattress, seen from above
DEEP = 0.51             # a sleeping pillow's shorter side
LAYER = {"none": 0.0, "throw": 0.012, "folded": 0.032, "quilt": 0.045}     # how thick what lies over the foot of the covers is, the thinnest of its layers, m


def mattress(v: Variants, s: Sizes, seeded: Streams, holders: Sequence[str]) -> list[Shape]:
    """The mattress, and a box spring under it. A made one wears its sheet and is flat under the covers; a bare one shows its ticking."""
    out: list[Shape] = []
    on = tuple(rests(n, 0.004) for n in holders)
    if s.spring:
        shape = bowed(s.width - 0.006, s.length - 0.006, 0.05, step=0.16)
        out.append(Soft("box spring", "spring", (0.0, 0.0, s.deck), X, Y, shape, s.spring, on, edge=0.012, blind=("under", "top"), filled=60.0, piped=("top",)))
        on = (rests("box spring", 0.004),)
    if v.bedding == "made":
        shape = bowed(s.width - 0.005, s.length - 0.005, CORNER, step=0.12)
        out.append(Soft("mattress", "sheet", (0.0, 0.0, s.base), X, Y, shape, s.mattress, on, edge=0.057, blind=("under",), grid=squared(shape), filled=62.0))
        return out
    cloth = cushion_folds(seeded("ticking"), 0.22, 0.28)
    shape = bowed(s.width, s.length, CORNER, step=0.085)
    pad = 0.055 if v.mattress == "pillow_top" else 0.0
    spots: tuple[tuple[float, float], ...] = ()
    if v.mattress == "buttoned":
        across, along = (3 if s.width < 1.2 else 4 if s.width < 1.7 else 5), 6
        spots = tuple((s.width * ((i + 0.5) / across - 0.5) * 0.94, s.length * ((j + 0.5) / along - 0.5) * 0.95) for i in range(across) for j in range(along))
    dents = tuple(Dent(a, b, 0.055, 0.055, 0.013) for a, b in spots)
    out.append(Soft("mattress", "mattress", (0.0, 0.0, s.base), X, Y, shape, s.mattress - pad - 0.014, on, edge=0.020, crown=(0.0, 0.014), puff=0.3, folds=cloth,
                    blind=("under",), piped=("under", "top"), cord=0.006, dents=dents, buttons=spots, grid=squared(shape), filled=62.0))
    if pad:
        shape = bowed(s.width - 0.012, s.length - 0.012, CORNER, step=0.085)
        out.append(Soft("pillow top", "mattress", (0.0, 0.0, s.base + s.mattress - pad - 0.016), X, Y, shape, pad, (rests("mattress", 0.03),), edge=0.024, crown=(0.0, 0.016), puff=0.3,
                        folds=replace(cloth, lumps=cloth.lumps[::-1]), blind=("under",), piped=("top",), cord=0.005, grid=squared(shape), filled=40.0))
    return out


def bed_of(v: Variants, s: Sizes, frame: Sequence[Shape]) -> Bed:
    """What the frame is to a cloth: how high it stands round the mattress, and how far out."""
    hx, hy = s.width / 2, s.length / 2
    ends = ("head", "foot", "wing", "case", "shelf", "divider", "ledge") if tucked(v) else ("head", "wing", "case", "shelf", "divider", "ledge")
    round_ = [p for p in frame if not p.name.startswith(ends) and p.box[1][2] > 0.15]
    out_x = max((p.box[1][0] for p in round_), default=hx) - hx
    out_y = -hy - min((p.box[0][1] for p in round_), default=-hy)
    return Bed((hx, hy), s.top, max((p.box[1][2] for p in round_), default=0.0), (max(0.0, out_x), max(0.0, out_y)), tucked(v), TUCK,
               v.frame == "storage" or max(out_x, out_y) >= LEDGE)


def drop_of(v: Variants, s: Sizes, bed: Bed) -> float:
    """How far a cover hangs from the top: over the rails or well past them, and never on the floor."""
    most = (s.top - CLEAR) / 1.2            # a corner hangs lower
    drop = min(s.drop, most)
    over = s.top - bed.rail                 # what of the mattress shows over the frame
    if bed.ledge:
        return min(drop, over - 0.022)
    if over - 0.03 < drop < over + 0.06:    # a hem on the rail's edge would lie on it
        drop = over + 0.06 if over + 0.06 < most else over - 0.03
    return drop


def _flat(drop: float) -> float:
    """How much cloth past the inner line of the mattress's edge hangs down by `drop`."""
    return ROUND * QUARTER + drop - ROUND


def pillows(v: Variants, s: Sizes, seeded: Streams, frame: Sequence[Shape]) -> list[Soft]:
    """Each person's, by how the pillows lie."""
    persons = 1 if s.width < 1.2 else 2
    face = front_of(frame, s)
    out: list[Soft] = []
    for k in range(persons):
        x = s.width * ((k + 0.5) / persons - 0.5)
        size = seeded("pillow place", k)
        off, high, lean = size.draw((-0.014, -0.003)) * (1 if x > 0 else -1), size.draw((0.96, 1.04)) * s.loft, math.radians(size.draw((24.0, 32.0)))
        y = place_of(s)
        if v.pillows in ("lying", "stacked"):
            out.append(_lying(f"pillow {k}", s, seeded("pillow cloth", k, 0), (x + off, y, s.top), high, (rests("mattress", 0.080),)))
        if v.pillows == "stacked":
            # the upper one presses into the lower, whose top is this high
            up = out[-1].origin[2] + out[-1].faces_at(0.0, 0.0)[1] - 0.026
            out.append(_lying(f"upper pillow {k}", s, seeded("pillow cloth", k, 1), (x + 1.4 * off, y - 0.01, up), 0.95 * high, (rests(f"pillow {k}", 0.10), beside("mattress", 0.080))))
        if v.pillows in ("leaning", "double"):
            first = _leaning(f"pillow {k}", s, seeded("pillow cloth", k, 0), x + off, face, high, lean, ())
            out.append(first)
            if v.pillows == "double":
                # its rear on the first one's front, pressed in a little
                back = _leaning(f"front pillow {k}", s, seeded("pillow cloth", k, 1), x + 1.4 * off, face, 0.95 * high, lean + math.radians(5.0), (f"pillow {k}",))
                way = 0.75 * high / math.cos(lean)
                out.append(replace(back, origin=add(back.origin, (0.0, -way, 0.0))))
    if persons == 2:                        # two that touch in the middle of a narrow bed press on each other
        out = [replace(p, joins=(*p.joins, *(beside(q.name, PRESS) for q in out if q.name[-1] == "1" and p.name[-1] == "0"))) for p in out]
    return out


def front_of(frame: Sequence[Shape], s: Sizes) -> float:
    """Where the headboard's face is, over the mattress."""
    reach = (0.25 * s.width if s.width > 1.2 else 0.0) + s.pillow / 2 + 0.02        # of the pillows, to either side
    ys = [p.box[0][1] for p in frame if p.name.startswith(("head", "case", "shelf", "divider")) and "knob" not in p.name and p.box[1][2] > s.top + 0.2
          and p.box[0][0] < reach and p.box[1][0] > -reach]
    return min(ys, default=s.length / 2 + 0.012)


def _pillow(name: str, s: Sizes, stream, high: float, at: Vec3, y: Vec3, joins: tuple) -> Soft:
    crown = (high - SEAM) / 2
    shape = bowed(s.pillow, DEEP, 0.028, (0.020, 0.016), 0.04)
    return Soft(name, "pillow", at, X, y, shape, SEAM, joins, edge=0.0045, crown=(crown, crown), puff=0.58, folds=cushion_folds(stream, 1.7, DEEP / 2), filled=22.0,
                grid=squared(shape))


def _lying(name: str, s: Sizes, stream, at: Vec3, high: float, joins: tuple) -> Soft:
    return laid(_pillow(name, s, stream, high, at, Y, joins), at)


def laid(pillow: Soft, at: Vec3) -> Soft:
    """A pillow as it lies flat on what is at `at`."""
    (x, y, z), high = at, 2 * pillow.crown[0] + SEAM
    return replace(pillow, origin=(x, y, z + (high - SEAM) / 2 - 0.16 * high - SINK), y=Y, floor=z - 0.002)


def place_of(s: Sizes) -> float:
    """How far towards the head a pillow lies, its middle."""
    return s.length / 2 - 0.015 - DEEP / 2


def _leaning(name: str, s: Sizes, stream, x: float, face: float, high: float, lean: float, on: tuple[str, ...]) -> Soft:
    """On its longer side, against what stands at y = `face`."""
    crown = (high - SEAM) / 2
    up, front = (0.0, math.sin(lean), math.cos(lean)), (0.0, -math.cos(lean), math.sin(lean))
    lift = scale(up, DEEP / 2 - (SINK + 0.004 + 0.97 * crown * math.sin(lean)) / math.cos(lean))
    pillow = _pillow(name, s, stream, high, add((x, 0.0, s.top), add(scale(front, 0.97 * crown), lift)), up, (rests("mattress", 0.080), *(rests(n, PRESS + 0.045) for n in on)))
    pillow = replace(pillow, floor=s.top - 0.002)
    rear = max(y for _, y, z in part_mesh(pillow)[0].verts if z < s.head + 0.01)      # a low headboard ends below its top
    return replace(pillow, origin=add(pillow.origin, (0.0, face - 0.002 - rear, 0.0)))


def covers(v: Variants, s: Sizes, seeded: Streams, bed: Bed, rest: Sequence[Soft]) -> list[Shape]:
    """What is laid over the mattress, from the lowest up."""
    hx, hy = bed.half
    drop = drop_of(v, s, bed)
    a, foot = hx - ROUND, ROUND - hy
    size = seeded("cover place")
    gap, band, off = size.draw((0.015, 0.05)), size.draw((0.22, 0.36)), size.draw((-0.02, 0.02))
    front = min(p.box[0][1] for p in rest)                  # of the pillows
    low = s.top - s.base                                    # down to the mattress's foot
    across = a + _flat(drop)
    down = foot - _flat(0.13 if bed.tucked else drop)
    hang = folds(seeded("cover folds"), hy - foot, 2 * a, s.thick * 0.4 + 0.026)
    if v.cover == "blanket":
        side = min(low - 0.004, s.top - bed.rail + 0.03) if min(bed.out) > 0.02 and bed.rail > s.base + 0.01 else low - 0.004
        reach = a + _flat(side)
        sheet = Cloth("cover", "cover", bed, (-reach, reach, foot - _flat(side), front - gap), s.thick, round=ROUND, tight=True,
                      creases=creases(seeded("cover creases"), hx, -hy, front, 0.35), band=band, band_thick=0.005, filled=90.0)
        out: list[Shape] = [sheet, *_corners(s, bed, side)]
    elif v.cover == "coverlet":
        lifted = tuple(Bump(p.box[0][0] - 0.13, p.box[1][0] + 0.13, p.box[0][1] - 0.11, hy, p.box[1][2] - s.top + 0.026) for p in rest)
        out = [Cloth("cover", "cover", bed, (-across, across, down, hy - 0.012), s.thick, round=ROUND, folds=hang, bumps=lifted,
                     creases=creases(seeded("cover creases"), hx, -hy, hy, 0.45), quilting=v.quilting, pitch=0.105 if v.quilting == "diamonds" else 0.16, filled=70.0)]
    else:
        turned = v.cover == "folded"
        head = front - gap - (0.05 + 0.4 * gap if turned else 0.0)
        out = [Cloth("cover", "cover", bed, (off - across, off + across, down, head), s.thick, round=ROUND, folds=hang,
                     creases=creases(seeded("cover creases"), hx, -hy, head, 1.0), quilting=v.quilting, pitch=2 * across / round(2 * across / 0.29) if v.quilting == "boxes" else 0.24,
                     band=band if turned else 0.0, band_thick=0.85 * s.thick if turned else 0.0, filled=16.0)]
    cover = replace(out[0], carries=LAYER[v.extra])         # before anything is laid on it: that is `on` this very one
    return [cover, *out[1:], *_extra(v, s, seeded, bed, cover, drop)]


def _corners(s: Sizes, bed: Bed, side: float) -> list[Shape]:
    """The fold of a tucked blanket at either corner of the foot, laid flat along the side."""
    (hx, hy), out = bed.half, []
    y0, z1, z0 = -hy + ROUND + 0.005, s.top - ROUND - 0.01, s.top - side + 0.004
    long = 0.85 * (z1 - z0)
    if z1 - z0 < 0.07:
        return []
    for name, k in (("left", -1), ("right", 1)):
        points = ((0.0, 0.0), (long, 0.0), (0.0, z1 - z0))
        middle = (long / 3, (z1 - z0) / 3)
        outline = tuple((k * (a - middle[0]), b - middle[1]) for a, b in points)
        x = k * (hx + s.thick - 0.0015)
        out.append(Slab(f"corner fold {name}", "cover", (x, y0 + middle[0], z0 + middle[1]), (0.0, float(k), 0.0), (0.0, 0.0, 1.0), outline if k > 0 else outline[::-1], 0.005, edge=0.002))
    return out


def _extra(v: Variants, s: Sizes, seeded: Streams, bed: Bed, cover: Cloth, drop: float) -> list[Shape]:
    """A throw, a folded blanket or a folded quilt over the foot of the covers."""
    if v.extra == "none":
        return []
    (hx, hy), size = bed.half, seeded("extra size")
    wide, start, short = size.draw((0.42, 0.68)), size.draw((0.05, 0.22)), size.draw((0.5, 0.95))
    a, q0 = hx - ROUND, -hy + ROUND + start
    p0, p1, _, _ = cover.ends
    if v.extra == "folded":                 # in layers, on the top alone
        reach = a - 0.03 - 0.10 * short
        q1 = q0 + 0.8 * wide
        first = Cloth("throw", "throw", bed, (-reach, reach, q0, q1), 0.034, on=cover, filled=70.0, creases=creases(seeded("extra creases"), reach, q0, q1, 0.4))
        return [first, Cloth("throw fold", "throw", bed, (0.012 - reach, reach - 0.008, q0 + 0.010, q1 - 0.014), LAYER[v.extra], on=first, filled=70.0,
                             creases=creases(seeded("fold creases"), reach, q0, q1, 0.5))]
    over = s.top - bed.rail - 0.035 if v.cover == "blanket" and bed.rail > s.base - 0.001 else drop - 0.03      # a deck too holds what hangs beside it
    reach = min(p1, -p0, a + _flat(max(0.08, short * min(over, drop - 0.03) if v.extra == "throw" else min(over, drop - 0.03))))
    thick = LAYER[v.extra]
    if v.extra == "quilt":
        q0, wide = -hy + ROUND, 0.62 + 0.15 * short
    return [Cloth("throw", "throw", bed, (-reach, reach, q0, q0 + wide), thick, on=cover, filled=60.0 if thick < 0.02 else 25.0,
                  creases=creases(seeded("extra creases"), hx, q0, q0 + wide, 0.8))]

