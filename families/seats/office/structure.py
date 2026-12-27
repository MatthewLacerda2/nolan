"""What a seed picks for an office chair before any part: its variants, and the sizes that lead. Pure Python."""
import math
from dataclasses import dataclass

from core.furniture.styles import STYLES
from core.streams import Streams, streams

from ..kinds import GRAVITY
from .kinds import BODIES, DOWN, EDGE, MARGIN, OUT, SHAPES, TRAIL, TURNED, WHEEL, Look
from .spec import OfficeSpec


@dataclass(frozen=True)
class OfficeVariants:
    """What tells two apart before their sizes. kinds.py names the values."""

    style: str
    place: str
    type: str
    back: str
    shape: str          # the outline of the back; none of a wooden one
    support: str        # what holds the back
    arms: str
    base: str
    feet: str
    headrest: bool
    footring: bool
    shroud: int         # the steps of the sleeve round the column; 0 for a bare one
    levers: int
    frame: str          # what the base is of, a surface of styles.py
    shell: str          # what holds the seat, the back and the arms
    board: str          # and the shells under the seat and behind the back
    cover: str          # the padding; none without any
    piping: str         # none | self | contrast


@dataclass(frozen=True)
class OfficeSizes:
    """Metres and radians; the seat's width leads."""

    width: float
    depth: float
    seat: float         # the height of its top, in the middle of its travel
    travel: float
    back: float         # the back's top over the seat, along it
    back_wide: float
    lean: float
    lumbar: float       # how far the back stands out at the small of one's back
    wrap: float         # how much its sides come round, 1/m
    cushion: float
    arm: float          # over the seat
    reach: float        # from the middle to where a castor turns
    wheel: float        # its radius
    trail: float
    footrest: float | None


def seeded_by(spec: OfficeSpec) -> Streams:
    return streams("seats", spec.kind, spec.seed)


def pick(spec: OfficeSpec) -> OfficeVariants:
    seeded, looks = seeded_by(spec), spec.looks()
    # first the type, as an office wants a set of one, then the style
    of = seeded("type").pick({t: sum(k.odds for k in looks if k.type == t) for t in dict.fromkeys(k.type for k in looks)})
    looks = [k for k in looks if k.type == of]
    look: Look = looks[seeded("style").pick({n: k.odds * STYLES[k.style].places["indoor"] for n, k in enumerate(looks)})]
    back = spec.back or seeded("back").pick(look.backs)
    arms = seeded("arms").pick(spec.arms_of(look))
    base, frame = seeded("base").pick({b: w for b, w in look.bases.items() if spec.base in (None, b[0])})
    carved = back in TURNED
    # a loop's feet are where the struts would pass
    held = {"bar": 1, "yoke": 1} if arms == "loop" else {"bar": 2, "yoke": 2, "struts": 3}
    support = "posts" if carved else seeded("support").pick(held)
    # a panel is a rectangle, and wants a back that is nearly one
    shapes = ("square", "broad") if back in ("tufted", "ribbed") else ("square", "tapered", "broad", "rounded") if back == "rolls" else SHAPES[:-1]
    shape = "none" if carved else seeded("back shape").pick(shapes)
    headrest = seeded("headrest").chance(look.headrest) if spec.headrest is None else spec.headrest
    piped, contrast = seeded("piped").chance(look.piped) and back in ("padded", "tufted"), seeded("contrast").chance(look.contrast)
    shell = seeded("shell surface").pick(look.shells)
    board = "none" if carved else shell if shell != "steel" else "wood" if look.style == "mid_century" else "plastic"      # no mirror
    padded = seeded("wooden seat pad").chance(0.4)
    return OfficeVariants(look.style, "indoor", of, back, shape, support, arms, base, "glides" if seeded("glides").chance(look.glides) else "castors", headrest,
                          BODIES[of].footring is not None, 0 if carved else seeded("shroud").pick((0, 2, 3)), seeded("levers").pick((1, 2)), frame,
                          shell, board, "none" if carved and not padded else seeded("cover").pick(look.covers),
                          ("self" if padded else "none") if carved else "none" if not piped else "contrast" if contrast else "self")


def plan_sizes(spec: OfficeSpec, v: OfficeVariants) -> OfficeSizes:
    b, seeded = BODIES[v.type], seeded_by(spec)
    size, back, foot, arm = seeded("size"), seeded("back size"), seeded("base size"), seeded("arm size")
    width, depth, seat, travel, cushion = (size.draw(span) for span in (b.width, b.depth, b.seat, b.travel, b.cushion))
    high, wide, lean, lumbar, wrap = (back.draw(span) for span in (b.back, b.back_wide, b.lean, (0.018, 0.034), (0.25, 0.95)))
    reach, wheel, trail = foot.draw(b.reach), foot.draw(WHEEL), foot.draw(TRAIL)
    if v.back in ("tufted", "rolls", "ribbed"):         # so deep a hollow would come through the panel on it
        wrap *= 0.45
    trail = trail if v.feet == "castors" else 0.0
    # who sits on its edge at the top of its travel does not tip it, however the castors point
    edge = max(width, depth) / 2 + 0.012 - EDGE + OUT / (DOWN * GRAVITY) * (seat + travel / 2)
    reach = max(reach, (edge + MARGIN + 0.002) / math.cos(math.pi / 5) + trail)
    return OfficeSizes(width, depth, seat, travel, high, width * wide, math.radians(lean), lumbar, wrap, cushion, arm.draw(b.arm), reach, wheel,
                       trail, seat - seeded("foot ring height").draw(b.footring) if b.footring else None)
