"""The wall a climber grows on, which is no part of the asset. Pure Python.

Metres; x runs along the wall from its middle, z up from its foot, and the wall's plane is y = 0 with the open air towards -Y, as
on the front of a building: an opening is (x0, z0, x1, z1), the `u0`, `z0`, `u1` and `z1` of one in a building's sidecar.
"""
import math
from collections.abc import Mapping
from dataclasses import dataclass

from core.streams import Streams

Rect = tuple[float, float, float, float]        # x0, z0, x1, z1

WIDTHS, HEIGHTS, MOST_OPENINGS = (1.0, 8.0), (2.0, 15.0), 20
COVERS = (0.05, 0.95)
CLEAR = 0.05            # the middle of a stem stays this far from an opening and from the wall's edges, m
OVERHANG = 0.04         # and a leaf hangs over either by so much at most, m
FOOT = 0.16             # the least width of wall that a root needs between two openings that reach the ground, m
LEAST = 0.1             # the width and the height of an opening, m
GROUNDED = 0.3          # an opening that starts lower than this leaves no place for a root under it, m
# what a building's window or door has round it that a climber stays off: beside, under and over it, m
TRIM = (0.13, 0.1, 0.2)


@dataclass(frozen=True)
class Wall:
    width: float
    height: float
    openings: tuple[Rect, ...] = ()

    def problem(self) -> str | None:
        """Why nothing can be grown on it."""
        for name, size, (lo, hi) in (("width", self.width, WIDTHS), ("height", self.height, HEIGHTS)):
            if not lo <= size <= hi:
                return f"a wall's {name} is {lo:g} to {hi:g} m, not {size}"
        if len(self.openings) > MOST_OPENINGS:
            return f"a wall has {MOST_OPENINGS} openings at most, not {len(self.openings)}"
        for box in self.openings:
            if len(box) != 4 or not (box[2] - box[0] >= LEAST and box[3] - box[1] >= LEAST):
                return f"an opening is x0,z0,x1,z1, {LEAST} m wide and high or more, not {box}"
        return None if self.feet() else "its openings leave no wall at the ground for a climber to root by"

    def feet(self) -> list[tuple[float, float]]:
        """The pieces of the wall's foot where a root has room, from x to x."""
        left, out = -self.width / 2 + CLEAR, []
        for x0, x1 in (*sorted((box[0], box[2]) for box in self.openings if box[1] < GROUNDED), (self.width / 2, math.inf)):
            if x0 - CLEAR - left >= FOOT - 2 * CLEAR:
                out.append((left, x0 - CLEAR))
            left = max(left, x1 + CLEAR)
        return out

    def free(self, x: float, z: float, clear: float = CLEAR) -> bool:
        """Whether a place is on the wall and `clear` of its edges and openings."""
        return (abs(x) <= self.width / 2 - clear and z <= self.height - clear
                and not any(x0 - clear < x < x1 + clear and z0 - clear < z < z1 + clear for x0, z0, x1, z1 in self.openings))

    def passes(self, a: tuple[float, float], b: tuple[float, float], clear: float = CLEAR) -> bool:
        """Whether a straight stem from one free place to another stays clear of every opening."""
        for x0, z0, x1, z1 in self.openings:
            first, last = 0.0, 1.0
            for p, q, lo, hi in ((a[0], b[0], x0 - clear, x1 + clear), (a[1], b[1], z0 - clear, z1 + clear)):
                if p == q:
                    if not lo < p < hi:
                        break
                    continue
                s, t = (lo - p) / (q - p), (hi - p) / (q - p)
                first, last = max(first, min(s, t)), min(last, max(s, t))
            else:
                if last - first > 1e-9:
                    return False
        return True

    def over(self, box: Rect) -> float:
        """How far what fills `box` hangs over an opening or the wall's edge at the most, m; 0 where it does not."""
        x0, z0, x1, z1 = box
        most = max(0.0, x1 - self.width / 2, -self.width / 2 - x0, z1 - self.height)
        for a, b, c, d in self.openings:
            most = max(most, min(x1 - a, c - x0, z1 - b, d - z0))
        return most


def draw_wall(seeded: Streams, climbs: float) -> Wall:
    """A likely wall: one to three storeys of a house or a yard, with none to four windows and perhaps a door, in line."""
    dice = seeded("wall")
    storeys = seeded("storeys").pick((1, 1, 2, 2, 3) if climbs > 9.0 else (1, 1, 2, 2))
    storey, columns = dice.draw((2.9, 3.5)), seeded("columns").pick((1, 2, 2, 3))
    width = max(1.9 * columns, dice.draw((2.4, 4.2)) * (1.0 + 0.32 * (columns - 1)))
    height = round(storeys * storey + dice.draw((0.0, 0.7)), 2)
    wide, tall, sill = dice.draw((0.85, 1.15)), dice.draw((1.4, 1.95)), dice.draw((0.7, 0.95))
    bay, places = width / columns, [(c, s) for s in range(storeys) for c in range(columns)]
    middles = [(c + 0.5) * bay - width / 2 for c in range(columns)]
    door = seeded("door").pick((None, None, *range(columns)))
    openings = []
    if door is not None:
        openings.append((middles[door] - 0.52, 0.0, middles[door] + 0.52, 2.15))
        places.remove((door, 0))
    windows = min(len(places), seeded("how many windows").pick((0, 1, 2, 2, 3, 4)))
    order = sorted(places, key=lambda place: seeded("window", *place).share())
    openings += [(middles[c] - wide / 2, s * storey + sill, middles[c] + wide / 2, s * storey + sill + tall) for c, s in sorted(order[:windows])]
    return Wall(round(width, 2), height, tuple(tuple(round(x, 3) for x in box) for box in openings))


def wall_of(building: Mapping, face: str = "front", height: float | None = None, trim: tuple[float, float, float] = TRIM) -> Wall:
    """The wall of a building's sidecar on one of its faces, up to `height` or its roof: its openings with the `trim` round them,
    and the stoop before the front. What no wall can be larger than, it is cut to. A row building's faces are flat but for that; a stepped tower's are not."""
    along = 0 if face in ("front", "back") else 1
    lows, highs = zip(*((tier["lo"], tier["hi"]) for tier in building["tiers"]))
    half = min(max(high[along] for high in highs), WIDTHS[1] / 2)
    top = min(height or math.inf, max(high[2] for high in highs), HEIGHTS[1])
    beside, under, over = trim
    openings = [(o["u0"] - beside, o["z0"] - under, o["u1"] + beside, o["z1"] + over) for o in building["openings"] if o["face"] == face]
    if face in ("back", "left"):        # seen from outside, those run the other way along the building's axis
        openings = [(-c, b, -a, d) for a, b, c, d in openings]
    stoop = building.get("stoop") if face == "front" else None
    if stoop:
        openings.append((stoop["u0"] - beside, 0.0, stoop["u1"] + beside, stoop["height"] + 1.0))
    seen = [box for box in openings if box[1] < top and box[0] < half and box[2] > -half]
    return Wall(round(2 * half, 4), round(top, 4), tuple(tuple(round(x, 4) for x in (a, max(0.0, b), c, d)) for a, b, c, d in seen))
