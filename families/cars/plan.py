"""Car plan: turns a CarSpec into the car as data, its body and its parts, and into its sidecar.
Pure Python, no bpy.

Conventions: metres, Z up, the car stands on z = 0 with its tyres touching the
ground. The front faces -Y. The origin is on the ground, midway between the axles.
The car is symmetric about the YZ plane, apart from the exhaust and the fuel filler.
"Left" and "right" are the driver's: facing -Y, left is +X.

The seed picks the variants; the kind's recipe (kinds/) then puts the car together: stations,
curves and zones of the body (shape.py), and the parts it wears (dress.py). `Plan.meshes` gives
the geometry at a level of detail (geometry.py); the plan is measured on the full one and keeps it.

Every part and every choice draws from a stream of its own (`core.streams`).
"""
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from types import MappingProxyType
from typing import Any

from core.mesh import Vec3, bounds
from core.streams import streams

from . import geometry
from .body import ROWS, Layout, Surface, glass_ends, row_line
from .dress import FACING
from .kind import Kind, Variants
from .kinds import KINDS
from .lines import Line
from .spec import CarSpec
from .structure import Door, Draft, Footprint, Light, Part, Wheel

PLAN_VERSION: int = 1
ON_BED = {"tool_box", "roll_bar", "ladder_rack", "rail_caps"}       # options of an open bed

ROLES: tuple[str, ...] = ("body", "glass", "trim", "chrome", "headlight", "taillight",
                          "indicator", "reverse", "plate", "under")


@dataclass(frozen=True)
class Dims:
    length: float
    width: float                # body, without mirrors and door handles
    height: float               # highest point, roof rails included
    wheelbase: float
    track: float
    wheel_radius: float
    tyre_width: float
    clearance: float
    front_overhang: float
    rear_overhang: float


@dataclass(frozen=True)
class Plan:
    spec: CarSpec
    variants: Variants
    kind: Kind = field(repr=False)  # the row it was drawn from, its design's, which a recipe may have changed
    colors: dict[str, str]          # role -> hex colour (tyre and rim included)
    dims: Dims
    layout: Layout
    parts: tuple[Part, ...]         # what is cut into the body, in this order, and what it wears
    lines: tuple[Line, ...]         # the shut lines, which `parts` cut
    footprints: tuple[Footprint, ...]       # what pockets and lamps cover of the two ends
    wheel: dict[str, Any]           # what parts.wheel_mesh makes the left wheel from
    wheels: tuple[Wheel, ...]       # where the four are plugged in
    lights: tuple[Light, ...]
    doors: tuple[Door, ...]
    points: dict[str, Vec3]         # fuel filler, exhaust, plates, mirrors...
    surface: Surface = field(compare=False, repr=False)     # the shell, which places are found on
    full: geometry.Car = field(compare=False, repr=False)   # its meshes at full detail, made once

    def meshes(self, level: int = 0, eased: Mapping[str, float] = MappingProxyType({})) -> geometry.Car:
        """The car's geometry at a level of detail; the plan and its sidecar are the same at all. `eased` has the roles, or the
        wheel, of which a level leaves out only a share of what it would."""
        return geometry.at_level(self.surface, self.layout, self.parts, self.wheel, self.full, level, eased) if level else self.full


# ---------- seeded choices -------------------------------------------------

def pick_design(spec: CarSpec) -> tuple[str, Kind]:
    """The design of a car and its row. A roofline that is asked for changes only a design without it, for one
    of those that have it."""
    seeded = streams("cars", spec.kind, spec.seed)
    name = spec.design or seeded("design").pick(tuple(KINDS[spec.kind].rows))
    fitting = KINDS[spec.kind].rows_for(spec.design, spec.roof)
    if name not in fitting:
        name = seeded("design with the roof").pick(tuple(fitting))
    return name, fitting[name]


def pick_variants(spec: CarSpec) -> Variants:
    design, kind = pick_design(spec)
    seeded = streams("cars", spec.kind, spec.seed)
    roof_name = spec.roof or seeded("roof").pick(kind.roofs)
    roof = kind.rooflines[roof_name]
    wheels = spec.wheels or seeded("wheel style").pick(kind.wheels)
    options = tuple(name for name, p in kind.options.items() if seeded("option", name).chance(p))
    if "roof_rack" in options and "roof_rails" in options:
        options = tuple(o for o in options if o != "roof_rails")
    if "window_chrome" in options and "pillar_black" not in options:
        options += ("pillar_black",)        # one bright frame round all the side windows
    if "cladding" in options:
        options = tuple(o for o in options if o != "running_boards")    # which would hide it
        if "arch_flares" not in options:
            options += ("arch_flares",)     # it runs round the wheels too
    if "spoiler_wing" in options:
        options = tuple(o for o in options if o != "spoiler_lip")
    if "bed_cap" in options:
        options = tuple(o for o in options if o != "bed_cover")
    if "bed_cover" in options or "bed_cap" in options:
        options = tuple(o for o in options if o not in ON_BED)      # they stand in the open bed
    if "ladder_rack" in options:
        options = tuple(o for o in options if o != "roll_bar")      # it stands where the rack does
    rim = {"steel": "steel", "hubcap": "silver"}.get(wheels) or seeded("rim finish").pick(kind.rims)
    units = seeded("headlight units").pick(kind.headlight_units)
    plate = seeded("rear plate place").pick(kind.rear_plates)
    if "spare_wheel" in options:
        plate = "bumper"            # the wheel is where it would be, and before the foot of the glass
        options = tuple(o for o in options if o != "rear_wiper")
    headlights = seeded("headlight shape").pick(kind.headlights)
    taillights = seeded("taillight shape").pick(kind.taillights)
    cells = seeded("taillight cells").pick(kind.taillight_cells)
    if headlights in FACING and units != "projector":
        units = "bowls"             # one round unit is all such a lamp holds
    if taillights == "round":
        cells = "rounds"
    elif taillights == "blade":
        cells = "columns"           # its thin inner end would leave another's reversing light the most room
    grille = seeded("grille shape").pick(kind.grilles)
    fill = seeded("grille fill").pick(kind.grille_fills)
    frame = seeded("grille frame").pick(kind.grille_frames)
    if grille == "none":
        fill = frame = "none"
    corner = "none" if headlights in FACING else seeded("headlight corner").pick(kind.corners)
    if headlights == "oval" and corner == "amber":
        corner = "stripe"           # an oval's end is too low for an amber foot
    return Variants(
        design=design, roof=roof_name, doors=roof.doors,
        quarter_window=seeded("has a quarter window").chance(roof.quarter),
        shoulder=seeded("shoulder").pick(kind.shoulders),
        headlights=headlights, taillights=taillights,
        grille=grille,
        intake=seeded("intake shape").pick(kind.intakes),
        bumper=seeded("bumper").pick(kind.bumpers),
        wheels=wheels, options=options,
        exhaust_side=seeded("exhaust side").pick(("left", "right")),
        rim_finish=rim,
        headlight_units=units,
        headlight_housing={"fluted": "chrome",
                           "bowls": seeded("headlight housing").pick(("chrome", "trim"))}.get(
            units, "trim"),
        headlight_corner=corner, taillight_cells=cells,
        taillight_surround=seeded("taillight surround").pick(kind.surrounds),
        grille_fill=fill, grille_frame=frame,
        intake_fill=seeded("intake fill").pick(("slats", "blades", "mesh")),
        rear_plate=plate,
        handles=seeded("door handles").pick(kind.handles),
        handle_finish=seeded("handle finish").pick(kind.handle_finishes),
        sill="trim" if "cladding" in options else seeded("sill").pick(kind.sills),
        repeater=seeded("repeater").pick(kind.repeaters),
        exhaust=seeded("exhaust tip").pick(kind.exhausts),
        pressing=seeded("pressing").pick(kind.pressings),
        roof_climb=seeded("roof climb").pick(kind.climbs),
    )


def pick_colors(kind: Kind, spec: CarSpec, v: Variants) -> dict[str, str]:
    """Paint comes from color_seed (default: seed), so shape and paint vary apart."""
    paint = streams("cars", spec.kind, spec.seed if spec.color_seed is None else spec.color_seed)
    body = spec.paint or paint("body paint").pick(dict(kind.paints))
    rims = {"silver": "#b4b8bc", "dark": "#4a4d51", "black": "#1e1f21",
            "steel": paint("steel wheel colour").pick(("#6c7074", "#85898d", "#9a9ea2"))}
    return {
        "body": body,
        "glass": "#10161b",
        "trim": "#1b1c1e",
        "chrome": "#c9cdd1",
        "headlight": "#d9e0e6",
        "taillight": "#7e060b",
        "indicator": "#d9780f",
        "reverse": "#dfe2e4",
        "plate": "#ece9dc",
        "under": "#121212",
        "tyre": "#1a1a1a",
        "rim": rims[v.rim_finish],
        "rim_recess": "#1c1d1f",      # back of a spoked rim, in the rim slot
    }


# ---------- the plan -------------------------------------------------------

def plan_car(spec: CarSpec) -> Plan:
    variants = pick_variants(spec)
    kind = KINDS[spec.kind].rows[variants.design]
    car = kind.recipe(kind, variants, streams("cars", spec.kind, spec.seed))
    made = car.all_parts()
    full = geometry.make(car.on, made, car.wheel)
    return Plan(spec=spec, variants=car.v, kind=car.kind, colors=pick_colors(kind, spec, car.v),
                dims=_measure(car, full), layout=car.lay, parts=made,
                lines=tuple(car.lines), footprints=tuple(car.footprints), wheel=car.wheel,
                wheels=tuple(car.wheels), lights=tuple(car.lights), doors=tuple(car.doors),
                points=car.points, surface=car.on, full=full)


def _measure(car: Draft, full: geometry.Car) -> Dims:
    """The car's size, taken from its meshes at full detail: what stands out furthest can be a
    lamp's lens, a plate or a bull bar's tube."""
    k = car.k
    lo, hi = bounds([full.shell, *(p.mesh for p in full.parts)])
    on_body = [p.mesh for p in full.parts if p.name not in ("mirror", "handle")]
    wheel = car.wheels[0]
    return Dims(length=round(hi[1] - lo[1], 4),
                width=round(2 * max(abs(p[0]) for m in (full.shell, *on_body) for p in m.verts), 4),
                height=round(hi[2], 4), wheelbase=round(k.yr - k.yf, 4),
                track=round(2 * wheel.hub[0], 4), wheel_radius=round(k.r, 4),
                tyre_width=round(car.wheel["width"], 4), clearance=round(k.clear, 4),
                front_overhang=round(k.yf - lo[1], 4), rear_overhang=round(hi[1] - k.yr, 4))


# ---------- sidecar --------------------------------------------------------

def plan_to_dict(plan: Plan) -> dict:
    """Plain-data summary of a car for the engine and the texture program (JSON)."""
    def r(x):
        if isinstance(x, float):
            return round(x, 4)
        if isinstance(x, (tuple, list)):
            return [r(i) for i in x]
        return x

    zones = plan.layout.zones

    def centre(span):       # where the glass starts and ends on the car's centreline
        return span and [r(y) for _, y, _ in row_line(plan.layout, ROWS - 1,
                                                      glass_ends(plan.layout, span))]

    return {
        "version": PLAN_VERSION,
        "family": "cars",
        "spec": asdict(plan.spec),
        "kind": plan.spec.kind,
        "variants": {k: r(x) for k, x in asdict(plan.variants).items()},
        "colors": dict(plan.colors),
        "dimensions": {k: r(x) for k, x in asdict(plan.dims).items()},
        "width_with_mirrors": r(2 * plan.points["mirror_left"][0]),
        "wheels": [{k: r(x) for k, x in asdict(w).items()} for w in plan.wheels],
        "doors": [{k: r(x) for k, x in asdict(d).items()} for d in plan.doors],
        "lights": [{k: r(x) for k, x in asdict(li).items()} for li in plan.lights],
        "points": {k: r(p) for k, p in plan.points.items()},
        "glass": {
            "windscreen": centre(zones.windscreen),
            "rear": centre(zones.rear_glass),
            "side": [r(s) for s in plan.layout.zones.side_windows],
            "side_door": list(plan.layout.zones.carried),
            "side_lean": [[r(plan.layout.rake.at(y)) for y in s]
                          for s in plan.layout.zones.side_windows],
            "sunroof": centre(zones.sunroof),
        },
    }
