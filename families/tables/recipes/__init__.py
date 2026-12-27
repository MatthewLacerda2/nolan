"""The recipes: how each base (`kinds.py`) is put together, a module each with one function,
`(variants, sizes, streams, sitter) -> (parts, those of them that the top lies on)`. Pure Python."""
from . import folding, legs, pedestal, sled, trestle

RECIPES = {"legs": legs.legs, "pedestal": pedestal.pedestal, "trestle": trestle.trestle, "sled": sled.sled, "folding": folding.folding}
