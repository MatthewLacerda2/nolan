"""The back of an office chair, but for a wooden one's: a net in a frame, padding on a shell or a padded body, what holds it, and a headrest.
Pure Python."""
from core.furniture.lines import bent
from core.furniture.parts import FIRST, LAST, Bar, Joint, Shape, beside, rests, sunk
from core.furniture.soft import Folds, bowed, folds
from core.mesh import Vec3, add, scale
from core.streams import Streams

from .bent import THIN, X, BentQuilt, Line, Spine
from .kinds import SOLID
from .structure import OfficeSizes, OfficeVariants

SEWN = 0.11             # how deep a panel's hidden underside may lie in the padding it is on, m
PRESS = 0.045           # and one cushion in another
SHELL = 0.012           # of plastic or board
BEHIND = 0.034          # how far behind the back what holds it runs
GONE = 0.010            # how much of the seat's depth the back takes, m
SMALL = 0.18            # how high over the seat the small of a back is


def spine_of(v: OfficeVariants, s: OfficeSizes) -> tuple[Spine, float]:
    """The surface at the rear of the back, and how thick what is on it is."""
    solid = v.back in SOLID or v.type == "executive"
    low = -0.055 if solid and v.type == "executive" else 0.015 if solid else 0.045
    head = s.back - 0.02
    if v.type == "executive":           # a high one comes forward again for the head
        bend: Line = ((low, 0.0), (SMALL, s.lumbar), (0.42, 0.004), (head, 0.030))
    elif s.back > 0.42:
        bend = ((low, 0.004), (SMALL, s.lumbar), (min(0.40, head - 0.06), 0.0), (head, 0.007))
    else:
        bend = ((low, 0.0), (SMALL, 0.7 * s.lumbar), (head, 0.002))
    thick = 0.072 if v.type == "executive" else 0.062 if solid else 0.0 if v.back == "mesh" else SHELL + 0.036
    # so that the small of the back is level with the seat's rear edge, whatever leans and stands out
    front = thick + read_at(bend) + (0.026 if v.back not in ("mesh",) else 0.006) + (0.012 if v.back in SOLID else 0.0)
    spine = Spine(0.0, s.seat, s.lean, bend, s.wrap, v.shape, s.back_wide / 2, low, s.back)
    y = s.depth / 2 - GONE - spine.up[1] * SMALL - spine.front[1] * front
    return Spine(y, s.seat, s.lean, bend, s.wrap, v.shape, s.back_wide / 2, low, s.back), thick


def read_at(bend: Line) -> float:
    return next(out for s, out in bend if s == SMALL)


def back(v: OfficeVariants, s: OfficeSizes, seeded: Streams, spine: Spine, thick: float) -> tuple[list[Shape], str, float]:
    """Its parts, the name of the one that holds the rest, and how deep into that its supports go."""
    piped = ("top",) if v.piping != "none" else ()
    cloth = folds(seeded("back cloth"), 0.45, spine.half)
    if v.back == "mesh":
        return _net(v, seeded, spine), "back frame", 0.0
    if v.type != "executive" and v.back not in SOLID:
        shell = spine.soft("back shell", "shell", 0.0, SHELL, (), 0.010, edge=0.004)
        pad = spine.soft("back", "cushion", SHELL - 0.002, thick - SHELL, (rests("back shell", 0.02), beside("cushion", PRESS)), edge=0.011, crown=(0.0, 0.024), full=0.008,
                         folds=cloth, piped=piped)
        return [shell, pad], "back shell", SHELL / 2
    solid = v.back in SOLID
    body = spine.soft("back", "cushion", 0.0, thick, (beside("cushion", PRESS),), edge=0.018, crown=(0.012, 0.004 if solid else 0.030), full=0.008,
                      folds=cloth if not solid else Folds(), piped=piped, filled=140.0)
    parts: list[Shape] = [body]
    if v.back == "rolls":
        parts += _rolls(v, seeded, spine, thick)
    elif solid:
        parts.append(_panel(v, seeded, spine, thick))
    return parts, "back", 0.016


def _net(v: OfficeVariants, seeded: Streams, spine: Spine) -> list[Shape]:
    """A frame bent to the back's shape, and one thin sheet in it."""
    outline, _ = spine.outline()
    size = seeded("back frame")
    wide, deep = size.draw((0.024, 0.036)), size.draw((0.020, 0.024))
    line = [(u, spine.middle + w) for u, w in outline]
    frame = Bar("back frame", "swivel", tuple(spine.at(u, t) for u, t in line), wide, deep, None, (), closed=True,
                ups=tuple(spine.facing(u, t) for u, t in line), sides=10)
    net = spine.soft("back", "back", -0.0015, 0.003, (rests("back frame", 0.02),), 0.002, edge=0.0012, folds=THIN, filled=180.0)
    return [frame, net]


def _rolls(v: OfficeVariants, seeded: Streams, spine: Spine, thick: float) -> list[Shape]:
    """Cushions one over another up the back, each by itself, the one on top the fullest where it is for the head."""
    low, high = 0.012 if spine.low < 0 else spine.low + 0.012, spine.high - (0.050 if spine.shape == "rounded" else 0.026)
    count = max(2, round((high - low) / seeded("rolls").draw((0.10, 0.19))))
    out: list[Shape] = []
    step = (high - low) / count
    for k in range(count):
        s = low + (k + 0.5) * step
        wide = 2 * min(spine.reach(s - step / 4), spine.reach(s + step / 4)) - 0.034
        full = 0.030 if k == count - 1 and v.type == "executive" else 0.022
        out.append(spine.patch(f"back roll {k}", "cushion", 0.0, s, thick - 0.012, wide, step - 0.002, 0.020, min(0.03, 0.3 * step),
                               (rests("back", PRESS), beside("cushion", PRESS), *((beside(f"back roll {k - 1}", PRESS),) if k else ())), follow=False, edge=0.008,
                               crown=(0.0, full), full=0.006, folds=folds(seeded("roll cloth", k), 0.6, 0.14)))
    return out


def _panel(v: OfficeVariants, seeded: Streams, spine: Spine, thick: float) -> BentQuilt:
    """The front of a padded body drawn in by buttons, or by seams across it."""
    low, high = 0.012 if spine.low < 0 else spine.low + 0.012, spine.high - 0.028
    middle, tall = (low + high) / 2, high - low
    wide = 2 * min(spine.reach(low + tall * k / 12) for k in range(13)) - 0.034
    flat = thick + spine.least - 0.014
    origin = add((0.0, spine.y, spine.z), add(scale(spine.up, middle), scale(spine.front, flat)))
    bend, joins = tuple((a, out - spine.least) for a, out in spine.along(middle)), (rests("back", SEWN), beside("cushion", PRESS))
    pitch, cloth = seeded("panel pitch").draw((0.0, 1.0)), folds(seeded("panel cloth"), 0.2)
    if v.back == "tufted":
        across, rows = max(2, round(wide / (0.13 + 0.05 * pitch))), max(2, round(tall / (0.095 + 0.03 * pitch)))
        return BentQuilt("back panel", "cushion", origin, X, spine.up, bowed(wide, tall, 0.02), 0.024, joins, pattern="tufts", pitch=(wide / across, 2 * tall / (rows + 0.3)),
                         rows=rows, deep=0.030, folds=cloth, bend=bend, curl=spine.curl)
    ribs = round(tall / (0.045 + 0.035 * pitch)) // 2 * 2 + 1
    return BentQuilt("back panel", "cushion", origin, spine.up, (-1.0, 0.0, 0.0), bowed(tall, wide, 0.02), 0.022, joins, pattern="channels", pitch=(tall / ribs, 0.2), deep=0.018,
                     folds=cloth, bend=bend, curl=spine.curl, along=0)


# ---------- what holds it ---------------------------------------------------------

def support(v: OfficeVariants, s: OfficeSizes, seeded: Streams, spine: Spine, holder: str, into: float, z: float) -> list[Shape]:
    """From the mechanism, in whose middle at the height z it starts, back and up behind the back to what `holder` is."""
    size = seeded("back support")
    # below where the back's sides run into its rounded top
    end, wide = min(size.draw((0.17, 0.25)) * min(1.0, spine.high / 0.42), spine.high - 0.32 * spine.tall), size.draw((0.045, 0.065))
    net = v.back == "mesh"
    # the net's edge is in the frame they go into, and a panel's underside deep in the padding
    near = (beside("back", 0.02),) if net else (beside("back panel", 0.03),) if v.back in ("tufted", "ribbed") else ()
    start: Vec3 = (0.0, 0.07, z)
    low = spine.level(z)
    clear = s.depth / 2 + 0.030         # of the cushion
    corner: Vec3 = (0.0, max(clear, spine.at(0.0, low, -BEHIND)[1]), z)
    if v.support == "struts":
        out: list[Shape] = []
        side = min(end, 0.16) + (0.02 if net else 0.0)
        for name, x in (("left", -1), ("right", 1)):
            u = x * spine.reach(side) * (1.0 if net else 0.66)
            low_y = max(clear, spine.at(u, low, -BEHIND)[1])
            last = (add(spine.rim(x, side - 0.05), scale(spine.front, -0.02)), spine.rim(x, side)) if net else (spine.at(u, side, -BEHIND), spine.at(u, side, into))
            path = bent(((x * 0.055, 0.07, z), (x * 0.075, 0.125, z), (u, low_y, z), *last), 0.045 if net else 0.03)
            out.append(Bar(f"back strut {name}", "swivel", path, 0.017, 0.017, None, (sunk("mechanism", FIRST), sunk(holder, LAST, 0.14), *near), sizes=_drawn_in(len(path), False), sides=10))
        return out
    steps = [spine.at(0.0, t, -BEHIND) for t in _steps(max(0.02, spine.low), end)]
    if v.support == "bar":
        if net:                 # to a brace across the back of the frame, clear of the net
            brace = _brace(spine, end)
            return [Bar("back bar", "swivel", bent((start, corner, *steps), 0.045), 0.014, wide, X, (sunk("mechanism", FIRST), rests(brace.name, 0.03)), False,
                        eased=(LAST,), edge=0.005), brace]
        path = bent((start, corner, *steps, spine.at(0.0, end, into)), 0.045)
        return [Bar("back bar", "swivel", path, 0.014, wide, X, (sunk("mechanism", FIRST), sunk(holder, LAST), *near), False, edge=0.005)]
    fork = 0.55 * end + 0.02            # a yoke: the bar ends where two arms go out to the sides
    stem = Bar("back bar", "swivel", bent((start, corner, *(spine.at(0.0, t, -BEHIND) for t in _steps(max(0.02, spine.low), fork))), 0.045), 0.016, wide, X,
               (sunk("mechanism", FIRST),), False, eased=(LAST,), edge=0.005)
    top, half = end + 0.03, spine.reach(end + 0.03) * (1.0 if net else 0.66)
    side_: list[Vec3] = []
    for x in (-1, 1):
        deep = -spine.curl * half * half * 0.4        # the frame comes round, and the arms with it
        ends = (spine.rim(x, top),) if net else (spine.at(x * half, top, into), spine.at(x * half, top, -BEHIND))
        mid = (*ends, spine.at(x * 0.45 * half, fork + 0.3 * (top - fork), -BEHIND + deep))
        side_ += mid if x < 0 else mid[::-1]
        if x < 0:
            side_.append(spine.at(0.0, fork - 0.008, -BEHIND))
    path = bent(side_, 0.05 if net else 0.02)
    yoke = Bar("back yoke", "swivel", path, 0.020, 0.020, None, (sunk(holder, FIRST, 0.11), sunk(holder, LAST, 0.11), rests("back bar", 0.03), *near), sizes=_drawn_in(len(path), True), sides=10)
    return [stem, yoke]


def _drawn_in(count: int, both: bool) -> tuple[float, ...]:
    """A tube's sizes: slimmer at the end, or both, that goes into the back, so that it does not come out in front."""
    ends = (0.55, 0.85)
    return (*(ends if both else (1.0, 1.0)), *(1.0,) * (count - 4), *ends[::-1])


def _steps(low: float, high: float) -> list[float]:
    count = max(2, round((high - low) / 0.05))
    return [low + (high - low) * k / count for k in range(count + 1)]


def _brace(spine: Spine, s: float) -> Bar:
    """Across the back from one side of its frame to the other, behind the net."""
    half, count = spine.reach(s), 14
    path = (spine.rim(-1, s), *(spine.at(half * t, s, -0.022 * (1.0 - t ** 6)) for t in (2 * k / count - 1 for k in range(1, count))), spine.rim(1, s))
    return Bar("back brace", "swivel", path, 0.034, 0.011, spine.front, (sunk("back frame", FIRST), sunk("back frame", LAST), beside("back", 0.02)), False,
               (0.45, 0.62, 0.8, *(1.0,) * (count - 5), 0.8, 0.62, 0.45), edge=0.004)


def headrest(v: OfficeVariants, s: OfficeSizes, seeded: Streams, spine: Spine) -> list[Shape]:
    """A small pad over the back, on a stalk out of its top."""
    size = seeded("headrest size")
    wide, tall, over = size.draw((0.24, 0.30)), size.draw((0.12, 0.155)), size.draw((0.025, 0.05))
    net = v.back == "mesh"
    outline, _ = spine.outline()
    head = spine.middle + max(w for u, w in outline if abs(u) < 0.03)
    middle = head + over + tall / 2
    first = (spine.at(0.0, head, 0.0),) if net else (spine.at(0.0, head - 0.035, SHELL + 0.020), spine.at(0.0, head + 0.012, SHELL + 0.018))
    path = bent((*first, spine.at(0.0, head + over + 0.01, -0.016), spine.at(0.0, middle, -0.016), spine.at(0.0, middle, 0.018)), 0.02)
    holder: Joint = sunk("back frame" if net else "back", FIRST)
    stalk = Bar("headrest stalk", "swivel", path, 0.010, 0.034, X, (holder, sunk("headrest", LAST)), False, edge=0.004)
    pad = spine.patch("headrest", "cushion", 0.0, middle, 0.008, wide, tall, 0.026, 0.04, (), edge=0.010, crown=(0.004, 0.018), full=0.006,
                      folds=folds(seeded("headrest cloth"), 0.4, 0.12))
    return [stalk, pad]
