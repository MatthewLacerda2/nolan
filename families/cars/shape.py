"""Shapes a car's body: the key stations and heights, the lines and the windows, as the `Layout` that
body.py lofts. Pure Python.

These are tools a kind's recipe (kinds/) picks from. The stations come first, a function at a
time, each adding to `Keys`: `stance`, `bonnet`, then a tail, `boot` or `hatch` (or one of the
recipe's own). From them `body` draws the layout round what the recipe hands it: the line over the
car (`top_line`), its two ends (`nose`, `tail`) and its side windows. A recipe that wants another
shape there makes its own and changes no other kind.
"""
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace

from core.streams import Streams

from . import parts
from .body import LEAN_ROOM, Creases, Curve, End, Layout, Zones, roof_station
from .kind import SHOULDERS, Kind, Range, Roof, Variants

RAKE_FADE = 0.8         # steepest change of a window's lean along the car, m per m
EDGE_GAP = 0.05         # least distance between two window edges along the car, m
LONG_DOOR = 1.35        # the front side door over the rear one, at most
WINDOW_MIN = 0.09       # side glass starts where it is this tall, m
GLASS_LEAST = 0.11      # and the last one ends where it is still this tall, m
LEAN_MOST = 1.8         # and leans no further than this share of that: over a needle its frame folds
MIN_ROOF = 0.55         # least length of the roof between the two screens, m
HEAD_BOW = 0.6          # the bow of a screen's head, as a share of its foot's
SCREEN_ROUND = 0.045    # what the rounding at a windscreen's head and foot takes off its height, m
DOOR_FRAME = 0.035      # from a door's line to the glass on either side of it, m
PAST_AXLE = (-0.1, 0.2)  # how far behind the rear axle a rear door can end, m
QUARTER = (0.22, 0.32)  # the least room a quarter window takes, m
LEANT_PILLAR = 0.12     # and this much more where the glass leans forward over a rear screen that slopes beside it, m
PILLAR_MOST = 0.37      # and in all, up to where the lean could reach: wider reads as a blank panel, m
CORNER_GAP = 0.09       # from glass that leans to where the tail's corner is drawn from, `End.bulge` and all, m
DOOR_MOST = 1.5         # a long door starts behind the wheel arch where it would be longer than this, m
ARCH_DOOR = (0.08, 0.34)    # and ends this far ahead of the rear one, least and most, m
FIXED_MOST = 0.85       # the window behind a long door over the door's own, at most
QUARTER_MIN = 0.16      # least length of a window between the windscreen's pillar and the front door, m
GLASS_RUN = 0.16        # the least a rear glass runs along the car behind side glass that leans over it, m
STEEP = 0.3             # a rear glass that runs less than this along the car is a steep one, m

Knots = Sequence[tuple[float, float, float]]    # a line's corners: y, z and how far each is rounded


@dataclass(frozen=True)
class Keys:
    """Key stations (y) and heights (z) of the side view, m."""

    y0: float; y1: float        # the two ends of the body
    yf: float; yr: float        # the axles
    r: float; ra: float         # radius of a wheel and of its arch
    form: float                 # of the arch (`Kind.arch_form`)
    clear: float; belt: float; height: float
    width: float
    z_bumper: tuple[float, float]   # the band of a bumper's strip
    tail_r: float               # plan-view corner radius of the tail
    chin: float; heel: float    # rise of the underside to the front and the rear bumper's lip
    raised: float = 0.0         # what of the height is a high roof's
    # from `bonnet`
    bonnet: float = math.nan    # its height at the nose
    z_cowl: float = math.nan    # and at the windscreen
    y_cowl: float = math.nan; y_ws: float = math.nan    # the windscreen's foot and head, at its edges
    bow: float = 0.0            # how far its middle stands ahead of its foot's edges
    # from the tail
    y_rw: float = math.nan; y_rg1: float = math.nan     # the rear glass's head and foot
    deck: float = math.nan      # height of the top at the tail

    @property
    def door_edge(self) -> float:
        """Where the front door starts, clear of the wheel arch."""
        return self.yf + self.ra + 0.06

    @property
    def steep(self) -> bool:
        return self.y_rg1 - self.y_rw < STEEP


@dataclass(frozen=True)
class Windows:
    """The side glass from the front door back, in stations."""

    spans: tuple[tuple[float, float], ...]
    doors: tuple[tuple[str, float], ...]    # each side door, front first, and where it ends:
                                            # front, rear or sliding (which is on one side only)
    lean: float = 0.0                       # how far the last one's rear edge leans forward
    door_from: float | None = None          # where the front door starts, if not at the wheel arch


def _along(r: Range, t: float) -> float:
    return r[0] + (r[1] - r[0]) * t


# ---------- stations and heights -------------------------------------------

def stance(kind: Kind, share: Range, options: Sequence[str], seeded: Streams) -> Keys:
    """The car's size, its wheels and the heights of its flanks, by the kind's `Design`. `share` is
    the part of its wheelbase and width ranges it uses."""
    d, size = kind.design, seeded("size").draw(share)
    wheelbase = _along((d.wheelbase[0] + 0.01, d.wheelbase[1] - 0.01), size)
    # width, height and length are overall: flares, rails or a bull bar take their share
    proud = 0.012       # what a sill, a strip or a lamp may stand out besides
    wide = _along((d.width[0] + 2 * parts.LIP_OUT + 0.005 + proud, d.width[1] - 0.005),
                  min(1.0, max(0.0, size + seeded("width").draw((-0.25, 0.25)))))
    width = wide - proud - 2 * (parts.FLARE_OUT if "arch_flares" in options else parts.LIP_OUT)
    tall, raised = wide * seeded("height").draw(d.tall), seeded("raised roof").draw(d.raised)
    extra = max([parts.ROOF_EXTRA.get(o, 0.0) for o in options] + [0.0])
    over = wheelbase * seeded("overhangs").draw(d.overhangs)
    ahead = over * seeded("front overhang").draw(d.front_share)
    y0 = -wheelbase / 2 - ahead + (0.14 if "bull_bar" in options else 0.0)
    y1 = wheelbase / 2 + over - ahead - (parts.SPARE_OUT if "spare_wheel" in options else 0.0)
    r = tall * seeded("wheel diameter").draw(d.wheel) / 2
    clear, belt = seeded("clearance").draw(d.clearance), tall * seeded("belt").draw(d.belt)
    z_bt = clear + kind.bumper_top * (belt - clear)
    return Keys(y0=y0, y1=y1, yf=-wheelbase / 2, yr=wheelbase / 2,
                r=r, ra=r + seeded("wheel arch").draw(kind.wheel_gap), form=kind.arch_form, clear=clear, belt=belt,
                raised=raised, height=tall + raised - extra, width=width, z_bumper=(z_bt - 0.1, z_bt),
                tail_r=seeded("tail corners").draw(kind.tail),
                chin=seeded("chin").draw(kind.chin), heel=seeded("heel").draw(kind.heel))


def bonnet(kind: Kind, k: Keys, seeded: Streams) -> Keys:
    """The bonnet's height and the windscreen behind it: its foot, and its head by its angle. Both
    are told on the centreline, where the screen stands `bow` ahead of its edges."""
    d, bow = kind.design, seeded("screen bow").draw(kind.screen_bow)
    z_cowl = k.belt + seeded("cowl height").draw(kind.cowl_rise)
    foot = k.yf + seeded("cowl").draw(d.cowl)
    run = (k.height - z_cowl - SCREEN_ROUND) / math.tan(math.radians(seeded("windscreen").draw(d.screen)))
    return replace(k, bonnet=k.belt * seeded("bonnet height").draw(d.bonnet), z_cowl=z_cowl, bow=bow,
                   y_cowl=foot + bow, y_ws=foot + run + HEAD_BOW * bow)


def boot(k: Keys, roof: Roof, seeded: Streams) -> Keys:
    """A rear glass that comes down on a boot."""
    end = k.y1 - k.tail_r - seeded("deck").draw(roof.deck)
    return _glass_to(k, end, k.belt + seeded("deck height").draw(roof.deck_rise), roof, seeded)


def hatch(k: Keys, roof: Roof, seeded: Streams) -> Keys:
    """A rear glass that runs on into the rounded tail, so that the tailgate stays one face, or ends on a
    ledge of the roofline's `deck`."""
    end = k.y1 - 0.3 * k.tail_r - seeded("deck").draw(roof.deck)
    return _glass_to(k, end, k.belt + 0.06 + seeded("deck height").draw(roof.deck_rise), roof, seeded)


def _glass_to(k: Keys, end: float, deck: float, roof: Roof, seeded: Streams) -> Keys:
    run = seeded("rear glass").draw(roof.rear_run)
    head = end - run
    if head - k.y_ws < MIN_ROOF:        # short car: shorten the tail first, then the screen
        head += MIN_ROOF - (head - k.y_ws)
        end = min(k.y1 - k.tail_r * 0.5, head + run * 0.7)
    return replace(k, y_rw=head, y_rg1=end, deck=deck)


def settled(k: Keys, layout: Callable[[Keys], Layout]) -> tuple[Keys, Layout]:
    """The layout, and the keys it is drawn from: on a short, square tail the roof comes down behind its tip,
    where the shell ends and the rear glass with it, so both are brought in to end at the tip."""
    lay = layout(k)
    if k.y_rg1 > lay.rear.y:
        k = replace(k, y_rw=k.y_rw - (k.y_rg1 - lay.rear.y), y_rg1=lay.rear.y)
        lay = layout(k)
    return k, lay


# ---------- the line over the car ------------------------------------------

def bonnet_line(k: Keys, dome: float) -> Knots:
    """From the nose to the foot of the windscreen, `dome` of its climb over the straight line."""
    # the bonnet is highest above the straight line to the windscreen over the front wheels, or
    # well ahead of a windscreen that stands over them
    y = min(k.yf, k.y0 + 0.7 * (k.y_cowl - k.y0))
    mid = k.bonnet + (k.z_cowl - k.bonnet) * (dome + (1 - dome) * (y - k.y0) / (k.y_cowl - k.y0))
    return (k.y0, k.bonnet, 0.0), (y, mid, 0.4), (k.y_cowl, k.z_cowl, 0.12)


def tail_line(k: Keys, rise: float) -> Knots:
    """From the foot of the rear glass to the tail, `rise` higher."""
    return (k.y_rg1, k.deck, 0.14 if k.steep else 0.22), (k.y1, k.deck + rise, 0.0)


# how a high roof climbs: not at all, up a step behind the windscreen, in a long slope, or as a moulded cap on a low roof
CLIMBS = ("none", "step", "slope", "cap")


def climb_line(k: Keys, climb: str, seeded: Streams) -> Knots:
    """From the windscreen's head up to a roof that is `raised` over it: at once and steeply, or in a long slope."""
    made = seeded("roof's climb")
    if climb == "step":
        start = k.y_ws + made.draw((0.1, 0.2))
        return (start, k.height - k.raised + 0.02, 0.1), (start + k.raised * made.draw((0.4, 0.55)), k.height - 0.03, 0.14)
    if climb == "slope":
        return (k.y_ws + k.raised * made.draw((1.7, 2.3)), k.height - 0.03, 0.5),
    return ()


def top_line(kind: Kind, k: Keys, seeded: Streams, tail: Knots | None = None,
             brow: float | None = None, climb: Knots = ()) -> Curve:
    """The whole line, by the kind's `bonnet_dome`, `roof_*` and `boot_rise`: bonnet, roof, and the boot or
    a `tail` of the recipe's own. A recipe that has already drawn the roof's `brow` gives it, and the `climb` behind it."""
    front = bonnet_line(k, seeded("bonnet dome").draw(kind.bonnet_dome))
    tail = tail or tail_line(k, seeded("boot rise").draw(kind.boot_rise))
    fall = seeded("roof fall").draw(kind.roof_drop)
    brow = seeded("roof brow").draw(kind.roof_brow) if brow is None else brow
    mid = _along((climb[-1][0] if climb else k.y_ws, k.y_rw), seeded("roof top").draw(kind.roof_peak))
    turn = seeded("roof rounding").draw(kind.roof_round)

    def line(top: float) -> Curve:
        knots = [*front, (k.y_ws, k.height - brow, turn), *climb, (mid, top, 0.3), (k.y_rw, k.height - fall, turn),
                 *tail]
        return Curve(tuple((y, z) for y, z, _ in knots), tuple(r for _, _, r in knots[1:-1]))
    curve = line(k.height)
    peak = max(curve.at(k.y_ws + (k.y_rw - k.y_ws) * i / 40) for i in range(41))
    return line(k.height + (k.height - peak))       # the rounding cuts the peak: lift it back


# ---------- the two ends ---------------------------------------------------

def nose(kind: Kind, k: Keys, seeded: Streams) -> End:
    made = seeded("nose")
    bulge = made.draw((0.015, 0.035))
    return End(y=k.y0 + bulge + kind.bumper_out, radius=made.draw(kind.nose), drop=made.draw(kind.nose_drop),
               lift=k.chin, lean=made.draw(kind.nose_lean), z_ref=k.z_bumper[1], bulge=bulge,
               bow=made.draw(kind.nose_bow), proud=kind.bumper_out)


def tail(kind: Kind, k: Keys, seeded: Streams) -> End:
    made = seeded("tail")
    bulge, drop = made.draw((0.02, 0.04)), made.draw(kind.tail_drop)
    return End(y=k.y1 - bulge - kind.bumper_out, radius=k.tail_r, drop=drop, lift=k.heel / 1.5,
               lean=made.draw(kind.tail_lean), z_ref=k.z_bumper[1], bulge=bulge, bow=made.draw(kind.tail_bow),
               proud=kind.bumper_out)


# ---------- the side windows -----------------------------------------------

def front_glass(k: Keys, start: float) -> tuple[tuple[tuple[float, float], ...], float]:
    """The side glass can start at `start`, behind the windscreen's pillar, and the front door only
    behind the wheel arch. Gives the window between them, or none where it would be a sliver, and
    where the door's own glass starts."""
    behind, ahead = k.door_edge + DOOR_FRAME, k.door_edge - DOOR_FRAME
    if start >= behind:
        return (), start
    return ((start, ahead),) if ahead - start >= QUARTER_MIN else (), behind


def pillar_width(seeded: Streams) -> float:
    """Of the one between two side doors."""
    return seeded("door pillar").draw((0.08, 0.11))


def _last_glass(k: Keys) -> float:
    """The last side glass ends ahead of the rear pillar."""
    return k.y_rw - (0.12 if k.steep else -0.05)


def _leant_glass(k: Keys, slant: float) -> float:
    """And one whose rear edge leans forward by `slant` ends over the rear glass, whose foot the lean must not
    reach, clear of the tail's round corners, where the frame would have no room."""
    rear = min(k.y_rg1 - slant / RAKE_FADE, k.y1 - k.tail_r - CORNER_GAP - LEAN_ROOM * slant)
    gap = EDGE_GAP + LEAN_ROOM * slant
    if k.y_rw + slant > rear:           # the rear glass starts behind this one: leave it its height
        rear = min(rear, k.y_rg1 - GLASS_RUN - gap)
    return rear


def _door_end(rear: float, wish: float, furthest: float, quarter: bool, seeded: Streams, pillar: Range
              ) -> tuple[float, bool]:
    """Where the last side door ends, ahead of glass that can run to `rear`, and whether a quarter window
    fills what is behind it. Without one the pillar takes it, as wide as it must be for the door to end by
    `furthest`; past the most of `pillar` that is a blank panel, and gets the window all the same. A door ahead of a
    quarter window ends at `wish`, or sooner where the window needs the room."""
    least, widest = max(pillar[0], rear - furthest), pillar[1]
    if not quarter and least <= widest:
        return rear - seeded("rear pillar").draw((least, widest)), False
    return min(wish, rear - seeded("quarter window").draw(QUARTER)), True


def four_door_windows(roof: Roof, k: Keys, start: float, quarter: bool, seeded: Streams) -> Windows:
    """Two doors a side, the front one's glass at least as long as the rear one's, and a `quarter` window
    behind them (`_door_end`). The last glass's rear edge leans forward by
    the roofline's `window_lean`."""
    slant = seeded("side window lean").draw(roof.window_lean)
    pillar, rear, widest = pillar_width(seeded), _last_glass(k), roof.pillar[1]
    if slant:
        rear = _leant_glass(k, slant)
        widest = min(widest + LEANT_PILLAR, PILLAR_MOST - (k.y_rg1 - slant / RAKE_FADE - rear))
    end, quarter = _door_end(rear, k.yr + seeded("rear door").draw(PAST_AXLE), k.yr + PAST_AXLE[1], quarter,
                             seeded, (roof.pillar[0], widest))
    glass = end - DOOR_FRAME if quarter else end
    y_b = between_doors(k, start, glass, seeded)
    spans = (start, y_b - pillar / 2), (y_b + pillar / 2, glass)
    if quarter:
        spans += ((end + DOOR_FRAME, rear),)
    return Windows(spans, (("front", y_b), ("rear", end)), slant)


def between_doors(k: Keys, start: float, end: float, seeded: Streams) -> float:
    """The middle of the pillar between two side doors, whose glass runs from `start` to `end`. The front
    window is no shorter than the rear one, and the front door, which starts at the wheel arch however far
    back its glass does, no longer than LONG_DOOR of the rear one where that leaves it so."""
    even = (k.door_edge + LONG_DOOR * end) / (1 + LONG_DOOR)
    return max(start + 0.5 * (end - start),
               min(even, start + (end - start) * seeded("front door").draw((0.5, 0.53))))


def two_door_windows(kind: Kind, roof: Roof, k: Keys, start: float, seeded: Streams) -> Windows:
    """One long door a side, and always a smaller fixed window behind it. The door has the kind's `long_door` of the
    glass, as far as the rear wheel's arch lets it, so it goes back with the cabin, its front edge too where it
    would be longer than DOOR_MOST. The fixed window's rear edge leans as in `four_door_windows`, and stands ahead of
    where it could by the roofline's `broad`."""
    slant = seeded("side window lean").draw(roof.window_lean)
    rear = _leant_glass(k, slant) if slant else _last_glass(k)
    rear -= seeded("rear pillar").draw(roof.broad)
    arch = k.yr - k.ra
    end = max(start + seeded("front door").draw(kind.long_door) * (rear - start), arch - ARCH_DOOR[1])
    end = min(end, arch - ARCH_DOOR[0], rear - seeded("quarter window").draw(QUARTER))
    rear = min(rear, end + DOOR_FRAME + FIXED_MOST * (end - DOOR_FRAME - start))    # the rest is a broader pillar
    return Windows(((start, end - DOOR_FRAME), (end + DOOR_FRAME, rear)), (("front", end),), slant,
                   max(k.door_edge, min(end - DOOR_MOST, start - DOOR_FRAME)))


def side_windows(kind: Kind, v: Variants, k: Keys, seeded: Streams) -> Callable[[float], Windows]:
    """Those of a car with one or two side doors, by its roofline."""
    roof = kind.rooflines[v.roof]
    if roof.doors == 1:
        return lambda start: two_door_windows(kind, roof, k, start, seeded)
    return lambda start: four_door_windows(roof, k, start, v.quarter_window, seeded)


# ---------- the whole body -------------------------------------------------

def _apart(s: float, edges: Sequence[float], rake: Curve) -> float:
    """The nearest place to `s` that is EDGE_GAP away from every one of `edges`, and more from one that
    leans, so that no window frame folds over a column of faces narrower than itself."""
    gaps = [(e, EDGE_GAP + LEAN_ROOM * rake.at(e)) for e in edges]
    places = [s, *(e + side * gap for e, gap in gaps for side in (-1, 1))]
    free = [p for p in places if all(abs(p - e) > gap - 1e-9 for e, gap in gaps)]
    return min(free, key=lambda p: abs(p - s))


def body(kind: Kind, k: Keys, v: Variants, seeded: Streams, *,
         top: Curve, front: End, rear: End, windows: Callable[[float], Windows],
         cabin_end: float | None = None, rear_bow: float = 0.0, blind: bool = False, glass_under: float = math.inf) -> Layout:
    """The layout round the line over the car, its ends and its windows, which are asked for with
    the station where the front door's glass starts. The glasshouse runs to the tail, or
    fades out by `cabin_end`, where a boot or a bed stands behind it. The middle of the rear
    glass stands back by `rear_bow` of the windscreen's bow; a `blind` tail has no glass. Where the
    roof climbs on over the height `glass_under`, the side glass stays below that."""
    half = k.width / 2
    wedge = seeded("belt rise").draw(kind.wedge)
    kick = seeded("belt kick").draw(kind.belt_kick)
    step = ((k.yr - 0.3, k.belt + 0.6 * wedge), (k.yr + 0.1, k.belt + 0.7 * wedge + kick)) if kick else ()
    belt = Curve(((k.y0, k.bonnet - 0.03), (k.y_cowl, k.belt), *step, (k.y1, k.belt + wedge + kick)),
                 (0.4, *(0.2 for _ in step)))
    floor = Curve(((k.y0, k.clear + k.chin), (k.yf - k.ra, k.clear + 0.01), (k.yf, k.clear),
                   (k.yr, k.clear), (k.yr + k.ra, k.clear + 0.01), (k.y1, k.clear + k.heel)),
                  (0.3, 0.2, 0.2, 0.2))
    half_width = Curve(((k.y0, half - seeded("front taper").draw(kind.front_taper)), (k.yf, half),
                        (k.yr, half), (k.y1, half - seeded("rear taper").draw(kind.rear_taper))), (0.8, 0.8))
    crown_roof, crown_bonnet = seeded("roof crown").draw(kind.roof_crown), seeded("bonnet crown").draw(kind.bonnet_crown)
    crown = Curve(((k.y0, crown_bonnet), (k.y_cowl, crown_bonnet + 0.005), (k.y_ws, crown_roof),
                   (k.y_rw, crown_roof), (k.y1, crown_bonnet)), (0.2, 0.2, 0.2))
    strip = seeded("roof rail").draw((0.045, 0.07))
    rail = Curve(tuple((y, strip + max(0.0, top.at(y) - glass_under)) for i in range(121)
                       for y in (k.y0 + (k.y1 - k.y0) * i / 120,)))
    start = k.y_cowl + 0.05
    while top.at(start) - crown.at(start) - rail.at(start) - belt.at(start) < WINDOW_MIN:
        start += 0.01
    ahead, door_glass = front_glass(k, start)
    glass = windows(door_glass)
    lean, (first, last) = glass.lean, glass.spans[-1]

    def tall(y: float) -> float:
        """Height of side glass that ends at `y`."""
        return top.at(y - lean) - crown.at(y - lean) - rail.at(y - lean) - belt.at(y)
    while last - first > QUARTER_MIN and tall(last) < GLASS_LEAST:
        last -= 0.01
    lean = min(lean, LEAN_MOST * tall(last))
    spans = (*ahead, *glass.spans[:-1], (first, last))
    edges = [y for s in spans for y in s]
    rake = Curve(((k.y0, 0.0), (glass.doors[0][1], 0.0), (edges[-1], lean), (k.y_rg1, 0.0),
                  (k.y1, 0.0))) if lean else Curve(((k.y0, 0.0), (k.y1, 0.0)))
    s_ws = _apart(k.y_ws, edges, rake)
    s_rw = _apart(roof_station(rake, k.y_rw), edges, rake)
    sunroof = None
    if "sunroof" in v.options and k.y_rw - k.y_ws > 0.9:
        y = k.y_ws + 0.2
        sunroof = tuple(_apart(s, edges, rake) for s in (y, y + min(0.75, k.y_rw - k.y_ws - 0.5)))
    screen_bow = Curve(((k.y0, 0.0), (max(k.y0 + 0.1, k.y_cowl - 0.7), 0.0), (k.y_cowl, k.bow),
                        (k.y_ws, HEAD_BOW * k.bow), (0.5 * (k.y_ws + k.y_rw), 0.0),
                        (k.y_rw, HEAD_BOW * rear_bow * k.bow), (k.y_rg1, rear_bow * k.bow), (k.y1 - 0.05, 0.0), (k.y1, 0.0)), 0.1)
    behind = ((k.y1, 1.0),) if cabin_end is None else (
        (edges[-1] + 0.04, 1.0), (cabin_end, 0.0), (k.y1, 0.0))
    pillar = seeded("windscreen pillar").draw((0.08, 0.11))
    ledge = seeded("window ledge")
    zones = Zones(
        windscreen=(k.y_cowl, s_ws), rear_glass=None if blind else (s_rw, k.y_rg1), cowl=(k.y_cowl - 0.08, k.y_cowl),
        side_windows=spans, fixed_ahead=len(ahead), doors=glass.doors,
        black_pillars=tuple((a[1], b[0]) for a, b in zip(spans, spans[1:]))
        if "pillar_black" in v.options else (),
        sunroof=sunroof, bumper_front=k.yf - k.ra - 0.03,
        bumper_rear=_apart(k.yr + k.ra + 0.03, [*edges, s_rw, k.y_rg1], rake), bumper=v.bumper, clad="cladding" in v.options,
        door_from=glass.door_from)
    return Layout(
        top=top, belt=belt, floor=floor, half_width=half_width, crown=crown,
        z_wide=k.clear + 0.55 * (k.belt - k.clear), z_bumper=k.z_bumper,
        tumble=math.tan(math.radians(seeded("tumblehome").draw(kind.design.tumblehome))),
        shelf=Curve(((k.y0, 0.06), (k.y_cowl, ledge.draw(kind.shelf[0])),
                     (k.y_rg1, ledge.draw(kind.shelf[1])), (k.y1, 0.07)), 0.2),
        rake=rake, screen_bow=screen_bow,
        creases=_creases(kind, k, v, wedge, seeded),
        cabin=Curve(((k.y0, 0.0), (k.y_cowl - 0.45, 0.0), (start - 0.04, 1.0), *behind)), rail=rail,
        edge=seeded("roof edge").draw(kind.roof_edge), wing=kind.wing_edge, barrel=seeded("barrel").draw(kind.barrel),
        line=Curve(((k.y0, 0.24), (k.y_cowl - 0.09, pillar + 0.03), (k.y_cowl, pillar), (k.y1, pillar))),
        front=front, rear=rear, zones=zones,
        stations=(k.y_cowl - 0.08, k.y_cowl, s_ws, s_rw, k.y_rg1, zones.bumper_front, zones.bumper_rear,
                  *edges, *(sunroof or ())),
        soft_stations=tuple(roof_station(rake, c + o) for c in (k.y_ws, k.y_rw) for o in (-0.07, 0.07)))


def _creases(kind: Kind, k: Keys, v: Variants, wedge: float, seeded: Streams) -> Creases:
    """The lines of the body: shoulder, low door crease, bonnet edge and ridge."""
    style = SHOULDERS[v.shoulder]
    line, sill = seeded("shoulder line"), seeded("sill line")
    z_mid = k.belt + 0.4 * wedge - line.draw(kind.shoulder_drop)
    rise = line.draw(style.rise)
    at_nose, at_door, at_tail = style.sharp
    low = seeded("door crease").draw((0.75, 1.0)) if "door_crease" in v.options else 0.0
    z_sill, climb = k.clear + sill.draw((0.13, 0.17)), sill.draw((0.01, 0.06))
    a, b = k.yf + k.ra, k.yr - k.ra             # the door crease runs between the arches
    lift = seeded("bonnet lift").draw(kind.bonnet_lift)
    ridge = seeded("bonnet ridge").draw((0.01, 0.016)) if "bonnet_ridge" in v.options else 0.0

    def on_bonnet(height: float) -> Curve:
        return Curve(((k.y0, 0.3 * height), (k.y0 + 0.3, height), (k.y_cowl - 0.25, height),
                      (k.y_cowl - 0.09, 0.0), (k.y1, 0.0)), 0.05)

    return Creases(
        shoulder=Curve(((k.y0, z_mid - 0.6 * rise), (k.y1, z_mid + 0.4 * rise))),
        sharp=Curve(((k.y0, at_nose), (k.y_cowl + 0.3, at_door), (k.yr, at_tail), (k.y1, at_tail)), 0.2),
        turn=line.draw(kind.crease_turn), undercut=line.draw(kind.undercut),
        sill=Curve(((k.y0, z_sill), (k.y1, z_sill + climb))),
        sill_sharp=Curve(((k.y0, 0.0), (a, 0.0), (a + 0.35, low), (b - 0.2, low), (b, 0.0),
                          (k.y1, 0.0)), 0.1),
        bonnet_lift=on_bonnet(lift), ridge=on_bonnet(ridge))
