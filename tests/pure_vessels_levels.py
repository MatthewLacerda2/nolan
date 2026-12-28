"""The levels of detail of the vessels, without Blender: what every family's levels are held to (tests/levels.py),
and the family's own rules on how its parts meet, at every level.

    make test-pure T=tests/pure_vessels_levels.py
"""
import itertools
import math
import unittest
from dataclasses import replace

from core.levels import LEVELS, detail_at
from core.light import light_problem, shaded
from core.mesh import triangles
from families.vessels.kinds import KINDS
from families.vessels.profile import Line
from families.vessels.recipes import recipe_of
from families.vessels.spec import VesselSpec
from families.vessels.structure import Part
from families.vessels.trim import Leg
from tests.levels import levels_problem
from tests.pure_vessels_planter import clear_of_posts, clear_of_saucer, plan_extreme
from tests.sweep import sweep_problems

ALL = range(len(LEVELS))
SEEDS = 4               # of every form, as many with every size at an end of its range, and one with each option forced
MEETS = 1e-6            # m
HANDLE_CLEAR = 0.0005   # a handle stays this far over its saucer, where it spreads into the wall, m


def _plan(run: dict):
    run = dict(run)
    extreme = run.pop("extreme", False)
    spec = VesselSpec(**run)
    return plan_extreme(spec) if extreme else recipe_of(spec).plan(spec)


def _placed(parts: list[Part]) -> dict:
    return {part.name: (part.mesh, part.z) for part in parts}


def _runs() -> list[dict]:
    runs = []
    for kind, row in KINDS.items():
        for form, data in row.rows.items():
            options = [{"material": m} for m in data.materials] + [{"feature": f} for f in data.features]
            options += [{"handle": h} for h in sorted(set(getattr(data, "handles", ()))) if h != "none"]
            options += [{"saucer": True}] if data.saucer else []
            for k, option in enumerate([*[{}] * SEEDS, *[{"extreme": True}] * SEEDS, *options]):
                try:
                    VesselSpec(kind=kind, form=form, seed=k, **{o: x for o, x in option.items() if o != "extreme"})
                except ValueError:
                    continue            # not in any material, say: the family's own sweeps hold what is refused
                runs.append({"kind": kind, "form": form, "seed": k, **option})
    return runs


def _problem(run: dict) -> str | None:
    """What is wrong with the levels of one vessel."""
    plan = _plan(run)
    levels = [plan.parts(level) for level in ALL]
    problem = levels_problem([_placed(parts) for parts in levels])
    if problem:
        return problem
    if levels[-1] != plan.parts(len(levels) - 1):
        return "its last level is not the same twice"
    painted = _painted(levels[0])
    for level, parts in enumerate(levels):
        if _painted(parts) != painted:
            return f"level {level}: a colour ends at another height"
    for mix in itertools.product(ALL, repeat=len(levels[0])):       # each object goes coarse by its own size in the picture
        problem = _meeting_problem(plan, [levels[level][k] for k, level in enumerate(mix)])
        if problem:
            return f"levels {mix}: {problem}"
    return None


def _painted(parts: list[Part]) -> dict:
    """The heights that each colour of each part starts and ends at, but for a handle's, which is all of one."""
    out = {}
    for part in parts:
        for f, role in zip(part.mesh.faces, part.mesh.roles):
            if role in ("rim", "foot"):
                zs = [round(part.mesh.verts[i][2], 6) for i in f]
                low, high = out.get((part.name, role), (math.inf, -math.inf))
                out[part.name, role] = min(low, *zs), max(high, *zs)
    return out


def _meeting_problem(plan, parts: list[Part]) -> str | None:
    """Whether the parts of a vessel, each at a level of its own, still meet as they are planned to."""
    body, *under = parts
    low = min(z for _, _, z in body.mesh.verts)
    if abs(low) > MEETS:
        return f"{body.name} ends {low * 1000:.3f} mm over its own underside"
    if not under:
        return None
    other = under[0]
    if other.name == "Saucer":
        floor = other.mesh.verts[-1]            # the middle of its inner floor
        if abs(floor[2] - body.z) > MEETS:
            return f"it rests {(body.z - floor[2]) * 1000:.3f} mm over its saucer"
        if plan.spec.kind == "cup":
            return _cup_problem(plan, body, other)
        gap = clear_of_saucer(plan, parts)
        return f"it goes {-gap * 1000:.2f} mm into its saucer's wall" if gap <= 0 else None
    if max(z for _, _, z in other.mesh.verts) < body.z:
        return "its stand does not reach it"
    if plan.stand.bar and clear_of_posts(plan, body.mesh) < 0:
        return "it goes into the posts of its stand"
    return None


def _cup_problem(plan, cup: Part, saucer: Part) -> str | None:
    """Whether a cup goes into its saucer: its foot flat on the well, and no point of it under the dish."""
    n = sum(abs(v[2] - saucer.mesh.verts[1][2]) < 1e-9 and abs(math.hypot(*v[:2]) - math.hypot(*saucer.mesh.verts[1][:2])) < 1e-9
            for v in saucer.mesh.verts)
    rows = [(math.hypot(*v[:2]), v[2]) for v in saucer.mesh.verts[1:-1:n]]
    top = max(range(len(rows)), key=lambda k: rows[k][1])
    dish = Line(tuple((z, r) for r, z in reversed(rows[top:])))         # its upper side's height at a radius
    handle = plan.dims.max_diameter / 2 + 1e-4
    for x, y, z in cup.mesh.verts:
        r = math.hypot(x, y)
        if dish.points[0][1] < r < dish.points[-1][1]:
            gap = z + cup.z - dish.at(r)
            if gap < (HANDLE_CLEAR if r > handle else -MEETS):
                return f"it is {gap * 1000:.2f} mm over its saucer at r = {r:.4f}"
    return None


class LevelTests(unittest.TestCase):
    def test_every_level_is_the_same_vessel_and_its_parts_meet(self):
        runs = _runs()
        found = sweep_problems(_problem, runs, chunk=2)
        self.assertFalse(found, f"{len(found)} of {len(runs)}: " + "\n".join(map(str, found[:8])))

    def test_a_level_that_lost_its_handle_is_flagged(self):
        for run in ({"form": "mug", "seed": 3}, {"form": "espresso", "seed": 2}, {"kind": "vase", "form": "jug", "seed": 1}):
            plan = _plan(run)
            bare = replace(plan, handle=None)
            for level in (1, 2):
                levels = [plan.parts(n) for n in range(level)] + [bare.parts(level)]
                self.assertIn("lost at a coarser level", levels_problem([_placed(parts) for parts in levels]), run)

    def test_parts_that_no_longer_meet_are_flagged(self):
        plan = _plan({"form": "teacup", "seed": 3, "handle": "ear", "saucer": True})
        cup, saucer = plan.parts(2)
        self.assertIsNone(_meeting_problem(plan, [cup, saucer]))
        for z, words in ((cup.z + 0.001, "over its saucer"), (cup.z - 0.001, "over its saucer")):
            self.assertIn(words, _meeting_problem(plan, [replace(cup, z=z), saucer]))
        tilted = replace(saucer.mesh, verts=tuple((x, y, z * (1.5 if math.hypot(x, y) > 0.05 else 1.0))
                                                  for x, y, z in saucer.mesh.verts))
        self.assertIn("over its saucer at", _meeting_problem(plan, [cup, replace(saucer, mesh=tilted)]))
        plan = _plan({"kind": "planter", "form": "trough", "seed": 6, "extreme": True})
        pot, dish = plan.parts(0)[0], plan.parts(2)[1]
        self.assertIsNone(_meeting_problem(plan, [pot, dish]))
        wide = replace(pot.mesh, verts=tuple((x + math.copysign(1.5 * plan.saucer.room, x), y, z) for x, y, z in pot.mesh.verts))
        self.assertIn("into its saucer's wall", _meeting_problem(plan, [replace(pot, mesh=wide), dish]))

    def test_a_cut_side_stays_flat_to_the_light(self):
        """Seed 11, a tumbler of ten flat sides: each keeps its light where the row under the cut's lip is gone, and a lip that does
        not shade hard there, which bends the light down the whole side, is flagged."""
        plan = _plan({"seed": 11})
        self.assertEqual(plan.cut.shape, "facets")
        full, *coarser = ([shaded(p.mesh) for p in plan.parts(level)][0] for level in ALL)
        for level, one in enumerate(coarser, 1):
            before = [{"Cup": full}] * level
            self.assertIsNone(light_problem([*before, {"Cup": one}]), level)
            mesh = plan.parts(level)[0].mesh
            n = sum(1 for f in mesh.faces if 0 in f)
            bent = replace(mesh, sharp=tuple((a, b) for a, b in mesh.sharp if (a - 1) // n != (b - 1) // n))
            self.assertIn("lit another way", str(light_problem([*before, {"Cup": shaded(bent)}])), level)

    def test_a_round_leg_stays_round_to_the_light(self):
        """Its sides shade smooth at every level, however few; as a prism, each edge hard, it is flagged."""
        for seed in (23, 35):
            plan = _plan({"kind": "planter", "seed": seed})
            for level in (1, 2):
                legs = [Leg(top, bottom, plan.stand.thick, plan.stand.thin, "stand").mesh(detail_at(level, 2 * plan.stand.reach))
                        for top, bottom in plan.stand.legs]
                for leg in legs:
                    around = [f for f in leg.faces if len(f) == 4]
                    upright = {tuple(sorted(e)) for f in around for e in zip(f, (*f[1:], f[0])) if leg.verts[e[0]][2] != leg.verts[e[1]][2]}
                    self.assertFalse(upright & {tuple(sorted(e)) for e in leg.sharp}, (seed, level))
                full, made = ({"Stand": shaded(plan.parts(n)[1].mesh)} for n in (0, level))
                self.assertIsNone(light_problem([full] * level + [made]))
                prisms = {"Stand": shaded(plan.parts(level)[1].mesh, smooth=False)}
                self.assertIn("lit another way", str(light_problem([full] * level + [prisms])))
        for run in ({"seed": 45}, {"seed": 53}, {"seed": 1020, "extreme": True}):       # whose foot's edge lights all of a leg
            self.assertIsNone(_problem({"kind": "planter", **run}))

    def test_a_deep_rib_stays_round(self):
        """One that stands out by more than the slack has points between its edge and its middle at level 2."""
        plan = _plan({"kind": "planter", "seed": 4})
        self.assertGreater(plan.waves.depth, 2 * detail_at(2, plan.dims.height).slack)
        self.assertIsNone(light_problem([{"Planter": shaded(plan.parts(level)[0].mesh)} for level in ALL]))

    def test_a_coarser_level_is_made_of_points_of_the_full_one(self):
        """At the same columns: what is left out moves nothing that stays."""
        plan = _plan({"form": "tumbler", "seed": 2, "feature": "swirl"})
        detail = detail_at(2, plan.dims.height)
        whole = set(plan.mesh(replace(detail, slack=0.0)).verts)
        left = plan.mesh(detail).verts
        self.assertLess(len(left), 0.5 * len(whole))
        self.assertLessEqual(set(left), whole)

    def test_a_wall_keeps_two_faces(self):
        """The thinnest metal and glass: the inside is never as far out as the outside."""
        for run in ({"form": "mug", "material": "metal"}, {"form": "goblet", "material": "glass"},
                    {"form": "tumbler", "material": "glass", "feature": "swirl"},
                    {"kind": "planter", "form": "trough", "material": "metal"}):
            for seed in range(3):
                plan = replace(_plan({**run, "seed": seed}), handle=None)
                for level in (1, 2):
                    mesh, top = plan.parts(level)[0].mesh, max(v[2] for v in plan.parts(level)[0].mesh.verts)
                    base = mesh.verts[0]
                    self.assertEqual(base[:2], (0.0, 0.0))
                    n = sum(1 for f in mesh.faces if 0 in f)
                    rows = [mesh.verts[i:i + n] for i in range(1, len(mesh.verts) - 1, n)]
                    k = max(range(len(rows)), key=lambda k: max(v[2] for v in rows[k]))
                    floor = mesh.verts[-1][2]
                    for s in range(n):
                        line = [(math.hypot(*row[s][:2]), row[s][2]) for row in rows]
                        outer, inner = Line(tuple(line[:k + 1])), Line(tuple(line[k:]))
                        for z in (floor + (top - floor) * i / 40 for i in range(1, 36)):
                            self.assertGreater(outer.narrowest(z), inner.widest(z), (run, seed, level, z))

    def test_the_kinds_suggest_a_third_and_a_tenth(self):
        """The suggestions stand near what a middling seed takes."""
        for kind, row in KINDS.items():
            suggested = (row.triangle_suggestion, *row.coarser_suggestions)
            self.assertEqual(len(suggested), len(LEVELS))
            for level in (1, 2):
                counts = sorted(sum(triangles(p.mesh) for p in _plan({"kind": kind, "seed": s}).parts(level)) for s in range(41))
                self.assertLess(abs(counts[20] / suggested[level] - 1), 0.25, (kind, level, counts[20]))
