"""The structure a seed picks for a vessel, before any size. Pure Python, no bpy."""
from dataclasses import dataclass

from core.mesh import Mesh
from core.streams import Streams, streams

from .kinds import FORMS, MATERIALS
from .relief import CUTS
from .spec import VesselSpec


@dataclass(frozen=True)
class Variants:
    """What tells two cups apart before their sizes."""
    form: str
    material: str
    wall: str           # the wall's shape (kinds.WALLS, or kinds.BOWLS on a stem)
    feature: str        # what the wall carries (kinds.FEATURES)
    foot: str           # kinds.FEET
    rim: str            # kinds.RIMS
    handle: str         # kinds.HANDLES
    saucer: bool
    stem: str | None    # a goblet's stem (kinds.STEMS)
    colors: str         # the colour scheme: solid | two_tone | rim_band | bare_foot


@dataclass(frozen=True)
class Part:
    """One object of a vessel, as build.py makes it."""
    name: str
    mesh: Mesh              # its roles are the zones the plan's colours paint
    material: str           # of kinds.SURFACES
    z: float = 0.0          # the height its origin stands at


def seeded_by(spec: VesselSpec) -> Streams:
    return streams("vessels", spec.kind, spec.seed)


def paint_of(spec: VesselSpec) -> Streams:
    """The streams of the colours, which `color_seed` picks alone."""
    return streams("vessels", spec.kind,
                   spec.seed if spec.color_seed is None else spec.color_seed)


def pick_variants(spec: VesselSpec) -> Variants:
    """The seed's structure. Forcing one choice (`--material`, `--handle`, `--saucer`,
    `--feature`) changes that part and what cannot go with it, and nothing else."""
    seeded = seeded_by(spec)
    form_name = seeded("form").pick(spec.forms())
    form = FORMS[form_name]
    material = spec.material or seeded("material").pick(
        {m: odds for m, (odds, _) in form.materials.items()
         if spec.feature is None or spec.feature in form.features_in(m)})
    feature = spec.feature or seeded("feature").pick(form.features_in(material))
    wall = seeded("wall shape").pick(form.walls)
    rim = seeded("rim shape").pick(form.rims)
    if feature == "waist" and wall == "bellied":
        wall = "straight"           # the one would undo the other
    if wall == "tulip" and rim == "flared":
        rim = "plain"               # a tulip's wall already flares at the rim
    foot = seeded("foot shape").pick(form.feet)
    if foot == "heavy" and feature in CUTS:
        foot = "flat"               # a cut runs down to the ground, and leaves no round base
    if rim not in MATERIALS[material].rims:
        rim = "plain"
    return Variants(
        form_name, material, wall, feature, foot, rim,
        handle=spec.handle or seeded("handle shape").pick(form.handles),
        saucer=seeded("has a saucer").chance(form.saucer) if spec.saucer is None else spec.saucer,
        stem=seeded("stem shape").pick(form.stems) if form.stems else None,
        colors=paint_of(spec)("colour scheme").pick(MATERIALS[material].schemes))
