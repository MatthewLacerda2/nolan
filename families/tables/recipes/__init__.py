"""The recipes: how each base (`kinds.py`) is put together, a module each with one function,
`(variants, sizes, streams, sitter) -> Made`. Pure Python."""
from . import block, box, ends, fins, folding, legs, lift, pedestal, pegs, sled, trestle

RECIPES = {"legs": legs.legs, "pedestal": pedestal.pedestal, "trestle": trestle.trestle, "sled": sled.sled, "folding": folding.folding,
           "ends": ends.ends, "lift": lift.lift, "pegs": pegs.pegs, "block": block.blocks, "fins": fins.fins, "box": box.box}
