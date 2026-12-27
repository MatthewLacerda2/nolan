"""What a seed picks for a bed before any part: its variants, and the sizes that lead. Pure Python."""
from dataclasses import dataclass

from core.furniture.styles import STYLES
from core.streams import Streams, streams

from .kinds import (BODIES, COVER_ODDS, EXTRAS, FOOT_OVER, HIGHEST, KINDS, LAYOUTS, MATTRESS, MATTRESSES, OVER, PADDED, PILLOWS, POSTS, QUILTINGS,
                    SIZES, SPRING, TALL, Look)
from .spec import UNCOVERED, BedSpec


@dataclass(frozen=True)
class Variants:
    """What tells two apart before their sizes. `none` for what the bed has not."""

    style: str
    size: str           # of the mattress
    frame: str
    headboard: str
    footboard: str
    feet: str
    surface: str        # what the frame is of
    upholstery: str     # and what is padded about it, or none
    crest: str          # of a headboard's top: straight | arched | shouldered
    bays: int           # panels, or shelves, side by side in a headboard; 0 where it has none
    wide: bool          # the headboard goes on past the bed at either side
    drawers: int        # down each side
    sprung: bool        # a box spring under the mattress
    bedding: str
    cover: str
    quilting: str
    extra: str          # at its foot: none | throw | folded | quilt
    pillows: str        # how the sleeping pillows lie: lying | stacked | leaning | double
    mattress: str       # a bare one's top


@dataclass(frozen=True)
class Sizes:
    """Metres."""

    width: float        # of the mattress
    length: float
    mattress: float     # its thickness
    spring: float       # a box spring's; 0 without
    deck: float         # what the mattress or the spring lies on, over the floor
    rail: float
    past: float
    post: float
    lip: float
    head: float         # how high the headboard goes; without one, as high as the rails
    foot: float         # and the footboard
    posts: float        # four posts' height
    drop: float         # how far the cover hangs from the top
    thick: float        # how thick it is
    pillow: float       # how wide a sleeping pillow is
    loft: float         # and how thick

    @property
    def base(self) -> float:
        """Where the mattress's underside is."""
        return self.deck + self.spring

    @property
    def top(self) -> float:
        """The sleeping height."""
        return self.base + self.mattress


def seeded_by(spec: BedSpec) -> Streams:
    return streams("beds", spec.kind, spec.seed)


def pick(spec: BedSpec) -> tuple[Variants, Look]:
    seeded, looks = seeded_by(spec), spec.looks()
    style = seeded("style").pick({s: 1 for s in STYLES if any(k.style == s for k in looks)})
    look = looks[seeded("design").pick({n: k.odds for n, k in enumerate(looks) if k.style == style})]
    head = seeded("headboard").pick(spec.heads_of(look))
    foot = spec.footboard or seeded("footboard").pick(look.foots)
    feet, surface = seeded("feet").pick(look.feet), seeded("surface").pick(look.surfaces)
    size = spec.size or seeded("size").pick(KINDS[spec.kind].sizes)
    crest = seeded("crest").pick({"tight": ("straight", "arched", "shouldered"), "tufted": ("straight", "straight", "arched"), "bars": ("straight", "arched"),
                                  "scrolls": ("arched", "straight"), "slats": ("straight", "arched"), "spindles": ("straight", "arched")}.get(head, ("straight",)))
    if head == "arched":
        crest = "arched"
    bays = seeded("bays").pick({1: 2, 2: 2, 3: 1.5}) if head in ("panel", "cane", "shelved") else 0
    if spec.kind == "single":
        bays = min(bays, 2)
    wide = seeded("wide").chance(0.35) and look.frame == "platform" and head in ("panel", "planks", "tight", "channelled")
    drawers = seeded("drawers").pick((2, 3)) if look.frame == "storage" else 0
    sprung = seeded("box spring").chance(BODIES[look.frame].sprung)
    padded = head in PADDED or look.frame in ("upholstered", "box")
    upholstery = seeded("upholstery").pick(look.covers) if padded else "none"
    if spec.bedding == "bare":
        cover = quilting = extra = pillows = "none"
    else:
        cover = spec.cover or seeded("cover").pick({c: w for c, w in COVER_ODDS.items() if c != "coverlet" or head not in UNCOVERED})
        quilting, extra = seeded("quilting").pick(QUILTINGS[cover]), seeded("extra").pick(EXTRAS[cover])
        flat = cover == "coverlet" or head == "none"        # nothing to lean on, or under the cover
        pillows = seeded("pillows").pick({k: w for k, w in LAYOUTS.items() if not flat or k == "lying" or k == "stacked" and cover != "coverlet"})
    mattress = seeded("mattress").pick(MATTRESSES) if spec.bedding == "bare" else "none"
    return Variants(style, size, look.frame, head, foot, feet, surface, upholstery, crest, bays, wide, drawers, sprung, spec.bedding, cover, quilting, extra,
                    pillows, mattress), look


def plan_sizes(spec: BedSpec, v: Variants) -> Sizes:
    b, size = BODIES[v.frame], seeded_by(spec)("sizes")
    width, length = SIZES[v.size]
    mattress, spring = size.draw(MATTRESS), size.draw(SPRING)
    deck, rail, post, lip = size.draw(b.deck), size.draw(b.rail), size.draw(b.post), size.draw(b.lip)
    past = seeded_by(spec)("rail").draw(b.past)
    if v.frame == "platform":               # flush with the mattress, or a ledge round it
        past = 0.012 if past < 0.06 else max(past, 0.08)
    spring = spring if v.sprung else 0.0
    over = seeded_by(spec)("head height")
    how = over.pick(TALL)
    above = over.draw(OVER["tall" if v.frame in ("sleigh", "poster") or v.headboard in ("winged", "shelved") else how])
    deck = min(deck, HIGHEST - spring - mattress)
    if v.frame in ("slatted", "upholstered"):      # nothing near the floor but its legs
        rail = min(rail, deck + lip - 0.09)
    top = deck + spring + mattress
    foot = seeded_by(spec)("foot height").draw(FOOT_OVER.get(v.footboard, (0.0, 0.0)))
    posts = seeded_by(spec)("post height").draw(POSTS)
    cloth = seeded_by(spec)("cover size")
    drop, thick = cloth.draw((0.24, 0.44)), cloth.draw((0.026, 0.040))
    thick = {"blanket": 0.007, "coverlet": 0.010 if v.quilting == "none" else 0.014}.get(v.cover, thick)
    rest = seeded_by(spec)("pillow size")
    share = width / KINDS[spec.kind].persons
    widths = [w for w, _ in PILLOWS.values() if w <= min(share - 0.02, 0.80 if spec.kind == "single" else 9.0)]
    pillow, loft = rest.pick(widths), rest.draw((0.15, 0.20))
    head = top + above + (0.07 if v.crest == "arched" else 0.0)
    return Sizes(width, length, mattress, spring, deck, rail, past, post, lip, deck + lip if v.headboard == "none" else head,
                 max(top + foot, deck + lip + 0.18) if v.footboard != "none" else deck + lip, max(posts, head + 0.25), drop, thick, pillow, loft)
