"""What a seed picks for a seat before any part: its variants, and the sizes that lead. Pure Python."""
import math
from dataclasses import dataclass, replace

from core.furniture.styles import STYLES
from core.streams import Streams, streams

from .kinds import KINDS, Design
from .spec import SeatSpec


@dataclass(frozen=True)
class Variants:
    """What tells two seats apart before their sizes."""

    style: str
    place: str
    build: str          # kinds.py: stick | joined | bentwood | tube | folding
    legs: str
    back: str
    seat: str
    arms: bool
    stretchers: str
    weave: str          # of what is woven: plain | checked | open | none
    outline: str        # the seat's, from above: square | shield | round | saddle
    frame: str          # what the frame is of, a surface of styles.py
    top: str            # what a solid or slatted seat is of, and a metal chair's solid back; none without either
    pad: str            # what its pad is covered in: fabric | leather | none
    height: str         # of a kind made at several: low | counter | bar; none for the others
    persons: int        # who sit on it, side by side
    swivels: bool       # whether what is over its column or its legs turns


@dataclass(frozen=True)
class Sizes:
    """Metres and radians; the seat's width leads, or one person's share of it."""

    width: float        # of the seat at its front
    back_width: float
    depth: float
    seat: float         # the height of the seat's top
    height: float       # overall
    lean: float
    curve: float
    leg: float          # a leg's thickness
    splay: float
    arm: float          # the arms' height over the seat
    board: float        # how thick a seat that holds the legs is
    arms_wide: float | None     # over a bentwood's arms, where that is given
    rake: float         # how far behind the seat its rear feet stand
    footrest: float | None      # how high the top of what the feet rest on is, where the seat is too high for the floor


def seeded_by(spec: SeatSpec) -> Streams:
    return streams("seats", spec.kind, spec.seed)


def pick_variants(spec: SeatSpec) -> tuple[Variants, Design]:
    seeded, designs, kind = seeded_by(spec), spec.designs(), KINDS[spec.kind]
    height = "none"
    if kind.heights:                    # first, as a bar wants a set of one height
        height = spec.height or seeded("height").pick({h: row.odds for h, row in kind.heights.items()
                                                       if any(h in kind.made_at(d, spec.back) for d in designs)})
        designs = [d for d in designs if height in kind.made_at(d, spec.back)]
    places = {p: sum(d.odds for d in designs if p in d.places) for p in ("indoor", "outdoor")}
    place = spec.place or seeded("place").pick({p: 1 for p, odds in places.items() if odds})
    designs = [d for d in designs if place in d.places]
    named = {d.style for d in designs}
    style = seeded("style").pick({s: row.places[place] for s, row in STYLES.items() if s in named})
    rows = {n: d.odds for n, d in enumerate(designs) if d.style == style}
    d = designs[seeded("design").pick(rows)]
    legs = spec.legs or seeded("legs").pick(d.legs)
    seat = spec.seat or seeded("seat").pick(d.seats)
    stretchers = seeded("stretchers").pick(d.stretchers)
    high = height != "none" and kind.heights[height].footrest is not None
    if legs in ("pedestal", "star"):
        stretchers = "ring" if high else "none"
    elif legs == "tripod":                                  # a ring holds three legs, or nothing does
        stretchers = "ring" if high or stretchers != "none" else "none"
    elif high and stretchers in ("none", "h", "beam"):      # the feet want something to stand on
        stretchers = "box"
    bare = height != "none" and not kind.heights[height].back
    back = "none" if bare else spec.back or seeded("back").pick(d.backs)
    frame, top = seeded("frame surface").pick(d.frames), seeded("top surface").pick(d.tops)
    top = frame if top == "frame" else top
    if not (solid_seat(d.build, seat) or solid_back(d.build, frame, back)):
        top = "none"
    weave, pad = seeded("weave").pick(d.weaves), seeded("pad surface").pick(d.pads)
    persons = seeded("persons").pick({n: row.odds for n, row in kind.persons.items() if n in (d.persons or kind.persons)})
    arms = seeded("arms").chance(d.arms) if spec.arms is None else spec.arms
    outline = "round" if legs == "tripod" else seeded("seat outline").pick(d.outlines)
    return Variants(style, place, d.build, legs, back, seat, arms, stretchers,
                    weave if "woven" in (seat, back) else "none", outline, frame, top,
                    pad if seat == "pad" else "none", height, persons, seeded("swivel").chance(d.swivels)), d


def solid_seat(build: str, seat: str) -> bool:
    """Whether it has a board or slats to sit on, or under its pad."""
    return seat in ("solid", "slatted") or seat == "pad" and build != "joined"


def solid_back(build: str, frame: str, back: str) -> bool:
    """Whether its back is of `Variants.top`: a metal frame's is, where it is broad enough to be a board. An open
    back of tube is all frame."""
    return frame in ("metal", "steel", "concrete") and back in ("panel", "ladder", "slats", "open") and (build, back) != ("tube", "open")


def plan_sizes(spec: SeatSpec, v: Variants, design: Design) -> Sizes:
    kind = KINDS[spec.kind]
    b, level = replace(kind.builds[v.build], **design.sizes), kind.heights.get(v.height)
    size, back = seeded_by(spec)("size"), seeded_by(spec)("back size")
    width = size.draw(b.width)
    depth = width * size.draw(b.depth)
    back_width = width * (1.0 - size.draw(b.narrower))
    seat, leg, splay = size.draw(level.seat if level else b.seat_height), width * size.draw(b.leg[v.frame]), size.draw(b.splay)
    height = back.draw(b.height)
    # a high back leans less, or it would reach far behind the seat
    upright = 1.0 - 0.35 * (height - b.height[0]) / max(1e-9, b.height[1] - b.height[0])
    if level:
        height = seat if v.back == "none" else seat + height
    row = kind.persons[v.persons]
    if row.width:                               # the rest follows from one person's share
        width = back_width = seeded_by(spec)("length").draw(row.armed if v.arms else row.width)
    if v.arms:
        width, back_width = width + 0.02, back_width + 0.02
    return Sizes(width, back_width, depth, seat, height, math.radians(back.draw(b.lean) * upright), width * back.draw(b.curve),
                 leg, math.radians(splay), back.draw(b.arm_height), seeded_by(spec)("board").draw(design.board),
                 seeded_by(spec)("arms over all").draw(b.arms_wide) if b.arms_wide else None,
                 depth * seeded_by(spec)("rake").draw(b.rake),
                 seat - seeded_by(spec)("footrest").draw(level.footrest) if level and level.footrest else None)
