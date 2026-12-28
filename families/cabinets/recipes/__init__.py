"""The recipes: how each form (`kinds.py`) is put together, a module each with one function,
`(assembly, variants, sizes, streams, form) -> Made`. Pure Python."""
from . import case, frame, run, stairs

RECIPES = {"case": case.case, "hutch": case.case, "frame": frame.frame, "stairs": stairs.stairs, "run": run.run}
