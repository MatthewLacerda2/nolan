"""What the levels of the furniture families and the lamps are held to beside tests/levels.py: that the objects of one asset, each at a level
of its own, still meet, and that every small sort of part catches the light as at level 0.

An object goes coarse by its own size on the screen, so any mix of levels is seen. `through_problem` looks at the asset from five sides, a grid
of places to each: where level 0 shows nothing but one object for some way round, no level of that object may let another one, at any level of
its own, or what is behind the asset be seen.
"""
import argparse
import importlib
import math
import re
from collections.abc import Collection, Mapping, Sequence
from unittest import mock

from core.furniture.solids import joined, part_mesh
from core.levels import LEVELS, detail_at, ranges_at
from core.light import SMALL, creased, light_problem, shaded
from core.mesh import Mesh, MeshBuilder, bounds, cut, triangles
from core.streams import Stream
from families.cabinets.runs import LENGTH
from families.lamps.kinds import DROP
from tests.levels import levels_problem
from tests.sweep import pooled, sweep_problems
from tools.contract import family_parser, level_suggestions
from tools.contract import kinds as all_kinds

ALL = range(len(LEVELS))
CELLS = 110             # along the asset's largest extent
ROUND = 2               # how many cells round one have to show the same object at level 0
PROUD = 3e-4            # what comes through does so by more than this, m
SEEN_FROM = {"the front": (0, 2, 1, 1), "the rear": (0, 2, 1, -1), "the left": (1, 2, 0, 1), "the right": (1, 2, 0, -1), "above": (0, 1, 2, -1)}
#           # across, up, the axis one looks along, and which way
FEW = 0.05              # of the places of a view where one object is seen alone, so many may be off: a ray through an edge

Depths = dict[tuple[int, int], float]


def _depths(mesh: Mesh, view: tuple[int, int, int, int], low: tuple[float, float], cell: float) -> Depths:
    """How far off the nearest face is, at the middle of each cell that has one."""
    a, b, c, way = view
    out: Depths = {}
    for f in mesh.faces:
        for p, q, r in ((mesh.verts[f[i]] for i in corners) for corners in cut(mesh, f)):
            x0, y0, x1, y1, x2, y2 = ((v[k] - low[n]) / cell - 0.5 for v in (p, q, r) for n, k in enumerate((a, b)))
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-9:
                continue
            for j in range(math.ceil(min(y0, y1, y2)), math.floor(max(y0, y1, y2)) + 1):
                for i in range(math.ceil(min(x0, x1, x2)), math.floor(max(x0, x1, x2)) + 1):
                    u = ((x1 - i) * (y2 - j) - (x2 - i) * (y1 - j)) / area
                    v = ((x2 - i) * (y0 - j) - (x0 - i) * (y2 - j)) / area
                    if u > -1e-9 and v > -1e-9 and u + v < 1 + 1e-9:
                        z = way * (u * p[c] + v * q[c] + (1 - u - v) * r[c])
                        if z < out.get((i, j), math.inf):
                            out[i, j] = z
    return out


def _lined(mesh: Mesh, view: tuple[int, int, int, int], low: tuple[float, float], cell: float) -> Depths:
    """How far off the edges are in each cell that one runs through, or beside: a bar thinner than a cell has some there though it has no face at
    its middle."""
    a, b, c, way = view
    out: Depths = {}
    for i, j in {(min(e), max(e)) for f in mesh.faces for e in zip(f, (*f[1:], f[0]))}:
        p, q = ([(mesh.verts[k][a] - low[0]) / cell, (mesh.verts[k][b] - low[1]) / cell, way * mesh.verts[k][c]] for k in (i, j))
        steps = 1 + int(2 * max(abs(p[0] - q[0]), abs(p[1] - q[1])))
        for k in range(steps + 1):
            x, y, z = (m + (n - m) * k / steps for m, n in zip(p, q))
            for at in ((int(x) + dx, int(y) + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                out[at] = min(z, out.get(at, math.inf))
    return out


def through_problem(levels: Sequence[Mapping[str, Mesh]], cells: int = CELLS, few: float = FEW, laid: Sequence[str] = ()) -> str | None:
    """Where one object shows through another, or through a gap where two met, at some mix of the levels of an asset, looked at so many `cells`
    across, but for `few` of its places. With objects `laid` one on another, the lowest first, it is only looked at what comes through from under."""
    lo, hi = bounds(list(levels[0].values()))
    cell = max(b - a for a, b in zip(lo, hi)) / cells
    near = [(i, j) for i in range(-ROUND, ROUND + 1) for j in range(-ROUND, ROUND + 1)]
    for name, view in SEEN_FROM.items():
        low = lo[view[0]], lo[view[1]]
        seen = {role: [_depths(own[role], view, low, cell) for own in levels if role in own] for role in levels[0]}
        first: dict[tuple[int, int], str] = {}
        for at in {at for own in seen.values() for at in own[0]}:
            first[at] = min((own[0][at], role) for role, own in seen.items() if at in own[0])[1]
        nearest = {role: {} for role in seen}
        for role, own in seen.items():          # at any of its levels
            for some in own:
                for at, z in some.items():
                    nearest[role][at] = min(z, nearest[role].get(at, math.inf))
        for role, own in seen.items():
            alone = [at for at, r in first.items() if r == role and all(first.get((at[0] + i, at[1] + j)) == role for i, j in near)]
            for level, some in enumerate(own):
                off = [(at, other) for at in alone
                       for z, other in [min(((nearest[o][at], o) for o in seen if o != role and at in nearest[o]), default=(math.inf, "nothing"))]
                       if (at not in some or z < some[at] - PROUD) and (not laid or other in laid[:laid.index(role)])]
                if len(off) > few * len(alone) + (3 if few else 0):         # the other one may be too thin at level 0 for its faces to have told
                    lined = {o: _lined(levels[0][o], view, low, cell) for o in {o for _, o in off} if o in levels[0]}
                    off = [(at, o) for at, o in off if lined.get(o, {}).get(at, math.inf) > own[0][at]]
                if len(off) > few * len(alone) + (3 if few else 0):
                    at, other = off[0]
                    spot = ", ".join(f"{low[n] + (at[n] + 0.5) * cell:.3f}" for n in (0, 1))
                    return f"{other} shows through {role} at level {level}, seen from {name}: at {len(off)} of {len(alone)} places, as ({spot})"
    return None


# ---------- one asset ---------------------------------------------------------

ENDS = {"low": lambda stream, span: span[0], "high": lambda stream, span: span[1],
        "either": lambda stream, span: span[int(stream.share() * 2)]}      # every size at an end of its range
SIZED = 1e-3            # m
FAINT = 4               # a small part is looked at where it is this many times the slack, some pixels: its light tells no more in fewer
PAINT = ("color_seed",)  # an option that changes no mesh
SPANS = {"length": LENGTH, "drop": DROP, "lean": (3.0, 35.0), "lights": range(1, 13), "persons": range(1, 9)}      # what is tried of an option without choices, rising
Run = tuple[str, dict, str | None]      # a family, its options, and the end its sizes are at


def planned(run: Run):
    """The plan of a run, and what its family says of it."""
    name, options, end = run
    family = importlib.import_module(f"families.{name}")
    args = argparse.Namespace(**{**vars(family_parser(family).parse_args([])), **options})
    with mock.patch.object(Stream, "draw", ENDS[end] if end else Stream.draw), mock.patch.object(family, "_plan", family._plan.__wrapped__):
        plan = family._plan(family.spec_from_args(args))
        with mock.patch.object(family, "_plan", lambda spec: plan):
            return plan, family.validate(args)


def level_problem(run: Run) -> str | None:
    """What is wrong with the levels of one asset: what every family's are held to, their size, what shows through, and the light of its small parts."""
    plan, told = planned(run)
    levels = [plan.meshes(level) for level in ALL]
    placed = [{role: (creased(mesh, plan.hard(role)), 0.0) for role, mesh in own.items()} for own in levels]
    problem = levels_problem(placed, relit=[role.lower() for role in told.light], by_area=True, sides=(told.side, *told.besides))
    if problem:
        return problem
    lo, hi = bounds(list(levels[0].values()))
    for level, own in enumerate(levels):
        size = [b - a for a, b in zip(*bounds(list(own.values())))]
        for axis, value, (least, most) in zip("XYZ", size, ranges_at(level, told.size, max(b - a for a, b in zip(lo, hi)))):
            if not least - SIZED <= value <= most + SIZED:
                return f"level {level}: {value:.3f} m along {axis}, not {least:.3f} to {most:.3f}"
    return through_problem(levels) or small_problem(plan, told.light)


def small_problem(plan, relit: Collection[str] = ()) -> str | None:
    """A sort of small parts of an object, as its knobs, that a coarser level lights another way: core/light.py judges all the small pieces of an
    object together, where a few of one sort count for little."""
    make = getattr(importlib.import_module(type(plan).__module__), "mesh_of", None) or getattr(importlib.import_module(type(plan).__module__), "solid_of", part_mesh)
    for role in plan.finishes:
        own = [p for p in plan.parts if p.role == role]
        lo, hi = bounds([m for p in own for m in plan.solids[p.name]])
        size, sorts = max(b - a for a, b in zip(lo, hi)), {}
        for p in own:
            if max(b - a for a, b in zip(*p.box)) < SMALL * size and role.capitalize() not in relit:
                sorts.setdefault(re.sub(r"\d+|left|right|front|rear", "", p.name), []).append(p)
        for name, some in sorts.items():
            some = some[:4]                 # they are alike
            shade = [shaded(creased(joined([*(m for p in some for m in plan.solids[p.name]), _speck(lo), _speck(hi)]), plan.hard(role)), by_area=True)]
            for level in ALL[1:]:
                if max(b - a for p in some for a, b in zip(*p.box)) < FAINT * LEVELS[level].slack * size:
                    break
                meshes = [m for p in some for m in make(p, detail_at(level, size), plan.hard(role))]
                if meshes:
                    problem = light_problem([{name: shade[0]}] * level + [{name: shaded(creased(joined(meshes), plan.hard(role)), by_area=True)}])
                    if problem:
                        return f"by itself, {problem}"
    return None


def _speck(at: tuple[float, float, float]) -> Mesh:
    """Next to nothing at a corner of an object, for some of its parts to be judged by the size of all of it."""
    mb = MeshBuilder()
    ring = mb.ring([at, (at[0] + 1e-5, at[1], at[2]), (at[0], at[1] + 1e-5, at[2])])
    mb.face(ring, "speck")
    return Mesh(tuple(mb.verts), tuple(mb.faces), tuple(mb.roles), (((0.0, 0.0),) * 3,))


# ---------- many --------------------------------------------------------------

def forced_values(family, kinds: Sequence[str]) -> list[tuple[str, str, object]]:
    """(kind, option, value) of what a family's options may be asked for, by those of its `kinds` that take it: every one of an option's choices, one
    at a time and none of them where it takes several; without choices, the least and the most that the kind takes of `SPANS`. The family's own sweeps
    hold what is refused, but one that no kind takes by itself is forced nowhere, and raises."""
    parser, out = family_parser(family), []
    own = argparse.ArgumentParser(add_help=False)
    family.add_arguments(own)
    for option in (a for a in own._actions if a.dest not in ("kind", *PAINT)):
        if not option.choices and option.dest not in SPANS:
            raise AssertionError(f"--{option.dest} has no choices: say in SPANS what is tried of it")
        values = [[], *([v] for v in option.choices)] if option.nargs == "*" else list(option.choices or SPANS[option.dest])
        taken = {kind: [v for v in values if _taken(family, parser, {"kind": kind, option.dest: v})] for kind in all_kinds(family)}
        strange = [v for v in values if not any(v in some for some in taken.values())] if option.choices else [] if any(taken.values()) else values
        if strange:
            raise AssertionError(f"no kind takes --{option.dest} {strange}: the sweep would leave it out")
        for kind in kinds:
            some = taken[kind] if option.choices else taken[kind][:1] + taken[kind][1:][-1:]
            out += [(kind, option.dest, v) for v in some]
    return out


def runs_of(name: str, kinds: Sequence[str], seeds: int, forced: int, edged: int) -> list[Run]:
    """So many `seeds` of each kind as they come, `forced` of each value of each option of its own (`forced_values`), every other with its sizes at an
    end, and `edged` more of each end."""
    out = []
    for kind in kinds:
        out += [(name, {"kind": kind, "seed": seed}, None) for seed in range(seeds)]
        out += [(name, {"kind": kind, "seed": 500 + seed}, end) for end in ENDS for seed in range(edged)]
        for k, (_, option, value) in enumerate(forced_values(importlib.import_module(f"families.{name}"), [kind])):
            out += [(name, {"kind": kind, option: value, "seed": 1000 + 10 * k + n}, (None, *ENDS)[2 * (k + n) % 8 // 2]) for n in range(forced)]
    return out


def _taken(family, parser: argparse.ArgumentParser, options: dict) -> bool:
    """Whether a kind takes an option: the family's own sweeps hold what is refused."""
    try:
        family.spec_from_args(argparse.Namespace(**{**vars(parser.parse_args([])), **options}))
    except ValueError:
        return False
    return True


def sweep(test, runs: list[Run], check=level_problem) -> None:
    """`check` is a family's own function where it holds more than `level_problem`."""
    found = sweep_problems(check, runs, chunk=1)
    test.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))


def _counts(run: Run) -> list[int]:
    plan = planned(run)[0]
    return [sum(map(triangles, plan.meshes(level).values())) for level in ALL]


def medians(name: str, kind: str, seeds: int = 41) -> list[int]:
    """The triangles of a middling seed at each level."""
    return [sorted(some)[seeds // 2] for some in zip(*pooled(_counts, [(name, {"kind": kind, "seed": seed}, None) for seed in range(seeds)]))]


def suggested(name: str, kind: str) -> tuple[int, ...]:
    family = importlib.import_module(f"families.{name}")
    args = family_parser(family).parse_args([])
    args.kind = kind
    return level_suggestions(family, args)
