"""What a seed picks for a lamp before any part: its variants, and the sizes that lead. Pure Python."""
from dataclasses import dataclass

from core.furniture.styles import STYLES
from core.streams import Streams, streams

from .kinds import BASES, CLOTH, KINDS, SHADES, Design, Odds, made_of
from .light import BULBS, FINIALS, GLASS, HOLDER, NONE, Shade, over
from .spec import LampSpec

# how wide a shade is where a lamp has several, or a small one at the end of an arm, m
SMALLER = {"tree": (0.15, 0.21), "cluster": (0.13, 0.19), "bar": (0.15, 0.25), "chandelier": (0.115, 0.15), "hoop": (0.12, 0.15), "spokes": (0.11, 0.15),
           "pharmacy": (0.16, 0.24), "sconce": (0.115, 0.15)}
HEIGHTS = {"arc": (1.80, 2.12), "pharmacy": (1.15, 1.45), "tree": (1.50, 1.75), "banker": (0.34, 0.42), "gooseneck": (0.36, 0.50), "boom": (0.38, 0.52)}


@dataclass(frozen=True)
class Variants:
    """What tells two lamps apart before their sizes."""

    style: str
    base: str
    form: str           # what its base comes in (kinds.py, `Base.forms`)
    body: str           # what its body is of, or none
    metal: str          # and all that is metal of it
    shade: str
    cover: str          # what the shade is of: linen | metal | milk | clear | tinted | none
    cut: str            # the line of its form
    outline: str        # the shade from above
    holder: str         # harp | carrier | carrier back | gallery | cap | cage | candle | tube | none
    hangs: str          # by a cord, a rod or a chain, or none
    lights: int
    bulb: str
    foot: str           # a desk lamp's disc, block or clamp; the plate of one on a wall; or none
    arms: str           # a jointed lamp's: pair | single | sprung; or none


@dataclass(frozen=True)
class Sizes:
    """Metres; the height leads what stands, the shade's width what hangs or is on a wall."""

    height: float       # of what stands
    mount: float        # where its head begins
    shade: Shade
    body: float         # the radius of its body
    foot: float         # and of its foot
    stem: float         # and of its stem
    reach: float        # how far out an arm goes
    drop: float


def seeded_by(spec: LampSpec) -> Streams:
    return streams("lamps", spec.kind, spec.seed)


def covers(kind: str, base: str, shade: str) -> Odds:
    """What a shade can be of on a base."""
    of = SHADES[shade].of
    if kind == "desk" and shade != "trough":
        return {"metal": 1}
    if base == "chandelier" or base == "sconce":
        return {m: n for m, n in of.items() if m in GLASS} if shade == "bell" else of
    if base in ("arc", "pharmacy", "tree", "cluster", "bar", "arm", "swing") and shade in ("cone", "dome", "bell"):
        return {m: n for m, n in of.items() if m != "linen"}
    if kind == "floor" and shade in ("dome", "bell"):
        return {m: n for m, n in of.items() if m in ("linen", "metal", "milk")}
    return of


def holder_of(kind: str, base: str, shade: str, cover: str, seeded: Streams) -> str:
    harp = seeded("holder").chance(0.8)
    if base in ("chandelier", "sconce", "hoop") and shade in ("bare", "empire"):
        return "candle"
    if shade in ("bare", "strip", "trough"):
        return "none"
    if shade in ("cage", "tube"):
        return shade
    if shade in ("globe", "bowl"):
        return "cap" if cover == "metal" else "gallery"
    upright = BASES[base].recipe == "column" or kind == "wall" and shade in CLOTH
    if upright:
        return "harp" if harp and kind in ("table", "floor") and shade in CLOTH else "carrier back"
    return "carrier" if cover == "linen" else "cap" if cover == "metal" else "gallery"


def pick_variants(spec: LampSpec) -> tuple[Variants, Design]:
    seeded, designs, kind = seeded_by(spec), spec.designs(), spec.kind
    named = {d.style for d in designs}
    style = seeded("style").pick({s: 1 for s in STYLES if s in named})
    d = designs[seeded("design").pick({n: d.odds for n, d in enumerate(designs) if d.style == style})]
    choices = spec.choices(d)
    base = seeded("base").pick({b: n for b, n in d.bases.items() if any(c[0] == b for c in choices)})
    shade = seeded("shade").pick({s: n for s, n in d.shades.items() if (base, s) in choices})
    row, form = BASES[base], SHADES[shade]
    body = seeded("body").pick(made_of(base, d))
    metal = seeded("metal").pick(d.metals)
    cover = seeded("cover").pick(covers(kind, base, shade))
    holder = holder_of(kind, base, shade, cover, seeded)
    lights = spec.lights or seeded("lights").pick(row.lights)
    outline = seeded("outline").pick(form.outlines)
    if holder == "candle" or lights > 1:
        outline = "round"
    bulb = seeded("bulb").pick(form.bulbs)
    bulb = "candle" if holder == "candle" else "mini" if shade == "trough" or base == "chandelier" else "small globe" if base == "spokes" and shade == "bare" else bulb
    foot = seeded("foot").pick({"round": 2, "tall": 2, "square": 1, "oval": 1}) if kind == "wall" else "none"
    arms = seeded("arms").pick({"pair": 2, "single": 1, "sprung": 2}) if base == "jointed" else "none"
    return Variants(style, base, seeded("form").pick(row.forms), body, metal, shade, cover, seeded("cut").pick(form.cuts), outline, holder,
                    seeded("hangs").pick(row.hangs), lights, bulb, foot, arms), d


def plan_shade(spec: LampSpec, v: Variants, height: float) -> tuple[Shade, str]:
    """The shade and the bulb that goes in it."""
    kind, form, size = KINDS[spec.kind], SHADES[v.shade], seeded_by(spec)("shade size")
    span = None if spec.kind == "desk" else SMALLER.get(v.base)
    span = span or kind.wide.get(v.shade, (0.3, 0.3))
    if spec.kind == "wall" and v.lights > 1:
        span = (span[0], 0.5 * (span[0] + span[1]))
    wide, top, tall = size.draw(span), size.draw(form.top), size.draw(form.tall)
    if v.shade == "bare":
        return NONE, v.bulb
    if spec.kind == "table" and v.shade in CLOTH:       # the lamp's height leads, and its shade is two thirds of what is under it
        wide = min(max(0.38 * height / tall, 0.24), 0.46)
    if v.shade == "dome" and v.holder == "carrier back":
        tall = max(tall, 0.152 / wide)
    if v.holder.startswith("carrier") and v.cover == "linen":
        tall = max(tall, 0.135 / wide)
    if v.shade == "tube":               # a bulb at each end of it, neither showing
        tall = max(tall, 0.225 / wide)
    if v.holder == "cap":
        tall = max(tall, 0.092 / wide)
    if v.shade == "cage":              # its last ring is clear of the bulb
        tall = max(tall, (0.080 + BULBS[v.bulb].tall) / wide)
    shade = Shade(v.shade, v.cover, v.outline, wide, top * wide, tall * wide, v.cut, v.shade == "pleated", seeded_by(spec)("finial").pick(tuple(FINIALS)))
    bulb = v.bulb
    if v.shade in ("globe", "bell", "dome") and v.holder == "gallery" and (HOLDER + BULBS[bulb].tall + 0.012 > shade.tall or wide < 0.13):
        bulb = "mini"
    if v.holder in ("harp", "carrier back") and shade.tall < 0.19 or v.holder == "cap" and shade.tall < 0.125 or v.shade == "tube":
        bulb = "mini"
    return shade, bulb


def plan_sizes(spec: LampSpec, v: Variants) -> tuple[Sizes, str]:
    size, table = seeded_by(spec)("size"), spec.kind == "table"
    height = seeded_by(spec)("height").draw((0.38, 0.52) if spec.kind == "desk" and v.base == "pharmacy" else HEIGHTS.get(v.base, KINDS[spec.kind].height))
    shade, bulb = plan_shade(spec, v, height)
    body, foot, stem, reach = (size.draw((0.0, 1.0)) for _ in range(4))

    def between(share: float, lo: float, hi: float) -> float:
        return lo + (hi - lo) * share
    if table and v.shade not in CLOTH:                  # a glass or a metal shade is on a lower lamp
        height = max(0.36, over(shade, bulb, v.holder) + 0.17, min(height, 1.9 * shade.wide + 0.10, 0.62))
    mount = height - over(shade, bulb, v.holder)
    drop = max(seeded_by(spec)("drop").draw(KINDS[spec.kind].drop), BASES[v.base].least_drop)
    drop = drop if spec.drop is None else spec.drop
    wide = shade.wide or 0.22
    return Sizes(height, mount, shade, between(body, 0.20, 0.27) * max(wide, 0.24), (between(foot, 0.070, 0.095) if table else between(foot, 0.130, 0.155)),
                 between(stem, 0.0065, 0.0095) if table else between(stem, 0.0105, 0.014), reach, drop), bulb
