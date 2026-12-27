"""How the drawers and the boards of a desk or a coffee table are made in each style, as data. Pure Python."""
from dataclasses import dataclass, field

from core.streams import Streams

from .bases import BASES, BOARDED, METALS, Odds


@dataclass(frozen=True)
class Look:
    """What a style gives a drawer: how its front is made, how it is fitted, and what a hand takes it by."""

    fronts: Odds
    fits: Odds
    handles: Odds
    handle_of: Odds
    front_of: Odds = field(default_factory=lambda: {"same": 5, "top": 1})       # as the boards round it, or as the top


LOOKS: dict[str, Look] = {
    "bistro": Look({"flat": 3, "framed": 1}, {"overlay": 1, "inset": 2}, {"knob": 3, "cup": 2, "ring": 1}, {"brass": 3, "metal": 1}),
    "farmhouse": Look({"flat": 2, "framed": 2}, {"overlay": 1, "inset": 3}, {"knob": 4, "cup": 3}, {"wood": 2, "metal": 3}, {"same": 3, "top": 2}),
    "mid_century": Look({"flat": 1}, {"overlay": 2, "inset": 1}, {"cutout": 3, "recess": 2, "knob": 2}, {"brass": 2, "wood": 2}),
    "industrial": Look({"flat": 1}, {"overlay": 2, "inset": 1}, {"cup": 2, "bar": 2, "ring": 1}, {"metal": 2, "steel": 1}, {"same": 2, "top": 1}),
    "modern": Look({"flat": 1}, {"overlay": 3, "inset": 1}, {"bar": 3, "cutout": 2, "none": 2, "recess": 1}, {"metal": 2, "steel": 2}, {"same": 3, "top": 2}),
    "traditional": Look({"flat": 1, "framed": 2, "raised": 3}, {"overlay": 1, "inset": 3}, {"bail": 4, "ring": 1, "knob": 2}, {"brass": 4, "metal": 1}),
}


def look_for(style: str, base: str, form: str, frame: str, top: str, seeded: Streams) -> dict[str, str]:
    """The variants that say how its boards and its drawers are made."""
    look = LOOKS[style]
    wooden = [s for s in (frame, top) if s in ("wood", "paint")]
    of_frame = BASES[base].recipe in BOARDED and form != "posts"      # its boards hold it up
    body = frame if of_frame else wooden[0] if wooden else "metal"
    front, fit = seeded("front").pick(look.fronts), seeded("fit").pick(look.fits)
    handle, handle_of = seeded("handle").pick(look.handles), seeded("handle surface").pick(look.handle_of)
    front_of = body if seeded("front surface").pick(look.front_of) == "same" or top not in ("wood", "paint") else top
    if body in METALS:                      # folded from sheet
        front, front_of = "flat", body
        handle = "bar" if handle in ("none", "bail", "ring") else handle
    if handle_of == "wood" and handle not in ("knob", "bar"):
        handle_of = "metal"
    return {"front": front, "fit": fit, "handle": handle, "body": body, "front_of": front_of, "handle_of": "none" if handle in ("none", "cutout") else handle_of}
