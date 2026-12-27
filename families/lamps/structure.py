"""What a seed picks for a lamp before any part: its variants, and the sizes that lead. Pure Python."""
from dataclasses import dataclass

from core.furniture.styles import STYLES
from core.streams import Streams, streams

from .kinds import BASES, CLOTH, KINDS, SHADES, Design, covers, made_of
from .light import BULBS, FINIALS, HOLDER, NONE, SHORT, Shade, over
from .spec import LampSpec

CLIP_TALL = (0.106, 0.121)          # how tall a small shade on a candle is, m: they are nearly all of one size


@dataclass(frozen=True)
class Variants:
    """What tells two lamps apart before their sizes."""

    style: str
    base: str
    form: str           # what its base comes in (kinds.py, `Base.forms`): a desk lamp's foot
    body: str           # what its body is of, or none
    metal: str          # and all that is metal of it
    shade: str
    cover: str          # what the shade is of: linen | metal | milk | clear | tinted | none
    cut: str            # the line of its form
    outline: str        # the shade from above
    holder: str         # harp | carrier | carrier back | gallery | cap | cage | candle | tube | none
    hangs: str          # by a cord, a rod or a chain, or none
    lights: int
    bulb: str           # which each light has
    foot: str           # the plate of one on a wall, or none
    post: str           # what a desk lamp's arm is on, or none
    arms: str           # and what that arm is, or none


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


def holder_of(kind: str, base: str, shade: str, cover: str, seeded: Streams) -> str:
    row, form, harp = BASES[base], SHADES[shade], seeded("holder").chance(0.8)
    if shade in row.candles:
        return "candle"
    round_neck = "cap" if cover == "metal" else "gallery"
    if form.held != "neck or ring":
        return round_neck if form.held == "neck" else form.held
    if row.recipe == "column" or shade in row.stands:
        return "harp" if harp and KINDS[kind].harps and shade in CLOTH else "carrier back"
    return "carrier" if cover == "linen" else round_neck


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
    if holder == "candle" or lights > form.lit:
        outline = "round"
    bulb = seeded("bulb").pick(form.bulbs)
    bulb = "candle" if holder == "candle" else row.bulbs.get(shade, bulb)
    made = seeded("form").pick(row.forms)
    return Variants(style, base, made, "none" if made in row.all_metal else body, metal, shade, cover, seeded("cut").pick(form.cuts), outline, holder,
                    seeded("hangs").pick(row.hangs), lights, bulb, seeded("foot").pick(KINDS[kind].plates), seeded("post").pick(row.posts),
                    seeded("arms").pick(row.arms)), d


def plan_shade(spec: LampSpec, v: Variants, height: float) -> tuple[Shade, str]:
    """The shade, and the bulb that goes in it: a smaller one where there is no room for the one picked."""
    kind, form, size = KINDS[spec.kind], SHADES[v.shade], seeded_by(spec)("shade size")
    span = kind.small.get(v.base) or kind.wide.get(v.shade, (0.3, 0.3))
    if v.lights > form.lit:
        span = (span[0], span[0] + kind.pairs * (span[1] - span[0]))
    wide, top, tall = size.draw(span), size.draw(form.top), size.draw(form.tall)
    if v.shade == "bare":
        return NONE, v.bulb
    if v.holder == "candle":
        tall = size.draw(CLIP_TALL) / wide
    if kind.cloth_share and v.shade in CLOTH:       # the lamp's height leads, and its shade is two thirds of what is under it
        wide = min(max(kind.cloth_share * height / tall, 0.24), 0.46)
    if v.holder == "carrier back":
        tall = max(tall, (0.152 if v.shade == "dome" else 0.135) / wide)
    if v.holder.startswith("carrier") and v.cover == "linen":
        tall = max(tall, 0.135 / wide)
    if v.shade == "tube":               # a bulb at each end of it, neither showing
        tall = max(tall, 0.225 / wide)
    if v.holder == "cap":
        tall = max(tall, 0.092 / wide)
    if v.holder == "gallery":           # its socket and the smallest bulb are over its rim
        tall = max(tall, (SHORT + BULBS["mini"].tall + 0.008) / wide)
    if v.shade == "cage":              # its last ring is clear of the bulb
        tall = max(tall, (0.080 + BULBS[v.bulb].tall) / wide)
    shade = Shade(v.shade, v.cover, v.outline, wide, top * wide, tall * wide, v.cut, v.shade == "pleated", seeded_by(spec)("finial").pick(tuple(FINIALS)))
    bulb = v.bulb
    if v.holder == "gallery" and (HOLDER + BULBS[bulb].tall + 0.012 > shade.tall or wide < 0.13):
        bulb = "mini"
    if v.holder in ("harp", "carrier back") and shade.tall < 0.19 or v.holder == "cap" and shade.tall < 0.125:
        bulb = "mini"
    return shade, bulb


def plan_sizes(spec: LampSpec, v: Variants) -> tuple[Sizes, str]:
    size, kind = seeded_by(spec)("size"), KINDS[spec.kind]
    height = seeded_by(spec)("height").draw(kind.heights.get(v.base, kind.height))
    shade, bulb = plan_shade(spec, v, height)
    body, foot, stem, reach = (size.draw((0.0, 1.0)) for _ in range(4))

    def between(share: float, lo: float, hi: float) -> float:
        return lo + (hi - lo) * share
    if kind.cloth_share and v.shade not in CLOTH:       # a glass or a metal shade is on a lower lamp
        height = max(0.36, over(shade, bulb, v.holder) + 0.20, min(height, 1.9 * shade.wide + 0.10, 0.62))
    mount = height - over(shade, bulb, v.holder)
    drop = max(seeded_by(spec)("drop").draw(kind.drop), BASES[v.base].least_drop)
    drop = drop if spec.drop is None else spec.drop
    return Sizes(height, mount, shade, between(body, 0.20, 0.27) * max(shade.wide or 0.22, 0.24), between(foot, *kind.foot), between(stem, *kind.stem), reach, drop), bulb
