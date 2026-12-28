"""Dresses a car's body: picks a place and a size for every lamp, grille, plate, shut line, fitting
and option, as `Part`s added to a `Draft`. Pure Python; the parts themselves are made by lamps.py,
tails.py, fittings.py and parts.py, the lines by lines.py.

A kind's recipe calls what its car has, one function per group of parts, and tells each what only
the recipe knows (how the tail opens, how tall the mirrors are); none of them asks for the kind.

Heights at the front and rear are shared out from the bumper's ledge: lamps, grille and boot
above it, plate, intakes and fog lamps below. Every pocket's outline is kept as a `Footprint`,
so the seed sweep can hold that no two of them cross. Sizes that hang on the body's real surface
(the room beside a fitted lamp, where a line crosses the tail) are measured here, on the shell at
full detail.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

from core.mesh import Vec3, bounds, dot, lerp, norm, sub

from . import fittings, lamps, lines, parts, tails
from .body import (J_BELT, J_BUMPER_LO, J_EDGE, J_GLASS_TOP, LEDGE, ROWS, glass_ends, row_line, station_line)
from .lamps import Shape
from .laid import Face, Place, across, inset_ring, pressing, rounded
from .lines import Line
from .structure import BOTH, LEFT, RIGHT, Door, Draft, Light, Part, Wheel, rounded_off

FRONT, REAR = (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)
NOSE_LINE = 0.01        # the bonnet shuts this far under the tip of the nose, m
MARGIN = 0.012          # least body between two pockets, or a pocket and a bumper's ledge, m
SPOILER = 0.94          # a boot's spoiler, as a share of its lid's width
SPARE = 0.95            # the cover of a spare wheel on the tail, as a share of a wheel's size
RAIL_FALL = (0.12, 0.05)    # a roof rail ends where the roof falls faster than this, m per m, or this far under its top, m
RACK_ON = 0.026         # a rack's bar over the middle of the rail it lies on, m
FILLER = 0.062          # half the fuel filler's flap, m
SKID_UNDER = 0.004      # a skid plate that would stand before the number plate ends this far under it, m
WELL_CLEAR = 0.14       # room between a tyre and the inner wall of its wheel well, m


# ---------- the front ------------------------------------------------------

def front(car: Draft) -> None:
    """Head lamps, grille or badge, bumper intakes, fog lamps and plate."""
    k, lay = car.k, car.lay
    ledge = lay.z_bumper[1] + LEDGE
    top = k.bonnet - lay.front.drop - NOSE_LINE - 0.006     # under the bonnet's line
    inner, level = head_lamps(car, ledge, top)
    middle = Place((0.0, k.y0, 0.0), FRONT)
    plate = _plate_height(car)
    lip, ceiling = (car.lip(True) + 0.018 if "skid_plate" not in car.v.options else _skid_top(car) + 0.012), lay.z_bumper[1] - 0.065    # room for intakes
    # the foot of a grille that goes down behind the plate: a strip stays free below it
    foot = max(plate - fittings.PLATE[1] + 0.02, lip + 0.075)
    if car.v.grille != "none":
        grille(car, middle, inner - MARGIN, (ledge, top), level, foot)
    else:
        car.badge(middle, min(level + 0.02, top - 0.045))
    intakes(car, middle, (lip, ceiling), foot - 0.035 if car.v.grille == "tall" else ceiling)
    face = car.on.face(middle)
    car.wear("plate_front", fittings.plate, middle, b=plate)
    car.footprint("plate", face, fittings.plate_outline(plate, 0.008))
    car.points["plate_front"] = rounded_off(fittings.plate_centre(face, plate))


FACING = {"round": 1, "round_pair": 2, "stack": 2, "tower": 1, "climb": 1}     # head lamps that look straight ahead, each a bowl
                        # or two in a pocket of its own and no outer corner: how many of them a side
LAMP_LONG = 1.5         # a head lamp that is not round, its length over its height at least
CLIMB = 1.45            # a lamp that climbs the wing, its height over that of one under the bonnet's edge
LAMP_BACK = 0.2         # the most a head lamp gives up to stay clear of the wheel arch, m
LAMP_WRAP = {"oval": (0.03, 0.06), "slim": (0.12, 0.2)}     # how far one runs back along the wing where its design does
LAMP_WRAP_ELSE = (0.08, 0.2)                                # not say, by its shape, m


def head_lamps(car: Draft, ledge: float, top: float) -> tuple[float, float]:
    """A lamp or a pair a side, between two heights. Returns their inner end's x and the height
    of their middle."""
    v, on, y0 = car.v, car.on, car.k.y0
    w = car.lay.half_width.at(y0 + 0.3)
    room = max(0.08, top - ledge) / 2 - MARGIN      # half the height free for a lamp
    shape, lamp, kind = v.headlights, car.seeded("head lamp"), car.kind
    hh = min(room, kind.lamp_most, {"slim": lamp.draw((0.045, 0.055)), "round_pair": 0.085}.get(
        shape, room * lamp.draw(kind.lamp_tall)))
    hz = ledge + MARGIN + hh + 2 * (room - hh) * lamp.draw((0.5, 1.0))
    if shape == "climb":            # it stands on the bumper and goes on up past the bonnet's edge, beside it
        hh = min(kind.lamp_most, CLIMB * hh)
        hz = ledge + MARGIN + hh
    inner = w * lamp.draw(kind.lamp_inner)
    wrap = lamp.draw(kind.lamp_wrap or LAMP_WRAP.get(shape, LAMP_WRAP_ELSE))

    def placed(back: float) -> tuple[Place, list[Shape]]:
        """Where they stand and their outlines, their outer end `back` m sooner than it could be."""
        if shape in ("stack", "tower"):     # upright beside a tall grille
            one = (hh - 0.006) / 2          # half of each of two
            hw = 0.62 * hh if shape == "tower" else 1.24 * one
            return Place((w - 0.05 - hw - back, y0, hz), (-0.2, 1.0, 0.0)), [Shape("tower", hw, hh)] if shape == "tower" else [
                Shape("rect", hw, one, 0.0, b) for b in (one + 0.006, -one - 0.006)]
        if shape == "climb":                # tall at the corner, up along the wing
            return Place((w - 0.12 - 0.5 * back, on.nose(w - 0.14, hz) + 0.05 - back, hz), (-0.75, 1.0, 0.0)), [Shape("climb", 0.68 * hh, hh)]
        if shape in FACING:
            return Place((w - 0.045 - hh - back, y0, hz), (-0.2, 1.0, 0.0)), [
                Shape("round", hh, hh), Shape("round", 0.85 * hh, 0.85 * hh, -(1.9 * hh + 0.02))][:FACING[shape]]
        # from beside the grille round into the wing
        p = (inner, on.nose(inner, hz), hz)
        y = p[1] + 0.06 + wrap - back
        q = (on.side(y, hz), y, hz)
        at = Place(tuple((a + b) / 2 for a, b in zip(p, q)), (-0.5, 1.0, 0.0))
        half = dot(sub(q, p), on.face(at).ua) / 2
        return at, [Shape(shape, half, min(hh, half / LAMP_LONG))]
    back = 0.0
    at, shapes = placed(back)
    while _by_arch(car, at, shapes) and back < LAMP_BACK:
        back += 0.01
        at, shapes = placed(back)
    for one in shapes:
        car.lamp("headlight", "main", one.name, lamps.head_lamp, at, one.fitted(on.face(at)), shape=one,
                 units=v.headlight_units, housing=v.headlight_housing, corner=v.headlight_corner)
    return min(x for f in car.footprints if f.name == "headlight_main" for x, _, _ in f.outline if x > 0), hz


GRILLE_HEIGHT = {"slot": 0.36, "split": 0.62, "wide": 0.74, "arch": 0.86, "oval": 0.78, "tall": 0.86}
GRILLE_WIDTH = {"arch": (0.7, 0.95), "oval": (0.75, 0.95), "tall": (0.65, 0.85)}   # of the gap


def grille(car: Draft, at: Place, half: float, band: tuple[float, float], level: float,
           foot: float) -> None:
    """The grille between the lamps, `half` the gap's half-width, in the `band` over the
    bumper; a slot stays `level` with the lamps, a `tall` one goes down to `foot`."""
    v = car.v
    rim = fittings.FRAMES[v.grille_frame][0]
    lo, hi = band[0] + MARGIN + rim, band[1] - MARGIN - rim
    tall = min(GRILLE_HEIGHT[v.grille] * (band[1] - band[0]), hi - lo)
    middle = level if v.grille in ("slot", "split") else hi - tall / 2
    middle = min(hi - tall / 2, max(lo + tall / 2, middle))
    b0, b1 = foot if v.grille == "tall" else middle - tall / 2, middle + tall / 2
    hw = max(0.12, (half - rim) * car.seeded("grille").draw(GRILLE_WIDTH.get(v.grille, (1.0, 1.0))))
    bars = {"chrome": "chrome", "slim": car.seeded("grille bars").pick(("trim", "chrome"))}.get(
        v.grille_frame, "trim")
    car.wear("grille", fittings.grille, at, shape=v.grille, hw=hw, b0=b0, b1=b1, style=v.grille_fill,
             bar_role="trim" if v.grille_fill == "mesh" else bars, frame=v.grille_frame)
    face = car.on.face(at)
    car.footprint("grille", face, inset_ring(fittings.grille_outline(face, v.grille, hw, b0, b1), -rim))


def intakes(car: Draft, middle: Place, heights: tuple[float, float], under: float) -> None:
    """The bumper's openings between two heights: one in the middle, no higher than `under`,
    one a side, fog lamps. A bumper too low for one in the middle goes without."""
    v, (b0, b1), made = car.v, heights, car.seeded("intake")
    w = car.lay.half_width.at(car.k.y0 + 0.3)
    fogs = "fog_lights" in v.options
    tall = min(under - b0, made.draw((0.07, 0.11)))
    side = 0.76 * w                     # x of what is at the corners
    if v.intake != "none" and tall > 0.035:
        hw = {"slot": 0.42, "wide": 0.62, "trio": 0.46}[v.intake] * w
        if fogs or v.intake == "trio":
            hw = min(hw, side - 0.15)
        points = rounded([(-hw, b0), (hw, b0), (0.93 * hw, b0 + tall), (-0.93 * hw, b0 + tall)],
                         0.3 * tall, step=0.07)
        car.wear("intake", fittings.intake, middle, points=points, style=v.intake_fill)
        car.footprint("intake", car.on.face(middle), points)
    else:
        car.v = replace(v, intake="none")
    hh = min(0.05, (b1 - b0) / 2)
    aside = v.intake == "trio" and hh >= 0.02
    if car.v.intake == "none" and (fogs or not aside):
        car.v = replace(car.v, intake_fill="none")
    if not aside and not (fogs and hh >= 0.02):
        return
    at = Place((side, car.k.y0, (b0 + b1) / 2), (-0.45, 1.0, 0.0))
    face = car.on.face(at)
    if aside:
        shape = face.fit(rounded([(-0.1, -hh), (0.1, -0.9 * hh), (0.1, hh), (-0.06, 0.8 * hh)],
                                 0.016, step=0.05))
    else:
        shape = Shape("round", min(0.045, hh), min(0.045, hh))
    if fogs:
        car.lamp("headlight", "fog", "rect" if aside else "round", lamps.fog_lamp, at,
                 lamps.fog_points(face, shape), shape=shape)
        return
    car.wear("intake_side", fittings.intake, at, BOTH, points=shape, style=v.intake_fill)
    car.footprint("intake_side", face, shape, BOTH)


# ---------- the rear -------------------------------------------------------

@dataclass(frozen=True)
class _Tail:
    """Where one tail lamp goes: from `inner`, its x on the tail, round the corner to `wrap`
    along the side, between two heights."""

    shape: str
    inner: float
    wrap: float
    low: float
    high: float
    share: tuple[float, float] = (0.0, 1.0)     # of the whole lamp, where it is split in two
    outer: float = 0.0                          # its outer end's x, where it stays on the tail
    beside: bool = False                        # all of it outside the opening's line


@dataclass(frozen=True)
class Opening:
    """How the tail opens: its kind in the sidecar, its line, and the height that the lamps and
    the badge stay under."""

    kind: str                   # boot | tailgate | twin_rear
    line: Line
    top: float


def _tail_top(car: Draft) -> float:
    """The height of the tail's upper edge at its tip."""
    return car.k.deck - car.lay.crown.at(car.k.y1) - car.lay.rear.drop


def _opening_edge(car: Draft) -> float:
    """How far from the middle an opening's line comes down the tail."""
    k, lay = car.k, car.lay
    edge = lines.panel_side(lay, [lay.rear.y - 0.45 * lay.rear.radius])[0][0] - 0.02
    if car.v.taillights == "vertical":      # outside the opening, not in it
        edge = min(edge, lay.half_width.at(k.y1 - 0.3) - 0.04 - car.upright)
    return edge


def _rear_line(car: Draft, y_top: float, crosses: bool) -> Line:
    foot = car.lay.z_bumper[1] + LEDGE - 0.002
    return lines.rear_line(car.on.skin, car.lay, y_top, foot, _opening_edge(car), crosses)


def boot(car: Draft) -> Opening:
    """A lid from behind the rear glass down to the bumper."""
    return Opening("boot", _rear_line(car, car.lay.zones.rear_glass[1] + 0.045, True), _tail_top(car))


def hatch(car: Draft, kind: str = "tailgate") -> Opening:
    """The whole tail with its glass, from the roof down; or `twin_rear`, the same as two doors."""
    top = min(_tail_top(car), car.lay.belt.at(car.k.y1) + 0.005)     # under the step in to the windows
    return Opening(kind, _rear_line(car, (car.lay.zones.rear_glass or (car.k.y_rw,))[0] - 0.045, True), top)


def bed_gate(car: Draft) -> Opening:
    """The gate that closes a pickup's bed."""
    return Opening("tailgate", _rear_line(car, car.lay.rear.y - 0.12, False), _tail_top(car))


PRESSINGS = {"none": 0, "panel": 1, "pair": 2, "ribs": 3}       # how many panels: one, two beside each other, three
                        # over one another
PRESSED = 0.015         # how deep, m
STEP_OUT = 0.11         # what a step bumper adds to a car's length, m


def press(car: Draft, at: Place, box: tuple[float, float, float, float], sides: tuple[int, ...] = LEFT, name: str = "pressing") -> None:
    """The panels of `Variants.pressing` pressed into the body between a0 and a1, b0 and b1 of a face."""
    count, (a0, a1, b0, b1), face = PRESSINGS[car.v.pressing], box, car.on.face(at)
    level = car.v.pressing == "ribs"
    for k in range(count):
        gap, long = (0.045, b1 - b0) if level else (0.07, a1 - a0)
        size = (long - gap * (count - 1)) / count
        low = k * (size + gap)
        p0, p1, q0, q1 = (a0, a1, b0 + low, b0 + low + size) if level else (a0 + low, a0 + low + size, b0, b1)
        points = rounded([(p0, q0), (p1, q0), (p1, q1), (p0, q1)], min(0.05, 0.3 * (q1 - q0)), step=0.08)
        car.wear(name, pressing, at, sides, points=points, depth=PRESSED)
        car.footprint(name, face, points, sides)


def bed_gate_dress(car: Draft, opening: Opening) -> None:
    """The handle in a bed gate's upper edge and the panels pressed into it."""
    at, ledge = Place((0.0, car.k.y1, 0.0), REAR), car.lay.z_bumper[1] + LEDGE
    hw, hh = fittings.HANDLE
    b = opening.top - 0.03 - hh
    car.wear("gate_handle", fittings.handle, at, a=0.0, b=b, style="flap", role=car.v.handle_finish)
    car.footprint("gate_handle", car.on.face(at), [(-hw, b - hh), (hw, b - hh), (hw, b + hh), (-hw, b + hh)])
    lamps = [x for outline in _tail_prints(car) for x, _, _ in outline if x > 0]     # which may reach onto the gate
    half = min(_line_x(opening.line, ledge, opening.top)[0] - 0.06, min(lamps) - 0.04)
    press(car, at, (-half, half, ledge + 0.045, b - hh - 0.02))


def step_bumper(car: Draft) -> None:
    """A pickup's rear bumper, STEP_OUT behind the tail, which a recipe leaves free for it."""
    top = car.lay.z_bumper[1]
    car.wear("step_bumper", parts.step_bumper, z0=max(top - 0.2, car.lip(False) - 0.03), z1=top, gap=fittings.PLATE[0] + 0.05,
             half=car.lay.half_width.at(car.k.y1) - 0.015, out=STEP_OUT,
             role={"chrome": "chrome", "black": "trim"}.get(car.v.bumper, "body"))


def rear(car: Draft, opening: Opening, badge: bool = True, grip: bool = False, reflectors: bool = True) -> None:
    """The opening's line and its door, tail lamps, plate, badge and reflectors, and a `grip` to lift a
    tailgate by, over the plate where that is on it."""
    k, lay, line, top = car.k, car.lay, opening.line, opening.top
    ledge = lay.z_bumper[1] + LEDGE
    if _tail_top(car) - lay.z_bumper[1] - LEDGE <= 2 * fittings.PLATE[1] + 0.09:
        car.v = replace(car.v, rear_plate="bumper")     # no room for it over the bumper
    v = car.v
    car.lines.append(line)
    car.doors.append(_rear_door(opening, k.y1))
    tail_lamps(car, line, ledge, top)
    middle = Place((0.0, k.y1, 0.0), REAR)
    face = car.on.face(middle)
    sunk = v.rear_plate == "boot"
    b = ledge + MARGIN + fittings.PLATE[1] + 0.022 if sunk else lay.z_bumper[1] - 0.036 - fittings.PLATE[1]
    car.wear("plate_rear", fittings.plate, middle, b=b, sunk=sunk)
    plate = fittings.recess_outline(b) if sunk else fittings.plate_outline(b, 0.008)
    car.footprint("plate", face, plate)
    car.points["plate_rear"] = rounded_off(fittings.plate_centre(face, b, sunk))
    # a badge over the plate, where nothing else is
    low, high = max(max(z for _, z in plate), ledge) + 0.05, top - 0.055
    if grip:
        low = _grip(car, line, low - 0.05, top)
    if badge and high > low and v.taillights != "bar" and "spare_wheel" not in v.options:
        car.badge(middle, low + 0.7 * (high - low))
    if reflectors and v.bumper in ("painted", "black"):
        at = Place((0.76 * _tail_half(car), k.y1, lay.z_bumper[0] + 0.4 * (lay.z_bumper[1] - lay.z_bumper[0])),
                   REAR)
        shape = Shape("slim", 0.075, 0.017)
        car.wear("reflector", lamps.reflector, at, BOTH, shape=shape)
        car.footprint("reflector", car.on.face(at), shape.on(car.on.face(at)), BOTH)


def _grip(car: Draft, line: Line, low: float, top: float) -> float:
    """The grip of a tailgate, over `low`; beside a spare wheel, which hides the middle, a short one at the
    edge that opens. Returns the least height of a badge over it."""
    v, (half, hh) = car.v, fittings.GRIP

    def free(z: float) -> float:
        """How far out from the middle it may reach at z: to the nearest of the lamps and the opening's line."""
        lamps = [p for p in _tail_prints(car) if p[0][0] > 0.0 and min(q[2] for q in p) - 0.02 < z + hh
                 and max(q[2] for q in p) + 0.02 > z - hh]
        return min([_line_x(line, z - hh, z + hh)[0], *(q[0] for p in lamps for q in p)]) - 0.025
    z, a = low + 0.012 + hh, 0.0
    if "spare_wheel" in v.options:
        half, wheel = 0.07, SPARE * car.k.r
        middle = car.lay.z_bumper[1] + 0.03 + wheel

        def room(z: float) -> float:
            """What is free beside the wheel at z."""
            near = max(0.0, abs(z - middle) - hh)
            return free(z) - math.sqrt(max(0.0, wheel ** 2 - near ** 2))
        places = [low + 0.02 + hh + (top - low - 0.06 - 2 * hh) * i / 24 for i in range(25)]
        fits = [z for z in places if room(z) > 2 * half + 0.025]
        if not fits:
            return low + 0.05
        z = min(fits, key=lambda z: abs(z - middle))
        a = free(z) - half
    elif v.taillights == "bar" or z + hh > top - 0.02 or free(z) < 0.1:     # no room: it opens by the plate's hollow
        return low + 0.05
    half = min(half, free(z) - a)
    at = Place((a, car.k.y1, z), REAR)
    points = fittings.grip_outline(half, hh)
    car.wear("grip", fittings.grip, at, half=half, hh=hh, role=v.handle_finish)
    car.footprint("grip", car.on.face(at), points)
    return z + hh + 0.045


def exhaust(car: Draft) -> None:
    x = (1 if car.v.exhaust_side == "left" else -1) * car.lay.half_width.at(car.k.y1) * 0.58
    lip = car.lip(False)
    tip = (x, car.on.tail(abs(x), lip) + 0.012, lip - 0.055)
    car.wear("exhaust", fittings.exhaust, centre=tip, reach=0.45, style=car.v.exhaust)
    car.points["exhaust"] = rounded_off(tip)


def _tail_half(car: Draft) -> float:
    """The half width that the tail lamps share out."""
    return car.lay.half_width.at(car.k.y1 - 0.3) - 0.04


def tail_lamps(car: Draft, line: Line, ledge: float, top: float) -> None:
    """The lamps at the corners, between two heights and clear of the opening's `line`, and the
    one across the lid that joins them where the car has a `bar`."""
    v, w = car.v, _tail_half(car)
    if v.taillights == "round":
        _round_tails(car, line, w, ledge, top)
    else:
        for t in _tails(car, line, w, ledge, top):
            _tail(car, line, t)
    if v.taillights == "bar":
        low, high = min(p[2] for p in _tail_prints(car)[0]), max(p[2] for p in _tail_prints(car)[0])
        low, high = low + 0.14 * (high - low), high - 0.14 * (high - low)
        if v.rear_plate == "boot":      # over the plate
            low = max(low, ledge + MARGIN + 2 * fittings.PLATE[1] + 0.056)
        z, hh = (low + high) / 2, (high - low) / 2
        half = min(min(x for f in _tail_prints(car) for x, _, _ in f if x > 0),
                   _line_x(line, low, high)[0]) - 0.02
        at, shape = Place((0.0, car.k.y1, z), REAR), Shape("rect", half, hh)
        car.lamp("taillight", "main", "bar", tails.tail_lamp, at, shape.fitted(car.on.face(at)), LEFT,
                 shape=shape, cells="plain", surround=v.taillight_surround)


def _tail_prints(car: Draft) -> list[tuple[Vec3, ...]]:
    return [f.outline for f in car.footprints if f.name == "taillight_main"]


def _line_up(line: Line, low: float, high: float) -> list[Vec3]:
    """The opening's line on the +X side between two heights, from its foot up the tail."""
    half = [p for p, _ in line.path if p[0] > 0.0]
    if half[0][2] > half[-1][2]:
        half = half[::-1]
    out: list[Vec3] = []
    for p, q in zip(half, half[1:]):
        if q[2] > p[2] and q[2] >= low and p[2] <= high:
            for z in (max(low, p[2]), min(high, q[2])):
                out.append(lerp(p, q, (z - p[2]) / (q[2] - p[2])))
        if q[2] >= high:
            break
    return out or half[:1]


def _line_x(line: Line, low: float, high: float) -> tuple[float, float]:
    """The least and the greatest x of the opening's line between two heights."""
    xs = [x for x, _, _ in _line_up(line, low, high)]
    return min(xs), max(xs)


def _seam(face: Face, line: Line, low: float, high: float) -> tails.Seam:
    """The opening's line as the face sees it: between two straight ones."""
    seen = [(dot(q, face.ua), dot(q, face.ub)) for q in
            (sub(p, face.centre) for p in _line_up(line, low, high))]
    (a0, b0), (a1, b1) = seen[0], seen[-1]
    slope = (a1 - a0) / (b1 - b0) if b1 - b0 > 0.01 else 0.0
    offsets = [a - slope * b for a, b in seen]
    return slope, min(offsets), max(offsets)


def _tail(car: Draft, line: Line, t: _Tail) -> None:
    """One corner lamp, seen from the corner: its cells follow the body round it."""
    v, on = car.v, car.on
    z = (t.low + t.high) / 2
    p = (t.inner, on.tail(t.inner, z), z)
    if t.outer:
        q, angle = (t.outer, on.tail(t.outer, z), z), 8.0
    else:
        # the filler goes between it and the last door
        y = min(p[1] - 0.03, max(p[1] - t.wrap, car.door_end + 0.085 + 2 * FILLER))
        q, angle = (on.side(y, z), y, z), 42.0
    at = Place(tuple((a + b) / 2 for a, b in zip(p, q)), tails.turned(angle))
    face = on.face(at)
    half = dot(sub(q, p), face.ua) / 2
    shape = Shape(t.shape, half, (t.high - t.low) / 2)
    slope, near, far = seam = _seam(face, line, t.low, t.high)
    if far + 0.014 - abs(slope) * (t.high - t.low) / 2 > half - 0.05 or t.outer:
        seam = None                 # the lamp is all on the lid
    elif t.beside:
        shape, seam = replace(shape, beyond=(slope, far + 0.014)), None
    car.lamp("taillight", "main", t.shape, tails.tail_lamp, at, shape.fitted(face), shape=shape,
             cells=v.taillight_cells, surround=v.taillight_surround, seam=seam, share=t.share)


# of each corner lamp's shape: its share of the height over the bumper, how far it runs along the side, m,
# and its inner end, of the tail's half width
TAILS = {
    "rect": ((0.6, 0.8), (0.07, 0.11), (0.48, 0.58)), "wrap": ((0.65, 0.9), (0.16, 0.24), (0.44, 0.56)),
    "fin": ((0.9, 1.0), (0.14, 0.2), (0.5, 0.6)), "block": ((0.9, 1.0), (0.1, 0.15), (0.6, 0.68)),
    "split": ((0.6, 0.85), (0.1, 0.18), (0.42, 0.5)), "bar": ((0.4, 0.55), (0.1, 0.16), (0.6, 0.68)),
    "lobe": ((0.65, 0.85), (0.16, 0.24), (0.48, 0.58)), "blade": ((0.6, 0.8), (0.22, 0.3), (0.32, 0.44)),
}


def _tails(car: Draft, line: Line, w: float, ledge: float, top: float) -> list[_Tail]:
    """Where the corner lamps go, over the bumper and under the boot's edge; `w` is the
    tail's half width."""
    v, lamp = car.v, car.seeded("tail lamp")
    low, high = ledge + MARGIN, top - 0.02
    room = high - low
    least = SPARE * car.k.r + 0.03 if "spare_wheel" in v.options else 0.0
    if v.taillights == "vertical":
        low = high - room * lamp.draw(car.kind.upright_tall)
        inner = _line_x(line, low, high)[1] + 0.014
        return [_Tail("vertical", inner, 0.1, low, high, beside=True)]
    share, wrap, inner = TAILS[v.taillights]
    tall = min(room, max(0.085, min(0.26, room * lamp.draw(share))))
    base = high - tall
    inner = max(w * lamp.draw(inner), least)
    wrap = lamp.draw(wrap)
    near, far = _line_x(line, base, high)
    beside = False
    if v.taillights == "split":         # its inner part sits on the boot lid
        inner = max(least, min(inner, near - 0.12))
        whole = w + 0.5 * wrap - inner
        cut = (far - inner) / whole
        return [_Tail("rect", far + 0.012, wrap, base, high, (cut, 1.0), beside=True),
                _Tail("rect", inner, 0.0, base, high, (0.0, cut), outer=near - 0.012)]
    if inner > near - (0.15 if v.taillight_cells in ("rounds", "hoop") else 0.08):
        # no room for a piece on the lid: all beside it
        inner, beside = max(least, far + 0.012), True
    return [_Tail(v.taillights if v.taillights != "bar" else "rect", inner, wrap, base, high,
                  beside=beside)]


def _round_tails(car: Draft, line: Line, w: float, ledge: float, top: float) -> None:
    """Two round lamps a side, one on each side of the lid's line where there is room, both behind the filler's
    place (as in `_tail`)."""
    r = min(0.085, (top - ledge) / 2 - MARGIN)
    z = top - 0.02 - r
    near, far = _line_x(line, z - r, z + r)

    def clear(x: float) -> bool:
        face = car.on.face(Place((x, car.on.tail(x, z), z), tails.turned(14.0)))
        return min(face.at(a, b)[1] for a, b in tails.round_points(face, r)) > car.door_end + 0.085 + 2 * FILLER
    outer = w - 0.015 - r
    while not clear(outer) and outer > 3 * r + 0.05:
        outer -= 0.01
    inner = outer - 2 * r - 0.03
    if near - r - 0.01 < outer < far + r + 0.01:
        outside = max(far + r + 0.012, w - r)
        outer = outside if far + r + 0.012 < w + 0.02 and clear(outside) else near - r - 0.012
        inner = outer - 2 * r - 0.03
    if near - r - 0.01 < inner < far + r + 0.01:
        inner = near - r - 0.012
    for x, eye in ((outer, "indicator"), (inner, "reverse")):
        at = Place((x, car.on.tail(x, z), z), tails.turned(14.0))
        car.lamp("taillight", "main", "round", tails.round_lamp, at, tails.round_points(car.on.face(at), r),
                 radius=r, eye=eye, surround=car.v.taillight_surround)


POST = 0.05             # width of the black post between a van's two rear panes, m


def twin_doors(car: Draft) -> None:
    """The line between two rear doors, down the middle of the tail, their handle and hinges, and over glass the
    black post that carries the line across it."""
    lay, on, z_low = car.lay, car.on, car.lay.z_bumper[1] + LEDGE - 0.002
    glazed = lay.zones.rear_glass is not None
    y0, y1 = lay.zones.rear_glass or (car.k.y_rw, car.k.y_rg1)
    at = Place((0.0, car.k.y1, 0.0), REAR)
    middle = on.face(at)
    over = on.face(Place((0.0, (y0 + y1) / 2, car.k.height), (0.0, -1.0, -0.5)))

    def on_view(y: float) -> float:
        return dot(sub((0.0, y, on.top(0.0, y)), over.centre), over.ub)

    def upright(path):      # in the car's middle plane, whatever facet the ray met
        return [((0.0, y, z), norm((0.0, b, c))) for (_, y, z), (_, b, c) in path]
    # the lower part ends at the glass, or at the beltline where there is none
    foot = min(z for _, _, z in row_line(lay, ROWS - 1, glass_ends(lay, (y0, y1)))) - 0.02 if glazed else lay.belt.at(car.k.y1)
    n = max(2, round((foot - z_low) / 0.08))
    low = upright(middle.path([(0.0, foot + (z_low - foot) * i / n) for i in range(n + 1)]))
    b0 = dot(sub((0.0, on.tail(0.0, foot - 0.01), foot - 0.01), over.centre), over.ub)
    line = next(n for n in car.lines if n.name == "rear")
    b1 = on_view(max((p for p, _ in line.path if abs(p[0]) < 0.1), key=lambda p: p[2])[1])     # up to the doors' upper edge
    m = max(3, round(abs(b1 - b0) / 0.06))
    high = upright(over.path([(0.0, b0 + (b1 - b0) * i / m) for i in range(m + 1)]))
    if glazed:
        car.wear("door_post", fittings.moulding, path=high, height=POST, out=0.006, role="trim")
    car.lines.append(Line("doors_rear", low if glazed else [*high[:0:-1], *low]))
    # the handle by the edge of the door that opens first, as far up as the lamps' middle
    hw, hh = fittings.HANDLE
    lamps = [z for outline in _tail_prints(car) for _, _, z in outline]
    b = max(z_low + 0.06 + hh, 0.5 * (min(lamps) + max(lamps)))
    car.wear("handle_rear", fittings.handle, at, a=hw + 0.03, b=b, style="flap", role=car.v.handle_finish)
    car.footprint("handle_rear", middle, [(0.03, b - hh), (2 * hw + 0.03, b - hh), (2 * hw + 0.03, b + hh), (0.03, b + hh)])
    for z in (z_low + 0.09, foot - 0.09, *(() if glazed else (foot + 0.55 * (car.k.height - foot),))):
        x = _line_x(line, z - 0.04, z + 0.04)[0] - 0.03
        car.wear("hinge", fittings.hinge, at, BOTH, a=x, b=z, role="body" if car.v.bumper == "painted" else "trim")
        car.footprint("hinge", middle, [(x - 0.07, z - 0.04), (x + 0.016, z - 0.04), (x + 0.016, z + 0.04), (x - 0.07, z + 0.04)], BOTH)


def load_sides(car: Draft, panes: int) -> None:
    """The long sides behind the front doors, where they have fewer than all their `panes`: panels pressed into each
    blind stretch, up from the beltline, in the sliding door and behind it. And the rail that door runs on."""
    k, lay = car.k, car.lay
    front, slide = (end for _, end in lay.zones.doors)
    at = Place((0.0, 0.0, k.belt), (-1.0, 0.0, 0.0))
    rear = min(k.y_rw - 0.1, k.y1 - lay.rear.radius - 0.12)
    blind = [("pressing_door", front + 0.08, slide - 0.08), ("pressing", slide + 0.08, rear)][min(panes, 2):]
    if not blind:
        car.v = replace(car.v, pressing="none")
    doors = max(z for d in car.doors if d.kind == "sliding" for _, z in d.outline)
    for name, a, b in blind:
        top = min(doors, *(z for _, _, z in row_line(lay, J_EDGE, [a, b]))) - 0.09
        press(car, at, (a, b, max(lay.belt.at(a), lay.belt.at(b)) + 0.045 - k.belt, top - k.belt), BOTH, name)
    z = min(lay.belt.at(slide), lay.belt.at(rear)) - 0.05 - k.belt
    end = min(k.y1 - lay.rear.radius - 0.05, min(y for outline in _tail_prints(car) for _, y, _ in outline) - 0.05)
    n = max(4, round((end - slide) / 0.12))
    face = car.on.face(at)
    path = [((-p[0], *p[1:]), (-m[0], *m[1:])) for p, m in
            face.path([(slide + 0.03 + (end - slide - 0.03) * i / n, z) for i in range(n + 1)])]
    car.wear("door_rail", fittings.door_rail, path=path)
    car.cover("door_rail", [(p[0], p[1], p[2] + dz) for p, dz in ((path[0][0], -0.015), (path[-1][0], -0.015), (path[-1][0], 0.015),
                                                                (path[0][0], 0.015))], (1.0, 0.0, 0.0))


def _rear_door(opening: Opening, y: float) -> Door:
    """The rear opening, in (x, z): the outline of its shut line seen from behind."""
    half = [(x, z) for (x, _, z), _ in opening.line.path]
    if opening.line.sides == BOTH:      # drawn on one side, cut on both
        half += [(-x, z) for x, z in half[::-1]]
    return Door(opening.kind, "rear", opening.kind, round(y, 4),
                tuple((round(x, 4), round(z, 4)) for x, z in half))


# ---------- the sides and the bonnet ---------------------------------------

def side_doors(car: Draft) -> None:
    """The doors at the sides, as outlines in (y, z). A door holds its window: its top follows
    the roof's edge and its rear edge leans as the window's does."""
    k, lay = car.k, car.lay
    spans, z_bot = lay.zones.side_windows[lay.zones.fixed_ahead:], k.clear + 0.07

    def at(row: int, stations: list[float]) -> list[tuple[float, float]]:
        return [(y, z) for _, y, z in row_line(lay, row, stations)]
    def head_at(stations: list[float]) -> list[tuple[float, float]]:
        """The roof's edge, or a strip over the glass where the roof climbs on over that."""
        return [(y, min(z, glass + 0.07)) for (y, z), (_, glass) in zip(at(J_EDGE, stations), at(J_GLASS_TOP, stations))]
    a = k.door_edge if lay.zones.door_from is None else lay.zones.door_from
    for i, (name, end) in enumerate(lay.zones.doors):
        b = max(end, spans[i][1] + 0.03) if i < len(spans) else end     # clear of the frame round the glass
        # its top edge ends at the windscreen's pillar, or over its front edge where that is behind it
        pillar = i == 0 and k.y_cowl + 0.03 > a + 0.06
        head = spans[0][0] if pillar else a
        n = max(2, round((b - head) / 0.12))
        pts = [(a, z_bot), (b, z_bot), *at(J_BELT, [b]),
               *head_at([b + (head - b) * t / n for t in range(n + 1)])]
        if pillar:                  # down it, then along under the glass
            pts += [(k.y_cowl + 0.03, lay.belt.at(k.y_cowl) - 0.03), (a, lay.belt.at(a) - 0.03)]
        slides = name == "sliding"              # on the kerb side only
        for side, sx in (("right", -1.0),) if slides else (("left", 1.0), ("right", -1.0)):
            x = car.on.side(0.5 * (a + b), k.belt - 0.15)
            car.doors.append(Door(f"{name}_{side}", side, "sliding" if slides else "hinged", round(sx * x, 4),
                                  tuple((round(y, 4), round(z, 4)) for y, z in pts)))
        a = end


def sides(car: Draft, filler_at: float | None = None, mirror: tuple[float, float] = (0.2, 0.125)
          ) -> None:
    """The lines of doors, bonnet, bumpers and fuel filler, and what the doors and the wings
    carry. The filler goes as near `filler_at` as there is room, by the rear wheel if None;
    `mirror` is how far the door mirrors reach out and how tall they are."""
    k, lay, v = car.k, car.lay, car.v
    right = [d for d in car.doors if d.side == "right"]     # every side door has one there
    at = Place((0.0, 0.0, k.belt), (-1.0, 0.0, 0.0))
    face = car.on.face(at)
    ends = [max(y for y, z in d.outline if z < lay.belt.at(y)) for d in right]
    car.lines += lines.door_lines(face, [(d.name.split("_")[0], d.kind != "sliding", d.outline)
                                         for d in right], [lay.belt.at(b) for b in ends])
    car.lines.append(lines.bonnet_line(car.on.skin, lay, k.y_cowl - 0.05,
                                       k.bonnet - lay.front.drop - NOSE_LINE))
    for at_front, y in ((True, k.yf), (False, k.yr)):
        car.lines.append(lines.bumper_line(car.ends[at_front], at_front, y, 0.5 * k.ra))
    for d, end in zip(right, ends):
        _handle(car, at, d, end)
    # the sill between the wheels, under the doors
    z = (min(z for d in right for _, z in d.outline) + lay.floor.at(0.5 * (k.yf + k.yr))) / 2
    a, b = k.yf + k.ra + 0.035, min(k.yr - k.ra - 0.035, car.cab_end - 0.015)
    path = face.path([(a + (b - a) * i / 16, z - k.belt) for i in range(17)])
    height, out = fittings.SILL
    car.wear("sill", fittings.moulding, None, BOTH, path=path, height=height, out=out, role=v.sill)
    _filler(car, face, ends[-1], k.yr + 0.2 * k.ra if filler_at is None else filler_at)
    if v.bumper in ("strip", "strip_side"):
        _strips(car, right, face)
    if v.repeater == "wing":
        z = k.r + k.ra + 0.035
        if "arch_flares" in v.options:
            z = max(z, k.r + _arch_side(k, 0.55 * k.ra, parts.FLARE + 0.035))
        shape = Shape("round", 0.026, 0.012, k.yf + 0.55 * k.ra, z - k.belt)
        car.footprint("repeater", face, shape.on(face), BOTH)
        car.wear("repeater", lamps.repeater, at, BOTH, shape=shape)
        x, y, z = face.at(shape.a, shape.b)
        car.lights += [Light("indicator", "repeater", side, rounded_off((sx * x, y, z)), (0.052, 0.024),
                             "oval") for side, sx in (("left", 1.0), ("right", -1.0))]
    # mirrors at the front corner of the front door's window
    y = lay.zones.side_windows[lay.zones.fixed_ahead][0] + 0.09
    z = lay.belt.at(y) - 0.02
    reach, height = mirror
    car.wear("mirror", fittings.mirror, None, BOTH, y=y, z=z, reach=reach, height=height,
             role="trim" if "mirror_black" in v.options else "body")
    tip = fittings.mirror_tip(car.on, y, z, reach, height)
    car.points["mirror_left"], car.points["mirror_right"] = (
        rounded_off(tip), rounded_off((-tip[0], *tip[1:])))
    _wipers(car)


def _handle(car: Draft, at: Place, door: Door, end: float) -> None:
    """The handle of a door that ends at y = `end` under the glass."""
    k, lay, face = car.k, car.lay, car.on.face(at)
    hw, hh = fittings.HANDLE
    aside = max(0.0, abs(end - 0.17 - k.yr) - hw)       # over the arch, near it
    arch = k.r + _arch_side(k, aside, _arch_trim(car)) + hh
    z = min(max(lay.creases.shoulder.at(end - 0.17) + 0.045, arch),
            lay.belt.at(end - 0.17) - hh - 0.02)
    # the door may end ahead of its widest place at this height
    edge = min(across(door.outline, 1, z + dz)[1] for dz in (-hh, hh))
    a, b = edge - hw - 0.05, z - k.belt
    sides = RIGHT if door.kind == "sliding" else BOTH
    car.wear("handle", fittings.handle, at, sides, a=a, b=b, style=car.v.handles, role=car.v.handle_finish)
    car.footprint("handle", face, [(a + da, b + db) for da, db in
                                   ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))], sides)


def _arch_trim(car: Draft) -> float:
    """How far the lip or the flare round a wheel arch covers the body beside it, m."""
    return parts.FLARE + 0.012 if "arch_flares" in car.v.options else 0.03


def _arch_side(k, d: float, clear: float = 0.0) -> float:
    """How far a wheel arch, `clear` larger all round, reaches from its middle, up or along, where it is
    `d` from it the other way."""
    return max(0.0, (k.ra + clear) ** k.form - abs(d) ** k.form) ** (1.0 / k.form)


def _by_arch(car: Draft, at: Place, shapes: Sequence[Shape]) -> bool:
    """Whether a head lamp reaches the front arch or what covers the body round it."""
    k, face = car.k, car.on.face(at)
    return any(math.hypot(y - k.yf, z - k.r) < k.ra * parts.arch_reach(k.form, math.atan2(z - k.r, y - k.yf)) + _arch_trim(car)
               for shape in shapes for _, y, z in (face.at(a, b) for a, b in shape.fitted(face)))


def _filler(car: Draft, face: Face, door_end: float, wish: float) -> None:
    """The fuel filler's flap, behind the last door: as near y = `wish` as there is room between
    the wheel arch and the beltline."""
    k, lay = car.k, car.lay
    lamp = min(y for outline in _tail_prints(car) for _, y, _ in outline)
    first = door_end + 0.05 + FILLER
    last = min(k.y1 - lay.rear.radius - 0.1, lamp - 0.03) - FILLER

    def room(y: float) -> tuple[float, float]:
        """The lowest and the highest place of its middle at y."""
        aside = max(0.0, abs(y - k.yr) - FILLER)
        over = k.r + _arch_side(k, aside, 0.02 + _arch_trim(car))
        return max(over, lay.z_bumper[1] + 0.05) + FILLER, min(lay.belt.at(y) - 0.03, lay.top.at(y) - 0.05) - FILLER
    places = [first + (last - first) * i / 24 for i in range(25)] if last > first else [first]
    y = min(places, key=lambda y: (max(0.0, room(y)[0] - room(y)[1]), abs(y - wish)))
    low, high = room(y)
    z = max(low, high - 0.02)
    z = min(z, high) if low <= high else high
    # a sliding door runs back over the other side
    side = -1 if car.v.exhaust_side == "left" and all(d.kind != "sliding" for d in car.doors) else 1
    line = lines.filler_line(face, y, z, FILLER, side)
    car.lines.append(line)
    x, _, _ = face.at(y - face.centre[1], z - face.centre[2])
    car.points["fuel_filler"] = rounded_off((side * x, y, z))
    car.cover("fuel_filler", [p for p, _ in line.path], (-float(side), 0.0, 0.0))


STRIP_AT = 0.65         # height of the rub strips, between the two upper rows of a bumper


def _strips(car: Draft, doors: Sequence[Door], face: Face) -> None:
    """The rub strip round each bumper and, with `strip_side`, along the doors."""
    k, lay = car.k, car.lay
    height, thick = fittings.STRIP
    z = lay.z_bumper[0] + STRIP_AT * (lay.z_bumper[1] - lay.z_bumper[0])
    clear = _arch_side(k, z - k.r) + 0.05
    for at_front, y_arch in ((True, k.yf), (False, k.yr)):
        low, high = (car.ends[at_front][J_BUMPER_LO + d] for d in (0, 1))
        path = lines.level_path([lerp(p, q, STRIP_AT) for p, q in zip(low, high)], y_arch)
        path = [(p, n) for p, n in path if p[0] > 0.0 and abs(p[1] - y_arch) > clear
                and (p[1] < y_arch) == at_front and (at_front or p[1] > car.door_end + 0.02)]
        # it stops at the plate, and at a grille that goes down behind it
        gap = max([fittings.PLATE[0] + 0.03, *(
            max(x for x, _, _ in f.outline) + 0.012 for f in car.footprints
            if f.name == "grille" and at_front and min(p[2] for p in f.outline) < z + height)])
        path = [lines.cross_x(path, gap), *(q for q in path if q[0][0] > gap + 0.01)] \
            if path[0][0][0] < path[-1][0][0] else \
            [*(q for q in path if q[0][0] > gap + 0.01), lines.cross_x(path, gap)]
        car.strip(path, height, thick)
    if car.v.bumper != "strip_side":
        return
    for d in doors:
        low, high = zip(*(across(d.outline, 1, z + dz) for dz in (-height / 2, height / 2)))
        a, b = max(*low, k.yf + clear - 0.012) + 0.012, min(*high, k.yr - clear + 0.012) - 0.012
        n = max(2, round((b - a) / 0.1))
        path = face.path([(a + (b - a) * i / n, z - face.centre[2]) for i in range(n + 1)])
        car.strip(path, height, thick)


def _wipers(car: Draft) -> None:
    """Two wipers parked along the foot of the windscreen, both pointing the same way."""
    k, lay = car.k, car.lay
    base, up = (station_line(lay, k.y_cowl + d) for d in (0.055, 0.1))
    cowl = station_line(lay, k.y_cowl - 0.035)
    face = car.on.face(Place((0.0, k.y_cowl, k.belt), (0.0, 0.0, -1.0)))

    def y_at(line: Sequence[Vec3], x: float) -> float:
        """The y of a station's line across the car, at x."""
        x = abs(x)
        for (x0, y0, _), (x1, y1, _) in zip(line, line[1:]):
            if x1 <= x <= x0:
                return y0 + (y1 - y0) * (x0 - x) / max(x0 - x1, 1e-9)
        raise ValueError(f"no glass at x = {x}")
    half = base[3][0] - 0.03            # J_PILLAR, the glass's own edge
    for x0, x1 in ((half, 0.04), (-0.01, -half + 0.04)):
        xs = [x0 + (x1 - x0) * i / 8 for i in range(9)]
        blade = [(x, y_at(base, x) + (y_at(up, x) - y_at(base, x)) * i / 8 - k.y_cowl)
                 for i, x in enumerate(xs)]
        path = face.path(blade)
        px = x0 - 0.07
        car.wear("wipers", fittings.wiper, blade=[p for p, _ in path], normals=[n for _, n in path],
                 pivot=face.at(px, y_at(cowl, px) - k.y_cowl))


# ---------- the wheels -----------------------------------------------------

def axles(car: Draft, housed: bool = False) -> None:
    """The four wheels, their arches and what stands between the two of an axle. Where the rear ones are `housed`, each
    has a well of its own, so that a bed can lie between them."""
    kind, k, lay, seeded = car.kind, car.k, car.lay, car.seeded
    width = 2 * k.r * seeded("tyre width").draw(kind.design.tyre)
    car.wheel = {"style": car.v.wheels, "radius": k.r, "width": width,
                 "rim_ratio": seeded("rim size").draw(kind.rim_ratio)}
    inset, half = seeded("wheel inset").draw(kind.wheel_inset), k.width / 2
    if "arch_flares" in car.v.options:      # and a little less under a flare
        inset -= 0.2 * parts.FLARE_OUT
    for axle, y in (("front", k.yf), ("rear", k.yr)):
        apart, inner = housed and axle == "rear", half - inset - width - WELL_CLEAR
        car.arches.append(Part(f"arch_{axle}", parts.arch, sides=BOTH if apart else LEFT, size={
            "y": y, "z": k.r, "radius": k.ra, "form": k.form, "half_span": half + 0.4, "inner": inner if apart else None}))
        if not apart:
            car.wear("well_core", parts.well_core, y=y, z=k.r, radius=k.ra, form=k.form, half=inner,
                     z_low=lay.floor.at(y) + 0.01)
        x = car.on.side(y, k.r + k.ra + 0.035) - inset - width / 2
        for side, sx in (("left", 1.0), ("right", -1.0)):
            car.wheels.append(Wheel(f"Wheel_{axle[0].upper()}{side[0].upper()}",
                                    (round(sx * x, 5), round(y, 5), round(k.r, 5)),
                                    round(k.r, 5), round(width, 5), axle == "front", side))


# ---------- the options ----------------------------------------------------

def options(car: Draft) -> None:
    """The optional parts the seed fitted, and the lip or the flare round each wheel arch."""
    k, lay, seeded, fitted = car.k, car.lay, car.seeded, set(car.v.options)
    if fitted & {"roof_rails", "roof_rack"}:
        _roof_load(car, "roof_rack" in fitted)
    half = SPOILER * _opening_edge(car)         # a boot's is as wide as its lid
    if "spoiler_lip" in fitted:
        car.wear("spoiler", parts.spoiler_lip, y_tail=lay.rear.y, half=half)
    if "spoiler_wing" in fitted:
        car.wear("spoiler", parts.spoiler_wing, y_tail=lay.rear.y, half=half)
    if "spoiler_roof" in fitted:
        car.wear("spoiler", parts.spoiler_roof, header=k.y_rw)
    if "bull_bar" in fitted:
        _bull_bar(car)
    if "spare_wheel" in fitted:
        r = SPARE * k.r
        z = lay.z_bumper[1] + 0.03 + r
        back, lean = parts.tail_rest(car.on, z, r)
        car.wear("spare_wheel", parts.spare_wheel, centre=(0.0, back, z), radius=r, depth=car.wheel["width"] + parts.COVER,
                 lean=lean, role=seeded("spare wheel cover").pick(("body", "trim")))
    if "running_boards" in fitted:
        car.wear("running_board", parts.running_board, None, BOTH, y0=k.yf + k.ra + 0.08,
                 y1=min(k.yr - k.ra - 0.08, car.cab_end), z=k.clear)
    if "skid_plate" in fitted:
        car.wear("skid_plate", parts.skid_plate, **_skid_size(car, _skid_top(car)))
    name, make = ("arch_flare", parts.arch_flare) if "arch_flares" in fitted else ("arch_lip", parts.arch_lip)
    for y in (k.yf, k.yr):
        car.wear(name, make, None, BOTH, y=y, z=k.r, radius=k.ra, form=k.form, z_low=lay.floor.at(y) + 0.03)
    if "rear_wiper" in fitted:
        _rear_wiper(car)


def _plate_height(car: Draft) -> float:
    """The middle of the front number plate, under the bumper's upper edge."""
    return car.lay.z_bumper[1] - 0.036 - fittings.PLATE[1]


def _skid_top(car: Draft) -> float:
    """How far a skid plate comes up the face of the front bumper, under its intakes, and under the number plate where
    it would stand before that."""
    top, height = car.lip(True) + 0.075, _plate_height(car)
    _, (skid,) = parts.skid_plate(car.on, **_skid_size(car, top))
    _, (holder, _) = fittings.plate(car.on.face(Place((0.0, car.k.y0, 0.0), FRONT)), height)
    return bounds([holder])[0][2] - SKID_UNDER if parts.stands_before(skid, holder) else top


def _skid_size(car: Draft, top: float) -> dict[str, Any]:
    """The measures of a skid plate that comes up to `top`."""
    k, lay = car.k, car.lay
    ys = [lay.front.y + (k.yf - k.ra - 0.02 - lay.front.y) * t for t in (0.0, 0.15, 0.4, 0.7, 1.0)]
    return {"top": top, "floor": [p[1:] for p in row_line(lay, 0, ys)], "low": k.clear, "half": 0.42 * k.width / 2}


def _rear_wiper(car: Draft) -> None:
    """One wiper parked along the foot of the rear glass, on a post in the panel under it."""
    k, lay = car.k, car.lay
    foot = glass_ends(lay, lay.zones.rear_glass)[1]
    face = car.on.face(Place((0.0, foot, k.deck), (0.0, -1.0, -0.5)))
    b0 = dot(sub(row_line(lay, ROWS - 1, [foot])[0], face.centre), face.ub)
    path = face.path([(0.05 + 0.034 * i, b0 + 0.05 + 0.004 * i) for i in range(9)])
    car.wear("wiper_rear", fittings.wiper, blade=[p for p, _ in path], normals=[n for _, n in path],
             pivot=face.at(0.0, b0 - 0.03, 0.012))


def _roof_load(car: Draft, rack: bool) -> None:
    """The roof rails, at one height over the roof all along, and the bars of a rack across them. Their top is the
    car's highest point, the body's height + ROOF_EXTRA. They stay where the roof is level, short of where it
    falls to the screens."""
    k = car.k
    ya, yb = k.y_ws + 0.12, k.y_rw - (0.02 if k.steep else 0.15)
    x = car.on.side(0.5 * (k.y_ws + k.y_rw), k.height - 0.1) - 0.12
    n = max(8, round((yb - ya) / 0.06))
    ys = [ya + (yb - ya) * i / n for i in range(n + 1)]
    roof = [car.on.top(x, y) for y in ys]
    first = last = roof.index(max(roof))
    steep, foot = RAIL_FALL[0] * (yb - ya) / n, max(roof) - RAIL_FALL[1]
    while first > 0 and roof[first] - roof[first - 1] < steep and roof[first - 1] > foot:
        first -= 1
    while last < n and roof[last] - roof[last + 1] < steep and roof[last + 1] > foot:
        last += 1
    ya, yb = ys[first], ys[last]
    bars = (ya + 0.35, yb - 0.35, 0.5 * (ya + yb)) if rack else ()
    if rack:
        lift = parts.ROOF_EXTRA["roof_rack"] - parts.RACK - RACK_ON + k.height - max(car.on.top(x, y) for y in bars)
    else:
        lift = parts.ROOF_EXTRA["roof_rails"] - parts.RAIL + k.height - max(roof)
    car.wear("rails", parts.roof_rail, None, BOTH, x=x, y0=ya, y1=yb, lift=lift,
             role="chrome" if car.seeded("roof rails").chance(0.4) else "trim")
    for y in bars:
        z = car.on.top(x, y) + lift + RACK_ON
        car.wear("rack", parts.tube, path=((-x - 0.03, y, z), (x + 0.03, y, z)), radius=parts.RACK, role="trim")


def _bull_bar(car: Draft) -> None:
    k, lay = car.k, car.lay
    y, x = k.y0 - 0.1, lay.half_width.at(k.y0 + 0.3) - lay.front.radius * 0.5
    top, low, level = k.bonnet - lay.front.drop - 0.02, k.clear + 0.12, lay.z_bumper[1]
    role = "chrome" if car.seeded("bull bar").chance(0.4) else "trim"
    for sides, path, radius in (
            (BOTH, ((x * 0.45, y, low), (x * 0.45, y, top)), 0.03),
            (BOTH, ((x * 0.45, y, low + 0.05), (x * 0.45, y + 0.22, low + 0.05)), 0.025),
            (LEFT, ((-x * 0.45, y, top), (x * 0.45, y, top)), 0.03),
            (LEFT, ((-x, y + 0.05, level), (x, y + 0.05, level)), 0.028)):
        car.wear("bull_bar", parts.tube, None, sides, path=path, radius=radius, role=role)


def cab_gap(car: Draft) -> float:
    """Parts a pickup's bed from its cab, behind the rear glass, down to the frame. Returns where the bed starts, m."""
    y = car.k.y_rg1 + 0.03
    car.arches.append(Part("cab_gap", parts.cab_gap, size={
        "y0": y, "y1": y + CAB_GAP, "z": car.lay.floor.at(y) + 0.07, "over": car.k.height + 1.0, "half": car.k.width}))
    car.cab_end = y
    return y + CAB_GAP + BED_WALL


def roof_cap(car: Draft) -> None:
    """The moulded cap of a high roof on a low one, from behind the windscreen to the tail."""
    k = car.k
    car.wear("roof_cap", parts.roof_cap, y0=k.y_ws + 0.08, y1=k.y_rw - 0.02, rise=k.raised,
             slope=k.raised * car.seeded("roof cap").draw((0.9, 1.6)))


CAB_GAP = 0.03          # between a cab and its bed, m
BED_WALL = 0.05         # how thick the bed's front wall is, m


def bed(car: Draft, start: float) -> None:
    """A pickup's bed from y = `start` to the gate, open unless it has a cover or a cap, and what the seed fitted to it."""
    k, fitted = car.k, car.v.options
    y1, top = k.y1 - 0.07, k.deck
    floor = top - car.seeded("bed depth").draw(car.kind.bed_depth)
    wall = car.on.side(0.5 * (start + y1), top - 0.04) - parts.BED_SIDE       # inside the walls
    for name, at in (("floor", (0.0, 0.5 * (start + y1), floor)), ("front", (0.0, start, top)), ("gate", (0.0, y1, top))):
        car.points[f"bed_{name}"] = rounded_off(at)
    if "bed_cover" in fitted:
        car.wear("bed_cover", parts.bed_cover, x=wall, y0=start, y1=y1, top=top)
        return
    if "bed_cap" in fitted:
        car.wear("bed_cap", parts.cap, y0=start - 0.03, y1=k.y1 - 0.02, z0=top, z1=k.height - 0.04)
        return
    well = car.arches[1].size
    car.arches.append(Part("bed", parts.bed, size={
        "x": wall, "y0": start, "y1": y1, "floor": floor, "over": k.height + 1.0, "house": (
            well["inner"] - 0.03, well["y"] - k.ra - 0.03, well["y"] + k.ra + 0.03, k.r + k.ra + 0.03)}))
    rail = wall + 0.4 * parts.BED_SIDE          # the middle of a wall's upper edge
    if "rail_caps" in fitted:
        n = 12
        path = car.on.face(Place((0.0, 0.0, top), (0.0, 0.0, -1.0))).path(
            [(rail, start + (y1 - start) * i / n) for i in range(n + 1)])
        car.wear("rail_caps", fittings.moulding, None, BOTH, path=path, height=0.055, out=0.012, role="trim")
    if "tool_box" in fitted:
        car.wear("tool_box", parts.tool_box, x=wall, y0=start + 0.03, top=top)
    if "roll_bar" in fitted:
        car.wear("roll_bar", parts.roll_bar, x=rail, y=start + 0.12, foot=top - 0.03, top=k.height - 0.03,
                 back=min(0.75, 0.55 * (y1 - start)), role="chrome" if car.seeded("roll bar").chance(0.35) else "trim",
                 lamps=car.seeded("roll bar lamps").pick((0, 4)))
    if "ladder_rack" in fitted:
        car.wear("ladder_rack", parts.ladder_rack, x=rail, y0=k.y_ws + 0.1, posts=(start + 0.1, y1 - 0.1), foot=top - 0.03,
                 top=k.height + parts.ROOF_EXTRA["ladder_rack"])
