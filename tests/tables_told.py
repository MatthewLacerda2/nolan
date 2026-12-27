"""Whether the sidecar of a desk or a coffee table says what stands there: `told_problem` holds what it tells against the meshes, by
the surfaces that lines through them meet. Pure Python; tests/pure_tables.py runs it over the sweep.
"""
from core.mesh import Vec2
from tests.hits import hits_of

NEAR = 0.0025           # what is told is rounded, and edges have bevels, m
EDGE = 0.030            # a surface is looked at so far inside its rectangle
GRID = 24               # lines each way over a lower table
BEHIND = 0.012          # what a hand meets in a hole lies so far behind the face of the front, m


def told_problem(plan, told: dict) -> str | None:
    """What the sidecar `told` says that the meshes of its plan do not."""
    return _surface_problem(plan, told) or _front_problem(plan, told) or (_sofa_problem(plan, told) if "distance_to_sofa" in told else None)


def _sofa_problem(plan, told: dict) -> str | None:
    """`front_edge` is the foremost of all its meshes, and `free_share` what is seen from above of a lower table's top."""
    front = min(v[1] for some in plan.solids.values() for m in some for v in m.verts)
    if abs(front - told["front_edge"]) > NEAR:
        return f"its front is at {front:.3f}, told at {told['front_edge']}"
    low = told["low_table"]
    if not low:
        return None
    (x, y), across = low["position"], [(k + 0.5) / GRID - 0.5 for k in range(GRID)]
    places = hits_of(plan, [(x + a * low["width"], y + b * low["depth"]) for a in across for b in across], 2).values()
    tops = [hits[-1].part.startswith("low ") for hits in places if any(h.part.startswith(("low top", "low board")) for h in hits)]
    share, slack = sum(tops) / len(tops), 0.05 if plan.variants.top == "slab" else 0.10      # some lines fall through the gaps of the higher one
    return None if abs(share - low["free_share"]) < slack else f"{share:.2f} of its lower top is free, told as {low['free_share']}"


def _spots(span_x: list[float], span_y: list[float]) -> list[Vec2]:
    """Nine places over a rectangle, a hair off its middle lines, where boards meet."""
    across, back = ([low + EDGE + (high - low - 2 * EDGE) * k / 2 for k in range(3)] for low, high in (span_x, span_y))
    return [(x + 0.0007, y + 0.0009) for x in across for y in back]


def _surface_problem(plan, told: dict) -> str | None:
    """Each surface told is the highest there, up to what is told to be over it."""
    surfaces = [*((f"top {n}", h) for n, h in enumerate(told["free"])), *((h["cell"], h) for h in told["shelves"])]
    if told.get("low_table"):
        surfaces.append(("low table", told["low_table"]["free"]))
    places = {name: _spots(h["x"], h["y"]) for name, h in surfaces}
    if len(places) < len(surfaces):
        return "two surfaces of one name"
    # nothing stands on a handle or on the rim of a hole for cables
    hits = {p: [h for h in some if h.role != "handle" and not h.part.startswith(("rim", "hole"))]
            for p, some in hits_of(plan, (p for some in places.values() for p in some), 2).items()}
    for name, h in surfaces:
        for p in places[name]:
            # a line may run between two boards of a top, and then meets none of them
            if not any(abs(hit.at - h["z"]) <= NEAR and hit.out > 0.5 for hit in hits[p]) and plan.variants.top == "slab":
                return f"{name}: no surface at {p}, told at {h['z']}"
            over, clear = [hit for hit in hits[p] if hit.at > h["z"] + NEAR], h.get("clear_height")
            if over and (clear is None or over[0].at < h["z"] + clear - NEAR):
                return f"{name}: the {over[0].part} is over it at {p}, z = {over[0].at:.3f}"
    return None


def _front_problem(plan, told: dict) -> str | None:
    """`y` is the foremost of a front at the middle of its width, and a hand finds a handle, a hole or a plain face where it is told to."""
    fronts, points = told["fronts"], []
    if [f["name"] for f in fronts] != [p.name for p in plan.made.fronts]:
        return "its drawers are not those told"
    for f in fronts:
        (x0, x1), (z0, z1) = f["x"], f["z"]
        points += [((x0 + x1) / 2 + 0.0003, z) for z in (z0 + 0.006, z1 - 0.006)]
        points += [(x, z) for x, _, z in f["pulls"]] + [(x, z - 0.025) for x, _, z in f["pulls"]]
    hits, handle = hits_of(plan, points, 1), plan.variants.handle
    for f, front in zip(fronts, plan.made.fronts):
        own, (x0, x1), (z0, z1) = {p.name for p in front.parts}, f["x"], f["z"]
        there = [h.at for z in (z0 + 0.006, z1 - 0.006) for h in hits[(x0 + x1) / 2 + 0.0003, z] if h.part in own]
        if not there or abs(min(there) - f["y"]) > NEAR:
            return f"{f['name']}: its face is at {min(there, default=None)}, told at {f['y']}"
        for x, y, z in f["pulls"]:
            first = hits[x, z][0]
            if handle == "cutout":
                right = first.at > y + BEHIND and any(h.part in own for h in hits[x, z - 0.025])
            elif handle == "none":
                right = first.part in own and abs(first.at - y) <= NEAR
            else:
                grip = [h.at for h in hits[x, z] if h.role == "handle"]
                right = first.role == "handle" and grip[0] - NEAR <= y <= grip[-1] + NEAR
            if not right:
                return f"{f['name']}: its pull {(x, y, z)} is not on its {handle}: the {first.part} is there, at y = {first.at:.3f}"
    return None
