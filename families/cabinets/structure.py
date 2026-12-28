"""What a seed picks for a cabinet before any part: its variants, and the sizes that lead. Pure Python."""
from dataclasses import dataclass

from core.furniture.styles import colours
from core.streams import Streams, streams

from .kinds import CHOICES, DOOR_ONLY, KINDS, LEGS, METAL_BASES, SHEET, Form, Range, divided
from .layout import parse
from .runs import KICK, WORKTOP, Run, plan_run
from .spec import CabinetSpec

SAG = 42.0              # an open shelf of wood is no longer than this many times its thickness (REFERENCES.md)
LEAST_ROW = 0.100       # m
SPLAY: Range = (6.0, 11.0)      # degrees


@dataclass(frozen=True)
class Variants:
    """What tells two cabinets apart before their sizes."""

    style: str
    form: str
    layout: str         # layout.py
    base: str
    top: str
    front: str
    fit: str            # inset | framed (in a face frame) | overlay | none
    handle: str
    body: str           # what the case is of, a surface of core/furniture/styles.py
    front_of: str       # what its fronts are of, or none
    top_of: str
    base_of: str
    handle_of: str      # or none
    edge: str           # the top's: square | eased | bullnose
    turning: str        # of a turned leg, or none
    brace: str          # what keeps an open frame from racking: cross | rails; or none
    panes: str          # what divides its glass: none | cross | grid
    slats: str          # which way they run: upright | level | none
    upper_of: str = "same"      # what a kitchen's wall units are of, where they are of another colour than the rest
    run: Run | None = None      # what a kitchen is made of


@dataclass(frozen=True)
class Sizes:
    """Metres and degrees; the width leads."""

    width: float
    depth: float
    height: float
    board: float        # how thick a side or a shelf is
    front: float        # and a door or a drawer's front
    gap: float          # round each front
    frame: float        # how wide the members of a face frame are
    base: float         # how high the case stands
    leg: float          # a leg's thickness
    splay: float
    bow: float
    pitch: float        # the clear height its shelves are set near
    grade: float        # how much taller each is than the one over it
    top: float          # how thick its top is
    overhang: float
    gallery: float      # how high the boards on its top stand
    crown: tuple[float, ...]        # how tall each member of a cornice is, from below; () for none
    knob: str           # the shape of its knobs
    handle: tuple[float, float, float]      # what its handles measure, each a share of its range


def seeded_by(spec: CabinetSpec) -> Streams:
    return streams("cabinets", spec.kind, spec.seed)


def pick_variants(spec: CabinetSpec) -> Variants:
    seeded, made = seeded_by(spec), {}
    for name in CHOICES:
        made[name] = seeded(f"choice {name}").pick(spec.open(tuple(made.values())))
    kind = KINDS[spec.kind]
    look, form = kind.looks[made["style"]], kind.forms[made["form"]]
    cells, body, front = divided(form, made["layout"]), made["body"], made["front"]
    front_of, top_of = seeded("front surface").pick(look.front_of), seeded("top surface").pick(look.top_of)
    base_of, handle_of = seeded("base surface").pick(look.base_of), seeded("handle surface").pick(look.handle_of)
    turning, edge = seeded("turning").pick({"baluster": 2, "ringed": 3}), seeded("edge").pick(look.edges)
    brace = seeded("brace").pick({"cross": 1, "rails": 1})
    panes, slats = seeded("panes").pick({"none": 2, "cross": 1, "grid": 2}), seeded("slats").pick({"upright": 3, "level": 1})
    if form.recipe == "frame":
        base_of = look.posts
    run, upper_of = None, "same"
    if form.recipe == "run":
        top_of = spec.worktop or top_of
        run = plan_run(seeded, spec.length, spec.gaps, spec.tall, made["fit"], top_of, made["front"] in DOOR_ONLY)
        cells = run.cells
        made["layout"] = run.text(made["form"])
    glazed = "glazed" in cells or front == "glass"
    wide = max((y.width[1] for y in form.layouts if y.text == made["layout"]), default=0.0)
    if not run and top_of == "stone" and (made["top"] in ("cornice", "gallery") or form.height[1] > 1.45 or wide > 2.1):
        top_of = "same"
    if front_of == "same" or front in ("none", "glass") and "drawer" not in cells:
        front_of = body
    if run and made["form"] != "base":
        upper_of = _upper(spec, seeded, made["style"], front_of)
    return Variants(
        **made, front_of="none" if front == "none" else front_of, top_of=body if top_of == "same" else top_of,
        base_of="metal" if made["base"] in (*METAL_BASES, "castors") else body if base_of == "same" or made["base"] not in (*LEGS, "posts") else base_of,
        handle_of="none" if made["handle"] in ("none", "cutout", "channel") else "metal" if made["handle"] == "recess" and handle_of == "wood"
        else handle_of if made["handle"] in ("knob", "bar", "recess") or handle_of != "wood" else "metal",
        edge="square" if top_of in SHEET or body in SHEET and top_of == "same" else edge,
        turning=turning if made["base"] == "turned" else "none", brace=brace if form.recipe == "frame" else "none",
        panes=panes if glazed else "none", slats=slats if front == "slatted" else "none", upper_of=upper_of, run=run)


def _upper(spec: CabinetSpec, seeded: Streams, style: str, front_of: str) -> str:
    """What the wall units of a two-toned kitchen are of: `second`, another colour of what the fronts below are of, or another surface."""
    other = {"paint": "wood", "wood": "paint", "metal": "wood"}[front_of]
    of = seeded("upper surface").pick({other: 1, "second": 1})
    if len(colours(style, "indoor", front_of)) < 3:
        of = other
    two = seeded("tone").chance(0.35)
    return of if (spec.tone == "two" if spec.tone else two) else "same"


def form_of(spec: CabinetSpec, v: Variants) -> Form:
    return KINDS[spec.kind].forms[v.form]


# how high each base holds the case, m
BASE: dict[str, Range] = {"floor": (0.045, 0.080), "plinth": (0.050, 0.090), "skirting": (0.070, 0.110), "bracket": (0.090, 0.140),
                          "bun": (0.075, 0.110), "square": (0.10, 0.17), "tapered": (0.13, 0.21), "splayed": (0.14, 0.22), "turned": (0.12, 0.19),
                          "metal": (0.12, 0.20), "hairpin": (0.15, 0.24), "sled": (0.11, 0.18), "posts": (0.05, 0.20),
                          "castors": (0.058, 0.072), "kick": KICK, "wall": KICK}
LEG: dict[str, Range] = {"square": (0.040, 0.052), "tapered": (0.040, 0.050), "splayed": (0.036, 0.046), "turned": (0.048, 0.060), "bun": (0.075, 0.095),
                         "metal": (0.022, 0.032), "hairpin": (0.010, 0.013), "sled": (0.018, 0.026), "posts": (0.020, 0.030), "castors": (0.040, 0.048)}

TOP: dict[str, Range] = {"wood": (0.018, 0.028), "paint": (0.018, 0.026), "stone": (0.016, 0.022), "metal": (0.016, 0.018), "enamel": (0.016, 0.018)}
CROWN: tuple[Range, ...] = ((0.014, 0.020), (0.026, 0.040), (0.012, 0.016))


def plan_sizes(spec: CabinetSpec, v: Variants) -> Sizes:
    form, seeded = form_of(spec, v), seeded_by(spec)
    layout = form.layouts[0] if v.run else next(y for y in form.layouts if y.text == v.layout)
    size, make = seeded("size"), seeded("make")
    width, depth, height = size.draw(layout.width), size.draw(form.depth), size.draw(layout.tall or form.height)
    board, front, gap = make.draw((0.018, 0.022)), make.draw((0.018, 0.022)), make.draw((0.0022, 0.0036))
    frame, base, leg = make.draw((0.036, 0.050)), make.share(), make.draw(LEG.get(v.base, (0.04, 0.05)))
    splay, bow = make.draw(SPLAY), make.draw(form.bow)
    pitch, grade = make.draw(form.pitch), seeded("shelf grade").pick((0.0, 0.0, 0.05, 0.10))
    if v.base == "bun" and width < 0.75:
        leg *= 0.75
    if v.base == "posts" and v.base_of != "metal":
        leg = 1.45 * leg
    if form.recipe == "case" and v.layout.isdigit():        # square openings, so its height follows
        pitch = (width - board) / int(v.layout) - board
        grade = 0.0
    low, high = form.legs or BASE[v.base]
    if height < 0.75 and not form.legs:                     # a low piece stands on low feet
        high = min(high, low + 0.04)
    base = low + (high - low) * base
    if v.base == "bun":                     # a ball, not an egg
        base = min(base, 0.95 * leg)
    if v.run:
        width, height = v.run.length, v.run.head
    if form.recipe == "case" and not v.layout.isdigit():    # the lowest row is still tall enough for a drawer
        rows = [h for h, _ in parse(v.layout)]
        least = LEAST_ROW + (0.018 if v.handle == "channel" else 0.0)
        between = 0.038 if v.fit == "framed" else 0.024
        base = min(base, height - least * sum(rows) / min(rows) - between * (len(rows) + 1))
    if v.fit == "framed":
        front = 0.020
    if v.body in SHEET:
        board = front = 0.016
    crown, edge, grip = seeded("crown"), seeded("top edge"), seeded("handle")
    rise = tuple(crown.draw(r) for r in CROWN)
    thin, thick = (WORKTOP if v.run else TOP)[v.top_of]
    top = max(thin + (thick - thin) * seeded("top").share(), board if v.top_of != "stone" else 0.0)
    knob = seeded("knob").pick({"ball": 1, "disc": 2, "cone": 1} if v.handle_of == "steel" else {"ball": 3, "disc": 2, "cone": 1})
    return Sizes(width, depth, height, board, front, gap, frame, base, leg, splay, bow, pitch, grade, top, edge.draw((0.010, 0.024)), edge.draw((0.05, 0.10)),
                 rise if v.top == "cornice" else (), knob, (grip.share(), grip.share(), grip.share()))
