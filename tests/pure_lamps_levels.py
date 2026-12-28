"""The levels of detail of the lamps, without Blender: the shared sweep of tests/furniture_levels.py over every kind as its seeds come, with each
value of each option forced, and with every size at an end of its range. The family's own sweeps hold level 0 over many more.

    make test-pure T=tests/pure_lamps_levels.py
"""
import math
import unittest
from collections.abc import Sequence
from dataclasses import replace

from core.furniture.parts import Bar
from core.levels import detail_at
from core.mesh import Mesh, bounds, cut, dot, sub
from families.lamps.kinds import KINDS
from families.lamps.shell import Shell, outline_of, solid_of
from tests.furniture_levels import ALL, Run, level_problem, medians, planned, runs_of, suggested, sweep

BEHIND = 1e-4           # how far behind the outer face of its shade a ring stays, m
SECTORS = 72            # that the faces of a shade are sorted into, round it


def _outer(shell: Shell, mesh: Mesh) -> list[list[tuple]]:
    """The triangles of a shade by the sectors round it that they are in, each corner as (out along its side, out across, along its axis)."""
    out = [[] for _ in range(SECTORS)]
    seen = [tuple(dot(sub(p, shell.origin), way) for way in (shell.side, shell.across, shell.axis)) for p in mesh.verts]
    for f in mesh.faces:
        for corners in cut(mesh, f):
            some = [seen[f[k]] for k in corners]
            turns = [math.atan2(v, u) % math.tau for u, v, _ in some]
            if max(turns) - min(turns) > math.pi:       # it is where the turns begin again
                turns = [a + math.tau * (a < math.pi) for a in turns]
            if min(math.hypot(u, v) for u, v, _ in some) < 1e-6:        # it ends on the axis
                turns = [0.0, math.tau - 1e-9]
            for k in range(int(min(turns) / math.tau * SECTORS), int(max(turns) / math.tau * SECTORS) + 1):
                out[k % SECTORS].append(some)
    return out


def _reach(faces: list[list[tuple]], u: float, v: float, h: float) -> float:
    """How far out the outermost face of a shade is, the way of (u, v) at a height; 0 without one."""
    far, most = math.hypot(u, v), 0.0
    x, y = u / far, v / far
    for some in faces[int(math.atan2(v, u) % math.tau / math.tau * SECTORS) % SECTORS]:
        # each corner as the ray sees it: how far beside it, how far above it, how far along it
        (a, b, r), (c, d, s), (e, f, t) = ((x * q - y * p, w - h, x * p + y * q) for p, q, w in some)
        area = (c - a) * (f - b) - (e - a) * (d - b)
        if abs(area) > 1e-15:
            one, two = ((c * f - e * d) / area, (e * b - a * f) / area)
            if min(one, two, 1 - one - two) > -1e-9:
                most = max(most, one * r + two * s + (1 - one - two) * t)
    return most


def ring_problem(shell: Shell, shades: Sequence[Mesh], rings: Sequence[Mesh]) -> str | None:
    """Where a ring inside a shade comes out through it, by radius round the shade: `through_problem` does not see a line so thin. Both at each
    of their levels, so any mix is looked at."""
    for level, shade in enumerate(shades):
        faces = _outer(shell, shade)
        for own, ring in enumerate(rings):
            for a, b in ((ring.verts[i], ring.verts[j]) for f in ring.faces for i, j in zip(f, (*f[1:], f[0])) if i < j):
                for p in (a, tuple((c + d) / 2 for c, d in zip(a, b))):
                    d = sub(p, shell.origin)
                    u, v = dot(d, shell.side), dot(d, shell.across)
                    past = math.hypot(u, v) + BEHIND - _reach(faces, u, v, dot(d, shell.axis))
                    if past > 0:
                        return f"at level {own} is {(past - BEHIND) * 1000:.2f} mm out of the {shell.name} at level {level}, near {tuple(round(c, 3) for c in p)}"
    return None


def ringed(plan) -> list[tuple[Shell, Bar]]:
    """The shades of a lamp and the rings that rest in them."""
    shells = {p.name: p for p in plan.parts if isinstance(p, Shell)}
    return [(shells[j.to], p) for p in plan.parts if isinstance(p, Bar) and p.closed for j in p.joins if j.to in shells]


def at_levels(plan, part) -> list[Mesh]:
    """The mesh of a part at each level at which it is made, as its object has it."""
    lo, hi = bounds([m for p in plan.parts if p.role == part.role for m in plan.solids[p.name]])
    size = max(b - a for a, b in zip(lo, hi))
    return [m for level in ALL for m in solid_of(part, detail_at(level, size), plan.hard(part.role))]


def lamp_level_problem(run: Run) -> str | None:
    """What any piece of furniture is held to, and the rings in its shades."""
    return level_problem(run) or rings_problem(planned(run)[0])


def lamp_rings_problem(run: Run) -> str | None:
    return rings_problem(planned(run)[0])


def rings_problem(plan) -> str | None:
    shades = {}
    for shell, ring in ringed(plan):
        problem = ring_problem(shell, shades.get(shell.name) or shades.setdefault(shell.name, at_levels(plan, shell)), at_levels(plan, ring))
        if problem:
            return f"{ring.name} {problem}"
    return None


class LevelTests(unittest.TestCase):
    def test_every_level_of_a_lamp_that_stands(self):
        sweep(self, runs_of("lamps", ["table", "floor", "desk"], *(6, 1, 2)), lamp_level_problem)

    def test_every_level_of_a_lamp_that_hangs_or_is_on_a_wall(self):
        sweep(self, runs_of("lamps", ["pendant", "wall"], *(6, 1, 2)), lamp_level_problem)

    def test_every_level_of_a_ring_stays_in_its_shade(self):
        """Over more seeds than the rest: the rings alone are soon looked at."""
        sweep(self, runs_of("lamps", list(KINDS), *(24, 2, 6)), lamp_rings_problem)

    def test_a_ring_that_comes_out_through_its_shade_is_flagged(self):
        """The sides of a shade of 16 sides come in by more than its wall leaves behind them; a ring 1 mm larger is out of any."""
        shell = Shell("shade", "shade", (0.1, 0.2, 0.3), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0), ((0.0, 0.12), (0.2, 0.17)), 0.0016)
        ring = shell.hoop("ring", 0.02, 0.0032)
        larger = replace(shell, line=tuple((h, r + 0.0015) for h, r in shell.line)).hoop("ring", 0.02, 0.0032)
        fewer = replace(shell, outline=outline_of("round", 16))
        for some, own, passes in ((shell, ring, True), (fewer, ring, False), (shell, larger, False)):
            problem = ring_problem(shell, [m for level in ALL for m in solid_of(some if level else shell, detail_at(level, 0.34))] if passes else solid_of(some), solid_of(own))
            self.assertEqual(problem is None, passes, problem)

    def test_the_suggestions_are_near_a_middling_seed(self):
        for kind in KINDS:
            for level, (count, told) in enumerate(zip(medians("lamps", kind), suggested("lamps", kind))):
                if level:
                    self.assertLess(abs(count / told - 1), 0.25, (kind, level, count))


if __name__ == "__main__":
    unittest.main()
