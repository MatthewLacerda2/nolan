"""What a seed picks for a sofa or an armchair before any part: its variants, and the sizes that lead. Pure Python."""
import math
from dataclasses import dataclass, replace

from core.furniture.styles import STYLES
from core.streams import Streams, streams

from .kinds import ARM_WIDE, EDGE_ROLL, SOFT_KINDS, WINGS, Look
from .spec import CORNER_BACKS, WHOLE, SofaSpec


@dataclass(frozen=True)
class SoftVariants:
    """What tells two apart before their sizes."""

    style: str
    place: str
    build: str          # kinds.py: padded | tub | wicker | joined | tube | lounge | bars | platform
    arms: str
    back: str
    seat: str           # the cushions under who sits on it
    base: str           # what it stands on
    legs: str           # of a framed one, else none
    fill: str           # and what fills its back
    frame: str          # what the legs or the frame are of, a surface of styles.py
    cover: str          # and the cushions and the body
    piping: str         # none | self | contrast
    shelf: str          # the side, as seen from the front, on which a platform goes on past the cushions: none | left | right
    pillowy: bool       # its back cushions are filled like pillows, without a wall round them
    wide_back: bool     # the back runs on behind the arms
    whole_base: bool    # the base runs on under the arms
    persons: int
    corner: str         # the side, as seen from the front, on which it turns the corner: none | left | right


@dataclass(frozen=True)
class SoftSizes:
    """Metres and radians."""

    share: float        # one person's width of the seat
    depth: float        # of the seat, to the back's cushion or the back itself
    seat: float         # the height of its top
    height: float
    arm: float          # the arms' height over the floor
    arm_wide: float
    roll: float         # the radius of a rolled arm's roll
    slope: float        # how much higher a sloped arm's rear end is than its front
    lean: float
    cushion: float
    loose: float        # the thickness of the back cushions; 0 without
    thick: float        # and of the back's body
    legs: float         # how high the body stands
    leg: float          # a leg's thickness


def seeded_by(spec) -> Streams:
    return streams("seats", spec.kind, spec.seed)


def pick(spec: SofaSpec) -> tuple[SoftVariants, Look]:
    seeded, looks, row = seeded_by(spec), spec.looks(), SOFT_KINDS[spec.kind]
    places = {p: 1 for p in ("indoor", "outdoor") if any(p in k.places for k in looks)}
    place = spec.place or seeded("place").pick(places if len(places) < 2 else {"indoor": 8, "outdoor": 1})
    looks = [k for k in looks if place in k.places]
    named = {k.style for k in looks}
    style = seeded("style").pick({s: r.places[place] for s, r in STYLES.items() if s in named})
    look = looks[seeded("design").pick({n: k.odds for n, k in enumerate(looks) if k.style == style})]
    odds = 1.0 if spec.cornered else 0.0 if spec.cornered is False or not row.corner_persons else look.corner
    if spec.back is not None and spec.back not in CORNER_BACKS:
        odds = 0.0
    corner = seeded("corner").chance(odds)
    side = seeded("corner side").pick(("left", "right"))
    side = (spec.corner or side) if corner else "none"
    arms = spec.arms if isinstance(spec.arms, str) else seeded("arms").pick({a: w for a, w in look.arms.items() if a != "none" or not spec.arms and spec.back != "wing"})
    back = spec.back or seeded("back").pick({b: w for b, w in look.backs.items() if (not corner or b in CORNER_BACKS) and (b != "wing" or arms != "none")})
    persons = spec.persons or 3 if spec.seat == "two_over_three" else spec.persons or seeded("persons").pick(row.corner_persons if corner else row.persons)
    seat = spec.seat or seeded("seat").pick({k: w for k, w in look.seats.items() if k != "two_over_three" or persons == 3 and not corner})
    base = spec.base or seeded("base").pick(look.bases)
    frame = seeded("frame surface").pick(look.frames)
    if base == "plinth" and frame == "metal" and place == "indoor":       # enamel is for legs
        frame = "wood"
    piped, contrast = seeded("piped").chance(look.piped), seeded("contrast").chance(look.contrast)
    none = {"none": 1}
    # behind the arms the back needs a base under it that is as wide; an open frame and a tub have neither
    body = look.build in WHOLE and arms != "none"
    wide_back = seeded("wide back").chance(0.45) and body and back != "wing"
    whole_base = body and (seeded("whole base").chance(0.25) or wide_back)
    pillowy = seeded("pillowy").chance(0.45) and look.build in WHOLE and back == "loose"
    shelf = seeded("shelf").pick(("none", "left", "right")) if look.build == "platform" and arms == "none" and persons in (2, 3) else "none"
    return SoftVariants(style, place, look.build, arms, back, seat, base, seeded("legs").pick(look.legs or none),
                        seeded("fill").pick(look.fills or none), frame, seeded("cover").pick(look.covers),
                        "none" if not piped else "contrast" if contrast else "self", shelf, pillowy,
                        wide_back, whole_base, persons, side), look


def plan_sizes(spec: SofaSpec, v: SoftVariants, look: Look) -> SoftSizes:
    b = replace(SOFT_KINDS[spec.kind].bodies[look.build], **look.sizes)
    size, back, arm = seeded_by(spec)("size"), seeded_by(spec)("back size"), seeded_by(spec)("arm size")
    share, depth, seat, cushion = size.draw(b.share), size.draw(b.depth), size.draw(b.seat), size.draw(b.cushion)
    if v.arms == "none":                # without arms there is more to sit on
        share += 0.06 if v.persons == 1 else 0.02
    legs, leg = size.draw(b.legs), size.draw((0.0, 1.0))
    height, lean, loose, thick = back.draw(b.height), back.draw(b.lean), back.draw(b.loose), back.draw(b.thick)
    high, wide, roll, slope = arm.draw(b.arm), arm.draw(ARM_WIDE[v.arms]), arm.draw(EDGE_ROLL), arm.draw((0.05, 0.12))
    if v.back == "wing":
        height = WINGS[0] + (WINGS[1] - WINGS[0]) * (height - b.height[0]) / (b.height[1] - b.height[0])
    if v.back == "tufted" and v.arms == "rolled":       # its back and its arms are one roll, of one height
        height = high = 0.72 + 0.35 * (height - b.height[0])
    if v.base == "plinth":
        legs *= 0.6
    elif v.base == "skirt":
        legs = 0.14 + 0.2 * (legs - b.legs[0])
    elif v.base == "bun":
        legs = min(legs, 0.12)
    # a base under the cushions is no thinner than 12 cm
    legs = min(legs, seat - cushion - 0.12)
    thin = {"metal": 0.022, "steel": 0.022}.get(v.frame, 0.036) + 0.012 * leg
    if v.base == "bun":
        thin = 0.055 + 0.02 * leg
    elif v.base == "square":
        thin *= 1.25
    if look.build in ("bars", "lounge", "platform"):        # the back stands well over the arms
        height = max(height, high + 0.10)
    return SoftSizes(share, depth, seat, height, high, wide, roll, slope, math.radians(lean), cushion, loose if v.back == "loose" else 0.0,
                     thick * (0.85 if v.back == "loose" else 1.0), legs, thin)
