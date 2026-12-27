"""The recipes: how each build (`kinds.py`) is put together, a module each with one function,
`(variants, sizes, streams) -> parts`. Pure Python."""
from . import bentwood, ends, folding, joined, park, perch, sheet, stick, tube

RECIPES = {"stick": stick.stick, "joined": joined.joined, "bentwood": bentwood.bentwood, "tube": tube.tube,
           "folding": folding.folding, "perch": perch.perch, "sheet": sheet.sheet, "ends": ends.ends, "park": park.park}
