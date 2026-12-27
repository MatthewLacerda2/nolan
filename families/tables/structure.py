"""What a seed picks for a table before any part: its variants, and the sizes that lead. Pure Python."""
import math
from dataclasses import dataclass, fields, replace

from core.furniture.styles import PLACES, STYLES
from core.streams import Streams, streams

from .bases import (BASES, BOARDED, FITTINGS, INSTEAD, LEANING, LEGS, METALS, PLANKED, PLATES, SPLAY, THICK, Design, Kind, forms_for, least_width, offered)
from .kinds import KINDS
from .looks import look_for
from .spec import TableSpec

LEAST = {"cases": {"pair": 1.36, "board": 1.14, "posts": 1.16}, "horses": {"depth": 0.70}}       # of a desk by base: its width in a form, its depth
NESTED = (0.80, 0.88)   # how wide the higher table of a nest is: the lower one goes in between its legs, m
SPARE = 0.012           # more room than a seat takes between two legs, m


@dataclass(frozen=True)
class Variants:
    """What tells two tables apart before their sizes."""

    style: str
    place: str
    base: str
    form: str           # what its base comes in (bases.py, `Base.forms`)
    shape: str
    top: str            # how it is made: slab | boards | slats
    surface: str        # what it is of, a surface of core/furniture/styles.py
    edge: str           # square | eased | bullnose | band
    band: str           # what the band round it is of, or none
    run: str            # which way its boards run: along (the table) | across | none
    stretchers: str
    frame: str          # what the base is of
    # what only a desk or a coffee table has, a row of `FITTINGS` each
    drawers: str = "none"
    stack: str = "none"
    panel: str = "none"
    hole: str = "none"
    pigeonholes: str = "none"
    shelf: str = "none"
    nest: str = "none"
    front: str = "none"         # how its drawers are made, a look of core/furniture/fronts.py
    fit: str = "none"           # let in between the boards round them, or laid over: inset | overlay
    handle: str = "none"
    body: str = "none"          # what its boards are of: a stack, a tray, a panel
    front_of: str = "none"
    handle_of: str = "none"


MORE = tuple(f.name for f in fields(Variants) if f.default == "none")      # the variants that a table people sit round lacks


@dataclass(frozen=True)
class Sizes:
    """Metres and radians; the top's width leads."""

    width: float
    depth: float
    height: float
    thick: float        # of the top
    leg: float          # a leg's thickness
    inset: float        # how far in from the top's edge the feet of four legs stand
    splay: float
    wave: tuple[float, ...] = ()        # how a free shape swells: (by how much, from where) twice and three times round
    grip: tuple = ()                    # what its handles measure (made.py, `grip`)
    turn: tuple[float, float, float] = ()       # of an L: the side its return is at, -1 or 1, how deep its long top is, how wide the return


def seeded_by(spec: TableSpec) -> Streams:
    return streams("tables", spec.kind, spec.seed)


def pick_variants(spec: TableSpec) -> tuple[Variants, Design]:
    seeded, designs, kind = seeded_by(spec), spec.designs(), KINDS[spec.kind]
    there = {p: 1 for p in PLACES if any(p in d.places for d in designs)}
    place = spec.place or seeded("place").pick(there)
    designs = [d for d in designs if place in d.places]
    named = {d.style for d in designs}
    style = seeded("style").pick({s: row.places[place] for s, row in STYLES.items() if s in named})
    d = designs[seeded("design").pick({n: d.odds for n, d in enumerate(designs) if d.style == style})]
    choices = spec.choices(d)
    base = seeded("base").pick({b: n for b, n in d.bases.items() if any(c[0] == b for c in choices)})
    shapes = {c[1] for c in choices if c[0] == base}
    shape = seeded("shape").pick({s: n * kind.shapes[s] for s, n in d.shapes.items() if s in shapes})
    tops = {c[2] for c in choices if c[:2] == (base, shape)}
    top, surface = seeded("top").pick({t: n for t, n in d.tops.items() if t in tops})
    edge = seeded("edge").pick(d.edges)
    if top in PLANKED:                      # a round of slats has a hoop that they end in
        edge = "band" if shape == "round" and top == "slats" else "eased"
    elif shape == "corner" and edge == "band":      # its two tops meet
        edge = "square"
    elif surface == "glass" and edge == "band":
        edge = "eased"
    frame = seeded("frame surface").pick({f: n for f, n in d.frames.items() if forms_for(base, f, shape, top)})
    band = seeded("band surface").pick(d.bands)
    band = "none" if edge != "band" else band if top == "slab" else frame if frame in METALS else "metal"
    form = seeded("form").pick(forms_for(base, frame, shape, top))
    if base == "claws" and shape == "round" and surface == "stone" and kind.persons[0] == 2 and frame == "metal":
        form = "three"                      # they hold a small round of stone, as on the old café tables
    run = "none" if top not in PLANKED else "across" if base == "folding" else "along"
    if run == "along" and base in ("square", "tapered", "turned") and seeded("run").chance(0.35):
        run = "across"
    if BASES[base].of_top:
        frame = surface
    tied = _stretchers(kind, d, base, shape, seeded)
    more = _fittings(spec, kind, d, base, form, shape, (top, surface), frame, seeded) if kind.fittings else {}
    if more.get("shelf", "none") != "none":         # it lies on rails of its own
        tied = "none"
    return Variants(style, place, base, form, shape, top, surface, edge, band, run, tied, frame, **more), d


def _fittings(spec: TableSpec, kind: Kind, d: Design, base: str, form: str, shape: str, top: tuple[str, str], frame: str, seeded: Streams) -> dict[str, str]:
    """What a desk or a coffee table has besides its base and its top, and how that is made."""
    out = dict.fromkeys(FITTINGS, "none")
    for name in kind.fittings:
        odds = offered(name, base, shape, top, kind, d)
        if spec.fitting == name:
            odds = {t: n for t, n in odds.items() if t != "none"}
        out[name] = seeded(f"fitting {name}").pick(odds)
    for name, other in INSTEAD.items():
        if out[name] != "none" != out[other]:
            out[other if spec.fitting == name else name] = "none"
    look = look_for(d.style, base, form, frame, top[1], seeded)
    if all(out[name] in ("none", "niche", "open") for name in ("drawers", "stack", "pigeonholes")):
        look |= dict.fromkeys(("front", "fit", "handle", "front_of", "handle_of"), "none")
    if any(out[name] != "none" for name in ("drawers", "stack", "panel", "pigeonholes", "shelf")) or BASES[base].recipe in BOARDED:
        return out | look
    return out | look | {"body": "none"}


def _stretchers(kind: Kind, d: Design, base: str, shape: str, seeded: Streams) -> str:
    if BASES[base].recipe == "legs":
        tied = seeded("stretchers").pick(d.stretchers)
        # those at the ends keep the seats at the two ends out, so a table for four has them only where two sit at a side
        return tied if kind.persons[0] <= 2 or shape == "rectangular" else "none"
    return seeded("stretchers").pick(BASES[base].ties or {"none": 1})


def plan_sizes(spec: TableSpec, v: Variants) -> Sizes:
    kind, size = KINDS[spec.kind], seeded_by(spec)("size")
    row, metal, base = kind.sizes[v.shape], v.frame in METALS, BASES[v.base]
    width = min(max(size.draw(row.width), least_width(v.base, v.shape, kind)), base.longest)
    more = size.draw((-row.spread, row.spread))
    if v.nest != "none":                    # two of them stand where one would
        width = min(max(width, NESTED[0]), NESTED[1])
    if v.base in PLATES and v.shape != "oval":      # a plate that holds it, and the seat's feet before that
        plate = 0.24 if v.shape == "square" else 0.19
        width = max(width, 2 * (plate + kind.sitter.middle + kind.sitter.under + 2 * SPARE))
    if v.form in LEANING:                   # its frames come in as they rise, or as they go down
        width = max(width, least_width(v.base, v.shape, kind) + 0.28)
    if v.base in ("cross", "claws", "folding"):     # light ones are held by feet that reach further
        width = max(width, (0.71 if metal or v.base != "folding" else 0.78) if v.shape == "square" else 0.60 if v.base == "folding" and metal else 0.64 if metal else 0.75)
    height, thick = size.draw(kind.height), size.draw(THICK[v.top, v.surface])
    if v.surface in ("wood", "paint") and v.top != "slats":      # a long one is thicker, or it would sag
        thick *= 1.0 + 0.08 * max(0.0, width - 1.0)
    if base.recipe != "legs":
        depth = row.at + row.share * width + (more if v.shape not in ("round", "square") else 0.0)
        if v.base in LEAST:                 # what stands beside the knees, or a tie behind them
            width, depth = max(width, LEAST[v.base].get(v.form, 0.0)), max(depth, LEAST[v.base].get("depth", 0.0))
        plain = Sizes(width, depth, height, thick, 0.0, 0.0, 0.0)
        return replace(plain, **_outline(spec, v)) if v.shape in ("free", "corner") else plain
    legs = seeded_by(spec)("leg size")
    share = legs.draw(LEGS[v.base, metal]) * kind.leg
    inset = legs.draw((0.0, 0.010) if metal and v.base != "splayed" else (0.012, 0.030))
    splay = math.radians(legs.draw(SPLAY)) if v.base == "splayed" else 0.0
    # a seat goes in between two legs, up to where the legs of a splayed one have come in at its height
    s = kind.sitter
    side = s.half + SPARE + inset + share * 1.12 + math.tan(splay) * s.seat_height[1]
    if v.shape in ("round", "oval"):
        return _round_legs(v, row, width, more, height, thick, share, inset, splay, side - inset)
    depth = row.at + row.share * width
    paired = 2 * (side + s.half + SPARE)
    if v.shape == "rectangular" and kind.persons[1] <= 1:       # one at the front, or nobody
        depth += more
        width = max(width, 2 * side)
    elif v.shape == "rectangular":
        depth += more
        if v.stretchers in ("h", "ends") or width > paired - 0.25:        # long enough for two at a side, or nearly
            width = max(width, paired)
        else:                                   # one at each side
            depth = max(depth, 2 * side)
        width = max(width, depth + 0.25)
    else:
        width = depth = max(width, 2 * side)
    leg = share * math.sqrt((width + depth) / 2)
    return Sizes(width, depth, height, thick, leg, inset, splay)


def _outline(spec: TableSpec, v: Variants) -> dict[str, tuple[float, ...]]:
    """What a free shape and an L have besides a width and a depth."""
    draws = seeded_by(spec)("outline")
    a, b, c, d = (draws.share() for _ in range(4))
    if v.shape == "corner":
        return {"turn": (-1.0 if a < 0.5 else 1.0, 0.60 + 0.12 * b, 0.44 + 0.10 * c)}
    return {"wave": (0.03 + 0.07 * a, 2 * math.pi * b, 0.05 + 0.06 * c, 2 * math.pi * d)}


def _round_legs(v: Variants, row, width: float, more: float, height: float, thick: float, share: float, inset: float,
                splay: float, clear: float) -> Sizes:
    """Four legs in a circle or an oval stand at its diagonals, so it is larger for the same seat between them."""
    if v.shape == "round":
        width = depth = max(width, 2 * (clear / math.sqrt(0.5) + inset))
    else:
        depth = max(row.at + row.share * width + more, 2 * (clear / math.sqrt(0.5) + inset))
        width = max(width, 1.35 * depth)
    return Sizes(width, depth, height, thick, share * math.sqrt((width + depth) / 2), inset, splay)
