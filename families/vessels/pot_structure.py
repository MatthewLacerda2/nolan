"""The structure a seed picks for a pot, before any size. Pure Python, no bpy."""
from dataclasses import dataclass

from .kinds import KINDS
from .pots import CLADDING, FINIALS, FREE, STANDS, WAVES, PotForm, PotMaterial
from .spec import VesselSpec
from .structure import paint_of, seeded_by


@dataclass(frozen=True)
class PotVariants:
    """What tells two pots apart before their sizes. The names are those of pots.py."""
    form: str
    material: str
    footprint: str
    wall: str           # its shape
    feature: str        # what the wall carries
    foot: str           # what it stands on
    rim: str
    saucer: bool
    stand: str | None       # what its stand is made of
    posts: str | None       # the tops of a boarded tub's corner posts; None without posts
    colors: str         # the colour scheme: solid | rim | dipped
    handle: str = "none"


def form_of(spec: VesselSpec, name: str) -> PotForm:
    return KINDS[spec.kind].rows[name]


def made_of(spec: VesselSpec, v: PotVariants) -> PotMaterial:
    return form_of(spec, v.form).table[v.material]


def pick_pot(spec: VesselSpec) -> PotVariants:
    """The seed's structure. A forced choice changes that part and what cannot go with it."""
    seeded = seeded_by(spec)
    name = seeded("form").pick(spec.forms())
    form = form_of(spec, name)
    fits = {m: odds for m, odds in form.materials.items()
            if (spec.feature is None or spec.feature in form.features_in(m)) and (not spec.saucer or form.saucer_in(m))}
    material = spec.material or seeded("material").pick(form.materials)
    if material not in fits:        # the seed's, but where a forced choice is not made in it
        material = seeded("material that fits").pick(fits)
    made = form.table[material]
    feature = spec.feature or seeded("feature").pick(form.features_in(material))
    saucer = form.saucer_in(material) and (seeded("has a saucer").chance(form.saucer)
                                           if spec.saucer is None else spec.saucer)
    wall, foot = seeded("wall shape").pick(form.shapes), seeded("foot shape").pick(form.under)
    rim = seeded("rim shape").pick([r for r in form.rims if r in made.rims])
    footprint = seeded("footprint").pick(form.footprints)
    if feature in WAVES and footprint in ("hexagon", "octagon"):
        footprint = "round"             # its faces are the pattern
    if saucer and foot not in ("flat", "ring"):
        foot = "flat"                   # it stands in the saucer
    posts = None
    if feature in CLADDING:             # joinery is square, and hides what is under it
        wall = "straight"
        if seeded("has posts").chance(0.6):
            posts, foot = seeded("finial").pick(FINIALS), "flat"
    return PotVariants(name, material, footprint, wall, feature, foot, rim, saucer,
                       stand=seeded("stand material").pick(STANDS) if foot in FREE else None, posts=posts,
                       colors=paint_of(spec)("colour scheme").pick(made.schemes),
                       handle=spec.handle or seeded("handle shape").pick(form.handles))
